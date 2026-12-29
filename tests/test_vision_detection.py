"""Image support read from a llama-swap config, including explicit vision flags on NInfer servers."""
import json, os, sys, tempfile, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "page"))
import live  # noqa: E402


class VisionDetection(unittest.TestCase):
    def setUp(self):
        live._vision.update(mtime=None, ids=set())

    def test_ninfer_needs_explicit_vision_flag(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "server.json"), "w") as fh:
                json.dump({"vision": {"mmproj": "x.gguf"}}, fh)
            config = os.path.join(d, "config.yaml")
            with open(config, "w") as fh:
                fh.write(f"""models:
  ninfer-vision:
    cmd: egpu launch main -- ninfer-serve model.ninfer --vision --port 8080
  ninfer-plain:
    cmd: egpu launch main -- ninfer-serve model.ninfer --port 8080
  ninfer-json:
    cmd: /bin/sh -c "cd {d} && exec ninfer-serve model.ninfer --config server.json"
  cpp:
    cmd: llama-server -m model.gguf --mmproj projector.gguf
  json:
    cmd: /bin/sh -c "cd {d} && exec python serve.py --config server.json"
""")
            self.assertEqual(live.vision_ids(config), {"ninfer-vision", "cpp", "json"})
            live.configure({"llama_swap_config": config})
            self.assertEqual(live.io_of("llama:ninfer-vision", "chat"), {"in": ["text", "image"], "out": ["text"]})
            self.assertEqual(live.io_of("llama:ninfer-plain", "chat"), {"in": ["text"], "out": ["text"]})
            self.assertEqual(live.io_of("llama:ninfer-json", "chat"), {"in": ["text"], "out": ["text"]})
        live._vision.update(mtime=None, ids=set())


if __name__ == "__main__":
    unittest.main()
