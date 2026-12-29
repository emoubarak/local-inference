"""The arbiter against a fake llama-swap, fake RAM, a fake nvidia-smi and a simulated clock. No GPU, no systemd:
python3 -m unittest discover -s tests"""
import importlib.machinery, importlib.util, json, os, shutil, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LONG, OTHER = "long-context-model", "undeclared-model"
FAST = "fast-model"
MAIN = "main-model"

# the example config plus the optional parts the tests exercise
EXTRA = r'''
[aliases]
quick = "fast"
strata = "long"
legacy = "fast"
[[guarded_agents]]
match = "/.pi/agent/"
name = "pi"
[[guarded_agents]]
match = "/.opencode/"
name = "opencode"
[[guarded_agents]]
match = "/opencode/bin/opencode-pty"
name = "opencode"
[[guarded_agents]]
comm = "opencode"
name = "opencode"
[[guarded_agents]]
match = "/.hermes/hermes-agent"
name = "hermes"
[agent_guard]
exempt = ["/.hermes/scripts/"]
may_use_remote_models = ["opencode"]
remote_model_regex = '(?:^|\s)(?:-m|--model)[ =](?!local/)[\w.-]+/'
[[borrow]]
command_regex = 'comfy_gen\.py .*--internal'
[[borrow]]
command_regex = '^\S*audiocpp_cli( |$)'
[[borrow]]
command_regex = '^\S*bash \S*/l\.sh$'
script_contains = "audiocpp_cli"
script_excludes = "llama|egpu|vllm"
'''


def write_config(path, extra=""):
    with open(os.path.join(ROOT, "config", "egpu.example.toml")) as src, open(path, "w") as fh:
        fh.write(src.read() + EXTRA + extra)
    return path


def script_at(path, body):
    with open(path, "w") as fh:
        fh.write("#!/bin/sh\n" + body)
    os.chmod(path, 0o755)
    return path


def load_egpu(name="egpu_under_test"):
    loader = importlib.machinery.SourceFileLoader(name, os.path.join(ROOT, "egpu"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


class FakeSwap:

    def __init__(self):
        self.loaded, self.busy, self.busy_slots, self.guard, self.loads = None, False, 1, None, []
        fs = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, d):
                b = json.dumps(d).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path == "/running":
                    r = []
                    if fs.loaded:
                        r.append({"model": fs.loaded, "state": "ready", "cmd": "/x/llama-server -ngl 99",
                                  "proxy": f"http://127.0.0.1:{fs.port}"})
                    r.append({"model": "embeddinggemma-2", "state": "ready", "cmd": "llama-server -dev Vulkan0 --embedding",
                              "proxy": "http://127.0.0.1:1"})
                    return self._json(200, {"running": r})
                if self.path == "/slots":
                    return self._json(200, [{"id": i, "is_processing": bool(fs.busy and i < fs.busy_slots)}
                                             for i in range(4)])
                if self.path.startswith("/upstream/") and self.path.endswith("/health"):
                    m = self.path.split("/")[2]
                    fs.loaded = None
                    if fs.guard and fs.guard({LONG: "long", FAST: "fast", MAIN: "main"}.get(m, "other")):
                        return self._json(502, {"error": "guard"})
                    fs.loaded = m
                    fs.loads.append(m)
                    return self._json(200, {"status": "ok"})
                self._json(404, {})

            def do_POST(self):
                if self.path.startswith("/api/models/unload/"):
                    if fs.loaded == self.path.rsplit("/", 1)[1]:
                        fs.loaded = None
                    return self._json(200, {})
                self._json(404, {})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

# no process is a "session" by default: the tests name theirs, like an installation does
SESSIONS = '\n[sessions]\nprocess_names = ["claude"]\n'


class Base(unittest.TestCase):
    extra_config = ""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="egpu-test-")
        self.swap = FakeSwap()
        self.mem = os.path.join(self.d, "meminfo")
        self.psi = os.path.join(self.d, "psi")
        self.gpu = os.path.join(self.d, "gpu.txt")
        open(self.gpu, "w").close()
        nv = os.path.join(self.d, "nvidia-smi")
        open(nv, "w").write(f"#!/bin/sh\ncase \"$*\" in *query-gpu*) echo 'Test GPU';; *) cat {self.gpu};; esac\n")
        sc = os.path.join(self.d, "systemctl")
        open(sc, "w").write(f"#!/bin/sh\ncase \"$*\" in *MainPID*) echo {os.getpid()};; esac\nexit 0\n")
        self.journal_file = os.path.join(self.d, "journal-swap.txt")
        open(self.journal_file, "w").write(f"[WARN] <{LONG}> upstream process exited unexpectedly\n"
                                           f"[WARN] <{FAST}> upstream process exited unexpectedly\n")
        jc = os.path.join(self.d, "journalctl")
        open(jc, "w").write(f"#!/bin/sh\ncat {self.journal_file}\n")
        os.chmod(nv, 0o755), os.chmod(sc, 0o755), os.chmod(jc, 0o755)
        env = {"EGPU_JOURNALCTL": jc, "EGPU_SWAP": f"http://127.0.0.1:{self.swap.port}", "EGPU_RUN": os.path.join(self.d, "run"),
               "EGPU_MEMINFO": self.mem, "EGPU_PSI": self.psi, "EGPU_NVSMI": nv, "EGPU_SYSTEMCTL": sc, "EGPU_GPU_WAIT": "0",
               "EGPU_CONFIG": write_config(os.path.join(self.d, "config.toml"), self.extra_config
                                             + ("" if "[sessions]" in self.extra_config else SESSIONS)),
               "EGPU_CGROUP": os.path.join(self.d, "cgroup")}
        self._env = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        self.e = load_egpu()
        self.t = [1_000_000.0]
        self.e.now = lambda: self.t[0]
        self.addCleanup(setattr, self.e.time, "sleep", self.e.time.sleep)
        self.e.time.sleep = lambda s: None
        self.e.log = lambda msg, st=None: (st.setdefault("events", []).append([0, msg]) if st is not None else None)
        self.ram(52)
        self.pressure(0)
        self.swap.guard = lambda m: self.e.cmd_guard(type("A", (), {"slot": m})()) != 0
        self.killed = []
        self.real_model_pids = self.e.model_pids
        self.e.model_pids = lambda: [424242] if self.swap.loaded in (LONG, FAST, MAIN) else []
        def kill(st=None):
            if self.swap.loaded not in (LONG, FAST, MAIN):
                return False
            self.killed.append(self.swap.loaded)
            self.swap.loaded = None
            open(os.path.join(self.e.rundir(), "floor"), "w").write(str(self.t[0]))
            return True
        self.e.kill_model = kill
        self.fds = []

    def tearDown(self):
        self.swap.srv.shutdown()
        self.swap.srv.server_close()
        for fd in self.fds:
            try:
                os.close(fd)
            except OSError:
                pass
        for k, v in self._env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(self.d, ignore_errors=True)

    def ram(self, gb):
        open(self.mem, "w").write(f"MemTotal: 62000000 kB\nMemAvailable: {int(gb * 1048576)} kB\n")

    def pressure(self, full):
        open(self.psi, "w").write(f"some avg10=0.00 avg60=0.00 avg300=0.00 total=0\nfull avg10={full:.2f} avg60=0.00 avg300=0.00 total=0\n")

    def advance_clock(self, s):
        self.t[0] += s

    def steps(self, n=1, dt=5):
        r = None
        for _ in range(n):
            r = self.e.reconcile()
            self.advance_clock(dt)
        return r

    def state(self):
        return self.e.read_state()

    def lease(self, type_, reason="test", quiet=60):
        id_, fd, b = self.e.open_lease(type_, reason, quiet, None, True)
        self.fds.append(fd)
        return id_, fd, b

    def give_back(self, id_, fd):
        os.close(fd)
        self.fds.remove(fd)

