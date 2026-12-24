"""egpu against a fake llama-swap, fake RAM, a fake nvidia-smi and a simulated clock. No GPU, no systemd needed:
python3 -m unittest discover -s tests"""
import importlib.machinery, importlib.util, json, os, shutil, subprocess, sys, tempfile, threading, unittest
import urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN, FAST, LONG, OTHER = "main-model", "fast-model", "long-context-model", "undeclared-model"
BY_SLOT = {"main": MAIN, "fast": FAST, "long": LONG}


class FakeSwap:
    """/running, /api/models/unload, /upstream/<m>/health (goes through egpu's guard, like the real command), /slots."""

    def __init__(self):
        self.loaded, self.busy, self.guard, self.loads = None, False, None, []
        fake = self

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
                    r = [{"model": "embedder", "state": "ready", "cmd": "llama-server -dev Vulkan0",
                          "proxy": "http://127.0.0.1:1"}]
                    if fake.loaded:
                        r.append({"model": fake.loaded, "state": "ready", "cmd": "llama-server -ngl 99",
                                  "proxy": f"http://127.0.0.1:{fake.port}"})
                    return self._json(200, {"running": r})
                if self.path == "/slots":
                    return self._json(200, [{"id": 0, "is_processing": fake.busy}])
                if self.path.startswith("/upstream/"):
                    m = self.path.split("/")[2]
                    fake.loaded = None               # llama-swap empties the card for the new model first
                    slot = next((s for s, v in BY_SLOT.items() if v == m), "other")
                    if fake.guard and fake.guard(slot):
                        return self._json(502, {"error": "guard"})
                    fake.loaded = m
                    fake.loads.append(m)
                    return self._json(200, {"status": "ok"})
                self._json(404, {})

            def do_POST(self):
                if fake.loaded == self.path.rsplit("/", 1)[1]:
                    fake.loaded = None
                self._json(200, {})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()


def load_egpu(env):
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    loader = importlib.machinery.SourceFileLoader("egpu_under_test", os.path.join(ROOT, "egpu"))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("egpu_under_test", loader))
    sys.dont_write_bytecode = True
    loader.exec_module(mod)
    return mod, old


def script(path, body):
    with open(path, "w") as fh:
        fh.write("#!/bin/sh\n" + body)
    os.chmod(path, 0o755)
    return path


class Base(unittest.TestCase):
    extra_config = ""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="egpu-test-")
        self.swap = FakeSwap()
        self.mem, self.psi, self.apps = (os.path.join(self.d, x) for x in ("meminfo", "psi", "apps"))
        open(self.apps, "w").close()
        self.journal = os.path.join(self.d, "journal")
        with open(self.journal, "w") as fh:
            fh.write("".join(f"<{m}> upstream process exited unexpectedly\n" for m in (FAST, LONG)))
        config = os.path.join(self.d, "config.toml")
        with open(os.path.join(ROOT, "config", "egpu.example.toml")) as src, open(config, "w") as fh:
            fh.write(src.read() + self.extra_config)
        env = {
            "EGPU_CONFIG": config, "EGPU_SWAP": f"http://127.0.0.1:{self.swap.port}",
            "EGPU_RUN": os.path.join(self.d, "run"), "EGPU_MEMINFO": self.mem, "EGPU_PSI": self.psi,
            "EGPU_NVSMI": script(os.path.join(self.d, "nvidia-smi"),
                                 f"case \"$*\" in *query-gpu*) echo 'Test GPU';; *) cat {self.apps};; esac\n"),
            "EGPU_SYSTEMCTL": script(os.path.join(self.d, "systemctl"),
                                     f"case \"$*\" in *MainPID*) echo {os.getpid()};; *is-active*) echo inactive;; esac\n"),
            "EGPU_JOURNALCTL": script(os.path.join(self.d, "journalctl"), f"cat {self.journal}\n"),
            "EGPU_GPU_WAIT": "0", "EGPU_CGROUP": os.path.join(self.d, "cgroup"),
        }
        self.e, self.env = load_egpu(env)
        self.t = [1_000_000.0]
        self.e.now = lambda: self.t[0]
        real_sleep = self.e.time.sleep
        self.e.time.sleep = lambda s: None
        self.addCleanup(setattr, self.e.time, "sleep", real_sleep)
        self.e.log = lambda msg, st=None: st.setdefault("events", []).append([0, msg]) if st is not None else None
        self.ram(52)
        self.pressure(0)
        self.swap.guard = lambda slot: self.e.cmd_guard(type("A", (), {"slot": slot})()) != 0
        self.killed = []
        self.real_model_pids = self.e.model_pids
        self.e.model_pids = lambda: [424242] if self.swap.loaded in BY_SLOT.values() else []

        def kill(st=None):
            if self.swap.loaded not in BY_SLOT.values():
                return False
            self.killed.append(self.swap.loaded)
            self.swap.loaded = None
            self.e.stamp("floor")
            return True
        self.e.kill_model = kill
        self.fds = []

    def tearDown(self):
        self.swap.srv.shutdown()
        self.swap.srv.server_close()
        for fd in self.fds:
            os.close(fd)
        for k, v in self.env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(self.d, ignore_errors=True)

    def ram(self, gb):
        with open(self.mem, "w") as fh:
            fh.write(f"MemAvailable: {int(gb * 1048576)} kB\nSwapFree: 0 kB\n")

    def pressure(self, full):
        with open(self.psi, "w") as fh:
            fh.write(f"full avg10={full:.2f} avg60=0.00 avg300=0.00 total=0\n")

    def steps(self, n=1, dt=5):
        r = None
        for _ in range(n):
            r = self.e.reconcile()
            self.t[0] += dt
        return r

    def lease(self, type_, reason="test", quiet=60):
        id_, fd, b = self.e.open_lease(type_, reason, quiet, None, True)
        self.fds.append(fd)
        return id_, fd, b

    def release(self, fd):
        os.close(fd)
        self.fds.remove(fd)

    def pin(self, slot):
        self.e.write_pin({"slot": slot, "until": None, "reason": "test"})

    def guard(self, slot):
        return self.e.cmd_guard(type("A", (), {"slot": slot})())

    def expected(self):
        return self.e.read_state()["expected"]


