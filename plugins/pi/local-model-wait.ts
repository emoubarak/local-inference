// pi extension: wait for the local model instead of failing while the GPU is busy.
// When egpu lends the card to a render or a generator, llama-swap refuses to start the model and answers 500
// "upstream command exited prematurely" in ~0.25 s; pi's own retry (2 s, 4 s, 8 s) is far too short and the session
// stops with a cryptic error. Before each local request (and before compaction), poll llama-swap /running and wait
// until a GPU model is ready, showing why in the footer. PI_LOCAL_WAIT=0 disables; PI_LOCAL_WAIT_MIN=20 sets the cap.
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { execFile } from "node:child_process";
import { realpathSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const ENABLED = process.env.PI_LOCAL_WAIT !== "0";
const MAX_WAIT_MS = Math.max(0, Number(process.env.PI_LOCAL_WAIT_MIN ?? "20")) * 60_000;
const KEY = "local-wait";
// real path (the extension is a symlink) to find the shared module beside this file
const here = dirname(realpathSync(fileURLToPath(import.meta.url)));
const shared = import(pathToFileURL(join(here, "local-model-wait.mjs")).href);

type Running = { model?: string; state?: string; cmd?: string };

async function fetchRunning(root: string): Promise<{ running: Running[] } | null> {
  const res = await fetch(`${root}/running`, { signal: AbortSignal.timeout(2500) });
  if (res.status === 404) return null; // plain llama-server or another server, not llama-swap
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as { running: Running[] };
}

function egpuReason(): Promise<string> {
  return new Promise((resolve) => {
    execFile("egpu", ["status", "--json"], { timeout: 2500 }, (err, stdout) => {
      if (err) return resolve("");
      try {
        const st = JSON.parse(stdout);
        const reason = String(st.reason ?? st.raison ?? "");
        const granted = /reservation:\s*(.+)$/i.exec(reason);
        if (granted) return resolve(granted[1].trim());
        if (/another program/i.test(reason)) return resolve("un autre programme utilise le GPU");
        resolve("");
      } catch {
        resolve("");
      }
    });
  });
}

function rootOf(baseUrl: string | undefined): string {
  if (!baseUrl) return "";
  return baseUrl.replace(/\/+$/, "").replace(/\/v1$/, "");
}

export default function (pi: ExtensionAPI) {
  if (!ENABLED) return;

  async function waitForModel(ctx: ExtensionContext) {
    const baseUrl = ctx.model?.baseUrl;
    const mod = await shared;
    if (!baseUrl || !mod.isLocal(baseUrl)) return;
    const root = rootOf(baseUrl);
    let lastReason = "";
    let saidAt = 0;
    let shown = false;
    const signal = ctx.signal;
    const show = async (force: boolean) => {
      const t = Date.now();
      if (!force && t - saidAt < 5000) return;
      saidAt = t;
      lastReason = (await egpuReason()) || lastReason;
      const msg = lastReason
        ? `GPU occupé : ${lastReason} — attente du modèle local`
        : "Attente du modèle local (GPU occupé)";
      try {
        if (ctx.hasUI) ctx.ui.setStatus(KEY, `⏳ ${msg}`);
        ctx.ui.setWorkingMessage(`⏳ ${msg}`);
        shown = true;
      } catch {}
    };
    const quiet = () => {
      if (!shown) return;
      try {
        if (ctx.hasUI) ctx.ui.setStatus(KEY, undefined);
        ctx.ui.setWorkingMessage();
      } catch {}
      shown = false;
    };

    let first = true;
    await mod.waitForLocalModel({
      root,
      fetchRunning,
      maxWaitMs: MAX_WAIT_MS,
      pollMs: 2000,
      signal,
      onProgress: () => {
        void show(first);
        first = false;
      },
    });
    quiet();
  }

  pi.on("before_provider_request", async (_event, ctx) => {
    await waitForModel(ctx);
  });
  pi.on("session_before_compact", async (_event, ctx) => {
    await waitForModel(ctx);
  });
  pi.on("session_shutdown", (_event, ctx) => {
    try {
      if (ctx.hasUI) ctx.ui.setStatus(KEY, undefined);
    } catch {}
  });
}