class Defaults(Base):

    def test_empty_card_loads_default_and_keeps_it(self):
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertEqual(self.state()["expected"], "main")
        self.steps(150)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertEqual(self.swap.loads, [MAIN])
        r = self.e.reconcile()
        self.assertEqual((r["gpu"], r["wanted"]), ("main", "main"))
        self.assertIn(r["reason"], ("default", "loaded (no automatic switch)"))

    def test_low_ram_leaves_card_empty_then_default_loads_with_20_gb(self):
        self.ram(9)
        r = self.steps(3)
        self.assertIsNone(self.swap.loaded)
        self.assertEqual(r["wanted"], "none")
        self.assertIn("GB of RAM available", r["reason"])
        self.ram(20)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertEqual(self.swap.loads, [MAIN])
        self.assertEqual(self.state()["expected"], "main")

    def test_fast_stays_loaded_without_automatic_return(self):
        self.swap.loaded = FAST
        self.steps()
        self.swap.busy = True
        self.steps(80)
        self.assertEqual(self.swap.loaded, FAST)
        self.swap.busy = False
        self.steps(150)
        self.assertEqual(self.swap.loaded, FAST)
        self.assertEqual(self.state()["expected"], "fast")

    def test_long_stays_loaded_without_automatic_return(self):
        self.swap.loaded = LONG
        self.steps()
        self.steps(150)
        self.assertEqual(self.swap.loaded, LONG)
        self.assertEqual(self.state()["expected"], "long")

    def fake_cgroup(self, name, anon_mb):
        d = os.path.join(self.d, "cgroup", "app.slice", name)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, "memory.stat"), "w").write(f"anon {anon_mb << 20}\nfile 0\n")
        open(os.path.join(d, "memory.reclaim"), "w").close()
        return os.path.join(d, "memory.reclaim")

    def test_reclaim_swaps_out_services_not_models(self):
        svc, swap_unit = self.fake_cgroup("dashboard.service", 3000), self.fake_cgroup("llama-swap.service", 3000)
        tiny = self.fake_cgroup("tiny.service", 10)
        free = [5.0]
        write = lambda: open(self.mem, "w").write(f"MemTotal: 62000000 kB\nMemAvailable: {int(free[0] * 1048576)} kB\n"
                                                    f"SwapFree: {32 * 1048576} kB\n")
        write()
        real = self.e.free_ram
        def fake_free(gb):
            r = real(gb)
            free[0] += 6; write()
            return r + 6
        self.e.free_ram = fake_free
        self.steps(20)
        self.assertGreater(int(open(svc).read() or 0), 2 << 30)
        self.assertEqual(open(swap_unit).read(), "")
        self.assertEqual(open(tiny).read(), "")
        self.assertEqual(self.swap.loaded, MAIN)

    def test_no_reclaim_without_free_swap(self):
        svc = self.fake_cgroup("dashboard.service", 3000)
        open(self.mem, "w").write(f"MemTotal: 62000000 kB\nMemAvailable: {40 * 1048576} kB\nSwapFree: {1048576} kB\n")
        self.assertEqual(self.e.free_ram(3), 0.0)
        self.assertEqual(open(svc).read(), "")

    def test_llama_swap_down(self):
        self.swap.srv.shutdown()
        self.swap.srv.server_close()
        r = self.steps()
        self.assertFalse(r["swap"])

class Pressure(Base):

    def setUp(self):
        super().setUp()
        self.swap.loaded = LONG
        self.steps()

    def test_low_ram_long_gives_way_then_rests(self):
        self.ram(0.9)
        self.steps(2)
        self.assertEqual(self.swap.loaded, LONG)
        self.steps(3)
        self.assertIsNone(self.swap.loaded)
        st = self.state()
        self.assertGreater(st["rest"]["long"]["until"], self.t[0])
        self.assertNotEqual(self.e.cmd_guard(type("A", (), {"slot": "long"})()), 0)
        self.ram(52)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertNotEqual(self.e.cmd_guard(type("A", (), {"slot": "long"})()), 0)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 0)
        self.steps(130)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "long"})()), 0)
        self.steps(30)
        self.assertEqual(self.swap.loaded, MAIN)
        self.swap.loaded = LONG
        self.steps()
        self.ram(0.9)
        self.steps(5)
        self.assertIsNone(self.swap.loaded)
        self.assertAlmostEqual(self.state()["rest"]["long"]["until"] - self.t[0], 1200, delta=30)

    def test_2_9_gb_without_psi_keeps_long(self):
        self.ram(2.9)
        self.pressure(0)
        self.steps(10)
        self.assertEqual(self.swap.loaded, LONG)

    def test_low_ram_fast_gives_way_then_rests(self):
        self.swap.loaded = FAST
        self.steps(2)
        self.ram(2.5)
        self.steps(2)
        self.assertEqual(self.swap.loaded, FAST)
        self.steps(3)
        self.assertIsNone(self.swap.loaded)
        st = self.state()
        self.assertGreater(st["rest"]["fast"]["until"], self.t[0])
        self.assertFalse(st.get("rest", {}).get("main", {}).get("until"))
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 1)
        self.ram(30)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.steps(100)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 1)
        self.steps(30)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 0)
        self.swap.loaded = FAST
        self.steps()
        self.ram(2.5)
        self.steps(5)
        self.assertAlmostEqual(self.state()["rest"]["fast"]["until"] - self.t[0], 1200, delta=30)

    def test_busy_waits_except_at_the_floor(self):
        self.swap.busy = True
        self.ram(2.5)
        self.steps(10)
        self.assertEqual(self.swap.loaded, LONG)
        self.ram(0.6)
        self.steps()
        self.assertEqual(self.killed, [LONG])
        self.ram(40)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)

    def test_floor_on_fast_does_not_loop(self):
        self.swap.loaded = FAST
        self.steps()
        self.swap.busy = True
        self.ram(0.6)
        self.steps()
        self.assertEqual(self.killed, [FAST])
        self.assertIsNone(self.swap.loaded)
        self.swap.busy = False
        self.ram(20)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        st = self.state()
        self.assertEqual(len(st["rest"]["fast"]["history"]), 1)
        self.assertGreater(st["rest"]["fast"]["until"], self.t[0])
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 1)
        self.steps(120)
        self.ram(30)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 0)

    def empties(self, n):
        h = []
        for _ in range(n):
            self.steps()
            h.append(self.swap.loaded)
        return h.count(None)

    def test_psi_pressure_unloads(self):
        self.ram(10)
        self.pressure(25)
        self.steps(5)
        self.assertNotEqual(self.swap.loaded, LONG)

    def test_psi_with_plenty_of_ram_does_not_unload(self):
        self.swap.loaded = FAST
        self.steps()
        self.ram(31)
        self.pressure(40)
        self.steps(12)
        self.assertEqual(self.swap.loaded, FAST)

    def test_psi_grace_after_loading_long(self):
        self.swap.loaded = None
        st = self.state(); st["expected"] = None; self.e.save_state(st)
        pin_slot(self.e, "long")
        self.steps(2)
        self.assertEqual(self.swap.loaded, LONG)
        self.ram(4.0)
        self.pressure(18)
        self.steps(10)
        self.assertEqual(self.swap.loaded, LONG)
        self.advance_clock(60)
        self.steps(5)
        self.assertNotEqual(self.swap.loaded, LONG)