class Default(Base):
    def test_empty_card_loads_default_and_keeps_it(self):
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.steps(150)
        self.assertEqual(self.swap.loads, [MAIN])
        self.assertEqual(self.expected(), "main")

    def test_not_enough_ram_leaves_the_card_empty(self):
        self.ram(9)
        r = self.steps(3)
        self.assertIsNone(self.swap.loaded)
        self.assertEqual(r["wanted"], "none")
        self.assertIn("GB of RAM available", r["reason"])
        self.ram(20)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)

    def test_on_demand_model_stays_loaded(self):
        for slot, model in (("fast", FAST), ("long", LONG)):
            self.swap.loaded = model
            self.e.save_state({})
            self.steps(150)
            self.assertEqual(self.swap.loaded, model)
            self.assertEqual(self.expected(), slot)

    def test_undeclared_model_is_left_alone(self):
        self.swap.loaded = OTHER
        r = self.steps(20)
        self.assertEqual((self.swap.loaded, r["wanted"]), (OTHER, None))

    def test_llama_swap_down(self):
        self.e.SWAP = "http://127.0.0.1:1"
        self.assertFalse(self.steps()["swap"])


class Pressure(Base):
    def test_low_ram_unloads_then_rests(self):
        self.swap.loaded = FAST
        self.steps()
        self.ram(2)
        r = self.steps(5)
        self.assertIsNone(self.swap.loaded)
        self.assertEqual(r["wanted"], "none")
        self.ram(52)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertEqual(self.guard("fast"), 1)     # still resting

    def test_busy_model_is_only_killed_at_the_floor(self):
        self.swap.loaded, self.swap.busy = MAIN, True
        self.steps()
        self.ram(2)
        self.steps(10)
        self.assertEqual(self.swap.loaded, MAIN)
        self.ram(0.3)
        r = self.steps()
        self.assertEqual((self.killed, r["action"]), ([MAIN], "floor"))
        self.ram(52)
        self.steps(5)
        self.assertIsNone(self.swap.loaded)          # rest: no load/kill loop

    def test_floor_drops_the_pin(self):
        self.pin("fast")
        self.swap.loaded = FAST
        self.steps()
        self.ram(0.3)
        self.steps(2)
        self.assertIsNone(self.e.valid_pin())

    def test_psi_counts_only_under_the_ceiling(self):
        self.swap.loaded = MAIN
        self.steps()
        self.pressure(40)
        self.ram(31)
        self.steps(10)
        self.assertEqual(self.swap.loaded, MAIN)
        self.ram(20)
        self.steps(5)
        self.assertIsNone(self.swap.loaded)

    def test_psi_grace_after_loading_a_slot(self):
        self.pin("long")
        self.steps()
        self.assertEqual(self.swap.loaded, LONG)
        self.pressure(16)
        self.ram(4)
        self.steps(12)                               # 60 s: inside the 90 s grace
        self.assertEqual(self.swap.loaded, LONG)


