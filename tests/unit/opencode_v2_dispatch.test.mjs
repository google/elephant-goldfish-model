// Copyright 2026 Google LLC.
// SPDX-License-Identifier: Apache-2.0

import assert from "node:assert/strict"
import { mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { basename, dirname, join } from "node:path"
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
  extraReads = [],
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
        ...extraReads.map((path) => ({ type: "tool", name: "read", state: { status: "completed", input: { path },
          content: [{ type: "text", text: `Read file ${path}, lines 1-${readFileSync(path, "utf8").trimEnd().split("\n").length}` }] } })),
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

test("a retry of the same reviewer for a different target does not clear an incomplete review", async () => {
  const guard = await fixture(undefined, process.cwd(), "Review complete", undefined, [standard])
  const reads = (path) => `EGM required reads:\n- ${path}`
  await guard.start("x", reads(standard))
  assert.match(await guard.finish("x", "failed"), /EGM: incomplete review/)
  await assert.rejects(guard.write("write"), /reviewer is incomplete/)
  await guard.start("y", reads(persona))
  assert.match(await guard.finish("y"), /\nreview\n/)
  await assert.rejects(guard.write("write"), /reviewer is incomplete/)
  // Retrying the same target clears it.
  await guard.start("x2", reads(standard))
  await guard.finish("x2")
  await guard.write("write")
})

test("a retry that spells the same file differently still clears an incomplete review", async () => {
  const guard = await fixture(undefined, process.cwd(), "Review complete", undefined, [standard])
  const reads = (path) => `EGM required reads:\n- ${path}`
  await guard.start("x", reads(standard))
  await guard.finish("x", "failed")
  await assert.rejects(guard.write("write"), /reviewer is incomplete/)
  await guard.start("x2", reads(`${dirname(standard)}/./${basename(standard)}`))
  await guard.finish("x2")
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