class Leases(Base):
    def setUp(self):
        super().setUp()
        self.swap.loaded = LONG
        self.steps()

    def test_gpu_lease_waits_for_quiet_empties_and_restores(self):
        self.swap.busy = True
        id_, fd, b = self.lease("gpu")
        self.steps(3)
        self.assertEqual(self.swap.loaded, LONG)
        self.assertFalse(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.swap.busy = False
        self.steps(11)
        self.assertEqual(self.swap.loaded, LONG)
        self.steps(2)
        self.assertIsNone(self.swap.loaded)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.assertNotEqual(self.e.cmd_guard(type("A", (), {"slot": "main"})()), 0)
        self.assertFalse(self.e.available()[0])
        self.steps(3)
        self.assertIsNone(self.swap.loaded)
        self.give_back(id_, fd)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.steps(70)
        self.assertEqual(self.swap.loaded, MAIN)

    def test_ram_lease_long_gives_way_to_default(self):
        id_, fd, b = self.lease("ram", quiet=0)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        b["granted"] = True
        self.e.write_json(os.path.join(self.e.rundir("leases"), f"{id_}.json"), b)
        self.assertTrue(self.e.available()[0])
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "main"})()), 0)
        self.assertNotEqual(self.e.cmd_guard(type("A", (), {"slot": "long"})()), 0)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 0)
        self.steps(100)
        self.assertEqual(self.swap.loaded, MAIN)
        self.give_back(id_, fd)
        self.steps(30)
        self.assertEqual(self.swap.loaded, MAIN)

    def test_dead_holder_removes_the_lease(self):
        id_, fd, b = self.lease("gpu")
        self.assertEqual(len(self.e.leases()), 1)
        self.give_back(id_, fd)
        self.assertEqual(self.e.leases(), [])

    def test_two_gpu_leases_one_at_a_time(self):
        self.swap.loaded = None
        a = self.lease("gpu", "a")
        self.advance_clock(1)
        b = self.lease("gpu", "b")
        bx = self.e.leases()
        o = self.e.observe()
        self.assertTrue(self.e.can_grant(a[2], o, [], bx))
        self.assertFalse(self.e.can_grant(b[2], o, [], bx))
        a[2]["granted"] = True
        self.e.write_json(os.path.join(self.e.rundir("leases"), f"{a[0]}.json"), a[2])
        self.assertFalse(self.e.can_grant(b[2], o, [], self.e.leases()))
        self.give_back(a[0], a[1])
        self.assertTrue(self.e.can_grant(b[2], o, [], self.e.leases()))

    def hold_usage(self):
        import fcntl
        fd = os.open(os.path.join(self.e.rundir(), "usage.lock"), os.O_RDWR | os.O_CREAT)
        fcntl.flock(fd, fcntl.LOCK_SH)
        self.fds.append(fd)
        return fd

    def test_usage_holds_a_lease_two_minutes_then_yields(self):
        self.hold_usage()
        self.lease("gpu")
        self.steps(20)
        self.assertEqual(self.swap.loaded, LONG)
        self.steps(6)
        self.assertIsNone(self.swap.loaded)

    def test_preemption_with_a_moving_clock(self):
        def clock():
            self.t[0] += 0.01
            return self.t[0]
        self.e.now = clock
        self.hold_usage()
        self.lease("gpu")
        self.steps(30)
        self.assertIsNone(self.swap.loaded)

    def test_preemption_waits_for_the_request_then_cuts(self):
        self.hold_usage()
        self.swap.busy = True
        self.lease("gpu")
        self.steps(40)
        self.assertEqual(self.swap.loaded, LONG)
        self.steps(10)
        self.assertIsNone(self.swap.loaded)

    def test_game_started_during_a_background_job(self):
        self.hold_usage()
        open(self.gpu, "w").write("999999, /usr/bin/some-game\n")
        self.assertFalse(self.e.available()[0])
        self.steps(20)
        self.assertEqual(self.swap.loaded, LONG)
        self.steps(6)
        self.assertIsNone(self.swap.loaded)
        open(self.gpu, "w").write("")
        self.assertTrue(self.e.available()[0])

    def test_wait_available_returns_when_the_gpu_is_released(self):
        id_, fd, _ = self.lease("gpu")
        said, n = [], [0]

        def doze(s):
            n[0] += 1
            self.advance_clock(s)
            if n[0] == 3:
                self.give_back(id_, fd)
        self.e.time.sleep = doze
        ok, _ = self.e.wait_available(3600, said.append)
        self.assertTrue(ok)
        self.assertTrue(said[0].startswith("waiting for the GPU"))
        self.assertIn("available again", said[-1])

    def test_unload_from_the_page_goes_before_a_background_job(self):
        self.hold_usage()
        self.swap.busy = True
        self.e.cmd_pin(type("A", (), {"slot": "none", "duration": 0, "reason": "status page", "wait": 0})())
        self.assertFalse(self.e.available()[0])
        self.steps(3)
        self.assertEqual(self.swap.loaded, LONG)
        self.swap.busy = False
        self.steps()
        self.assertIsNone(self.swap.loaded)
        self.e.cmd_pin(type("A", (), {"slot": "main", "duration": 0, "reason": "status page", "wait": 0})())
        self.assertTrue(self.e.available()[0])
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)

    def test_wait_available_is_bounded(self):
        self.lease("gpu")
        self.e.time.sleep = self.advance_clock
        ok, why = self.e.wait_available(120)
        self.assertFalse(ok)
        self.assertIn("gpu reservation", why)

    def test_a_waiting_lease_closes_new_usages(self):
        self.swap.busy = True
        self.lease("ram")
        self.assertFalse(self.e.available()[0])


