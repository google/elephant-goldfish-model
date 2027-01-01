// Copyright 2026 Google LLC.
// SPDX-License-Identifier: Apache-2.0

// Server plugin for the experimental OpenCode V2 adapter (#282). The installer passes
// { primary: "egm", bundle: "<bundle root>", reviewers: { "<agent ID>": "<persona path>" },
//   agents: { "<agent ID>": <reviewer agent definition> } }.
// The generated config asks before every dispatch; this plugin allows the reviewer dispatches it
// has checked and denies the rest.

import { readFileSync, realpathSync } from "node:fs"
import { basename, isAbsolute, relative, resolve as resolvePath, sep } from "node:path"

type Part = { type: string; text?: string; metadata?: any }

// core/instructions carries every AGENTS.md and configured instruction file; Code Mode, MCP
// and skill guidance belong to the parent. Reviewers keep only these sources.
const KEEP = new Set(["core/date", "core/environment"])
const REVIEWER_TOOLS = new Set(["read", "glob"])
const READS_HEADER = "EGM required reads:"
const MAX_SESSIONS = 256
const touch = <K, V>(map: Map<K, V>, key: K, value: V, limit: number) => {
  map.delete(key)
  map.set(key, value)
  while (map.size > limit) map.delete(map.keys().next().value!)
}

const real = (path: string) => {
  if (!path) return undefined
  try {
    return realpathSync(path)
  } catch {
    return undefined
  }
}
const within = (path: string, root: string) => path === root || path.startsWith(root + sep)
// The installer's read rules deny *.env and *.env.*, then allow *.env.example. Matching ignores
// case here because macOS and Windows file systems usually do.
const secret = (path: string) => /\.env($|\.)/i.test(path) && !/\.env\.example$/i.test(path)
// OpenCode injects AGENTS.md as instructions; the guard strips the injected copy, and reviewers
// must not fetch it themselves.
const instructions = (path: string) => basename(path).toLowerCase() === "agents.md"

// OpenCode 2.2.6 starts read output with "Read file <path>, lines A-B", counting only the lines
// it returned, or "Read file <path>, 0 lines".
const readRange = (text: string): [number, number] | undefined => {
  const match = /, lines (\d+)-(\d+)$/.exec(text.split("\n", 1)[0])
  return match ? [Number(match[1]), Number(match[2])] : undefined
}
// Unreadable files count as empty, so they can never satisfy a required read.
const lineCount = (path: string) => {
  let text = ""
  try {
    text = readFileSync(path, "utf8")
  } catch {
    return 0
  }
  if (!text) return 0
  const lines = text.split("\n").length
  return text.endsWith("\n") ? lines - 1 : lines
}
const covers = (ranges: [number, number][], total: number) => {
  let next = 1
  for (const [start, end] of [...ranges].sort((a, b) => a[0] - b[0])) {
    if (start > next) break
    next = Math.max(next, end + 1)
  }
  return next > total
}

