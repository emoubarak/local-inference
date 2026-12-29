"""Image support from llama-swap commands: NInfer needs its explicit --vision flag."""
import json, os, sys, tempfile, unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "page"))
import live  # noqa: E402


class VisionFlags(unittest.TestCase):
    def setUp(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML not installed")
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        live._vision.update(mtime=None, ids=set())
        self.addCleanup(lambda: live._vision.update(mtime=None, ids=set()))
        self.addCleanup(live.configure, {})

    def config(self, models):
        cfg = os.path.join(self.dir.name, "swap.yaml")
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write("models:\n")
            for mid, cmd in models.items():
                fh.write(f"  {mid}:\n    cmd: {cmd}\n")
        return cfg

    def test_ninfer_vision_flag(self):
        cfg = self.config({
            "enabled": "egpu launch fast -- /opt/ninfer-serve model.ninfer --vision "
                       "--vision-residency overlay --media-cache-mib 256 --port 1",
            "disabled": "egpu launch fast -- /opt/ninfer-serve model.ninfer --port 1",
        })
        self.assertEqual(live.vision_ids(cfg), {"enabled"})

    def test_ninfer_config_vision_is_not_enough_without_flag(self):
        model_cfg = os.path.join(self.dir.name, "model.json")
        with open(model_cfg, "w", encoding="utf-8") as fh:
            json.dump({"vision": {"mmproj": "projector.gguf"}}, fh)
        cfg = self.config({
            "off": f"ninfer-serve model.ninfer --config {model_cfg} --port 1",
        })
        self.assertEqual(live.vision_ids(cfg), set())

    def test_io_of_follows_ninfer_vision_flag(self):
        cfg = self.config({
            "needs": "ninfer-serve --model m.ninfer --vision",
            "plain": "ninfer-serve --model m.ninfer --vision-residency overlay",
        })
        live.configure({"llama_swap_config": cfg})
        self.assertEqual(live.io_of("llama:needs", "chat")["in"], ["text", "image"])
        self.assertEqual(live.io_of("llama:plain", "chat")["in"], ["text"])

    def test_other_servers_keep_existing_detection(self):
        cfg = self.config({
            "cpp": "llama-server -m a.gguf --mmproj b.gguf",
            "plain": "llama-server -m a.gguf",
        })
        self.assertEqual(live.vision_ids(cfg), {"cpp"})


if __name__ == "__main__":
    unittest.main()