class OwnerQuiet(Base):
    """A routine reservation waits until the owner has left the GPU alone (30 min), without taking the card from him
    while it waits; routine jobs (tickets) and routine reservations do not count as the owner."""

    def setUp(self):
        super().setUp()
        self.swap.loaded = LONG
        saved = {k: os.environ.pop(k, None) for k in ("ROUTINES_TASK", "ROUTINES_TACHE")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in saved.items()])
        # the test process may itself run in a routines unit (cgroup) or inherit ROUTINES_TASK: neutral unless a test
        # sets it
        self.e.is_routine_pid = lambda pid: False

    def routine_lease(self, owner_quiet=1800, reason="video"):
        id_, fd, b = self.e.open_lease("gpu", reason, 60, None, True, owner_quiet)
        self.fds.append(fd)
        return id_, fd, b

    def owner_used_for(self, seconds):
        self.swap.busy = True
        self.steps(max(1, int(seconds // 5)))
        self.swap.busy = False

    def hold_usage(self):
        import fcntl
        fd = os.open(os.path.join(self.e.rundir(), "usage.lock"), os.O_RDWR | os.O_CREAT)
        fcntl.flock(fd, fcntl.LOCK_SH)
        self.fds.append(fd)
        return fd

    def routine_mark(self, pid=None, ts=None, name=None):
        d = os.path.join(self.e.rundir(), "routine-requests")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, name or str(pid or os.getpid()))
        with open(path, "w") as fh:
            fh.write(f"{self.t[0] if ts is None else ts} {pid or os.getpid()}\n")
        return path

    def test_waits_for_the_owner_without_taking_the_card(self):
        self.steps()                                   # LONG stays loaded
        self.owner_used_for(10)
        id_, fd, b = self.routine_lease()
        self.steps()
        r = self.e.reconcile()
        self.assertEqual(r["wanted"], self.e.NAMES[LONG])  # the owner keeps the card while the routine waits
        self.assertEqual(self.swap.loaded, LONG)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": self.e.NAMES[MAIN]})()), 0)
        self.assertTrue(self.e.available()[0])         # the owner's tools keep the card
        self.e.is_routine_pid = lambda pid: True
        self.assertFalse(self.e.available()[0])        # routine clients (tickets) yield
        self.e.is_routine_pid = lambda pid: False
        self.assertFalse(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.advance_clock(28 * 60)
        self.steps(2)
        self.assertEqual(self.swap.loaded, LONG)
        self.assertFalse(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.advance_clock(3 * 60)
        self.steps(2)
        self.assertIsNone(self.swap.loaded)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.give_back(id_, fd)

    def test_owner_coming_back_restarts_the_wait(self):
        self.steps()
        self.owner_used_for(10)
        id_, fd, b = self.routine_lease()
        self.advance_clock(20 * 60)
        self.steps()
        self.assertEqual(self.swap.loaded, LONG)
        self.owner_used_for(10)                        # Mehdi works again
        self.advance_clock(25 * 60)
        self.steps(2)
        self.assertEqual(self.swap.loaded, LONG)       # only 25 min since his last use
        self.assertFalse(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.advance_clock(7 * 60)
        self.steps(2)
        self.assertIsNone(self.swap.loaded)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.give_back(id_, fd)

    def test_routine_jobs_are_not_the_owner(self):
        self.steps()
        self.owner_used_for(10)
        owner = self.e.read_float(self.e.FILES["owner"])
        id_, fd, b = self.routine_lease()
        self.e.is_routine_pid = lambda pid: True
        self.hold_usage()
        self.routine_mark()
        self.swap.busy = True
        self.steps(10)
        self.assertEqual(self.e.read_float(self.e.FILES["owner"]), owner)
        self.advance_clock(31 * 60)
        self.steps(60)                                 # eligible: the routine preempts the background job
        self.assertIsNone(self.swap.loaded)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.give_back(id_, fd)

    def test_owner_request_between_ticket_calls_is_the_owner(self):
        """A ticket holds usage.lock during its tool phase (no marked pi request); an isolated budget request is the
        owner's."""
        self.steps()
        self.owner_used_for(10)
        owner = self.e.read_float(self.e.FILES["owner"])
        self.e.is_routine_pid = lambda pid: True
        self.hold_usage()
        self.swap.busy = True
        self.steps(2)
        self.assertGreater(self.e.read_float(self.e.FILES["owner"]), owner)
        self.advance_clock(10)
        self.routine_mark()
        owner = self.e.read_float(self.e.FILES["owner"])
        self.steps(2)
        self.assertEqual(self.e.read_float(self.e.FILES["owner"]), owner)

    def test_dead_or_stale_routine_mark_is_ignored(self):
        self.steps()
        self.e.is_routine_pid = lambda pid: True
        self.hold_usage()
        self.routine_mark(pid=999999, name="999999")
        self.routine_mark(ts=self.t[0] - 5 * 3600, name=str(os.getpid()))
        self.assertEqual(self.e.active_routine_requests(), 0)
        self.routine_mark(ts=self.t[0] - 5 * 3600, pid=999999, name="999998")
        self.assertEqual(self.e.active_routine_requests(), 0)

    def test_manual_usage_is_the_owner(self):
        self.steps()
        self.owner_used_for(10)
        owner = self.e.read_float(self.e.FILES["owner"])
        self.e.is_routine_pid = lambda pid: False
        self.hold_usage()
        self.steps(3)
        self.assertGreater(self.e.read_float(self.e.FILES["owner"]), owner)

    def test_owner_request_alongside_a_routine_job_is_the_owner(self):
        self.steps()
        self.owner_used_for(10)
        owner = self.e.read_float(self.e.FILES["owner"])
        self.e.is_routine_pid = lambda pid: True
        self.hold_usage()
        self.routine_mark()
        self.swap.busy, self.swap.busy_slots = True, 2
        self.steps(2)
        self.assertGreater(self.e.read_float(self.e.FILES["owner"]), owner)
        self.swap.busy_slots = 1
        owner = self.e.read_float(self.e.FILES["owner"])
        self.advance_clock(10)
        self.steps(2)
        self.assertEqual(self.e.read_float(self.e.FILES["owner"]), owner)

    def test_empty_card_loads_and_changes_models_while_a_routine_waits(self):
        self.swap.loaded = None
        open(os.path.join(self.e.rundir(), self.e.FILES["owner"]), "w").write(str(self.t[0] - 10))
        id_, fd, b = self.routine_lease()
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)       # the default model loads for the owner
        self.assertEqual(self.e.wanted(self.state(), self.e.leases(), [], self.e.observe())[0], "main")
        for slot in ("main", "fast", "long"):
            self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": slot})()), 0)
        self.advance_clock(31 * 60)
        self.steps(2)
        self.assertIsNone(self.swap.loaded)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.give_back(id_, fd)

    def test_a_routine_reservation_is_not_the_owner(self):
        self.steps()
        open(os.path.join(self.e.rundir(), self.e.FILES["owner"]), "w").write(str(self.t[0] - 100))
        before = self.e.read_float(self.e.FILES["owner"])
        id_, fd, b = self.routine_lease()
        b["granted"] = True
        self.e.write_json(os.path.join(self.e.rundir("leases"), f"{id_}.json"), b)
        self.steps(10)
        self.assertEqual(self.e.read_float(self.e.FILES["owner"]), before)
        self.assertFalse(self.e.owner_used(self.e.observe(), self.e.leases(), []))
        self.give_back(id_, fd)

    def test_the_owner_reservation_goes_first_and_restamps(self):
        self.swap.loaded = None
        open(os.path.join(self.e.rundir(), self.e.FILES["owner"]), "w").write(str(self.t[0] - 2000))
        rid, rfd, rb = self.routine_lease()
        self.advance_clock(1)
        oid, ofd, ob = self.e.open_lease("gpu", "render by hand", 60, None, True, 0)
        self.fds.append(ofd)
        o, bx = self.e.observe(), self.e.leases()
        self.assertTrue(self.e.can_grant(ob, o, [], bx))
        self.assertFalse(self.e.can_grant(rb, o, [], bx))
        self.steps(2)
        self.assertGreater(self.e.read_float(self.e.FILES["owner"]), self.t[0] - 2000)
        self.give_back(oid, ofd)
        self.give_back(rid, rfd)

    def test_launch_policy_routine_and_manual(self):
        a = type("A", (), {"wait": None, "owner_quiet": None})()
        self.assertEqual(self.e.launch_policy(a), (0, 7200))
        os.environ["ROUTINES_TASK"] = "bouffon-video-nuit"
        self.addCleanup(lambda: os.environ.pop("ROUTINES_TASK", None))
        self.assertEqual(self.e.launch_policy(a), (1800, 43200))
        b = type("B", (), {"wait": 60, "owner_quiet": 0})()
        self.assertEqual(self.e.launch_policy(b), (0, 60))
        os.environ.pop("ROUTINES_TASK")
        self.e.is_routine_pid = lambda pid: True       # e.g. in its systemd unit cgroup, no env var
        self.assertEqual(self.e.launch_policy(a), (1800, 43200))

class Guard(Base):
    def g(self, m):
        return self.e.cmd_guard(type("A", (), {"slot": m})())

    def test_not_enough_ram(self):
        self.ram(46)
        self.assertEqual(self.g("long"), 1)
        self.assertEqual(self.g("main"), 0)
        self.assertEqual(self.g("fast"), 0)
        self.ram(9)
        self.assertEqual(self.g("main"), 1)
        self.ram(49)
        self.assertEqual(self.g("long"), 0)

    def test_pin_on_fast_blocks_default(self):
        pin_slot(self.e, "fast")
        self.assertEqual(self.g("main"), 1)
        self.assertIn("pinned on fast", json.load(open(os.path.join(self.e.rundir(), "refused.json")))["reason"])

    def test_not_enough_ram_for_fast(self):
        self.ram(20)
        self.assertEqual(self.g("fast"), 1)
        self.assertIn("GB of RAM", json.load(open(os.path.join(self.e.rundir(), "refused.json")))["reason"])
        self.ram(23)
        self.assertEqual(self.g("fast"), 0)

    def test_guard_respects_the_rest_of_fast(self):
        st = self.state()
        self.e.rest_slot(st, "test", 600, "fast")
        self.e.save_state(st)
        self.assertEqual(self.g("fast"), 1)
        self.assertIn("no Fast model before", json.load(open(os.path.join(self.e.rundir(), "refused.json")))["reason"])
        self.e.cmd_pin(type("A", (), {"slot": "fast", "duration": 0, "reason": "t", "wait": 0})())
        self.assertEqual(self.g("fast"), 0)
        self.advance_clock(700)
        self.e.cmd_auto(type("A", (), {"lift": False})())
        self.assertEqual(self.g("fast"), 0)

    def test_retired_slot_name_is_refused(self):
        for args in (["pin", "retired"], ["launch", "retired", "--", "true"]):
            r = subprocess.run([sys.executable, os.path.join(ROOT, "egpu"), *args], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertIn("invalid choice", r.stderr)

    def test_old_pin_name_is_read_as_fast(self):
        self.e.write_pin({"slot": "legacy", "until": None, "reason": "old"})
        self.assertEqual(self.e.valid_pin()["slot"], "fast")

    def test_foreign_program(self):
        open(self.gpu, "w").write("999999, /usr/bin/python3\n")
        self.assertEqual(self.g("main"), 1)
        self.swap.loaded = FAST
        self.steps()
        self.steps(13)
        self.assertIsNone(self.swap.loaded)
        open(self.gpu, "w").write(f"{os.getpid()}, llama-server\n")
        self.assertEqual(self.g("main"), 0)

    def test_pins(self):
        self.e.cmd_pin(type("A", (), {"slot": "none", "duration": 0, "reason": "t", "wait": 0})())
        self.assertEqual(self.g("main"), 1)
        self.e.cmd_pin(type("A", (), {"slot": "main", "duration": 0, "reason": "t", "wait": 0})())
        self.assertEqual(self.g("fast"), 1)
        self.assertEqual(self.g("main"), 0)
        self.e.cmd_auto(type("A", (), {"lift": False})())
        self.assertEqual(self.g("fast"), 0)

class Outside(Base):
    def test_fast_vanished(self):
        self.swap.loaded = FAST
        self.steps()
        self.swap.loaded = None
        self.steps()
        self.assertIsNone(self.swap.loaded)
        self.steps(25)
        self.assertEqual(self.swap.loaded, MAIN)
        self.steps(100)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertIn("without egpu", self.state()["rest"]["fast"]["why"])
        self.assertNotEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 0)

    def test_fast_unloaded_cleanly_no_rest(self):
        open(self.journal_file, "w").close()
        self.swap.loaded = FAST
        self.steps()
        self.swap.loaded = None
        self.steps()
        self.assertFalse(self.state().get("rest", {}).get("fast", {}).get("until"))
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "fast"})()), 0)
        self.assertEqual(self.swap.loaded, MAIN)
        self.steps(30)
        self.assertEqual(self.swap.loaded, MAIN)

    def test_unreadable_journal_counts_as_crash(self):
        os.environ["EGPU_JOURNALCTL"] = os.path.join(self.d, "absent")
        self.e.JOURNALCTL = os.environ["EGPU_JOURNALCTL"]
        self.assertTrue(self.e.recently_crashed("fast"))

    def test_default_loaded_outside_is_not_pinned(self):
        self.swap.loaded = MAIN
        self.steps()
        self.swap.loaded = None
        self.steps(30)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertIsNone(self.e.valid_pin())

    def test_other_model_is_left_alone(self):
        self.swap.loaded = OTHER
        self.steps(100)
        self.assertEqual(self.swap.loaded, OTHER)

    def test_pin_long_counts_the_ram_of_fast(self):
        self.e.gpu_model_ram_gb = lambda o: 6.0 if o and o.get("model") == FAST else 0.0
        self.swap.loaded = FAST
        self.ram(44)
        self.steps()
        pin_slot(self.e, "long")
        self.ram(50)
        self.steps(3)
        self.assertEqual(self.swap.loaded, LONG)

    def test_pin_default_needs_no_quiet_time(self):
        self.swap.loaded = FAST
        self.steps()
        self.e.cmd_pin(type("A", (), {"slot": "main", "duration": 0, "reason": "t", "wait": 0})())
        self.steps(3)
        self.assertEqual(self.swap.loaded, MAIN)

