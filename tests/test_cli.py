"""The common verbs, in an empty HOME with fake systemctl and nvidia-smi: nothing of the machine is touched."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EGPU = str(ROOT / "egpu")


class Cli(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        fake = self.home / "fake-bin"
        fake.mkdir()
        for name in ("systemctl", "nvidia-smi"):
            (fake / name).write_text("#!/bin/sh\nexit 0\n")
            (fake / name).chmod(0o755)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("EGPU_", "XDG_"))}
        self.env = dict(env, HOME=str(self.home), PATH=f"{fake}{os.pathsep}{env['PATH']}", EGPU_SWAP="http://127.0.0.1:9",
                        EGPU_RUN=str(self.home / "run"), EGPU_GPU_WAIT="0")

    def run_egpu(self, *args, **env):
        return subprocess.run([sys.executable, EGPU, *args], capture_output=True, text=True,
                              env={**self.env, **env}, timeout=60)

    def test_install_writes_units_and_keeps_your_config(self):
        self.assertEqual(self.run_egpu("install").returncode, 0)
        unit = (self.home / ".config/systemd/user/egpu.service").read_text()
        for line in ("After=llama-swap.service", "Restart=always", f'ExecStart="{EGPU}" daemon'):
            self.assertIn(line, unit)
        self.assertIn(f'ExecStart="{EGPU}" serve', (self.home / ".config/systemd/user/egpu-page.service").read_text())
        config = self.home / ".config/egpu/config.toml"
        config.write_text('default = "main"\n# mine\n')
        self.run_egpu("install")
        self.assertIn("# mine", config.read_text())

    def test_egpu_home_moves_the_config_and_status_lists_the_units(self):
        instance = str(self.home / "instance")
        self.assertEqual(self.run_egpu("config", "--path", EGPU_HOME=instance).stdout.strip(), instance + "/config.toml")
        data = json.loads(self.run_egpu("status", "--json").stdout)
        self.assertEqual(data["tool"], "egpu")
        self.assertEqual([u["unit"] for u in data["units"]], ["egpu.service", "egpu-page.service"])
        self.assertIn("leases", data)

    def test_an_ntfy_address_is_not_shown(self):
        config = self.home / ".config/egpu/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('[notify]\nurl = "https://ntfy.sh/private-topic"\n')
        self.assertNotIn("private-topic", self.run_egpu("config").stdout)
        self.assertEqual(self.run_egpu("doctor", "--json").returncode, 0)

    def test_notify_command_gets_the_message(self):
        out = self.home / "message.json"
        config = self.home / ".config/egpu/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('notify_command = ["sh", "-c", \'cat > "$1"\', "-", "%s"]\n' % out)
        code = f"""
import importlib.machinery, importlib.util
loader = importlib.machinery.SourceFileLoader("egpu", {EGPU!r})
egpu = importlib.util.module_from_spec(importlib.util.spec_from_loader("egpu", loader))
loader.exec_module(egpu)
print(egpu.notify("title", "text"))
"""
        done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual(done.stdout.strip(), "True", done.stderr)
        self.assertEqual(json.loads(out.read_text())["tool"], "egpu")


if __name__ == "__main__":
    unittest.main()
