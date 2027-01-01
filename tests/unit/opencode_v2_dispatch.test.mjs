// Copyright 2026 Google LLC.
// SPDX-License-Identifier: Apache-2.0

import assert from "node:assert/strict"
import { mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { fileURLToPath } from "node:url"
import test from "node:test"
import guard from "../../adapters/opencode/plugin/index.ts"

const persona = fileURLToPath(new URL("../../agents/style.md", import.meta.url))
const bundle = fileURLToPath(new URL("../../", import.meta.url))
const standard = fileURLToPath(new URL("../../resources/document_standards/feature-spec-standard.md", import.meta.url))
const lines = readFileSync(persona, "utf8").trimEnd().split("\n").length

async function fixture(
  savedMessage,
  directory = process.cwd(),
  reviewText = "Review complete",
  projectDirectory = undefined,
) {
  const tool = {}, session = {}, permission = {}
  const options = { primary: "egm", bundle, reviewers: { reviewer: persona }, agents: { reviewer: {} } }
  const location = projectDirectory !== undefined
    ? { directory, project: { directory: projectDirectory } }
    : { directory }
  await guard.setup({
    options,
    location,
    agent: { transform() {} },
    permission: { hook(name, fn) { permission[name] = fn } },
    tool: { hook(name, fn) { tool[name] = fn } },
    session: {
      hook(name, fn) { session[name] = fn },
      get: async () => savedMessage ? { agent: "reviewer" } : {},
      context: async () => [...(savedMessage ? [{ type: "user", ...savedMessage }] : []), {
        type: "assistant", content: [
        { type: "text", text: reviewText },
        { type: "tool", name: "read", state: { status: "completed", input: { path: persona },
          content: [{ type: "text", text: `Read file ${persona}, lines 1-${lines}` }] } },
      ] }],
    },
  })
  const parent = { agent: "egm", sessionID: "parent" }
  return {
    async start(id, prompt = "EGM required reads:") {
      const event = { ...parent, id, tool: "subagent", input: { agent: "reviewer", prompt } }
      await tool["execute.before"](event)
      await tool["execute.after"]({ ...event, status: "completed", result: { metadata: { sessionID: `ses_${id}`, status: "running" } } })
    },
    async finish(id, state = "completed", body = "review") {
      const content = `<background-result kind="subagent" sessionID="ses_${id}" state="${state}">\n${body}\n</background-result>`
      const message = { role: "user", content }
      await session.context({ ...parent, messages: [message] })
      return message.content
    },
    write: (name) => tool["execute.before"]({ ...parent, tool: name }),
    // Start both hooks before awaiting either, matching parallel tool calls in one turn.
    parallel(id, prompt = "EGM required reads:", writeTool = "write") {
      const dispatch = tool["execute.before"]({ ...parent, id, tool: "subagent", input: { agent: "reviewer", prompt } })
      return [dispatch, tool["execute.before"]({ ...parent, tool: writeTool })]
    },
    async readPermission(path, agent = parent.agent) {
      const event = { ...parent, agent, action: "read", effect: "allow", resources: [path] }
      await permission.evaluate(event)
      return event.effect
    },
  }
}

test("the project path and its alias allow reads of the same ordinary file", async (t) => {
  const directory = mkdtempSync(join(tmpdir(), "egm-dispatch-"))
  const alias = `${directory}-alias`
  t.after(() => {
    rmSync(alias, { force: true })
    rmSync(directory, { recursive: true, force: true })
  })
  writeFileSync(join(directory, "design.md"), "# Design\n")
  symlinkSync(directory, alias, "junction")
  const [direct, aliased] = await Promise.all([fixture(undefined, directory), fixture(undefined, alias)])
  assert.equal(await direct.readPermission(join(alias, "design.md")), "allow")
  assert.equal(await aliased.readPermission(join(directory, "design.md")), "allow")
})

test("symlinks to .env or outside the project ask for egm and deny for reviewers", async (t) => {
  const parentDir = mkdtempSync(join(tmpdir(), "egm-symlink-"))
  const directory = join(parentDir, "project")
  const outside = join(parentDir, "outside")
  const alias = `${directory}-alias`
  t.after(() => {
    rmSync(alias, { force: true })
    rmSync(parentDir, { recursive: true, force: true })
  })
  mkdirSync(directory)
  mkdirSync(outside)
  writeFileSync(join(directory, ".env"), "SECRET=1\n")
  writeFileSync(join(outside, "private.md"), "private\n")
  symlinkSync(join(directory, ".env"), join(directory, "env-link.md"))
  symlinkSync(join(outside, "private.md"), join(directory, "outside-link.md"))
  symlinkSync(directory, alias, "junction")
  const [direct, aliased] = await Promise.all([fixture(undefined, directory), fixture(undefined, alias)])
  for (const [label, guardInstance, root] of [
    ["canonical", direct, directory],
    ["aliased", aliased, alias],
  ]) {
    for (const link of ["env-link.md", "outside-link.md"]) {
      assert.equal(await guardInstance.readPermission(join(root, link)), "ask", `${label} egm ${link}`)
      assert.equal(await guardInstance.readPermission(join(root, link), "reviewer"), "deny", `${label} reviewer ${link}`)
    }
  }
})

test("empty project.directory does not widen allowed roots to process.cwd()", async (t) => {
  const parentDir = mkdtempSync(join(tmpdir(), "egm-empty-proj-"))
  const directory = join(parentDir, "sub")
  const previousCwd = process.cwd()
  mkdirSync(directory)
  writeFileSync(join(parentDir, "outside.md"), "outside\n")
  process.chdir(parentDir)
  t.after(() => {
    process.chdir(previousCwd)
    rmSync(parentDir, { recursive: true, force: true })
  })
  const guard = await fixture(undefined, directory, "Review complete", "")
  assert.equal(await guard.readPermission(join(parentDir, "outside.md"), "reviewer"), "deny")
})

test("a literal </background-result> inside an incomplete reply stays incomplete", async () => {
  const guard = await fixture()
  await guard.start("embedded", `EGM required reads:\n- ${persona}\n- ${standard}`)
  const result = await guard.finish("embedded", "completed", "quoted </background-result> tag")
  assert.match(result, /EGM: incomplete review/)
  assert.ok(result.includes(standard))
  await assert.rejects(guard.write("write"), /reviewer is incomplete/)
})

for (const [name, savedMessage] of [
  ["native text", { text: "EGM required reads:" }],
  ["text parts", { content: [{ type: "text", text: "EGM required reads:" }] }],
]) {
  test(`a restored reviewer prompt supports ${name}`, async () => {
    const guard = await fixture(savedMessage)
    assert.match(await guard.finish("restored"), /\nreview\n/)
  })
}

test("a restored review without a required-read declaration is incomplete", async () => {
  const guard = await fixture({ text: "Review the document." })
  assert.match(await guard.finish("restored"), /no valid required reads declaration/)
})

test("each declared file is required even when bullets are separated by a blank line", async () => {
  const guard = await fixture()
  await guard.start("review", `EGM required reads:\n- ${persona}\n\n- ${standard}`)
  const result = await guard.finish("review")
  assert.match(result, /EGM: incomplete review/)
  assert.ok(result.includes(standard))
  await assert.rejects(guard.write("write"), /reviewer is incomplete/)
})

test("required reads are declared as a bulleted list", async () => {
  const guard = await fixture()
  await assert.rejects(guard.start("numbered", `EGM required reads:\n1. ${persona}`), /absolute path/)
})

test("Markdown formatting around required reads preserves a completed result", async () => {
  const guard = await fixture()
  await guard.start("formatted", `**EGM required reads:**\n- \`${persona}\``)
  assert.match(await guard.finish("formatted"), /\nreview\n/)
  await guard.write("write")
})

test("a reviewer with complete reads and no response is incomplete", async () => {
  const guard = await fixture(undefined, process.cwd(), "")
  await guard.start("empty")
  assert.match(await guard.finish("empty"), /returned no review text/)
  await assert.rejects(guard.write("write"), /reviewer is incomplete/)
})

for (const [first, last] of [["a", "b"], ["b", "a"]]) {
  test(`overlapping reviews, ${first} completes first`, async () => {
    const guard = await fixture()
    await guard.start("a")
    await guard.start("b")
    await guard.finish(first)
    await guard.finish(first)
    for (const tool of ["write", "edit"]) await assert.rejects(guard.write(tool), /reviewer is running/)
    await guard.finish(last)
    await guard.write("write")
  })
}

test("a sibling's success does not clear an incomplete review; a later retry can", async () => {
  const guard = await fixture()
  await guard.start("a")
  await guard.start("b")
  assert.match(await guard.finish("a", "failed"), /EGM: incomplete review/)
  assert.match(await guard.finish("b"), /\nreview\n/)
  await assert.rejects(guard.write("write"), /reviewer is incomplete/)
  await guard.start("retry")
  await guard.finish("a", "failed")
  await guard.finish("retry")
  await guard.write("write")
})

for (const writeTool of ["write", "edit"]) {
  test(`a parallel ${writeTool} in the same turn is held while a dispatch validates`, async () => {
    const guard = await fixture()
    const [dispatch, write] = guard.parallel("a", "EGM required reads:", writeTool)
    await assert.rejects(write, /reviewer is running/)
    await dispatch
  })
}

test("a rejected parallel dispatch cleans up its tentative hold without clearing earlier failures", async () => {
  const guard = await fixture()
  const [dispatch, write] = guard.parallel("a", "EGM required reads:\n- /nonexistent/egm-required.md")
  await assert.rejects(write, /reviewer is running/)
  await assert.rejects(dispatch, /required read is missing/)
  await guard.write("write")

  await guard.start("b")
  await guard.finish("b", "failed")
  const [failedRetry, blockedWrite] = guard.parallel("retry", "EGM required reads:\n- /nonexistent/egm-required.md")
  await assert.rejects(blockedWrite, /reviewer is running/)
  await assert.rejects(failedRetry, /required read is missing/)
  await assert.rejects(guard.write("write"), /reviewer is incomplete/)
})

async function trackedFixture(reviewText = "Review complete", directory = process.cwd()) {
  const tool = {}, session = {}, permission = {}
  const children = new Map()
  const getCalls = new Map()
  const contextCalls = new Map()
  const options = { primary: "egm", bundle, reviewers: { reviewer: persona }, agents: { reviewer: {} } }
  await guard.setup({
    options,
    location: { directory },
    agent: { transform() {} },
    permission: { hook(name, fn) { permission[name] = fn } },
    tool: { hook(name, fn) { tool[name] = fn } },
    session: {
      hook(name, fn) { session[name] = fn },
      get: async ({ sessionID }) => {
        getCalls.set(sessionID, (getCalls.get(sessionID) ?? 0) + 1)
        const child = children.get(sessionID)
        return child ? { agent: child.agent } : {}
      },
      context: async ({ sessionID }) => {
        contextCalls.set(sessionID, (contextCalls.get(sessionID) ?? 0) + 1)
        const child = children.get(sessionID)
        const reads = [{ path: persona, lines }, ...(child?.extraReads ?? [])]
        return [
          ...(child ? [{ type: "user", text: child.prompt }] : []),
          {
            type: "assistant",
            content: [
              { type: "text", text: reviewText },
              ...reads.map(({ path, lines: count }) => ({
                type: "tool", name: "read", state: {
                  status: "completed", input: { path },
                  content: [{ type: "text", text: `Read file ${path}, lines 1-${count}` }],
                },
              })),
            ],
          },
        ]
      },
    },
  })
  return {
    getCount: (sessionID) => getCalls.get(sessionID) ?? 0,
    contextCount: (sessionID) => contextCalls.get(sessionID) ?? 0,
    async before(sessionID, id, prompt = "EGM required reads:") {
      const event = { agent: "egm", sessionID, id, tool: "subagent", input: { agent: "reviewer", prompt } }
      await tool["execute.before"](event)
      return event
    },
    async start(sessionID, id, prompt = "EGM required reads:", extraReads = []) {
      const event = await this.before(sessionID, id, prompt)
      children.set(`ses_${id}`, { agent: "reviewer", prompt, extraReads })
      await tool["execute.after"]({ ...event, status: "completed", result: { metadata: { sessionID: `ses_${id}`, status: "running" } } })
    },
    async finish(sessionID, id, state = "completed", body = "review") {
      const content = `<background-result kind="subagent" sessionID="ses_${id}" state="${state}">\n${body}\n</background-result>`
      const message = { role: "user", content }
      await session.context({ agent: "egm", sessionID, messages: [message] })
      return message.content
    },
    context: (sessionID) => session.context({ agent: "egm", sessionID, messages: [] }),
    write: (sessionID, name = "write") => tool["execute.before"]({ agent: "egm", sessionID, tool: name }),
    async subagentPermission(sessionID) {
      const event = { agent: "egm", sessionID, action: "subagent", effect: "ask", resources: ["reviewer"] }
      await permission.evaluate(event)
      return event.effect
    },
    async readPermission(sessionID, path = persona, agent = "egm") {
      const event = { agent, sessionID, action: "read", effect: "allow", resources: [path] }
      await permission.evaluate(event)
      return event.effect
    },
  }
}

test("checked results evict child awaiting and directory state while caching verdicts across replays", async () => {
  const g = await trackedFixture()

  // Complete review: first delivery checks and evicts awaiting/directory; replay reuses cached verdict.
  await g.start("parent-ok", "ok1")
  const okFirst = await g.finish("parent-ok", "ok1")
  assert.match(okFirst, /\nreview\n/)
  await g.write("parent-ok")
  const okGetsAfterFirst = g.getCount("ses_ok1")
  const okContextsAfterFirst = g.contextCount("ses_ok1")
  const okSecond = await g.finish("parent-ok", "ok1")
  assert.equal(okSecond, okFirst)
  assert.equal(g.getCount("ses_ok1"), okGetsAfterFirst, "replayed result reuses cached verdict without session.get")
  assert.equal(g.contextCount("ses_ok1"), okContextsAfterFirst, "replayed result reuses cached verdict without session.context")
  await g.write("parent-ok")
  const okGetsBeforeRead = g.getCount("ses_ok1")
  await g.readPermission("ses_ok1", persona, "reviewer")
  assert.equal(g.getCount("ses_ok1"), okGetsBeforeRead + 1, "child directory was evicted after first check")

  // Failed review: first delivery uses awaiting without session.get; replay reuses cached verdict.
  await g.start("parent-fail", "fail1")
  const failFirst = await g.finish("parent-fail", "fail1", "failed")
  assert.match(failFirst, /EGM: incomplete review/)
  assert.equal(g.getCount("ses_fail1"), 0)
  assert.equal(g.contextCount("ses_fail1"), 0)
  await assert.rejects(g.write("parent-fail"), /reviewer is incomplete/)
  const failSecond = await g.finish("parent-fail", "fail1", "failed")
  assert.equal(failSecond, failFirst)
  assert.equal(g.getCount("ses_fail1"), 0, "replayed failed result reuses cached verdict without session.get")
  assert.equal(g.contextCount("ses_fail1"), 0, "replayed failed result reuses cached verdict without session.context")
  await assert.rejects(g.write("parent-fail"), /reviewer is incomplete/)

  // After retry succeeds, re-delivering the old failed result stays identical without re-blocking writes.
  await g.start("parent-fail", "retry1")
  assert.match(await g.finish("parent-fail", "retry1"), /\nreview\n/)
  assert.equal(await g.finish("parent-fail", "fail1", "failed"), failFirst)
  assert.equal(g.getCount("ses_fail1"), 0)
  assert.equal(g.contextCount("ses_fail1"), 0)
  await g.write("parent-fail")

  // Incomplete review (missing required file): replay returns the exact same cached notice.
  await g.start("parent-inc", "inc1", `EGM required reads:\n- ${persona}\n- ${standard}`)
  const incFirst = await g.finish("parent-inc", "inc1")
  assert.match(incFirst, /EGM: incomplete review/)
  assert.ok(incFirst.includes(standard))
  const incGetsAfterFirst = g.getCount("ses_inc1")
  const incContextsAfterFirst = g.contextCount("ses_inc1")
  const incSecond = await g.finish("parent-inc", "inc1")
  assert.equal(incSecond, incFirst)
  assert.equal(g.getCount("ses_inc1"), incGetsAfterFirst)
  assert.equal(g.contextCount("ses_inc1"), incContextsAfterFirst)
  await assert.rejects(g.write("parent-inc"), /reviewer is incomplete/)

  // Empty review text: replay returns the exact same cached notice.
  const emptyGuard = await trackedFixture("")
  await emptyGuard.start("parent-empty", "empty1")
  const emptyFirst = await emptyGuard.finish("parent-empty", "empty1")
  assert.match(emptyFirst, /returned no review text/)
  const emptyGetsAfterFirst = emptyGuard.getCount("ses_empty1")
  const emptyContextsAfterFirst = emptyGuard.contextCount("ses_empty1")
  assert.equal(await emptyGuard.finish("parent-empty", "empty1"), emptyFirst)
  assert.equal(emptyGuard.getCount("ses_empty1"), emptyGetsAfterFirst)
  assert.equal(emptyGuard.contextCount("ses_empty1"), emptyContextsAfterFirst)
})

test("replayed completed results stay valid after a required file grows and verdicts stay LRU-bounded", async (t) => {
  const directory = mkdtempSync(join(tmpdir(), "egm-verdicts-"))
  t.after(() => rmSync(directory, { recursive: true, force: true }))
  const doc = join(directory, "design.md")
  writeFileSync(doc, "# Design\nInitial draft\n")

  const g = await trackedFixture("Review complete", directory)
  const prompt = `EGM required reads:\n- ${doc}`
  const extraReads = [{ path: doc, lines: 2 }]

  // First completed delivery verifies against initial 2-line file and caches verdict.
  await g.start("parent-grow", "grow1", prompt, extraReads)
  const first = await g.finish("parent-grow", "grow1")
  assert.match(first, /\nreview\n/)
  await g.write("parent-grow")
  const getsAfterFirst = g.getCount("ses_grow1")
  const contextsAfterFirst = g.contextCount("ses_grow1")

  // Later in the session the design doc grows; replaying the earlier result must keep the cached completed verdict.
  writeFileSync(doc, "# Design\nInitial draft\nAdded section after review\nMore detail\n")
  const replayed = await g.finish("parent-grow", "grow1")
  assert.equal(replayed, first)
  assert.equal(g.getCount("ses_grow1"), getsAfterFirst, "replay must not re-fetch session")
  assert.equal(g.contextCount("ses_grow1"), contextsAfterFirst, "replay must not re-read child context")
  await g.write("parent-grow")

  // Verdicts cache is LRU-bounded by maxAwaiting (256 * 1 reviewer = 256).
  const docLru = join(directory, "lru-design.md")
  writeFileSync(docLru, "# Design\nInitial draft\n")
  const lruGuard = await trackedFixture("Review complete", directory)
  const lruPrompt = `EGM required reads:\n- ${docLru}`
  const lruReads = [{ path: docLru, lines: 2 }]

  await lruGuard.start("verdict-0", "v0", lruPrompt, lruReads)
  assert.match(await lruGuard.finish("verdict-0", "v0"), /\nreview\n/)
  await lruGuard.start("verdict-hot", "vhot", lruPrompt, lruReads)
  assert.match(await lruGuard.finish("verdict-hot", "vhot"), /\nreview\n/)

  const hotGetsAfterFirst = lruGuard.getCount("ses_vhot")
  const hotContextsAfterFirst = lruGuard.contextCount("ses_vhot")

  for (let i = 1; i <= 260; i++) {
    if (i === 150) {
      assert.match(await lruGuard.finish("verdict-hot", "vhot"), /\nreview\n/)
      assert.equal(lruGuard.getCount("ses_vhot"), hotGetsAfterFirst)
      assert.equal(lruGuard.contextCount("ses_vhot"), hotContextsAfterFirst)
    }
    await lruGuard.start(`verdict-${i}`, `v${i}`, lruPrompt, lruReads)
    assert.match(await lruGuard.finish(`verdict-${i}`, `v${i}`), /\nreview\n/)
  }

  const oldestGetsBefore = lruGuard.getCount("ses_v0")
  const oldestContextsBefore = lruGuard.contextCount("ses_v0")
  const newestGetsBefore = lruGuard.getCount("ses_v260")
  const newestContextsBefore = lruGuard.contextCount("ses_v260")

  // Grow docLru so an evicted verdict visibly re-evaluates while cached verdicts stay valid.
  writeFileSync(docLru, "# Design\nInitial draft\nExpanded later\nFourth line\n")

  assert.match(await lruGuard.finish("verdict-hot", "vhot"), /\nreview\n/)
  assert.equal(lruGuard.getCount("ses_vhot"), hotGetsAfterFirst, "recently touched verdict stays cached")
  assert.equal(lruGuard.contextCount("ses_vhot"), hotContextsAfterFirst)

  assert.match(await lruGuard.finish("verdict-260", "v260"), /\nreview\n/)
  assert.equal(lruGuard.getCount("ses_v260"), newestGetsBefore, "most recent verdict stays cached")
  assert.equal(lruGuard.contextCount("ses_v260"), newestContextsBefore)

  const evicted = await lruGuard.finish("verdict-0", "v0")
  assert.match(evicted, /EGM: incomplete review/)
  assert.ok(evicted.includes(docLru))
  assert.ok(lruGuard.getCount("ses_v0") > oldestGetsBefore, "oldest untouched verdict was evicted")
  assert.ok(lruGuard.contextCount("ses_v0") > oldestContextsBefore, "evicted verdict fell back to context re-evaluation")
  const evictedGetsBeforeRead = lruGuard.getCount("ses_v0")
  await lruGuard.readPermission("ses_v0", persona, "reviewer")
  assert.equal(lruGuard.getCount("ses_v0"), evictedGetsBeforeRead + 1, "child directory was evicted again after re-evaluation")
})

test("completed and rejected dispatch cycles do not retain empty open or live entries", async () => {
  const g = await trackedFixture()
  await g.start("sentinel-open", "sentopen")
  await g.before("sentinel-live", "sentlive")

  for (let i = 0; i < 300; i++) {
    const sid = `cycle-${i}`
    await assert.rejects(
      g.before(sid, `rej${i}`, "EGM required reads:\n- /nonexistent/egm-required.md"),
      /required read is missing/,
    )
    await g.start(sid, `c${i}`)
    assert.match(await g.finish(sid, `c${i}`), /\nreview\n/)
    await g.write(sid)
  }

  // If completed or rejected sessions leaked empty entries into open or live, 300 cycles would evict sentinels.
  await assert.rejects(g.write("sentinel-open"), /reviewer is running/)
  assert.equal(await g.subagentPermission("sentinel-live"), "allow")

  // Child directory entries from finished cycles were evicted rather than kept in the cache.
  const childGets = g.getCount("ses_c0")
  await g.readPermission("ses_c0", persona, "reviewer")
  assert.equal(g.getCount("ses_c0"), childGets + 1)

  // Stale grants cleared by session.context also delete empty live entries.
  const liveGuard = await trackedFixture()
  await liveGuard.before("sentinel-live", "sentlive")
  for (let i = 0; i < 300; i++) {
    const sid = `ctx-${i}`
    await liveGuard.before(sid, `stale${i}`)
    await liveGuard.context(sid)
  }
  assert.equal(await liveGuard.subagentPermission("sentinel-live"), "allow")
  assert.equal(await liveGuard.subagentPermission("ctx-299"), "deny")
  await assert.rejects(liveGuard.write("ctx-299"), /reviewer is incomplete/)
})

test("directory cache is LRU-bounded across many sessions", async () => {
  const g = await trackedFixture()
  await g.readPermission("dir-0")
  await g.readPermission("dir-0")
  assert.equal(g.getCount("dir-0"), 1, "cached directory avoids repeated session.get")

  await g.readPermission("dir-hot")
  for (let i = 1; i <= 260; i++) {
    if (i === 150) await g.readPermission("dir-hot")
    await g.readPermission(`dir-${i}`)
  }

  assert.equal(g.getCount("dir-hot"), 1, "recently accessed session stays cached")
  assert.equal(g.getCount("dir-260"), 1)
  await g.readPermission("dir-260")
  assert.equal(g.getCount("dir-260"), 1)

  await g.readPermission("dir-0")
  assert.equal(g.getCount("dir-0"), 2, "oldest untouched session was evicted")
})

test("orphaned sessions that never deliver results are bounded in open, awaiting, and live", async () => {
  const g = await trackedFixture()
  for (let i = 0; i < 300; i++) {
    await g.start(`orphan-${i}`, `orph${i}`)
  }

  // Oldest orphaned session was evicted from both open and awaiting; restart-recovery still produces the verdict.
  await g.write("orphan-0")
  assert.equal(g.getCount("ses_orph0"), 0)
  assert.match(await g.finish("orphan-0", "orph0", "failed"), /EGM: incomplete review/)
  assert.equal(g.getCount("ses_orph0"), 1, "evicted child fell back to session.get")

  // Most recent orphaned session remains tracked in both open and awaiting.
  await assert.rejects(g.write("orphan-299"), /reviewer is running/)
  assert.equal(g.getCount("ses_orph299"), 0)
  assert.match(await g.finish("orphan-299", "orph299", "failed"), /EGM: incomplete review/)
  assert.equal(g.getCount("ses_orph299"), 0, "recent child resolved from awaiting without session.get")
  await assert.rejects(g.write("orphan-299"), /reviewer is incomplete/)

  // Orphaned execute.before grants without execute.after or context are bounded in live.
  const liveGuard = await trackedFixture()
  for (let i = 0; i < 300; i++) {
    await liveGuard.before(`live-${i}`, `call${i}`)
  }
  assert.equal(await liveGuard.subagentPermission("live-0"), "deny")
  assert.equal(await liveGuard.subagentPermission("live-299"), "allow")

  // A single-session flood of unreturned dispatches stays fail-closed while bounding awaiting.
  const floodGuard = await trackedFixture()
  for (let i = 0; i < 300; i++) {
    await floodGuard.start("flood", `fl${i}`)
  }
  await assert.rejects(floodGuard.write("flood"), /reviewer is running/)
  assert.match(await floodGuard.finish("flood", "fl0", "failed"), /EGM: incomplete review/)
  assert.equal(floodGuard.getCount("ses_fl0"), 1)
  assert.match(await floodGuard.finish("flood", "fl299", "failed"), /EGM: incomplete review/)
  assert.equal(floodGuard.getCount("ses_fl299"), 0)
})