class Usages(Base):

    def client(self, model):
        import urllib.request
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{self.swap.port}/upstream/{model}/health", timeout=5).read()
            return True
        except OSError:
            return False

    def test_default_slot_names(self):
        self.swap.loaded = MAIN
        o = self.e.observe()
        self.assertEqual(self.e.NAMES[MAIN], "main")
        self.assertEqual(self.e.NAMES[FAST], "fast")
        self.assertEqual(self.e.NAMES[LONG], "long")
        self.assertEqual(self.e.model_of("main"), MAIN)
        self.assertEqual(self.e.model_of("fast"), FAST)
        self.assertEqual(self.e.model_of("long"), LONG)
        target, why = self.e.wanted(self.state(), [], [], o)
        self.assertEqual((target, why), ("main", "loaded (no automatic switch)"))
        self.assertEqual(self.e.summary(self.state(), o, [], [], 46, None, target, why, False, 0)["gpu"], "main")
        target, why = self.e.wanted(self.state(), [], [], {"model": None, "state": None})
        self.assertEqual((target, why), ("main", "default"))

    def test_fast_from_default_stays_loaded(self):
        self.swap.loaded = MAIN
        self.steps()
        self.assertTrue(self.client(FAST))
        self.steps(3)
        self.assertEqual(self.swap.loaded, FAST)
        self.assertIsNone(self.e.valid_pin())
        self.assertFalse(self.state().get("rest", {}).get("fast", {}).get("until"))
        self.steps(120)
        self.assertEqual(self.swap.loaded, FAST)

    def test_long_from_default_stays_loaded(self):
        self.swap.loaded = MAIN
        self.steps()
        self.assertTrue(self.client(LONG))
        self.steps(3)
        self.assertEqual(self.swap.loaded, LONG)
        self.steps(120)
        self.assertEqual(self.swap.loaded, LONG)

    def test_gap_during_a_switch_is_not_a_failure(self):
        self.swap.loaded = FAST
        self.steps()
        self.e.cmd_guard(type("A", (), {"slot": "main"})())
        self.swap.loaded = None
        self.steps()
        self.assertFalse(self.state().get("rest", {}).get("fast", {}).get("until"))
        self.assertNotIn("without egpu", " ".join(m for _t, m in self.state().get("events", [])))
        self.assertNotIn("without egpu", " ".join(m for _t, m in self.state().get("events", [])))

    def test_fast_refused_when_ram_is_low(self):
        self.swap.loaded = MAIN
        self.steps()
        self.ram(20)
        self.assertFalse(self.client(FAST))
        self.assertIn("GB of RAM", json.load(open(os.path.join(self.e.rundir(), "refused.json")))["reason"])

    def test_load_by_egpu_is_not_a_request(self):
        self.swap.loaded = None
        self.steps(30)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertFalse(self.e.recently_requested())

    def test_fast_pinned_from_the_page_stays(self):
        self.swap.loaded = MAIN
        self.steps()
        pin_slot(self.e, "fast")
        self.steps(3)
        self.assertEqual(self.swap.loaded, FAST)
        self.steps(120)
        self.assertEqual(self.swap.loaded, FAST)
        self.e.cmd_auto(type("A", (), {"lift": False})())
        self.steps(30)
        self.assertEqual(self.swap.loaded, FAST)

    def test_ram_lease_replaces_long_despite_fast_resting(self):
        self.swap.loaded = LONG
        self.steps()
        st = self.state()
        self.e.rest_slot(st, "test", 600, "fast")
        self.e.save_state(st)
        self.ram(40)
        id_, fd, b = self.lease("ram", quiet=0)
        self.steps(3)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))

    def test_ram_lease_keeps_default(self):
        self.swap.loaded = FAST
        self.steps()
        self.lease("ram", quiet=0)
        self.steps(3)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "main"})()), 0)
        self.assertNotEqual(self.e.cmd_guard(type("A", (), {"slot": "long"})()), 0)

    def test_cold_fast_refused_on_low_ram_then_default_returns(self):
        self.ram(20)
        self.assertFalse(self.client(FAST))
        self.steps(5)
        self.assertEqual(self.swap.loaded, MAIN)
        self.ram(52)
        self.steps(30)
        self.assertEqual(self.swap.loaded, MAIN)

