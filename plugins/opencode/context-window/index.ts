// opencode plugin: the context window of local models is read from the server, not from opencode.jsonc.
// The provider transform notes the local models and applies the last value read; the read (at start, on each prompt
// and every 15 s) reloads providers when a value changes. Disable: OPENCODE_CONTEXT_WINDOW=0.
import { appendFileSync, mkdirSync } from "node:fs"
import { homedir } from "node:os"
import { dirname, join } from "node:path"
// @ts-ignore JS module of the repository
import { realContext, isLocal } from "../../context-window/context.mjs"

const LOG = join(homedir(), ".local", "state", "opencode-context-window.log")
const log = (msg: string) => {
  try {
    mkdirSync(dirname(LOG), { recursive: true })
    appendFileSync(LOG, `${new Date().toISOString()} ${msg}\n`)
  } catch {}
}

type Target = { provider: string; model: string; baseURL: string; apiKey?: string }

export default {
  id: "context-window",
  async setup(ctx: any) {
    if (process.env.OPENCODE_CONTEXT_WINDOW === "0") return
    const served = new Map<string, number>() // "provider/model" -> served window
    const targets = new Map<string, Target>() // local models seen in the configuration

    let busy = false
    async function read() {
      if (busy || !targets.size) return
      busy = true
      try {
        let changed = false
        for (const [key, t] of targets) {
          const n = await realContext(t.baseURL, t.model, { apiKey: t.apiKey }).catch(() => undefined)
          if (!n || served.get(key) === n) continue
          log(`${key}: ${served.get(key) ?? "declared value"} -> ${n}`)
          served.set(key, n)
          changed = true
        }
        if (changed) await ctx.model.reload()
      } catch (e: any) {
        log(`error: ${e?.stack ?? e}`)
      } finally {
        busy = false
      }
    }

    await ctx.model.transform((t: any) => {
      try {
        let added = false
        for (const m of [...(t.list() ?? [])]) {
          const p = t.provider.get(m.providerID)
          const base = m.settings?.baseURL ?? (p?.provider ?? p)?.settings?.baseURL
          if (!base || !isLocal(base)) continue
          const id = String(m.modelID ?? m.id)
          const key = `${m.providerID}/${m.id}`
          if (!targets.has(key)) added = true
          targets.set(key, { provider: m.providerID, model: id, baseURL: base, apiKey: (p?.provider ?? p)?.settings?.apiKey })
          const n = served.get(key)
          if (n && m.limit?.context !== n) t.update(m.providerID, m.id, (x: any) => { x.limit = { ...(x.limit ?? {}), context: n } })
        }
        if (added) setTimeout(read, 0)
      } catch (e: any) {
        log(`transform: ${e?.stack ?? e}`)
      }
    })

    const timer = setInterval(read, 15_000)
    ;(timer as any).unref?.()
    await ctx.session.hook("prompt", () => read().then(() => undefined))
  },
}
