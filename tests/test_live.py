"""The diagram's data: who started what, in every arbiter state. No GPU and no llama-swap needed."""
import json, os, sys, tempfile, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "page"))
import live  # noqa: E402

AGENTS = {"claude": "Claude", "agy": "Antigravity"}
MAIN, FAST, LONG = "main-model", "fast-model", "long-context-model"
EGPU = {"leases": [], "pin": None, "default": "main", "rest": {},
        "slots": {"main": "Main", "fast": "Fast", "long": "Long"}, "models": {"main": MAIN, "fast": FAST, "long": LONG}}


class Base(unittest.TestCase):
    cfg = {"agents": AGENTS}

    def setUp(self):
        live.configure(self.cfg)


class Tools(Base):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        listing = os.path.join(d.name, "tools.json")
        with open(listing, "w") as fh:
            json.dump({"groups": [{"title": "Sound", "kind": "sound", "models": [
                {"id": "gen", "files": [], "proc": ["audio_cli", "--family", "stable"]},
                {"id": "cut", "files": [], "proc": ["cutout.py"]}]}]}, fh)
        live.configure({"tools": listing})

    def found(self, line):
        x = live.tool_of(line.split(), live.tools())
        return x and x[2]["id"]

    def test_recognised(self):
        self.assertEqual(self.found("/h/cpu/audio_cli --task gen --family stable"), "gen")
        self.assertEqual(self.found("/h/venv/bin/python -I /h/cut/cutout.py a.png b.png"), "cut")

    def test_commands_that_only_quote_it(self):
        self.assertIsNone(self.found("egpu run gpu --reason x -- /h/audio_cli --family stable"))
        self.assertIsNone(self.found("bash -c cutout.py"))


class Arbiter(Base):
    def who(self, model, events=None, **e):
        o, why = live.rtx_why(model, {**EGPU, **e}, events)
        return o["kind"], o.get("label"), why

    def test_default(self):
        self.assertEqual(self.who(MAIN, ["loading main (54 GB available)"], wanted="main"), ("auto", "Automatic", "default model"))

    def test_asked_by_a_client(self):
        self.assertEqual(self.who(FAST, [], wanted="fast"), ("client", "Asked by a client", ""))

    def test_giving_way(self):
        self.assertEqual(self.who(FAST, ["loading fast (54 GB available)"], wanted="main"), ("auto", "Automatic", "giving way to Main"))
        ev = ["loading long (54 GB available)"]
        self.assertEqual(self.who(LONG, ev, wanted="fast", leases=[{"id": "r", "type": "ram", "granted": True}]),
                         ("auto", "Automatic", "Fast takes over while RAM is reserved"))
        self.assertEqual(self.who(LONG, ev, wanted="fast", rest={"long": {"until": 9e9, "why": "Long resting"}}),
                         ("auto", "Automatic", "Fast takes over: Long resting"))

    def test_emptied_for_a_reservation(self):
        k, _, why = self.who(LONG, [], wanted="none", leases=[{"id": "a", "type": "gpu", "granted": False}])
        self.assertEqual((k, why), ("auto", "making room for a reservation"))

    def test_pinned_from_the_page(self):
        pin = {"slot": "long", "reason": "Local inference page"}
        self.assertEqual(self.who(LONG, wanted="long", pin=pin)[:2], ("hand", "Pinned from this page"))

    def test_undeclared_model(self):
        self.assertEqual(self.who("other", wanted=None)[:2], ("hand", "Loaded by hand"))

    def test_events_of_an_earlier_load(self):
        ev = [(100.0, "loading fast"), (200.0, "loading main")]
        self.assertEqual(live.events_of(ev, 201.0), ["loading main"])
        self.assertEqual(live.events_of(ev, 4000.0), [])
        self.assertIsNone(live.events_of(ev, 50.0))

    def test_silent_or_stopped_arbiter(self):
        self.assertEqual(live.rtx_why(LONG, {})[0]["label"], "llama-swap")
        self.assertIsNone(live.next_step({}, []))
        self.assertIsNone(live.next_step({**EGPU, "wanted": "main", "gpu": "fast", "daemon": False}, []))

    def test_pinned_by_a_session(self):
        o, why = live.rtx_why(FAST, {**EGPU, "wanted": "fast", "pin": {"slot": "fast", "session": 42}}, (), {42: ("claude", "app")})
        self.assertEqual((o["label"], why), ("Claude · app", "pinned"))

    def test_client_that_triggered_the_load(self):
        live._asked.clear()
        self.assertIsNone(live.remember_client(("m", 1), {"a": "service", "b": "hand"}, False, 1))
        self.assertIsNone(live.remember_client(("m", 1), {"a": "service"}, True, 1))
        self.assertEqual(live.remember_client(("m", 1), {"Claude · app": "claude"}, False, 1)["kind"], "claude")
        self.assertEqual(live.remember_client(("m", 1), {"a": "service"}, True, 1)["label"], "Claude · app")

    def test_next_step(self):
        self.assertIsNone(live.next_step({**EGPU, "wanted": "main", "gpu": "main"}, []))
        self.assertIsNone(live.next_step({**EGPU, "wanted": "none", "gpu": "main"}, []))
        rest = {"main": {"until": 9e9}}
        n = live.next_step({**EGPU, "wanted": "main", "gpu": "fast", "rest": rest}, [])
        self.assertEqual((n["model"], n["not_before"]), ("Main", 9e9))
        r = live.next_step({**EGPU, "wanted": "none", "gpu": None, "rest": rest}, [])
        self.assertEqual((r["model"], r["not_before"]), ("Main", 9e9))
        self.assertIsNone(live.next_step({**EGPU, "wanted": "none", "gpu": None, "rest": rest, "leases": [{"type": "gpu"}]}, []))
        self.assertIsNone(live.next_step({**EGPU, "wanted": "none", "gpu": None, "rest": {"main": {"until": 1}}}, []))