class LongAlias(Base):

    def test_old_pin_alias_is_read_as_long(self):
        self.e.write_json(self.e.PIN, {"slot": "strata", "until": None})
        self.assertEqual(self.e.valid_pin()["slot"], "long")
        self.e.write_json(self.e.PIN, {"slot": "long", "until": None})
        self.assertEqual(self.e.valid_pin()["slot"], "long")
        st = self.state(); st["expected"] = "strata"; self.e.save_state(st)
        self.assertEqual(self.e.read_state()["expected"], "long")

    def test_rest_is_recorded_per_slot(self):
        st = self.state()
        self.e.rest_slot(st, "test", 600, "long")
        self.assertIn("long", st["rest"])

class FastAlias(Base):

    def test_second_alias_is_read_as_fast(self):
        self.e.write_json(self.e.PIN, {"slot": "legacy", "until": None})
        self.assertEqual(self.e.valid_pin()["slot"], "fast")

    def test_alias_in_state_and_refusal(self):
        st = self.state(); st["expected"] = "legacy"; self.e.save_state(st)
        self.assertEqual(self.e.read_state()["expected"], "fast")
        self.e.write_json(os.path.join(self.e.rundir(), "refused.json"), {"slot": "legacy", "t": self.e.now()})
        self.assertTrue(self.e.recently_refused("fast"))

def pin_slot(e, slot, duree=0):
    e.cmd_pin(type("A", (), {"slot": slot, "duration": duree, "reason": "t", "wait": 0})())

