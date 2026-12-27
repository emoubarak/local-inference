"""The bench against a fake streaming llama-swap: measures, output file, fingerprint and --check."""
import importlib.util, json, os, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Fake(BaseHTTPRequestHandler):
    seen_prompts = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = {"running": []} if self.path == "/running" else {"data": [{"id": "m", "name": "M", "context_length": 4096}]}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        ask = d["messages"][-1]["content"]
        Fake.seen_prompts.append(ask)
        words = ask.split()
        text = str(int(words[1]) * int(words[3])) if " x " in ask else "ok"
        self.send_response(200)
        self.end_headers()
        for chunk in ({"choices": [{"delta": {"content": text}}]},
                      {"choices": [], "usage": {"prompt_tokens": 100, "completion_tokens": 10}}):
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


class Bench(unittest.TestCase):
    def test_measure_write_and_check(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        with tempfile.TemporaryDirectory() as d:
            config, out, weights = (os.path.join(d, n) for n in ("config.yaml", "perf.json", "m.gguf"))
            with open(weights, "w") as fh:
                fh.write("x")
            with open(config, "w") as fh:
                fh.write(f"models:\n  m:\n    cmd: llama-server -m {weights}\n")
            spec = importlib.util.spec_from_file_location("bench", os.path.join(ROOT, "page", "perf_bench.py"))
            bench = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(bench)
            bench.CONFIG, bench.NVSMI = config, "true"
            bench.empreinte.__defaults__ = (config,)
            args = ["--url", f"http://127.0.0.1:{srv.server_address[1]}", "--out", out, "m"]
            self.assertEqual(bench.main(args + ["--check"]), 1)
            self.assertEqual(bench.main(args), 0)
            with open(out) as fh:
                m = json.load(fh)["models"]["m"]
            self.assertEqual((m["arith"]["ok"], m["agent"]["requests"], m["context"], sorted(m["writing"])),
                             (40, 11, 4096, ["code", "prose", "tri"]))
            self.assertIn("load_s", m)
            self.assertEqual(sorted(m["parallel"]["chats"]), ["1"])
            self.assertEqual(bench.parallel_slots("m", config), (1, None))
            Fake.seen_prompts.clear()
            par4 = bench.measure_parallel(f"http://127.0.0.1:{srv.server_address[1]}", "m", 4)
            self.assertEqual(sorted(par4), ["1", "2", "4"])
            self.assertEqual(len(set(Fake.seen_prompts[-4:])), 4)
            self.assertEqual(bench.main(args + ["--check"]), 0)
            with open(weights, "w") as fh:
                fh.write("changed")
            self.assertEqual(bench.main(args + ["--check"]), 1)


if __name__ == "__main__":
    unittest.main()