class Programs(Base):
    cfg = {"programs": [{"match": r"facecam/bridge\.py", "name": "Live face swap"}]}

    def test_names(self):
        p = live.program
        self.assertEqual(p(["/x/ComfyUI/.venv/bin/python", "/x/ComfyUI/main.py", "--port", "8188"]), "ComfyUI")
        self.assertEqual(p([".venv/bin/python", "main.py", "--output-directory", "/h/.local/share/comfyui/output"]), "ComfyUI")
        self.assertEqual(p(["python3", "/h/facecam/bridge.py"]), "Live face swap")
        self.assertEqual(p(["/x/llama-server", "-m", "/m/Foo-Q4-00001-of-00003.gguf"]), "Foo-Q4")
        self.assertEqual(p(["python3", "-I", "bench.py", "--only", "x"]), "bench.py")
        self.assertEqual(p([]), "Unknown program")

    def test_short_names_and_engines(self):
        self.assertEqual(live.short("Qwen3.8-27B abliterated (RTX): long tasks"), "Qwen3.8-27B")
        self.assertEqual(live.short("EmbeddingGemma 2 Q8_0 (iGPU, embeddings)"), "EmbeddingGemma 2")
        self.assertEqual(live.engine("X (maya-ik2, RTX)"), "maya-ik2")
        self.assertEqual(live.engine("X (RTX)", "/h/tools/llamAmpere/llama-server -m x"), "llamAmpere")
        self.assertEqual(live.engine("X (RTX)", "/h/ninfer-serve x.ninfer"), "NInfer-all")

    def test_comfyui_model(self):
        cat = {"groups": [{"title": "Video", "models": [
            {"name": "Turbo", "files": ["d/base.safetensors", "loras/t_adapter.safetensors"], "uncensored": {"name": "Alt", "files": ["d/alt.safetensors"]}},
            {"name": "Full", "files": ["d/base.safetensors"]}]}]}
        self.assertEqual(live.comfy_models({"base.safetensors"}, cat), ["Full"])
        self.assertEqual(live.comfy_models({"base.safetensors", "t_adapter.safetensors"}, cat), ["Turbo"])
        self.assertEqual(live.comfy_models({"alt.safetensors"}, cat), ["Alt"])
        self.assertEqual(live.comfy_models(set(), cat), [])

    def test_use_and_uncensored(self):
        for n, k in (("E (iGPU, embeddings)", "embed"), ("Q (iGPU, llm tool)", "small"), ("Q (iGPU)", "chat")):
            self.assertEqual(live.use_of(n)[0], k)
        self.assertTrue(live.uncensored("X abliterated (RTX)"))
        self.assertFalse(live.uncensored("X (iGPU)"))

    def test_hidden_models(self):
        live.configure({"hide_models": "decision"})
        llama = {"models": [{"id": "d", "name": "D (decisions)", "gpu": "rtx"}, {"id": "m", "name": "M (RTX)", "gpu": "rtx"}]}
        (chat,) = live.library(llama, None, [], [])
        self.assertEqual([m["name"] for m in chat["models"]], ["M"])


class Levels(Base):
    SPEC = {"groups": [{"title": "Chat", "criteria": [{"id": "q", "label": "Exam", "kind": "quality"},
                                                      {"id": "v", "label": "Speed", "kind": "speed", "unit": "tok/s"}],
                        "models": {"llama:a": {"q": [40, 40], "v": "perf:writing.prose"}, "llama:b": {"q": [20, 40], "v": 100},
                                   "llama:c": {"q": [40, 40]}},
                        "unrated": {"llama:d": "Not measured"}}]}

    def test_relative(self):
        r = live.levels(self.SPEC, {"models": {"a": {"writing": {"prose": [40, 60]}}}})
        self.assertEqual(r["llama:a"]["rows"][1]["share"], .5)
        self.assertEqual((r["llama:c"]["level"], r["llama:c"]["rows"][1]["text"]), (5, "not measured"))
        self.assertEqual((r["llama:a"]["level"], r["llama:b"]["level"]), (5, 2.5))
        self.assertIn("note", r["llama:a"]["rows"][1])
        self.assertNotIn("level", r["llama:d"])

    def test_alone_in_its_group(self):
        group = {**self.SPEC["groups"][0], "models": {"llama:a": {"q": [1, 2], "v": 3}}, "unrated": {}}
        self.assertEqual(live.levels({"groups": [group]}, {}), {})