class Leases(Base):
    def test_gpu_lease_waits_for_quiet_empties_then_restores(self):
        self.steps()
        self.swap.busy = True
        self.steps()
        id_, fd, b = self.lease("gpu")
        self.steps(3)
        self.assertEqual(self.swap.loaded, MAIN)     # request in flight
        self.swap.busy = False
        self.steps(14)
        self.assertIsNone(self.swap.loaded)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.release(fd)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)

    def test_ram_lease_evicts_the_heavy_slot(self):
        self.swap.loaded = LONG
        self.steps()
        id_, fd, b = self.lease("ram")
        self.assertFalse(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.steps(20)
        self.assertEqual(self.swap.loaded, MAIN)
        self.assertTrue(self.e.can_grant(b, self.e.observe(), [], self.e.leases()))
        self.assertEqual(self.guard("long"), 1)

    def test_dead_holder_removes_the_lease(self):
        id_, fd, b = self.lease("gpu")
        self.assertEqual(len(self.e.leases()), 1)
        self.release(fd)
        self.assertEqual(self.e.leases(), [])

    def test_one_gpu_lease_at_a_time_in_order(self):
        _, _, first = self.lease("gpu")
        self.t[0] += 1
        _, _, second = self.lease("gpu")
        o, bx = self.e.observe(), self.e.leases()
        self.assertTrue(self.e.can_grant(first, o, [], bx))
        self.assertFalse(self.e.can_grant(second, o, [], bx))

    def test_model_loaded_during_a_lease_is_unloaded_after(self):
        id_, fd, b = self.lease("gpu")
        b["granted"] = True
        self.e.write_json(os.path.join(self.e.rundir("leases"), id_ + ".json"), b)
        self.steps()
        self.swap.loaded = OTHER
        self.steps()
        self.release(fd)
        self.steps()
        self.assertNotEqual(self.swap.loaded, OTHER)

    def test_background_job_yields_after_preempt_delay(self):
        self.steps()
        fd = os.open(os.path.join(self.e.rundir(), "usage.lock"), os.O_RDWR | os.O_CREAT, 0o600)
        self.e.fcntl.flock(fd, self.e.fcntl.LOCK_SH)
        self.fds.append(fd)
        self.lease("gpu")
        self.steps(10)
        self.assertEqual(self.swap.loaded, MAIN)
        self.steps(30)
        self.assertIsNone(self.swap.loaded)

    def test_available_is_false_while_reserved(self):
        self.assertTrue(self.e.available()[0])
        self.lease("gpu")
        self.assertFalse(self.e.available()[0])
        self.assertFalse(self.e.wait_available(0)[0])


class Guard(Base):
    def test_ram_thresholds(self):
        self.ram(21)
        self.assertEqual((self.guard("main"), self.guard("fast"), self.guard("long")), (0, 1, 1))
        self.ram(23)                                  # guard 22, although the daemon itself asks for 24
        self.assertEqual(self.guard("fast"), 0)

    def test_pin_blocks_other_slots(self):
        self.pin("fast")
        self.assertEqual((self.guard("main"), self.guard("fast")), (1, 0))
        self.pin("none")
        self.assertEqual((self.guard("main"), self.guard("other")), (1, 1))

    def test_foreign_program(self):
        with open(self.apps, "w") as fh:
            fh.write("999999, /usr/bin/some-game\n")
        self.assertEqual((self.guard("main"), self.guard("other")), (1, 1))
        r = self.steps()
        self.assertIn("some-game", r["reason"])
        self.assertIsNone(self.swap.loaded)

    def test_missing_card(self):
        self.e.GPU_NAME = "4090"
        self.assertEqual(self.guard("main"), 1)


class Outside(Base):
    def test_crash_of_an_on_demand_model_rests_it(self):
        self.swap.loaded = FAST
        self.steps()
        self.swap.loaded = None
        self.steps()
        self.assertIn("fast", self.e.read_state()["rest"])
        self.steps(30)
        self.assertEqual(self.swap.loaded, MAIN)

    def test_clean_unload_is_not_a_crash(self):
        open(self.journal, "w").close()
        self.swap.loaded = FAST
        self.steps()
        self.swap.loaded = None
        self.steps()
        self.assertNotIn("fast", self.e.read_state().get("rest", {}))
        self.assertEqual(self.swap.loaded, MAIN)

    def test_pinned_slot_is_loaded(self):
        self.steps()
        self.pin("fast")
        self.steps(3)
        self.assertEqual(self.swap.loaded, FAST)

    def test_refused_request_restores_the_previous_model(self):
        self.steps()
        self.ram(12)
        with self.assertRaises(urllib.error.HTTPError):       # a client asks llama-swap for the long model
            urllib.request.urlopen(f"{self.e.SWAP}/upstream/{LONG}/health")
        self.assertIsNone(self.swap.loaded)
        self.steps()
        self.assertEqual(self.swap.loaded, MAIN)


class Machine(Base):
    """Kill target selection, RAM reclaim and silent /slots, without sending any signal."""
    extra_config = """
[kill]
patterns = ['^llama-server .*main-model', '^python[0-9.]* \\S*serve/server\\.py .*--engine x( |$)']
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

    def cgroup(self, name, anon_mb):
        d = os.path.join(self.d, "cgroup", "app.slice", name)
        os.makedirs(d)
        with open(os.path.join(d, "memory.stat"), "w") as fh:
            fh.write(f"anon {anon_mb << 20}\n")
        open(os.path.join(d, "memory.reclaim"), "w").close()
        return os.path.join(d, "memory.reclaim")

    def test_reclaim_skips_models_and_needs_free_swap(self):
        idle, model = self.cgroup("idle.service", 1000), self.cgroup("llama-swap.service", 4000)
        with open(self.mem, "w") as fh:
            fh.write("MemAvailable: 8388608 kB\nSwapFree: 0 kB\n")
        self.e.free_ram(3)
        self.assertEqual(os.path.getsize(idle), 0)
        with open(self.mem, "w") as fh:
            fh.write("MemAvailable: 8388608 kB\nSwapFree: 33554432 kB\n")
        self.e.free_ram(3)
        with open(idle) as fh:
            self.assertEqual(int(fh.read()), 3 << 30)
        self.assertEqual(os.path.getsize(model), 0)

    def test_silent_slots_count_as_busy_for_ten_minutes(self):
        o = {"model": MAIN, "state": "ready", "proxy": "http://127.0.0.1:1"}
        self.assertTrue(self.e.in_flight(o))
        self.t[0] += 599
        self.assertTrue(self.e.in_flight(o))
        self.t[0] += 2
        self.assertFalse(self.e.in_flight(o))

    def test_endless_requests_are_cut_after_the_preempt_delay(self):
        self.steps()
        self.swap.busy = True
        self.lease("gpu")
        self.steps(40)                                   # 200 s: urgent, still waiting for the request
        self.assertEqual(self.swap.loaded, MAIN)
        self.steps(20)
        self.assertIsNone(self.swap.loaded)


class Compat(Base):
    extra_config = """
[aliases]
quick = "fast"
[compat.commands]
avec = "run"
epingle = "pin"
[compat.options]
"--raison" = "--reason"
[compat.json_keys]
reason = "raison"
"""

    def test_command_slot_and_option_aliases(self):
        self.assertEqual(self.e.translate_argv(["epingle", "quick", "--raison", "x"]), ["pin", "fast", "--reason", "x"])
        self.assertEqual(self.e.translate_argv(["avec", "gpu", "--raison=x"]), ["run", "gpu", "--reason=x"])
        self.assertEqual(self.e.translate_argv(["avec", "gpu", "--", "tool", "--raison"]),
                         ["run", "gpu", "--", "tool", "--raison"])

    def test_json_key_aliases(self):
        d = self.e.rename_keys(self.e.status(), self.e.section("compat")["json_keys"])
        self.assertEqual(d["raison"], d["reason"])


class Agents(Base):
    extra_config = """
[compat.python]
local_free = "available"
[[guarded_agents]]
match = "no-such-path"
comm = "nope"
name = "fake-agent"
[sessions]
process_names = ["no-such-session"]
[[borrow]]
command_regex = "generate\\\\.py .*--internal"
"""

    def test_guarded_agent_is_refused(self):
        with open("/proc/self/comm") as fh:
            comm = fh.read().strip()
        self.e.AGENTS = [(None, "no-such-process", "fake-agent")]
        self.assertEqual(self.e.local_agent(), "")
        self.assertIs(self.e.local_free, self.e.available)
        self.e.AGENTS = [(None, comm, "fake-agent")]           # recognised by process name
        self.assertEqual(self.e.local_agent(), "fake-agent")
        with self.assertRaises(SystemExit) as c:
            self.e.refuse_local_agent("egpu pin")
        self.assertEqual(c.exception.code, 4)

    def test_generation_tool_may_borrow_the_card(self):
        self.assertTrue(self.e.borrows_gpu("run", ["python3", "generate.py", "--internal"]))
        self.assertFalse(self.e.borrows_gpu("run", ["python3", "other.py"]))
        self.assertFalse(self.e.borrows_gpu("pin", ["python3", "generate.py", "--internal"]))


if __name__ == "__main__":
    unittest.main()
