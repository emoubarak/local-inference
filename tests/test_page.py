"""The status page against the fake llama-swap: status, pin, auto, and the two refusals."""
import json, os, sys, threading, unittest, urllib.error, urllib.request
import importlib.util
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_egpu as t


class Page(t.Base):
    def setUp(self):
        super().setUp()
        os.environ.update({k: getattr(self.e, v) for k, v in
                           {"EGPU_SWAP": "SWAP", "EGPU_RUN": "RUN"}.items()})
        keys = {"EGPU_CONFIG": self.e.CONFIG_PATH, "EGPU_MEMINFO": self.mem, "EGPU_PSI": self.psi,
                "EGPU_NVSMI": self.e.NVSMI, "EGPU_SYSTEMCTL": self.e.SYSTEMCTL}
        self.added = [*keys, "EGPU_SWAP", "EGPU_RUN"]
        os.environ.update(keys)
        spec = importlib.util.spec_from_file_location("page_server", os.path.join(t.ROOT, "page", "server.py"))
        self.page = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.page)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), self.page.Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        for k in self.added:
            os.environ.pop(k, None)
        super().tearDown()

    def call(self, path, method="GET", headers={}):
        req = urllib.request.Request(self.url + path, method=method, headers=headers,
                                     data=b"" if method == "POST" else None)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_page_and_actions(self):
        self.assertIn(b"<title>egpu</title>", self.call("/")[1])
        status = json.loads(self.call("/api/status")[1])["egpu"]
        self.assertEqual(list(status["slots"]), ["main", "fast", "long"])
        ok = {"X-Egpu": "1"}
        self.assertEqual(self.call("/api/pin/fast", "POST", ok)[0], 200)
        self.assertEqual(self.e.valid_pin()["slot"], "fast")
        self.assertEqual(self.call("/api/auto", "POST", ok)[0], 200)
        self.assertIsNone(self.e.valid_pin())
        self.assertEqual(self.call("/api/pin/unknown", "POST", ok)[0], 404)
        self.assertEqual(self.call("/api/auto", "POST")[0], 403)
        self.assertEqual(self.call("/api/status", headers={"Host": "evil.example"})[0], 403)


if __name__ == "__main__":
    unittest.main()