class Review(Base):

    def start_long(self):
        self.swap.loaded = LONG
        self.steps()
        self.assertEqual(self.swap.loaded, LONG)

    def empties(self, n):
        h = []
        for _ in range(n):
            self.steps()
            h.append(self.swap.loaded)
        return h.count(None)

    def test_pin_default_then_pressure_no_loop(self):
        self.swap.loaded = MAIN
        self.steps()
        pin_slot(self.e, "main", 600)
        self.ram(0.9)
        self.steps(5)
        self.assertIsNone(self.swap.loaded)
        self.assertIsNone(self.e.valid_pin())
        self.ram(41)
        self.steps()
        self.assertIsNone(self.swap.loaded)
        self.steps(130)
        self.assertEqual(self.swap.loaded, MAIN)

    def test_ram_lease_and_pin_default(self):
        self.swap.loaded = MAIN
        self.steps()
        pin_slot(self.e, "main", 600)
        id_, fd, b = self.lease("ram", "video edit")
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.assertLessEqual(self.empties(60), 0)

    def test_refused_request_for_fast_restores_default(self):
        self.swap.loaded = MAIN
        self.steps()
        st = self.state()
        self.e.rest_slot(st, "test", 600, "fast")
        self.e.save_state(st)
        import urllib.request, urllib.error
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(f"http://127.0.0.1:{self.swap.port}/upstream/{FAST}/health").read()
        self.assertIsNone(self.swap.loaded)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertIn("refused by the guard", " ".join(m for _t, m in self.state()["events"]))

    def test_silent_llama_swap_grants_nothing(self):
        b = {"id": "x", "type": "ram", "start": 0}
        self.assertFalse(self.e.can_grant(b, None, [], [b]))
        b["type"] = "gpu"
        self.assertFalse(self.e.can_grant(b, None, [], [b]))

    def test_unknown_own_pids_means_no_foreign(self):
        self.e.our_pids = lambda: None
        open(self.gpu, "w").write("1234, llama-server\n")
        self.assertEqual(self.e.foreign_programs(), [])

    def test_silent_slots_count_as_busy(self):
        o = {"model": LONG, "state": "ready", "proxy": "http://127.0.0.1:1"}
        self.assertTrue(self.e.in_flight(o))
        self.advance_clock(700)
        self.assertFalse(self.e.in_flight(o))

    def test_old_lease_takes_the_first_idle_moment(self):
        self.swap.loaded = LONG
        self.steps()
        self.lease("gpu")
        n = 0
        for _ in range(150):
            self.swap.busy = (n % 6 == 0)
            n += 1
            self.steps()
            if self.swap.loaded is None:
                break
        self.assertIsNone(self.swap.loaded)

    def test_guard_without_the_card(self):
        card = os.environ["EGPU_NVSMI"]
        open(card, "w").write("#!/bin/sh\nexit 9\n")
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "main"})()), 1)

    def test_trial_model_during_and_after_a_lease(self):
        self.swap.loaded = LONG
        self.steps()
        id_, fd, b = self.lease("gpu", "trying another model", quiet=5)
        self.steps(2)
        self.assertIsNone(self.swap.loaded)
        b["granted"] = True
        self.e.write_json(os.path.join(self.e.rundir("leases"), f"{id_}.json"), b)
        self.swap.loaded = OTHER
        self.steps(200)
        self.assertEqual(self.swap.loaded, OTHER)
        self.give_back(id_, fd)
        self.steps()
        self.assertIsNone(self.swap.loaded)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.steps(70)
        self.assertEqual(self.swap.loaded, MAIN)

    def test_floor_with_pinned_default_no_loop(self):
        self.swap.loaded = MAIN
        self.steps()
        pin_slot(self.e, "main")
        self.e.kill_model()
        self.swap.loaded = FAST
        self.steps()
        st = self.state()
        self.assertIsNone(self.e.valid_pin())
        self.assertEqual(len(st["rest"]["main"]["history"]), 1)
        self.assertAlmostEqual(st["rest"]["main"]["until"] - self.t[0], 600, delta=10)
        self.steps(100)
        self.assertEqual(self.swap.loaded, FAST)

    def test_intruder_under_a_reserved_card(self):
        self.swap.loaded = None
        id_, fd, b = self.lease("gpu", "image job")
        b["granted"] = True
        self.e.write_json(os.path.join(self.e.rundir("leases"), f"{id_}.json"), b)
        open(self.gpu, "w").write("999999, python3\n")
        self.swap.loaded = OTHER
        self.steps()
        self.assertIsNone(self.swap.loaded)
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "other"})()), 1)
        open(self.gpu, "w").write("")
        self.assertEqual(self.e.cmd_guard(type("A", (), {"slot": "other"})()), 0)

    def test_manual_pin_is_not_overwritten(self):
        self.swap.loaded = LONG
        self.steps()
        pin_slot(self.e, "main")
        self.swap.loaded = FAST
        self.steps()
        self.assertEqual(self.e.valid_pin()["slot"], "main")

class Extras(Base):
    extra_config = """
[kill]
patterns = ['^llama-server .*main-model', '^python[0-9.]* \\S*serve/server\\.py .*--engine x( |$)']
[sessions]
process_names = ["no-such-session"]
"""

    def test_only_the_server_is_a_kill_target_not_a_shell_quoting_it(self):
        spawn = lambda argv0, *args: subprocess.Popen([argv0, *args], executable="/bin/sh", stdin=subprocess.PIPE)
        server = spawn("llama-server", "-s", "--", "main-model")
        quoting = spawn("bash", "-s", "--", "llama-server --model main-model")
        try:
            found = []
            for _ in range(100):
                found = self.real_model_pids()
                if server.pid in found:
                    break
            self.assertIn(server.pid, found)
            self.assertNotIn(quoting.pid, found)
        finally:
            for p in (server, quoting):
                p.stdin.close()
                p.wait()

    def test_agent_recognised_by_process_name(self):
        with open("/proc/self/comm") as fh:
            comm = fh.read().strip()
        self.e.AGENTS = [(None, comm, "fake-agent")]
        self.assertEqual(self.e.local_agent(), "fake-agent")
        with self.assertRaises(SystemExit) as c:
            self.e.refuse_local_agent("egpu pin")
        self.assertEqual(c.exception.code, 4)


# the vocabulary of an earlier install: names on disk, in JSON, on the command line and for importers
OLD_WORDS = """
[compat]
disk_keys = true
[compat.files]
state = "old-state.json"
pin = "old-pin.json"
leases = "old-leases"
[compat.commands]
reserve = "run"
hold = "pin"
[compat.options]
"--why" = "--reason"
[compat.json_keys]
gpu = "card"
slot = "which"
wanted = "target"
until = "upto"
reason = "because"
expected = "awaited"
events = "history"
leases = "holds"
granted = "ok"
start = "since"
holder = "owner"
with_command = "wrapped"
quiet = "calm"
end = "stop"
[compat.json_values]
none = "nothing"
[compat.rest_keys]
until = "{slot}_not_before"
why = "{slot}_because"
[compat.observe]
model = "card"
[compat.python]
local_free = "available"
[compat.constants]
FAST_ID = "fast-model"
"""