// Bullets after the last "EGM required reads:" header; models often add Markdown emphasis
// to the header and code spans or quotes to paths. An empty list is valid.
const declaredReads = (prompt: unknown) => {
  const text = String(prompt ?? "")
  const at = text.lastIndexOf(READS_HEADER)
  const [rest, ...lines] = at < 0 ? [""] : text.slice(at + READS_HEADER.length).split("\n")
  if (at < 0 || !/^[*_\s]*$/.test(rest)) return undefined
  const paths: string[] = []
  for (const line of lines.map((value) => value.trim())) {
    const bullet = /^[-*]\s+[`"']?(.+?)[`"']?$/.exec(line)
    if (bullet) paths.push(bullet[1].trim())
    else if (line) return undefined
  }
  return paths
}

export default {
  id: "egm-guard",
  async setup(ctx: any) {
    const { primary, bundle, reviewers, agents: definitions } = ctx.options ?? {}
    const ids = Object.keys(reviewers ?? {})
    if (typeof primary !== "string" || typeof bundle !== "string" || !ids.length || !ids.every((id) => definitions?.[id])) {
      throw new Error("egm-guard: missing installer options; no reviewer is registered")
    }
    const bundleRoot = realpathSync(bundle)
    const isReviewer = (agent: unknown): agent is string => typeof agent === "string" && Object.hasOwn(reviewers, agent)
    const maxAwaiting = MAX_SESSIONS * ids.length

    // Reviewers exist only through this plugin, so without it no reviewer can start.
    await ctx.agent.transform((agents: any) => {
      for (const [id, agent] of Object.entries(definitions)) agents.update(id, (info: any) => void Object.assign(info, agent))
    })

    const systems = new Map<string, string>()
    const systemOf = async (agent: string) => {
      if (!systems.has(agent)) {
        const info = await ctx.agent.get({ agentID: agent })
        systems.set(agent, info?.data?.system ?? info?.system ?? "")
      }
      return systems.get(agent)!
    }
    const directories = new Map<string, string>()
    const directoryOf = async (sessionID: string) => {
      if (directories.has(sessionID)) {
        const cached = directories.get(sessionID)!
        touch(directories, sessionID, cached, MAX_SESSIONS)
        return cached
      }
      const session = await ctx.session.get({ sessionID })
      const directory = session?.location?.directory ?? ctx.location.directory
      touch(directories, sessionID, directory, MAX_SESSIONS)
      return directory
    }
    // The Location and its project worktree are internal to OpenCode; the bundle is the one allowed external root.
    const rootsOf = async (sessionID: string) => {
      const directory = real(await directoryOf(sessionID))
      const project = real(ctx.location?.project?.directory ?? "")
      return [directory, directory && project && within(directory, project) ? project : undefined, bundleRoot].filter(
        (root): root is string => !!root,
      )
    }
    const resolve = (path: string, directory: string) => resolvePath(directory, path)
    // Checks the file a path resolves to, so symlinks cannot reach .env files or leave the roots.
    const allowedFile = (requested: string, directory: string, roots: string[]) => {
      if (secret(relative(directory, requested))) return false
      const target = real(requested)
      // A missing file cannot leak; the read itself reports it.
      if (!target) return true
      const root = roots.find((candidate) => within(target, candidate))
      return !!root && !secret(relative(root, target))
    }
    const reviewerMayRead = (requested: string, directory: string, roots: string[]) =>
      allowedFile(requested, directory, roots) && !instructions(requested) && !instructions(real(requested) ?? requested)

    const isolate = (strict: boolean) => async (event: any) => {
      if (!isReviewer(event.agent)) return
      const own = await systemOf(event.agent)
      event.system = (event.system ?? []).flatMap((part: Part) => {
        const sources = part.metadata?.experimental?.instructions
        if (!Array.isArray(sources)) return own && part.text === own ? [part] : []
        const kept = sources.filter((source: any) => KEEP.has(source.key))
        const metadata = { ...part.metadata, experimental: { ...part.metadata.experimental, instructions: kept } }
        return kept.length ? [{ ...part, text: kept.map((source: any) => source.text).join("\n\n"), metadata }] : []
      })
      // Without its own system prompt the reviewer has no EGM instructions; fail rather than run.
      if (strict && !event.system.some((part: Part) => part.text === own)) {
        throw new Error(`EGM: ${event.agent} system prompt not found; the guard does not recognize this OpenCode request`)
      }
      // Instruction files, notifications and plugin injections arrive as synthetic messages.
      const history = await ctx.session.context({ sessionID: event.sessionID })
      const synthetic = new Set(history.filter((message: any) => message.type === "synthetic").map((message: any) => message.id))
      event.messages = (event.messages ?? []).filter((message: any) => !synthetic.has(message.id))
      for (const tool of Object.keys(event.tools ?? {})) if (!REVIEWER_TOOLS.has(tool)) delete event.tools[tool]
    }

    // Dispatches that passed the checks in execute.before (sessionID -> tool call ID -> reviewer);
    // the permission hook allows only these.
    type Dispatch = { agent: string; state: "running" | "incomplete" }
    const live = new Map<string, Map<string, Dispatch>>()
    const open = new Map<string, Set<Dispatch>>()

    type Review = { agent: string; prompt: unknown }
    type Verdict = { agent: string; reasons: string[] }
    // Reviewers still running when their dispatch returned (child sessionID -> dispatch).
    const awaiting = new Map<string, Review & { sessionID: string; dispatch: Dispatch }>()
    const verdicts = new Map<string, Verdict>()
    const release = (sessionID: string, dispatch: Dispatch) => {
      const pending = open.get(sessionID)
      if (!pending) return
      pending.delete(dispatch)
      if (!pending.size) open.delete(sessionID)
    }
    const finish = (sessionID: string, dispatch: Dispatch, reasons: string[]) => {
      if (reasons.length) {
        dispatch.state = "incomplete"
        const pending = open.get(sessionID)
        if (pending) touch(open, sessionID, pending, MAX_SESSIONS)
      } else {
        release(sessionID, dispatch)
      }
    }
    const incomplete = async (child: string | undefined, { agent, prompt }: Review) => {
      const reads = declaredReads(prompt)
      if (!reads) return ["had no valid required reads declaration"]
      const ranges = new Map<string, [number, number][]>()
      let finalText = ""
      if (child) {
        const directory = await directoryOf(child)
        for (const message of await ctx.session.context({ sessionID: child })) {
          if (message.type !== "assistant") continue
          finalText = (message.content ?? []).filter((part: any) => part.type === "text").map((part: any) => part.text ?? "").join("")
          for (const part of message.content ?? []) {
            if (part.type !== "tool" || part.name !== "read" || part.state?.status !== "completed") continue
            const target = real(resolve(String(part.state.input?.path ?? ""), directory))
            const text = part.state.content?.find((content: any) => content.type === "text")?.text ?? ""
            const range = readRange(text)
            if (target && range) ranges.set(target, [...(ranges.get(target) ?? []), range])
          }
        }
      }
      // The orchestrator may list the persona too; report each file once.
      const required = new Map([reviewers[agent], ...reads].map((path) => [real(path) ?? path, path]))
      const missing = [...required].filter(([target]) => {
        const total = lineCount(target)
        return total === 0 || !covers(ranges.get(target) ?? [], total)
      }).map(([, path]) => path)
      // A reviewer that ends without text has not reviewed, even after reading everything.
      return [
        ...(missing.length ? [`did not read these required files in full: ${missing.join(", ")}`] : []),
        ...(finalText.trim() ? [] : ["returned no review text"]),
      ]
    }
    const noticeFor = (agent: string, reasons: string[]) =>
      `EGM: incomplete review. ${agent} ${reasons.join(" and ")}. Do not use this review; report it as incomplete.`
    // A restart loses `awaiting`; the child session still holds its agent and the dispatch prompt.
    const reviewOf = async (child: string): Promise<Review | undefined> => {
      if (awaiting.has(child)) return awaiting.get(child)
      const session = await ctx.session.get({ sessionID: child }).catch(() => undefined)
      const agent = session?.agent
      if (!isReviewer(agent)) return undefined
      const first = (await ctx.session.context({ sessionID: child })).find((message: any) => message.type === "user")
      const prompt = first?.text ?? (Array.isArray(first?.content)
        ? first.content.filter((part: any) => part.type === "text").map((part: any) => part.text ?? "").join("\n")
        : "")
      return { agent, prompt }
    }
    // OpenCode 2.3.0 and later run reviewers in the background and deliver each one's last reply to
    // the orchestrator as a <background-result> message, so the review is checked when it arrives.
    const RESULT = /^\s*<background-result kind="subagent" sessionID="(ses_[A-Za-z0-9]+)" state="([a-z]+)"([^>]*)>[\s\S]*<\/background-result>\s*$/
    const checkResults = async (text: string, sessionID: string) => {
      const envelope = RESULT.exec(text)
      if (!envelope) return text
      const [, child, state, attributes] = envelope
      let verdict = verdicts.get(child)
      if (verdict) {
        touch(verdicts, child, verdict, maxAwaiting)
      } else {
        const review = await reviewOf(child)
        if (!review) return text
        const reasons = state === "completed" ? await incomplete(child, review) : [`ended as ${state}`]
        verdict = verdicts.get(child) ?? { agent: review.agent, reasons }
        touch(verdicts, child, verdict, maxAwaiting)
      }
      const pending = awaiting.get(child)
      if (pending?.sessionID === sessionID) {
        finish(sessionID, pending.dispatch, verdict.reasons)
        awaiting.delete(child)
      }
      if (!pending || pending.sessionID === sessionID) directories.delete(child)
      if (!verdict.reasons.length) return text
      return `<background-result kind="subagent" sessionID="${child}" state="${state}"${attributes}>\n${noticeFor(verdict.agent, verdict.reasons)}\n</background-result>`
    }

    const contextHook = isolate(true)
    await ctx.session.hook("context", async (event: any) => {
      if (event.agent === primary) {
        // No dispatch is being evaluated while the parent calls the model, so leftover grants are
        // stale: execute.after does not fire for calls that fail before execution.
        const grants = live.get(event.sessionID)
        for (const dispatch of grants?.values() ?? []) dispatch.state = "incomplete"
        live.delete(event.sessionID)
        for (const message of event.messages ?? []) {
          if (message.role !== "user") continue
          if (typeof message.content === "string") message.content = await checkResults(message.content, event.sessionID)
          else {
            for (const part of message.content ?? []) {
              if (part.type === "text" && part.text) part.text = await checkResults(part.text, event.sessionID)
            }
          }
        }
      }
      await contextHook(event)
    })
    await ctx.session.hook("compaction", isolate(false))
    await ctx.session.hook("generate", isolate(false))

    await ctx.tool.hook("execute.before", async (event: any) => {
      // glob permissions see only the pattern, so a path through a project symlink would list outside files.
      if (isReviewer(event.agent) && event.tool === "glob" && event.input?.path !== undefined) {
        const directory = await directoryOf(event.sessionID)
        const target = real(resolve(String(event.input.path), directory))
        if (!target || !(await rootsOf(event.sessionID)).some((root) => within(target, root))) {
          throw new Error("EGM: reviewers may only glob inside the project and the EGM bundle")
        }
      }
      // The prompt tells the orchestrator to stop on an incomplete review; this holds it to that.
      if (event.agent === primary && (event.tool === "write" || event.tool === "edit")) {
        const pending = open.get(event.sessionID)
        if (pending?.size) {
          touch(open, event.sessionID, pending, MAX_SESSIONS)
          throw new Error(
            `EGM: no report can be written yet. ${[...pending].map(({ agent, state }) => `${agent} is ${state}`).join(", ")}. ` +
              "Wait for a running reviewer's result; dispatch an incomplete reviewer again or stop and tell the user.",
          )
        }
      }
      if (event.tool !== "subagent" || event.agent !== primary || !isReviewer(event.input?.agent)) return
      const reads = declaredReads(event.input.prompt)
      if (!reads || reads.some((path) => !isAbsolute(path))) {
        throw new Error(
          `EGM: end the reviewer prompt with "${READS_HEADER}" followed by one "- <absolute path>" line for each file ` +
            "the stage requires the reviewer to read (target, standards, supplied reports); leave the list empty if there are none.",
        )
      }
      // A model can send the dispatch and a write as parallel calls in one turn, so hold writes
      // before the first await below gives a parallel write hook a chance to run.
      const pending = open.get(event.sessionID) ?? new Set<Dispatch>()
      const dispatch: Dispatch = { agent: event.input.agent, state: "running" }
      pending.add(dispatch)
      while (pending.size > maxAwaiting) pending.delete(pending.values().next().value!)
      touch(open, event.sessionID, pending, MAX_SESSIONS)
      try {
        // Fail before the reviewer runs rather than report an incomplete review afterwards.
        const directory = await directoryOf(event.sessionID)
        const roots = await rootsOf(event.sessionID)
        for (const path of reads) {
          if (!real(path) || !reviewerMayRead(path, directory, roots) || lineCount(path) === 0) {
            throw new Error(`EGM: required read is missing, empty, an AGENTS.md file, or outside the project and the EGM bundle: ${path}`)
          }
        }
      } catch (error) {
        release(event.sessionID, dispatch)
        throw error
      }
      // Every review is a fresh child: never resume a reviewer session.
      const { sessionID: _session, background: _background, ...input } = event.input
      event.input = input
      // A retry replaces failures already known when it starts, never a sibling still in flight.
      for (const prior of pending) {
        if (prior !== dispatch && prior.agent === input.agent && prior.state === "incomplete") pending.delete(prior)
      }
      const grants = live.get(event.sessionID) ?? new Map<string, Dispatch>()
      touch(grants, event.id, dispatch, maxAwaiting)
      touch(live, event.sessionID, grants, MAX_SESSIONS)
    })

    await ctx.tool.hook("execute.after", async (event: any) => {
      if (event.tool !== "subagent" || event.agent !== primary || !isReviewer(event.input?.agent)) return
      const agent = event.input.agent
      const grants = live.get(event.sessionID)
      const dispatch = grants?.get(event.id)
      if (grants) {
        grants.delete(event.id)
        if (!grants.size) live.delete(event.sessionID)
      }
      if (!dispatch) return
      if (event.status !== "completed") {
        dispatch.state = "incomplete"
        return
      }
      const child = event.result?.metadata?.sessionID
      const review = { agent, prompt: event.input.prompt }
      if (child && event.result?.metadata?.status === "running") {
        touch(awaiting, child, { ...review, sessionID: event.sessionID, dispatch }, maxAwaiting)
        return
      }
      const reasons = ["did not return a running background session"]
      finish(event.sessionID, dispatch, reasons)
      const notice = noticeFor(agent, reasons)
      event.result = {
        ...event.result,
        output: { ...event.result?.output, output: notice },
        content: [{ type: "text", text: notice }],
        metadata: { ...event.result?.metadata, egmIncomplete: reasons },
      }
    })

    // Project config and session rules can append allows after the installer's rules; configured
    // denies never reach this hook. It loosens one thing: a reviewer dispatch the guard has checked.
    await ctx.permission.hook("evaluate", async (event: any) => {
      const resources: string[] = event.resources ?? []
      // Reviewers serve only the EGM orchestrator, whose dispatches the hooks above check.
      if (event.action === "subagent" && event.agent !== primary && resources.some(isReviewer)) {
        event.effect = "deny"
        event.message = "EGM reviewers can only be dispatched by the egm agent."
        return
      }
      if (event.action === "subagent" && event.agent === primary) {
        const checked = new Set(Array.from(live.get(event.sessionID)?.values() ?? [], (dispatch) => dispatch.agent))
        const granted = resources.length > 0 && resources.every((resource) => checked.has(resource))
        event.effect = granted ? "allow" : "deny"
        if (!granted) event.message = "The egm agent dispatches only EGM reviewers, through the guard's checks."
        return
      }
      // The orchestrator's rules ask before .env files and outside reads, but they match the path as
      // written; ask too when a path inside the project resolves through a symlink to either.
      if (event.agent === primary && event.action === "read" && event.effect === "allow") {
        const directory = await directoryOf(event.sessionID)
        const roots = await rootsOf(event.sessionID)
        const escapes = resources.some((resource) => {
          const requested = resolve(resource, directory)
          const inside = [directory, ctx.location?.project?.directory, bundle, ...roots].some((root) => root && within(requested, root))
          return inside && !allowedFile(requested, directory, roots)
        })
        if (escapes) {
          event.effect = "ask"
          event.message = "This path resolves through a symlink to a .env file or outside the project."
        }
        return
      }
      if (!isReviewer(event.agent)) return
      let permitted = event.action === "glob"
      if (event.action === "external_directory") {
        permitted = resources.every((resource) => {
          // A directory that does not exist cannot leak; let the read report it as missing.
          const directory = resource.replace(/\/\*$/, "")
          return within(real(directory) ?? resolvePath(directory), bundleRoot)
        })
      }
      if (event.action === "read") {
        const directory = await directoryOf(event.sessionID)
        const roots = await rootsOf(event.sessionID)
        permitted = resources.every((resource) => reviewerMayRead(resolve(resource, directory), directory, roots))
      }
      if (!permitted) {
        event.effect = "deny"
        event.message = "EGM reviewers may only read the project and the EGM bundle, excluding .env and AGENTS.md files."
      }
    })
  },
}
