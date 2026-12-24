import assert from "node:assert";
import { mkdtempSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

process.env.XDG_CACHE_HOME = mkdtempSync(join(tmpdir(), "context-"));
const { realContext, isLocal } = await import("./context.mjs");

test("reads the served window, follows an alias, remembers it when cold", async () => {
  let loaded = true;
  const srv = createServer((req, res) => res.end(JSON.stringify({ data: [
    { id: "a", status: { value: loaded ? "loaded" : "unloaded" }, meta: loaded ? { n_ctx: 4096 } : {} },
    { id: "alias", meta: { llamaswap: { targets: ["a"] } } },
  ] })));
  await new Promise((done) => srv.listen(0, "127.0.0.1", done));
  const url = `http://127.0.0.1:${srv.address().port}/v1`;
  assert.equal(await realContext(url, "a"), 4096);
  assert.equal(await realContext(url, "alias"), 4096);
  loaded = false;
  await new Promise((done) => setTimeout(done, 1100));
  assert.equal(await realContext(url, "alias"), 4096);
  srv.close();
});

test("only local servers", async () => {
  assert.equal(isLocal("https://api.example.com/v1"), false);
  assert.equal(await realContext("https://api.example.com/v1", "a"), undefined);
});