class Compat(Base):
    extra_config = OLD_WORDS

    def test_command_slot_and_option_aliases(self):
        self.assertEqual(self.e.translate_argv(["hold", "quick", "--why", "x"]), ["pin", "fast", "--reason", "x"])
        self.assertEqual(self.e.translate_argv(["reserve", "gpu", "--why=x", "--", "tool", "--why"]),
                         ["run", "gpu", "--reason=x", "--", "tool", "--why"])

    def test_existing_lease_and_pin_files_are_read(self):
        leases = self.e.rundir("old-leases")
        fd = os.open(os.path.join(leases, "ab12.lock"), os.O_RDWR | os.O_CREAT)
        self.e.fcntl.flock(fd, self.e.fcntl.LOCK_EX)
        self.fds.append(fd)
        with open(os.path.join(leases, "ab12.json"), "w") as fh:
            json.dump({"id": "ab12", "type": "gpu", "because": "old job", "since": 0, "stop": None, "ok": True,
                       "wrapped": True, "owner": os.getpid()}, fh)
        with open(os.path.join(self.e.RUN, "old-pin.json"), "w") as fh:
            json.dump({"which": "nothing", "upto": None}, fh)
        (b,) = self.e.leases()
        self.assertEqual((b["reason"], b["granted"]), ("old job", True))
        self.assertEqual(self.e.valid_pin()["slot"], "none")
        self.assertEqual(self.guard_of("main"), 1)

    def guard_of(self, slot):
        return self.e.cmd_guard(type("A", (), {"slot": slot})())

    def test_files_and_json_keep_the_old_names(self):
        self.steps()
        with open(os.path.join(self.e.RUN, "old-state.json")) as fh:
            state = json.load(fh)
        self.assertEqual((state["awaited"], "history" in state), ("main", True))
        self.e.write_pin({"slot": "none", "until": None, "reason": "r"})
        with open(os.path.join(self.e.RUN, "old-pin.json")) as fh:
            self.assertEqual(json.load(fh), {"which": "nothing", "upto": None, "because": "r"})
        d = self.e.public(self.e.status())
        self.assertEqual((d["card"], d["target"], d["pin"]["which"]), ("main", "nothing", "nothing"))
        self.assertEqual((d["wanted"], d["pin"]["slot"]), ("none", "none"))     # the engine's keys keep its values
        self.assertIn("fast_not_before", d)

    def test_importers_keep_their_names(self):
        self.assertIs(self.e.local_free, self.e.available)
        self.assertEqual(self.e.FAST_ID, FAST)
        self.swap.loaded = MAIN
        self.assertEqual(self.e.observe()["card"], MAIN)


class LocalAgent(unittest.TestCase):

    def setUp(self):
        d = tempfile.mkdtemp(prefix="egpu-agent-")
        self.addCleanup(shutil.rmtree, d, True)
        old = os.environ.get("EGPU_CONFIG")
        os.environ["EGPU_CONFIG"] = write_config(os.path.join(d, "config.toml"), SESSIONS)
        self.e = load_egpu("egpu_agents")
        os.environ.pop("EGPU_CONFIG") if old is None else os.environ.__setitem__("EGPU_CONFIG", old)

    def chain(self, procs):
        import builtins
        real_open = builtins.open
        table = {1000 + i: (c, l, 1000 + i + 1 if i + 1 < len(procs) else 1) for i, (c, l) in enumerate(procs)}

        def fake(path, mode="r", *a, **k):
            if isinstance(path, str) and path.startswith("/proc/"):
                pid, what = path.split("/")[2], path.split("/")[3]
                comm, cmd, ppid = table[int(pid)]
                import io
                if what == "stat":
                    return io.StringIO(f"{pid} ({comm}) S {ppid} 0 0")
                if what == "comm":
                    return io.StringIO(comm + "\n")
                return io.BytesIO(cmd.replace(" ", "\0").encode())
            return real_open(path, mode, *a, **k)
        builtins.open = fake
        try:
            return self.e.local_agent(1000)
        finally:
            builtins.open = real_open

    def test_under_a_guarded_agent(self):
        self.assertEqual(self.chain([("python3", "python3 llm-delegue"), ("bash", "bash -c x"),
                                      ("node", "/h/.pi/agent/install/1.4.0/node pi -p"), ("claude", "claude")]), "pi")

    def test_delegate_started_by_a_session(self):
        self.assertEqual(self.chain([("python3", "python3 pi-delegue"), ("claude", "claude"),
                                      ("python3", "/h/.hermes/hermes-agent gateway run")]), "")

    def test_exempt_cron_script(self):
        self.assertEqual(self.chain([("python3", "python3 llm-delegue --json"),
                                      ("python", "/h/venv/bin/python /h/.hermes/scripts/mail_sorter.py"),
                                      ("python3", "/h/.hermes/hermes-agent/hermes_cli/main.py gateway run")]), "")
        self.assertEqual(self.chain([("python3", "python3 llm-delegue"), ("bash", "bash -c x"),
                                      ("python3", "/h/.hermes/hermes-agent/hermes_cli/main.py gateway run")]), "hermes")

    def test_under_opencode(self):
        self.assertEqual(self.chain([("python3", "python3 egpu pin"), ("opencode", "/h/.opencode/bin/opencode run")]),
                         "opencode")

    def test_borrow_image_generation(self):
        self.assertTrue(self.e.borrows_gpu("run", ["/usr/bin/python3", "/h/local-inference/benchmarks/video-h3/comfy_gen.py",
                                                            "jobs.json", "--out", "x", "--internal"]))
        self.assertFalse(self.e.borrows_gpu("run", ["python3", "/h/comfy_gen.py", "jobs.json"]))
        self.assertFalse(self.e.borrows_gpu("pin", ["comfy_gen.py", "--internal"]))
        self.assertFalse(self.e.borrows_gpu("run", ["llama-server", "--internal"]))

    def test_borrow_audio_generation(self):
        import tempfile
        self.assertTrue(self.e.borrows_gpu("run", ["/h/.local/share/audiocpp/cuda/audiocpp_cli", "--task", "gen"]))
        with tempfile.TemporaryDirectory() as d:
            ok, ko = os.path.join(d, "ok", "l.sh"), os.path.join(d, "ko", "l.sh")
            os.makedirs(os.path.dirname(ok)); os.makedirs(os.path.dirname(ko))
            open(ok, "w").write('for f in m*.wav; do "/h/audiocpp/cuda/audiocpp_cli" --task s2s; done\n')
            open(ko, "w").write('audiocpp_cli --task s2s; llama-server -m x.gguf\n')
            self.assertTrue(self.e.borrows_gpu("run", ["bash", ok]))
            self.assertFalse(self.e.borrows_gpu("run", ["bash", ko]))
            self.assertFalse(self.e.borrows_gpu("run", ["bash", os.path.join(d, "absent", "l.sh")]))
        self.assertFalse(self.e.borrows_gpu("pin", ["audiocpp_cli"]))
        self.assertFalse(self.e.borrows_gpu("run", []))

    def test_terminal(self):
        self.assertEqual(self.chain([("python3", "python3 egpu run"), ("bash", "-bash")]), "")

    def test_opencode_service_and_pty(self):
        self.assertEqual(self.chain([("python3", "python3 llm-delegue"), ("opencode-pty", "/h/.cache/opencode/bin/opencode-pty/0.6 daemon"),
                                      ("opencode", "/h/.opencode/bin/opencode serve --service")]), "opencode")

    def test_opencode_with_a_remote_model(self):
        self.assertEqual(self.chain([("python3", "python3 llm-delegue"), ("opencode", "/h/.opencode/bin/opencode serve --stdio"),
                                      ("opencode", "opencode run -m openrouter/x/y hello"),
                                      ("claude", "claude")]), "")

    def test_opencode_with_an_explicit_local_model(self):
        self.assertEqual(self.chain([("python3", "python3 egpu pin"), ("opencode", "opencode run -m local/local-model x")]),
                         "opencode")


if __name__ == "__main__":
    unittest.main()
