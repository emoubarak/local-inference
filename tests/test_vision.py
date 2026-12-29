"""Vision support read from llama-swap commands: NInfer's --vision switch and honest model notes."""
import json, os, sys, tempfile, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "page"))
import live  # noqa: E402


class Vision(unittest.TestCase):
    def setUp(self):
        saved = live.CFG
        self.addCleanup(lambda: (live.configure(saved), live._vision.update(mtime=None, ids=set()),
                                  live._ctx.update(mtime=None, ctx={})))
        live._vision.update(mtime=None, ids=set())
        live._ctx.update(mtime=None, ctx={})

    def write(self, directory, name, text):
        with open(os.path.join(directory, name), "w", encoding="utf-8") as fh:
            fh.write(text)
        return os.path.join(directory, name)

    def test_ninfer_vision_flag_is_detected(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        with tempfile.TemporaryDirectory() as d:
            c = self.write(d, "config.yaml", """models:
  vision:
    cmd: ninfer-serve /models/vision.ninfer --vision --vision-residency overlay --media-cache-mib 256
  residency-only:
    cmd: ninfer-serve /models/plain.ninfer --vision-residency overlay --media-cache-mib 256
""")
            live.configure({"llama_swap_config": c})
            self.assertEqual(live.vision_ids(), {"vision"})
            self.assertEqual(live.io_of("llama:vision", "chat"), {"in": ["text", "image"], "out": ["text"]})
            self.assertEqual(live.io_of("llama:residency-only", "chat"), {"in": ["text"], "out": ["text"]})

    def test_model_note_does_not_claim_images_without_vision(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        with tempfile.TemporaryDirectory() as d:
            c = self.write(d, "config.yaml", """models:
  vision:
    cmd: ninfer-serve /models/vision.ninfer --vision
  plain:
    cmd: ninfer-serve /models/plain.ninfer
""")
            live.configure({"llama_swap_config": c,
                            "model_notes": [["Vision", "Reads images"], ["Plain", "Reads images"]]})
            llama = {"models": [{"id": "vision", "name": "Vision (RTX)", "gpu": "rtx"},
                                {"id": "plain", "name": "Plain (RTX)", "gpu": "rtx"}]}
            (chat,) = live.library(llama, None, [], [])
            by_id = {m["llama"]: m for m in chat["models"]}
            self.assertEqual(by_id["vision"]["info"]["Use"], "Reads images")
            self.assertNotIn("images", by_id["plain"]["info"]["Use"].lower())
            self.assertEqual(by_id["vision"]["io"]["in"], ["text", "image"])
            self.assertEqual(by_id["plain"]["io"]["in"], ["text"])

    def test_example_config_keeps_mistral5_nano_vision(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "examples", "llama-swap.yaml")
        with open(path, encoding="utf-8") as fh:
            models = (yaml.safe_load(fh) or {}).get("models") or {}
        cmd = " ".join(str(models["mistral5-nano"]["cmd"]).split())
        words = cmd.split()
        self.assertIn("--vision", words)
        self.assertIn("--vision-residency", words)
        self.assertIn("overlay", words)
        self.assertIn("--media-cache-mib", words)
        self.assertIn("256", words)
        live.configure({"llama_swap_config": path})
        self.assertIn("mistral5-nano", live.vision_ids())
        self.assertEqual(live.io_of("llama:mistral5-nano", "chat"), {"in": ["text", "image"], "out": ["text"]})


if __name__ == "__main__":
    unittest.main()
