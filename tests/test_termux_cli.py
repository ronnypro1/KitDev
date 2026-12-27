"""Test Termux CLI with signed disposable Git repositories and fake tmux."""
import fcntl
import os
from pathlib import Path
import re
import shlex
import shutil
import sys
import time
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True,
                                   stderr=subprocess.STDOUT).strip()


class TermuxCLITests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "Kit Dev's checkout"
        self.repo.mkdir()
        self.bin = self.root / "prefix" / "bin"
        self.bin.mkdir(parents=True)
        key = self.root / "key"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
        pub = " ".join(key.with_suffix(".pub").read_text().split()[:2])
        self.script = self.repo / "install-termux.sh"
        self.script.write_text(re.sub(r'^RELEASE_PUBLIC_KEY = "[^"]*"$',
                                      f'RELEASE_PUBLIC_KEY = "{pub}"',
                                      (ROOT / "install-termux.sh").read_text(), flags=re.M))
        (self.repo / "requirements.txt").write_text("cryptography>=44\n")
        (self.repo / ".gitignore").write_text(".env\nvenv/\n.kitdev-runtime.lock\n")
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "signed installer")
        self.sha = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "-c", "gpg.format=ssh", "-c", f"user.signingkey={key}",
            "tag", "-s", "-m", "test", f"kitdev-release-main-{self.sha}", self.sha)
        venv = self.repo / "venv/bin"
        venv.mkdir(parents=True)
        py = venv / "python"
        py.write_text("#!/bin/sh\nexit 0\n")
        py.chmod(0o700)
        (self.repo / ".env").write_text("PRIVATE_TEST=unchanged\n")
        self.env = dict(os.environ, KITDEV_DIR=str(self.repo), PREFIX=str(self.bin.parent),
                        PATH=f"{self.bin}:{os.environ['PATH']}", KITDEV_ANY_OS="1",
                        KITDEV_LANG="en", KITDEV_PLAIN="1", KITDEV_TOKEN="", TMPDIR=str(self.root),
                        GIT_TERMINAL_PROMPT="0")
        self.launcher = self.bin / "kitdev"
        self.tmux_log = self.root / "tmux.log"
        self.session = self.root / "session"
        self.env.update(TEST_TMUX_LOG=str(self.tmux_log), TEST_TMUX_SESSION=str(self.session))
        tmux = self.bin / "tmux"
        tmux.write_text("""#!/bin/bash
printf '%s\\n' "$*" >> "$TEST_TMUX_LOG"
case "$1" in
  has-session) [ "$2" = -t ] && { [ "$3" = '=kitdev' ] || [ "$3" = '$12' ]; } && [ -f "$TEST_TMUX_SESSION" ] ;;
  list-panes)
    [ "$2" = -s ] && [ "$3" = -t ] && [ "$4" = '=kitdev' ] && [ "$5" = -F ] || exit 3
    [ "$6" = $'#{session_id}\t#{pane_id}\t#{pane_current_path}' ] || exit 3
    if [ -n "${TEST_TMUX_UNVERIFIED:-}" ]; then
      printf '$12\t%%34\t%s\n' "$TEST_TMUX_UNVERIFIED"
      exit 0
    fi
    if [ -n "${TEST_TMUX_DELAY_ONCE:-}" ] && [ ! -f "$TEST_TMUX_DELAY_ONCE" ]; then
      : > "$TEST_TMUX_DELAY_ONCE"
      printf '$12\t%%34\t\n'
      exit 0
    fi
    while IFS= read -r path; do printf '$12\t%%34\t%s\n' "$path"; done < "$TEST_TMUX_SESSION" ;;
  send-keys)
    [ "$2" = -t ] && [ "$3" = '%34' ] && [ "$4" = C-c ] || { echo "can't find pane: $3" >&2; exit 1; } ;;
  attach) [ "$2" = -t ] && [ "$3" = '$12' ] ;;
  new-session)
    [ "$2" = -d ] && [ "$3" = -s ] && [ "$4" = kitdev ] && [ "$5" = -c ] && [ "$8" = -m ] && [ "$9" = kitdev ] || exit 3
    printf '%s\\n' "$6" > "$TEST_TMUX_SESSION" ;;
  kill-session) [ "$2" = -t ] && [ "$3" = '$12' ] && rm -f "$TEST_TMUX_SESSION" ;;
  *) exit 2 ;;
esac
""")
        tmux.chmod(0o700)

    def invoke(self, *args, launcher=False):
        command = [str(self.launcher)] if launcher else ["bash", str(self.script)]
        return subprocess.run(command + list(args), env=self.env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)

    def test_signed_launcher_bound_to_checkout_and_external(self):
        r = self.invoke("launcher")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(self.launcher.is_file())
        self.assertIn("# KITDEV_TERMUX_MANAGED_V1", self.launcher.read_text())
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.env["KITDEV_DIR"] = str(self.root / "other")
        r = self.invoke("status", launcher=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn(self.sha[:7], r.stdout)
        self.assertIn("stopped", r.stdout)
        self.assertEqual((self.repo / ".env").read_text(), "PRIVATE_TEST=unchanged\n")

    def test_foreign_launcher_and_dirty_checkout_refused(self):
        self.launcher.write_text("foreign command\n")
        r = self.invoke("launcher")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.launcher.read_text(), "foreign command\n")
        self.launcher.unlink()
        self.script.write_text(self.script.read_text() + "\n# changed\n")
        r = self.invoke("launcher")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertFalse(self.launcher.exists())

    def test_foreign_tmux_never_stopped_or_attached(self):
        self.session.write_text(str(self.root / "another") + "\n")
        for cmd in ("stop", "logs", "status"):
            r = self.invoke(cmd)
            self.assertNotEqual(r.returncode, 0, r.stdout)
        calls = self.tmux_log.read_text()
        self.assertNotIn("kill-session", calls)
        self.assertNotIn("send-keys", calls)
        self.assertNotIn("attach", calls)

    def test_owned_tmux_stop_and_logs(self):
        self.session.write_text(str(self.repo) + "\n")
        for cmd in ("status", "logs", "stop"):
            r = self.invoke(cmd)
            self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse(self.session.exists())
        calls = self.tmux_log.read_text()
        self.assertIn("send-keys -t %34 C-c", calls)
        self.assertIn("kill-session -t $12", calls)

    def test_multiple_panes_refused(self):
        self.session.write_text((str(self.repo) + "\n") * 2)
        r = self.invoke("stop")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("send-keys", self.tmux_log.read_text())
        self.assertTrue(self.session.exists())

    def test_bg_and_restart_use_direct_tmux_command(self):
        (self.repo / ".env").write_text("SESSION_STRING=" + "A" * 220 + "\n")
        r = self.invoke("bg")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.session.read_text().strip(), str(self.repo))
        r = self.invoke("restart")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.session.read_text().strip(), str(self.repo))
        self.assertEqual(self.tmux_log.read_text().count("new-session -d -s kitdev -c "), 2)

    def test_background_waits_for_new_pane_working_directory(self):
        (self.repo / ".env").write_text("SESSION_STRING=" + "A" * 220 + "\n")
        marker = self.root / "tmux-delayed-path"
        self.env["TEST_TMUX_DELAY_ONCE"] = str(marker)
        result = self.invoke("bg")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(marker.exists())
        calls = self.tmux_log.read_text().splitlines()
        self.assertGreaterEqual(sum(c.startswith("list-panes ") for c in calls), 2)
        self.assertFalse(any(c.startswith(("send-keys ", "kill-session ")) for c in calls))
        self.assertEqual(self.invoke("status").returncode, 0)

    def test_background_does_not_report_unverified_pane_as_started(self):
        (self.repo / ".env").write_text("SESSION_STRING=" + "A" * 220 + "\n")
        self.env["TEST_TMUX_UNVERIFIED"] = str(self.root / "another")
        result = self.invoke("bg")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Could not start the tmux session", result.stdout)
        calls = self.tmux_log.read_text().splitlines()
        self.assertFalse(any(c.startswith(("send-keys ", "kill-session ", "attach ")) for c in calls))

    def test_unsigned_launcher_is_refused(self):
        git(self.repo, "commit", "--allow-empty", "-m", "unsigned")
        r = self.invoke("launcher")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertFalse(self.launcher.exists())

    def test_update_refuses_active_lock_and_tmux(self):
        lock = self.repo / ".kitdev-runtime.lock"
        with lock.open("w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            r = self.invoke("update")
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("process is active", r.stdout)
        self.assertTrue(lock.exists())
        self.session.write_text(str(self.repo) + "\n")
        r = self.invoke("update")
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("Stop KitDev", r.stdout)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), self.sha)

    @unittest.skipUnless(shutil.which("tmux"), "real tmux unavailable")
    def test_real_tmux_background_restart_stop(self):
        # A unique, disposable server; no access to a user's tmux socket.
        binary = shutil.which("tmux")
        socket = self.root / "tmux.sock"
        cmd = [binary, "-S", str(socket), "-f", "/dev/null"]
        self.addCleanup(lambda: subprocess.run(cmd + ["kill-server"], capture_output=True))
        mock = self.bin / "tmux"
        mock.write_text("#!/bin/sh\nexec " + shlex.join(cmd) + ' "$@"\n')
        mock.chmod(0o700)
        py = self.repo / "venv/bin/python"
        py.write_text(f"""#!{sys.executable}
import fcntl, os, pathlib, signal, sys, time
if sys.argv[1:] != ["-m", "kitdev"]:
    sys.exit(0)
with open(".kitdev-runtime.lock", "a") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    pathlib.Path("venv/running.pid").write_text(str(os.getpid()))
    while True:
        time.sleep(0.1)
""")
        py.chmod(0o700)
        (self.repo / ".env").write_text("SESSION_STRING=" + "A" * 220 + "\n")
        ready = self.repo / "venv/running.pid"

        def wait_pid(previous=None):
            for _ in range(100):
                if ready.exists():
                    pid = ready.read_text().strip()
                    if pid and pid != previous:
                        return pid
                time.sleep(0.05)
            self.fail("Disposable tmux worker did not start")

        for action in ("bg", "status"):
            result = self.invoke(action)
            self.assertEqual(result.returncode, 0, result.stdout)
        first = wait_pid()
        result = self.invoke("restart")
        self.assertEqual(result.returncode, 0, result.stdout)
        wait_pid(first)
        result = self.invoke("stop")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotEqual(subprocess.run(cmd + ["has-session", "-t", "=kitdev"],
                                           capture_output=True).returncode, 0)
        self.assertEqual(self.invoke("status").returncode, 0)

    def test_help_and_unknown_command(self):
        r = self.invoke("help")
        self.assertEqual(r.returncode, 0, r.stdout)
        for command in ("restart", "update", "logs", "backup-key"):
            self.assertIn(command, r.stdout)
        self.assertEqual(self.invoke("nonsense").returncode, 2)


if __name__ == "__main__":
    unittest.main()
