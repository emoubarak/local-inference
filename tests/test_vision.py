"""Image support read from the llama-swap config, including NInfer's --vision flag."""
import os, sys, tempfile, unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "page"))
import live  # noqa: E402


class Vision(unittest.TestCase):
    def reset(self):
        live._vision.update(mtime=None, ids=set())

    def test_ninfer_vision_flag(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        with tempfile.TemporaryDirectory() as d:
            config = os.path.join(d, "config.yaml")
            with open(config, "w", encoding="utf-8") as fh:
                fh.write("""models:
  ninfer-vision:
    cmd: >-
      /path/to/egpu launch main --
      /path/to/ninfer-serve --model /models/chat.ninfer --port ${PORT}
      --vision --vision-residency overlay --media-cache-mib 256
  ninfer-plain:
    cmd: >-
      /path/to/ninfer-serve --model /models/chat.ninfer --port ${PORT}
  ninfer-residency-only:
    cmd: >-
      /path/to/ninfer-serve --model /models/chat.ninfer --port ${PORT}
      --vision-residency overlay
  cpp-vision:
    cmd: llama-server -m a.gguf --mmproj b.gguf
""")
            self.reset()
            live.configure({"llama_swap_config": config})
            try:
                self.assertEqual(live.vision_ids(config), {"ninfer-vision", "cpp-vision"})
                self.assertEqual(live.io_of("llama:ninfer-vision", "chat"), {"in": ["text", "image"], "out": ["text"]})
                self.assertEqual(live.io_of("llama:ninfer-plain", "chat"), {"in": ["text"], "out": ["text"]})
            finally:
                self.reset()

    def test_example_config_keeps_ninfer_vision_on(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        example = os.path.join(ROOT, "examples", "llama-swap.yaml")
        with open(example, encoding="utf-8") as fh:
            models = yaml.safe_load(fh)["models"]
        vision = {mid: m for mid, m in models.items() if "ninfer-serve" in str((m or {}).get("cmd", ""))}
        self.assertTrue(vision, "the example llama-swap config needs an NInfer vision model")
        for mid, m in vision.items():
            cmd = " ".join(str(m.get("cmd", "")).split())
            self.assertIn("--vision", cmd.split())
            self.assertIn("--vision-residency overlay", cmd)
            self.assertIn("--media-cache-mib 256", cmd)
            caps = (m.get("capabilities") or {}).get("in") or []
            self.assertIn("image", caps, mid)
        self.reset()
        live.configure({"llama_swap_config": example})
        try:
            self.assertTrue(set(vision) <= live.vision_ids(example))
            for mid in vision:
                self.assertEqual(live.io_of("llama:" + mid, "chat"), {"in": ["text", "image"], "out": ["text"]})
        finally:
            self.reset()


if __name__ == "__main__":
    unittest.main()
