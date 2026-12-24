#!/usr/bin/env python3
"""A small web page for egpu: what holds the GPU, reservations, events, and load / unload / auto buttons.

It only reads `egpu status --json`, llama-swap's model list and nvidia-smi, and only acts through `egpu pin` and
`egpu auto`. Binds 127.0.0.1; for remote access put a private proxy in front and add its name to EGPU_PAGE_HOSTS."""
import json, os, subprocess, sys, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
EGPU = os.environ.get("EGPU_BIN") or os.path.join(os.path.dirname(HERE), "egpu")
HOST = os.environ.get("EGPU_PAGE_HOST", "127.0.0.1")
PORT = int(os.environ.get("EGPU_PAGE_PORT", "8435"))
ALLOWED = {HOST, "127.0.0.1", "localhost", *filter(None, os.environ.get("EGPU_PAGE_HOSTS", "").split(","))}
NVSMI = os.environ.get("EGPU_NVSMI", "nvidia-smi")


def run(cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)
    return r.returncode, (r.stdout + r.stderr).strip()


def arbiter():
    try:
        r = subprocess.run([sys.executable, EGPU, "status", "--json"], capture_output=True, text=True, timeout=30)
        return json.loads(r.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"error": "egpu status is unavailable"}


def gpu():
    rc, out = run([NVSMI, "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu",
                   "--format=csv,noheader,nounits"], 10)
    v = [x.strip() for x in out.splitlines()[0].split(",")] if rc == 0 and out else []
    return dict(zip(("name", "mem_used", "mem_total", "util", "temp"), v)) if len(v) == 5 else {}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def host_ok(self):                       # against DNS rebinding
        return (self.headers.get("Host") or "").split(":")[0] in ALLOWED

    def do_GET(self):
        if not self.host_ok():
            return self.send(403, {"error": "host refused"})
        if self.path in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as fh:
                return self.send(200, fh.read(), "text/html; charset=utf-8")
        if self.path == "/api/status":
            return self.send(200, {"egpu": arbiter(), "gpu": gpu()})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        # the custom header cannot be sent by a form or a cross-site request without a preflight
        if not self.host_ok() or self.headers.get("X-Egpu") != "1":
            return self.send(403, {"error": "refused"})
        parts = self.path.strip("/").split("/")
        slots = arbiter().get("slots", {})
        if parts == ["api", "auto"]:
            rc, out = run([sys.executable, EGPU, "auto", "--lift"])
        elif len(parts) == 3 and parts[:2] == ["api", "pin"] and parts[2] in (*slots, "none"):
            rc, out = run([sys.executable, EGPU, "pin", parts[2], "--reason", "status page"])
        else:
            return self.send(404, {"error": "unknown action"})
        self.send(200 if rc == 0 else 500, {"ok": rc == 0, "output": out})


if __name__ == "__main__":
    print(f"egpu page on http://{HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
