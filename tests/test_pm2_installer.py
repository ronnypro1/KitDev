"""Linux integration tests with real signed Git commits and a fake PM2 CLI."""
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from kitdev.core import runtime_lock

ROOT = Path(__file__).resolve().parents[1]


def git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], check=True,
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


FAKE_PM2 = '''#!/usr/bin/env python3
import json, os, pathlib, sys
root = pathlib.Path(os.environ["PM2_HOME"])
state = root / "state.json"
calls = root / "calls.jsonl"
assert all(k not in os.environ for k in ("KITDEV_TOKEN", "SESSION_STRING", "API_HASH", "BOT_TOKEN"))
args = sys.argv[1:]
with calls.open("a") as f:
    f.write(json.dumps(args) + "\\n")
items = json.loads(state.read_text()) if state.exists() else []
action = args[0]
if action == "jlist":
    print(json.dumps(items))
elif action == "start":
    app = json.loads(pathlib.Path(args[1]).read_text())["apps"][0]
    items.append({"name": app["name"], "pm_id": 7, "pm2_env": {
        "pm_exec_path": app["script"], "pm_cwd": app["cwd"], "args": app["args"],
        "status": "online",
    }})
    state.write_text(json.dumps(items))
elif action in ("restart", "stop"):
    assert args[1] == "7"
    items[0]["pm2_env"]["status"] = "online" if action == "restart" else "stopped"
    state.write_text(json.dumps(items))
elif action in ("logs", "save", "startup"):
    pass
else:
    raise SystemExit(1)
'''


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux installer")
class PM2InstallerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="kp2-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.pm_home = self.home / ".pm2"
        self.pm_home.mkdir()
        # Fake CLI only needs a socket inode. This also runs in isolated CI
        # environments that disallow network/Unix socket construction.
        os.mknod(self.pm_home / "rpc.sock", stat.S_IFSOCK | 0o600)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for name, content in (("pm2", FAKE_PM2), ("node", "#!/bin/sh\nexit 0\n"),
                              ("tmux", "#!/bin/sh\nexit 1\n")):
            p = self.bin / name
            p.write_text(content)
            p.chmod(0o700)
        self.repo = self.root / "KitDev with spaces"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.invalid")
        self.key = self.root / "key"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.key)], check=True)
        public = " ".join(self.key.with_suffix(".pub").read_text().split()[:2])
        self.script = self.repo / "install-linux.sh"
        self.script.write_text(re.sub(r'^RELEASE_PUBLIC_KEY = "[^"]+"$', 'RELEASE_PUBLIC_KEY = "' + public + '"',
                                      (ROOT / "install-linux.sh").read_text(), flags=re.M))
        (self.repo / ".gitignore").write_text(".env\ndata/\nvenv/\n/.kitdev-runtime.lock\n")
        (self.repo / "content").write_text("official\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "signed fixture")
        head = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "-c", "gpg.format=ssh", "-c", f"user.signingkey={self.key}",
            "tag", "-s", "-m", "fixture", f"kitdev-release-main-{head}", head)
        (self.repo / ".env").write_text("SESSION_STRING=" + "a" * 280 + "\n")
        (self.repo / "data").mkdir()
        (self.repo / "venv/bin").mkdir(parents=True)
        python = self.repo / "venv/bin/python"
        python.write_text('#!/bin/sh\n[ "$1 $2" = "-m kitdev" ] || exit 1\nprintf "%s\\n" "$KITDEV_PM2_LAUNCHER" > data/worker.called\n')
        python.chmod(0o700)
        self.env = dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / ".config"),
                        KITDEV_DIR=str(self.repo), KITDEV_LANG="en", KITDEV_PLAIN="1",
                        TMPDIR=str(self.root), PM2_HOME=str(self.pm_home),
                        PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
                        KITDEV_TOKEN="private-pat-test", SESSION_STRING="secret-session-test",
                        API_HASH="secret-api-test", BOT_TOKEN="secret-bot-test")

    def cli(self, *args):
        return subprocess.run(["bash", str(self.script), *args], cwd=self.repo, env=self.env,
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)

    def calls(self):
        path = self.pm_home / "calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def config(self):
        path = next((self.home / ".config/kitdev/pm2").glob("*/ecosystem.json"))
        return path, json.loads(path.read_text())["apps"][0]

    def worker(self, launcher):
        return subprocess.run(["bash", launcher, "pm2-run", str(self.repo)], cwd=self.repo,
                              env=self.env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)

    def test_start_stop_restart_and_external_launcher(self):
        result = self.cli("pm2", "start")
        self.assertEqual(result.returncode, 0, result.stdout)
        config, app = self.config()
        self.assertEqual(app["instances"], 1)
        self.assertFalse(app["watch"])
        self.assertEqual(app["stop_exit_codes"], [75, 78])
        self.assertEqual(app["max_restarts"], 5)
        self.assertFalse(Path(app["script"]).is_relative_to(self.repo))
        self.assertEqual(app["args"], ["pm2-run", str(self.repo)])
        self.assertEqual(Path(app["script"]).read_bytes(), self.script.read_bytes())
        self.assertEqual(config.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.worker(app["script"]).returncode, 0)
        self.assertEqual((self.repo / "data/worker.called").read_text().strip(), app["script"])
        self.assertEqual(self.cli("pm2", "start").returncode, 0)
        self.assertEqual(sum(c[0] == "start" for c in self.calls()), 1)
        result = self.cli("pm2", "restart")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn(["restart", "7"], self.calls())
        self.assertIn("online", self.cli("pm2", "status").stdout)
        self.assertEqual(self.cli("pm2", "logs").returncode, 0)
        self.assertEqual(self.cli("pm2", "stop").returncode, 0)
        self.assertIn(["stop", "7"], self.calls())
        self.assertIn("stopped", self.cli("pm2", "status").stdout)

    def test_invalid_signature_blocks_worker_and_restart(self):
        self.assertEqual(self.cli("pm2", "start").returncode, 0)
        _, app = self.config()
        (self.repo / "content").write_text("local tampering")
        result = self.worker(app["script"])
        self.assertEqual(result.returncode, 78, result.stdout)
        self.assertFalse((self.repo / "data/worker.called").exists())
        result = self.cli("pm2", "restart")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(["restart", "7"], self.calls())

    def test_unsigned_commit_blocks_worker(self):
        self.assertEqual(self.cli("pm2", "start").returncode, 0)
        _, app = self.config()
        (self.repo / "content").write_text("unsigned change")
        git(self.repo, "commit", "-am", "unsigned")
        result = self.worker(app["script"])
        self.assertEqual(result.returncode, 78, result.stdout)
        self.assertFalse((self.repo / "data/worker.called").exists())

    def test_running_instance_prevents_second_start_and_worker_exit_is_permanent(self):
        with runtime_lock.instance_lock(self.repo):
            result = self.cli("pm2", "start")
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertNotIn("start", [c[0] for c in self.calls()])
        self.assertEqual(self.cli("pm2", "start").returncode, 0)
        _, app = self.config()
        with runtime_lock.instance_lock(self.repo):
            result = self.worker(app["script"])
            self.assertEqual(result.returncode, 75, result.stdout)
            self.assertFalse((self.repo / "data/worker.called").exists())

    def test_foreign_or_duplicate_pm2_processes_are_not_modified(self):
        state = self.pm_home / "state.json"
        for status in ("online", "stopped"):
            state.write_text(json.dumps([{"name": "kitdev", "pm_id": 7,
                                         "pm2_env": {"pm_exec_path": "/other/worker", "pm_cwd": str(self.repo),
                                                     "status": status}}]))
            for action in ("start", "restart", "stop"):
                result = self.cli("pm2", action)
                self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertTrue(all(c == ["jlist"] for c in self.calls()))

    def test_pm2_active_blocks_start_switch_and_update(self):
        self.assertEqual(self.cli("pm2", "start").returncode, 0)
        for args in (("start",), ("branch", "dev"), ("update",)):
            result = self.cli(*args)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("supervised by PM2", result.stdout)


@unittest.skipUnless(os.name == "posix", "POSIX advisory lock")
class RuntimeLockTests(unittest.TestCase):
    def test_lock_exclusion_and_reacquire(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            with runtime_lock.instance_lock(root):
                with self.assertRaises(runtime_lock.RuntimeLockError):
                    with runtime_lock.instance_lock(root):
                        pass
            with runtime_lock.instance_lock(root):
                self.assertTrue((root / runtime_lock.LOCK_NAME).exists())

    def test_restart_uses_verified_supervisor(self):
        with tempfile.TemporaryDirectory() as tmp:
            launcher = Path(tmp) / "launch.sh"
            launcher.touch()
            with patch.dict(os.environ, {"KITDEV_PM2_LAUNCHER": str(launcher)}), patch.object(os, "execv") as execute:
                runtime_lock.restart_image()
                execute.assert_called_once_with(str(launcher), [str(launcher), "pm2-run", str(runtime_lock.ROOT)])


if __name__ == "__main__":
    unittest.main()
