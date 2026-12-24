// pi extension: the context window of a local model is read from the server, not from models.json.
// Install: symlink into ~/.pi/agent/extensions/. Disable: PI_CONTEXT_WINDOW=0.
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { realpathSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

// real path (the extension is a symlink) to find the shared module of the repository
const here = dirname(realpathSync(fileURLToPath(import.meta.url)));
const shared = import(pathToFileURL(join(here, "..", "context-window", "context.mjs")).href);

export default function (pi: ExtensionAPI) {
  if (process.env.PI_CONTEXT_WINDOW === "0") return;
  let last = "";

  async function adjust(ctx: any) {
    const m = ctx?.model;
    if (!m?.baseUrl) return;
    let n: number | undefined;
    try {
      n = await (await shared).realContext(m.baseUrl, m.id);
    } catch {
      return;
    }
    if (!n || n === m.contextWindow) return;
    const before = m.contextWindow;
    m.contextWindow = n;
    const key = `${m.provider}/${m.id}:${n}`;
    if (key !== last && ctx.hasUI) ctx.ui.notify(`Context of ${m.id}: ${before} -> ${n} tokens (served by the loaded model)`, "info");
    last = key;
  }

  for (const ev of ["session_start", "model_select", "input", "turn_end"] as const) pi.on(ev as any, async (_e: any, ctx: any) => adjust(ctx));
}
