// pi extension: mark a local-model request made inside a routines task, so egpu can tell the owner's requests from
// the tickets and other background routines even while usage.lock is held. A pi process outside a routines task
// (no ROUTINES_TASK / ROUTINES_TACHE) leaves no mark. One file per live pid in <egpu run dir>/routine-requests:
// created before each local provider request, removed when the assistant message is finished (before tools run),
// at agent end, at session shutdown and on process exit.
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent"
import { mkdirSync, unlinkSync, writeFileSync } from "node:fs"
import { join } from "node:path"

const TASK = process.env.ROUTINES_TASK || process.env.ROUTINES_TACHE || ""

function isLocal(ctx: ExtensionContext | undefined): boolean {
  const model = ctx?.model
  const url = model?.baseUrl ?? ""
  return url.includes(":8089") || /llama-swap/i.test(url) || /llama-swap/i.test(model?.provider ?? "")
}

export default function (pi: ExtensionAPI) {
  if (!TASK) return
  const uid = typeof process.getuid === "function" ? process.getuid() : 0
  const base = process.env.EGPU_RUN || join(process.env.XDG_RUNTIME_DIR || `/run/user/${uid}`, "egpu")
  const dir = join(base, "routine-requests")
  const file = join(dir, String(process.pid))
  const pidsDir = join(base, "pi-routine-pids")
  const pidFile = join(pidsDir, String(process.pid))
  try {
    mkdirSync(pidsDir, { recursive: true })
    writeFileSync(pidFile, `${process.pid}\n`)
  } catch {}
  const clear = () => {
    try {
      unlinkSync(file)
    } catch {}
  }
  const mark = () => {
    try {
      mkdirSync(dir, { recursive: true })
      writeFileSync(file, `${Date.now() / 1000} ${process.pid}\n`)
    } catch {}
  }
  pi.on("before_provider_request", async (_event, ctx) => {
    if (isLocal(ctx)) mark()
  })
  pi.on("message_end", async (event) => {
    if ((event as { message?: { role?: string } })?.message?.role === "assistant") clear()
  })
  pi.on("agent_end", () => clear())
  pi.on("session_shutdown", () => clear())
  process.on("exit", () => {
    clear()
    try {
      unlinkSync(pidFile)
    } catch {}
  })
}
