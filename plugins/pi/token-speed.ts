// pi extension: live generation speed in the footer, like an FPS counter. While the assistant streams it shows
// tokens/s over a short rolling window; after the message it shows the final speed (provider output tokens over
// decode time). Deltas count as tokens (llama.cpp / OpenAI-compatible streams send one per chunk).
// PI_TOKEN_SPEED=0 disables.
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent"

const ENABLED = process.env.PI_TOKEN_SPEED !== "0"
const KEY = "token-speed"
const WINDOW_MS = 1500 // rolling window for the live rate
const SILENCE_MS = 700 // no token for this long (prefill, pause): show …
const TICK_MS = 200 // footer refresh, like a frame counter

// Live tokens/s from the arrival times of deltas since the stream's first token.
export function liveRate(stamps: number[], startedAt: number, now: number): number | null {
  while (stamps.length && stamps[0] < now - WINDOW_MS) stamps.shift()
  const last = stamps[stamps.length - 1]
  if (last === undefined || now - last > SILENCE_MS) return null
  const elapsed = Math.max(Math.min(WINDOW_MS, now - startedAt), 1)
  return (stamps.length * 1000) / elapsed
}

const isDelta = (e: any): e is { delta: string } =>
  typeof e?.type === "string" && e.type.endsWith("_delta") && typeof e.delta === "string" && e.delta.length > 0

export default function (pi: ExtensionAPI) {
  if (!ENABLED) return
  let ctx: ExtensionContext | undefined
  let timer: ReturnType<typeof setInterval> | undefined
  let stamps: number[] = []
  let startedAt = 0
  let lastAt = 0
  let tokens = 0

  const show = (text: string, color: "accent" | "dim") => {
    try {
      ctx?.ui.setStatus(KEY, ctx.ui.theme.fg(color, text))
    } catch {}
  }
  const stopTimer = () => {
    if (timer) clearInterval(timer)
    timer = undefined
  }
  const tick = () => {
    if (!startedAt) return
    const rate = liveRate(stamps, startedAt, Date.now())
    if (rate === null) show("… tok/s", "dim")
    else show(`${Math.round(rate)} tok/s`, "accent")
  }

  pi.on("message_start", (event, c) => {
    if ((event.message as any)?.role !== "assistant") return
    ctx = c
    stopTimer()
    stamps = []
    startedAt = 0
    lastAt = 0
    tokens = 0
    show("… tok/s", "dim")
    timer = setInterval(tick, TICK_MS)
    timer.unref?.()
  })

  pi.on("message_update", (event, c) => {
    ctx = c
    if ((event.message as any)?.role !== "assistant") return
    if (!isDelta(event.assistantMessageEvent)) return
    const now = Date.now()
    if (!startedAt) startedAt = now
    lastAt = now
    tokens++
    stamps.push(now)
    // throttle the footer update to one per tick; the timer handles decay between tokens
    if (!timer) tick()
  })

  pi.on("message_end", (event, c) => {
    if ((event.message as any)?.role !== "assistant") return
    ctx = c
    stopTimer()
    const usage = (event.message as any).usage?.output
    const ms = lastAt - startedAt
    let rate: number | null = null
    if (typeof usage === "number" && usage > 0 && ms > 0) rate = usage / (ms / 1000)
    else if (tokens > 1 && ms > 0) rate = tokens / (ms / 1000)
    if (rate !== null && Number.isFinite(rate)) show(`${Math.round(rate)} tok/s`, "dim")
    else if (tokens === 0) ctx.ui.setStatus(KEY, undefined)
    stamps = []
    startedAt = 0
    lastAt = 0
    tokens = 0
  })

  pi.on("session_shutdown", () => {
    stopTimer()
    try {
      ctx?.ui.setStatus(KEY, undefined)
    } catch {}
  })
}
