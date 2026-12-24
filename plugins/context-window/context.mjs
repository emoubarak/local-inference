// The context window a local model really serves, read from llama-swap or llama-server, for pi and opencode.
// A declared value goes stale when the model behind a name changes, and the tool then compacts too late.
//
// Reads GET <root>/v1/models. Loaded model: meta.n_ctx, else context_length. A llama-swap alias takes the smallest
// n_ctx of its loaded targets; when cold, the last value seen for its first target (kept in the cache file).
// Only for a local or private-network server (never a hosted API). Nothing found: undefined, keep the declared value.
import { mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";

const CACHE = join(process.env.XDG_CACHE_HOME || join(homedir(), ".cache"), "local-context.json");
// localhost, private IPv4 ranges, carrier-grade NAT (overlay networks) and single-label host names
const LOCAL = /^(localhost|127(\.\d+){3}|\[?::1\]?|10(\.\d+){3}|192\.168(\.\d+){2}|100(\.\d+){3}|[a-z0-9-]+)$/i;
const recent = new Map(); // root -> { t, data }: at most one request per second

export function isLocal(baseUrl) {
  try {
    return LOCAL.test(new URL(baseUrl).hostname);
  } catch {
    return false;
  }
}

function readCache() {
  try {
    return JSON.parse(readFileSync(CACHE, "utf8"));
  } catch {
    return {};
  }
}

function contextOf(m) {
  const n = Number(m?.meta?.n_ctx ?? m?.context_length);
  return Number.isSafeInteger(n) && n > 0 ? n : undefined;
}

async function models(root, apiKey, timeoutMs) {
  const r = recent.get(root);
  if (r && Date.now() - r.t < 1000) return r.data;
  const res = await fetch(`${root}/v1/models`, {
    headers: apiKey ? { Authorization: `Bearer ${apiKey}` } : {},
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const data = (await res.json())?.data ?? [];
  recent.set(root, { t: Date.now(), data });
  return data;
}

export async function realContext(baseUrl, id, { apiKey, timeoutMs = 1500 } = {}) {
  if (!baseUrl || !id || !isLocal(baseUrl)) return undefined;
  const root = baseUrl.replace(/\/+$/, "").replace(/\/v1$/, "");
  const data = await models(root, apiKey, timeoutMs);
  const byId = new Map(data.map((m) => [m.id, m]));

  const cache = readCache();
  const seen = { ...(cache[root] ?? {}) };
  for (const m of data) {
    const n = contextOf(m);
    if (n && m?.status?.value !== "unloaded") seen[m.id] = n;
  }
  if (JSON.stringify(seen) !== JSON.stringify(cache[root] ?? {})) {
    try {
      mkdirSync(dirname(CACHE), { recursive: true });
      writeFileSync(`${CACHE}.tmp`, JSON.stringify({ ...cache, [root]: seen }, null, 1));
      renameSync(`${CACHE}.tmp`, CACHE);
    } catch {}
  }

  const m = byId.get(id);
  if (!m) return undefined;
  const direct = contextOf(m);
  if (direct) return direct;
  const targets = m?.meta?.llamaswap?.targets;
  if (Array.isArray(targets) && targets.length) {
    const loaded = targets
      .map((t) => byId.get(t))
      .filter((t) => t && t.status?.value !== "unloaded" && contextOf(t))
      .map(contextOf);
    if (loaded.length) return Math.min(...loaded);
    return seen[targets[0]];
  }
  return seen[id];
}
