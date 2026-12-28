"""The page server against the fake llama-swap: status JSON, load / unload / auto, /api/gpu-busy and the refusals."""
import importlib.util, json, os, sys, threading, time, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_egpu as t  # noqa: E402


class Page(t.Base):
    def setUp(self):
        super().setUp()
        config = os.path.join(self.d, "page.json")
        with open(config, "w") as fh:
            json.dump({"llama_url": self.e.SWAP, "llama_swap_config": os.path.join(self.d, "none.yaml"), "engines": []}, fh)
        added = {"EGPU_PAGE_CONFIG": config, "EGPU_CONFIG": self.e.CONFIG_PATH, "EGPU_SWAP": self.e.SWAP,
                 "EGPU_RUN": self.e.RUN, "EGPU_MEMINFO": self.mem, "EGPU_PSI": self.psi, "EGPU_NVSMI": self.e.NVSMI,
                 "EGPU_SYSTEMCTL": self.e.SYSTEMCTL, "PATH": self.d + os.pathsep + os.environ["PATH"]}
        saved = {k: os.environ.get(k) for k in added}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in saved.items()])
        os.environ.update(added)
        t.script_at(os.path.join(self.d, "journalctl"), "echo demo log line\n")
        spec = importlib.util.spec_from_file_location("page_server", os.path.join(t.ROOT, "page", "server.py"))
        self.page = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.page)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), self.page.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def call(self, path, method="GET", headers={}):
        req = urllib.request.Request(self.url + path, method=method, headers=headers,
                                     data=b"" if method == "POST" else None)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_page_status_and_actions(self):
        self.swap.loaded = t.MAIN
        html = self.call("/")[1]
        self.assertIn(b"<title>Local inference</title>", html)
        status = json.loads(self.call("/api/status")[1])
        self.assertEqual(sorted(status), ["gpu", "groups", "hardware", "live"])
        self.assertNotIn("error", status["live"])
        self.assertEqual(status["hardware"]["llama"]["egpu"]["default"], "main")
        ok = {"X-Services": "1"}
        self.assertEqual(self.call(f"/api/llama/load/{t.FAST}", "POST", ok)[0], 200)
        self.assertEqual(self.e.valid_pin()["slot"], "fast")
        self.assertEqual(self.call("/api/llama/auto", "POST", ok)[0], 200)
        self.assertIsNone(self.e.valid_pin())
        self.assertEqual(self.call("/api/llama/load/nope", "POST", ok)[0], 400)
        self.assertEqual(self.call("/api/unknown/start", "POST", ok)[0], 404)
        self.assertEqual(self.call("/api/llama/auto", "POST")[0], 403)
        self.assertEqual(self.call("/api/status", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(json.loads(self.call("/api/logs/llama")[1]), {"logs": "demo log line"})

    def test_old_words_do_not_reach_the_diagram(self):
        """With [compat] json_values, a pin to "none" and a waiting reservation still read as the engine's "none"."""
        with open(self.e.CONFIG_PATH) as fh:
            config = fh.read()
        with open(self.e.CONFIG_PATH, "w") as fh:
            fh.write(config + t.OLD_WORDS)
        e = t.load_egpu("egpu_old_words")
        e.write_pin({"slot": "none", "until": None, "reason": "r"})
        d = self.page.egpu_etat()
        self.assertEqual((d["wanted"], d["pin"]["slot"], d["target"]), ("none", "none", "nothing"))
        self.swap.loaded = t.LONG
        live = json.loads(self.call("/api/status")[1])["live"]
        self.assertNotIn("nothing", json.dumps(live))

    def test_times_in_the_configured_zone(self):
        self.page.CFG["timezone"] = "Pacific/Kiritimati"
        os.environ["TZ"] = "UTC"
        time.tzset()
        self.addCleanup(lambda: (os.environ.pop("TZ"), time.tzset()))
        self.assertEqual(self.page.shown_timer("Fri 2026-12-04 01:30:00 UTC"), "Fri 2026-12-04 15:30:00")
        self.assertEqual(self.page.shown_times("no Long before 01:30)"), "no Long before 15:30)")
        self.page.CFG.pop("timezone")
        self.assertEqual(self.page.shown_times("before 01:30"), "before 01:30")

    def test_a_retired_model_does_not_hide_outdated_measurements(self):
        script = os.path.join(self.d, "perf.py")
        with open(script, "w") as fh:
            fh.write("def empreinte(m):\n    return {'kept': 'new'}[m]\n")
        perf = os.path.join(self.d, "perf.json")
        with open(perf, "w") as fh:
            json.dump({"models": {"gone": {"fingerprint": "x"}, "kept": {"fingerprint": "old"}}}, fh)
        self.page.CFG["perf_script"] = script
        d = self.page.perf_ref(perf)["models"]
        self.assertEqual((d["kept"]["stale"], "stale" in d["gone"]), (True, False))

    def test_parallel_choice(self):
        """A declared slot count rewrites only that model's -np/-c/-kvu, restarts and reloads;
        busy or undeclared choices are refused. Generated options skip iGPU/embedding/small ctx."""
        cfg = os.path.join(self.d, "swap.yaml")
        with open(cfg, "w") as fh:
            fh.write("models:\n"
                     "  main-model:\n    cmd: >-\n      /x/llama-server -m /x.gguf -c 4096 -np 1\n"
                     "  fast-model:\n    cmd: llama-server -m /y.gguf -c 8192 -np 2\n")
        self.page.live.LLAMA_CONFIG = cfg
        self.page.CFG["parallel"] = {"main-model": {"options": [
            {"np": 1, "ctx": 4096, "kvu": False}, {"np": 4, "ctx": 4096, "kvu": True}]}}
        restarts = []
        self.page.run = lambda cmd, t: (restarts.append(cmd), (0, ""))[1]
        self.swap.guard = None  # the egpu guard layer is covered by test_egpu, not here
        ok = {"X-Services": "1"}
        self.swap.loaded = t.MAIN
        self.assertEqual(self.call("/api/llama/parallel/main-model:7", "POST", ok)[0], 400)
        code, body = self.call("/api/llama/parallel/main-model:4", "POST", ok)
        self.assertEqual(code, 200, body)
        text = open(cfg).read()
        self.assertIn("-c 4096 -np 4 -kvu", text)
        self.assertIn("-c 8192 -np 2", text)
        self.assertTrue(any("restart" in c for c in restarts))
        self.assertIn(t.MAIN, self.swap.loads)
        self.swap.busy = True
        self.assertEqual(self.call("/api/llama/parallel/main-model:1", "POST", ok)[0], 400)
        self.assertIn("-c 4096 -np 4 -kvu", open(cfg).read())
        self.swap.busy = False
        code, body = self.call("/api/llama/parallel/main-model:1", "POST", ok)
        self.assertEqual(code, 200, body)
        self.assertIn("-c 4096 -np 1", open(cfg).read())
        self.assertNotIn("-kvu", open(cfg).read())
        out = self.page.rewrite_parallel("models:\n  m:\n    cmd: llama-server -c 4096\n", "m", 2, 4096, True)
        self.assertIn("-c 4096 -np 2 -kvu", out)
        self.page.CFG["parallel"] = {"x": False}
        self.assertIsNone(self.page.parallel_options("x", "llama-server -c 262144 -np 1"))
        self.page.CFG.pop("parallel")
        gen = self.page.parallel_options("x", "llama-server -c 262144 -np 1")
        self.assertEqual([(o["np"], o["label"], o["sub"]) for o in gen["options"]],
                         [(1, "1 chat", "256k"), (2, "2 chats", "128k each"), (4, "4 chats", "64k each")])
        gen_kvu = self.page.parallel_options("x", "llama-server -c 262144 -np 4 -kvu")
        self.assertEqual([(o["np"], o["sub"], o["kvu"]) for o in gen_kvu["options"]],
                         [(1, "256k", True), (2, "256k shared", True), (4, "256k shared", True)])
        # Comment lines and folded-line -kvu must not corrupt YAML or shadow cmd:
        tricky = ("models:\n"
                  "  m:\n"
                  "    # old: -c 131072 -np 2 -kvu\n"
                  "    cmd: >-\n"
                  "      llama-server -m /m.gguf -c 262144 -np 4\n"
                  "      -kvu -ub 1024\n")
        rewritten = self.page.rewrite_parallel(tricky, "m", 1, 262144, False)
        self.assertIn("# old: -c 131072 -np 2 -kvu", rewritten)
        self.assertIn("llama-server -m /m.gguf -c 262144 -np 1\n      -ub 1024", rewritten)
        # Same np with kvu vs split disambiguated by :kvu / :split
        self.page.CFG["parallel"] = {"main-model": {"options": [
            {"np": 4, "ctx": 4096, "kvu": False}, {"np": 4, "ctx": 4096, "kvu": True}]}}
        code, body = self.call("/api/llama/parallel/main-model:4:kvu", "POST", ok)
        self.assertEqual(code, 200, body)
        self.assertIn("-c 4096 -np 4 -kvu", open(cfg).read())
        self.page.CFG.pop("parallel")
        self.assertIsNone(self.page.parallel_options("x", "llama-server -c 65536 -np 1", gpu="igpu"))
        self.assertIsNone(self.page.parallel_options("x", "llama-server --embedding -c 65536 -np 1"))
        self.assertIsNone(self.page.parallel_options("x", "python serve.py --port 1"))
        self.assertIsNone(self.page.parallel_options("x", "llama-server -c 16384 -np 1"))

    def test_gpu_busy(self):
        self.assertEqual(json.loads(self.call("/api/gpu-busy")[1]), {"busy": False, "why": []})
        with open(self.gpu, "w") as fh:
            fh.write("999999, /usr/bin/some-game\n")
        d = json.loads(self.call("/api/gpu-busy")[1])
        self.assertEqual((d["busy"], d["why"]), (True, ["program some-game"]))

    def test_page_shell_ships_the_product_design_contract(self):
        """The page renders from the inlined initial status and uses the house picker and SVG icons, not native controls."""
        html = self.call("/")[1].decode("utf-8")
        self.assertIn("const INITIAL ={", html, "initial status inlined for the first paint")
        self.assertNotIn("<select", html.lower())
        self.assertNotIn('type="file"', html.lower())
        self.assertIn('id="theme"', html)
        self.assertIn('role="combobox"', html)
        self.assertIn("pkStep", html)
        self.assertIn("pkHTML(opts, shown", html)
        self.assertIn('id:"logsContainer"', html)
        for glyph in ("⋯", "✕", "▸", "▾", "—"):
            self.assertNotIn(glyph, html)
        self.assertIn('aria-label="More actions for', html)


if __name__ == "__main__":
    unittest.main()
