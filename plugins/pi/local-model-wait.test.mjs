import assert from "node:assert";
import { test } from "node:test";
import { gpuModelReady, isLocal, waitForLocalModel } from "./local-model-wait.mjs";

const GPU = { model: "muse-glimmer", state: "ready", cmd: "llama-server -ngl 99 -m muse.gguf" };
const EMBED = { model: "embeddinggemma-2", state: "ready", cmd: "llama-server -dev Vulkan0 -m embed.gguf" };

test("only local or private-network servers are gated", () => {
  assert.equal(isLocal("http://127.0.0.1:8089/v1"), true);
  assert.equal(isLocal("http://100.111.115.112:8089/v1"), true);
  assert.equal(isLocal("https://api.example.com/v1"), false);
});

test("a ready GPU model is required: the iGPU embedding model alone does not count", () => {
  assert.equal(gpuModelReady([EMBED]), false);
  assert.equal(gpuModelReady([]), false);
  assert.equal(gpuModelReady([EMBED, GPU]), true);
  assert.equal(gpuModelReady([EMBED, { ...GPU, state: "stopping" }]), false);
  assert.equal(gpuModelReady([EMBED, { ...GPU, state: "starting" }]), false);
});

test("returns at once when the GPU model is ready", async () => {
  let calls = 0;
  const r = await waitForLocalModel({
    root: "http://x",
    fetchRunning: async () => {
      calls++;
      return { running: [EMBED, GPU] };
    },
    now: () => 0, // fixed clock: with the real one, a slow machine counts 1 ms and the test fails at random
    sleep: async () => assert.fail("must not sleep"),
  });
  assert.equal(r.ok, true);
  assert.equal(r.waitedMs, 0);
  assert.equal(calls, 1);
});

test("waits while the card is lent, then succeeds when the model is back", async () => {
  const states = [{ running: [EMBED] }, { running: [] }, { running: [EMBED, GPU] }];
  let i = 0;
  let progress = 0;
  const r = await waitForLocalModel({
    root: "http://x",
    fetchRunning: async () => states[Math.min(i++, states.length - 1)],
    sleep: async () => {},
    onProgress: () => progress++,
  });
  assert.equal(r.ok, true);
  assert.equal(progress, 2);
  assert.equal(i, 3);
});

test("skips a server without /running (plain llama-server)", async () => {
  let calls = 0;
  const r = await waitForLocalModel({
    root: "http://x",
    fetchRunning: async () => {
      calls++;
      return null;
    },
    sleep: async () => assert.fail("must not sleep"),
  });
  assert.equal(r.ok, true);
  assert.equal(r.skipped, "not llama-swap");
  assert.equal(calls, 1);
});

test("keeps waiting while llama-swap is unreachable, gives up at the cap", async () => {
  let t = 0;
  let calls = 0;
  const r = await waitForLocalModel({
    root: "http://x",
    fetchRunning: async () => {
      calls++;
      throw new Error("ECONNREFUSED");
    },
    maxWaitMs: 1000,
    pollMs: 300,
    now: () => t,
    sleep: async (ms) => {
      t += ms;
    },
  });
  assert.equal(r.ok, false);
  assert.equal(r.reason, "llama-swap injoignable");
  assert.equal(calls, 5); // at 0, 300, 600, 900, 1000 ms
});

test("stops waiting when the user aborts", async () => {
  const ac = new AbortController();
  let calls = 0;
  const r = await waitForLocalModel({
    root: "http://x",
    fetchRunning: async () => {
      calls++;
      setImmediate(() => ac.abort());
      return { running: [] };
    },
    pollMs: 5000,
    signal: ac.signal,
  });
  assert.equal(r.ok, false);
  assert.equal(r.aborted, true);
  assert.equal(calls, 1);
});
