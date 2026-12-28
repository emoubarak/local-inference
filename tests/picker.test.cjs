"use strict";
const { test } = require("node:test");
const assert = require("node:assert");
const { pkNorm, pkLabel, pkStep } = require("../page/picker.js");

test("picker normalises pairs and objects, keeps groups and disabled flags", () => {
  const opts = pkNorm([["auto", "Auto"], ["light", "Light"], { v: "dark", l: "Dark", d: true }, { v: "x", l: "X", g: "More" }]);
  assert.deepStrictEqual(opts.map(o => [o.v, o.l, !!o.d]), [["auto", "Auto", false], ["light", "Light", false], ["dark", "Dark", true], ["x", "X", false]]);
  assert.strictEqual(pkLabel({ opts, v: "light" }), "Light");
  assert.strictEqual(pkLabel({ opts, v: "missing", ph: "Pick" }), "Pick");
});

test("picker keyboard steps wrap, skip disabled options and honour Home/End", () => {
  const opts = pkNorm([["a", "A"], ["b", "B", "disabled"], ["c", "C"], ["d", "D"]]);
  opts[1].d = true;
  assert.strictEqual(pkStep(opts, -1, "ArrowDown"), 0);
  assert.strictEqual(pkStep(opts, -1, "ArrowUp"), 3);
  assert.strictEqual(pkStep(opts, 0, "ArrowDown"), 2, "skips disabled");
  assert.strictEqual(pkStep(opts, 2, "ArrowUp"), 0, "skips disabled backwards");
  assert.strictEqual(pkStep(opts, 3, "ArrowDown"), 0, "wraps");
  assert.strictEqual(pkStep(opts, 0, "Home"), 0);
  assert.strictEqual(pkStep(opts, 0, "End"), 3);
  assert.strictEqual(pkStep(pkNorm([{ v: "only", l: "Only", d: true }]), -1, "ArrowDown"), -1, "all disabled");
});
