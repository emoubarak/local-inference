// Wait for a llama-swap GPU model to be ready before sending a request.
// While the card is lent to a reservation (render, image/video generation, inspection), llama-swap cannot start the
// model and answers 500 "upstream command exited prematurely" in a fraction of a second; a client that retries with
// its own 2 s backoff still fails for the whole job. Polling /running here lets the request wait quietly instead.
//
// Only local or private-network llama-swap servers: a hosted API is never polled and never delayed.
const LOCAL = /^(localhost|127(\.\d+){3}|\[?::1\]?|10(\.\d+){3}|192\.168(\.\d+){2}|100(\.\d+){3}|[a-z0-9-]+)$/i;

export function isLocal(baseUrl) {
  try {
    return LOCAL.test(new URL(baseUrl).hostname);
  } catch {
    return false;
  }
}

// Same rule as egpu: a model is on the arbitrated card unless its command carries the iGPU marker alone.
export function usesGpu(cmd) {
  if (typeof cmd !== "string") return false;
  return cmd.includes("CUDA0") || !cmd.includes("Vulkan0");
}

export function gpuModelReady(running) {
  return (Array.isArray(running) ? running : []).some(
    (m) => usesGpu(m?.cmd) && (m?.state ?? "ready") === "ready",
  );
}

function defaultSleep(ms, signal) {
  return new Promise((resolve) => {
    if (signal?.aborted) return resolve();
    const done = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", done);
      resolve();
    };
    const timer = setTimeout(done, ms);
    signal?.addEventListener("abort", done, { once: true });
  });
}

// fetchRunning(root) -> {running: [...]} or null when the server is not llama-swap (no /running, HTTP 404).
// Throws on a network error or unexpected status: llama-swap restarting is treated as busy, not as unsupported.
export async function waitForLocalModel({
  root,
  fetchRunning,
  maxWaitMs = 20 * 60_000,
  pollMs = 2000,
  signal,
  onProgress,
  sleep = defaultSleep,
  now = Date.now,
}) {
  const started = now();
  for (;;) {
    if (signal?.aborted) return { ok: false, aborted: true, waitedMs: now() - started };
    let data;
    let reason = "";
    try {
      data = await fetchRunning(root);
    } catch (err) {
      reason = "llama-swap injoignable";
    }
    if (data === null) return { ok: true, skipped: "not llama-swap", waitedMs: now() - started };
    const running = Array.isArray(data?.running) ? data.running : [];
    if (gpuModelReady(running)) return { ok: true, waitedMs: now() - started };
    const elapsed = now() - started;
    onProgress?.({ elapsedMs: elapsed, running, reason });
    if (elapsed >= maxWaitMs) return { ok: false, waitedMs: elapsed, reason: reason || "modèle local indisponible" };
    await sleep(Math.min(pollMs, Math.max(1, maxWaitMs - elapsed)), signal);
  }
}