class Clients(Base):
    def test_kept_alive_connection(self):
        line = '0 0 127.0.0.1:1 127.0.0.1:8080 users:(("%s",pid=%d,fd=9))\n\t cubic rto:201 lastsnd:%d lastrcv:%d lastack:9 x\n'
        out = line % ("a", 11, 60000, 50000) + line % ("b", 12, 4000, 90000) + line % ("c", 13, 9000, 40)
        self.assertEqual(live.active_peers(out), {12, 13})
        self.assertEqual(live.active_peers(""), set())

    def test_first_reply_awaited(self):
        line = ('0 0 127.0.0.1:1 127.0.0.1:8080 users:(("curl",pid=21,fd=9))\n\t cubic rto:201 bytes_sent:300 '
                'lastsnd:5067 lastrcv:5067 lastack:5067 x\n')
        self.assertEqual(live.active_peers(line), {21})
        self.assertEqual(live.active_peers(line.replace("bytes_sent:300", "bytes_sent:300 bytes_received:900")), set())


class Owner(Base):
    def setUp(self):
        super().setUp()
        saved = live.unit, live._read, live.ppid
        self.addCleanup(lambda: (setattr(live, "unit", saved[0]), setattr(live, "_read", saved[1]), setattr(live, "ppid", saved[2])))
        self.me = os.getpid()
        self.comm(b"claude")
        live.ppid = lambda pid: 1

    def comm(self, name):
        live._read = lambda path: name if path.endswith(f"/{self.me}/comm") else b"x"

    def test_reservation_of_a_session(self):
        live.unit = lambda pid: "egpu-1a2b3c4d.scope"
        b = {"id": "1a2b3c4d", "session": self.me, "type": "gpu"}
        self.assertEqual(live.owner(5, {self.me: ("claude", "app")}, [b]), {"kind": "claude", "label": "Claude · app"})
        self.assertEqual(live.owner(5, {self.me: ("agy", "cam")}, [b]), {"kind": "agy", "label": "Antigravity · cam"})

    def test_service_and_terminal(self):
        live.unit = lambda pid: "comfy.service"
        self.assertEqual(live.owner(5, {}, [])["kind"], "service")
        live.unit = lambda pid: "tmux-spawn-aa.scope"
        self.assertEqual(live.owner(5, {77: ("claude", "app")}, [])["label"], "Claude · app")
        self.assertEqual(live.owner(5, {77: ("claude", "app"), 78: ("claude", "web")}, [])["label"], "Claude · app or web")
        self.assertEqual(live.owner(5, {}, [])["label"], "Terminal")

    def test_lease_session_that_is_not_an_agent(self):
        live.unit = lambda pid: "comfy.service"
        self.assertNotEqual(live.lease_owner({"id": "a", "session": 1}, {}, [])["kind"], "claude")


class InputsOutputs(Base):
    def test_io(self):
        live.configure({"io": {"comfy:v": [["text", "image"], ["video"]]}})
        self.assertEqual(live.io_of("comfy:v", "video"), {"in": ["text", "image"], "out": ["video"]})
        self.assertEqual(live.io_of("llama:new", "chat"), {"in": ["text"], "out": ["text"]})
        self.assertEqual(live.io_of("x", "unknown"), {"in": [], "out": []})

    def write(self, directory, name, text):
        with open(os.path.join(directory, name), "w") as fh:
            fh.write(text)
        return os.path.join(directory, name)

    def test_vision_and_context_from_the_llama_swap_config(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "s.json", json.dumps({"vision": {"mmproj": "x.gguf"}, "args": ["--max-context", "131072"]}))
            c = self.write(d, "config.yaml", f"""models:
  json:
    cmd: /bin/sh -c "cd {d} && exec python serve.py --config s.json --port 1"
  cpp:
    cmd: llama-server -m a.gguf --mmproj b.gguf -c 65536
  plain:
    cmd: llama-server -m a.gguf
""")
            live._vision.update(mtime=None, ids=set())
            live._ctx.update(mtime=None, ctx={})
            self.assertEqual(live.vision_ids(c), {"json", "cpp"})
            self.assertEqual(live.contexts(c), {"json": 131072, "cpp": 65536})
            live._vision.update(mtime=None, ids=set())
            live._ctx.update(mtime=None, ctx={})


if __name__ == "__main__":
    unittest.main()
