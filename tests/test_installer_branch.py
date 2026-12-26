"""Exercise both standalone Bash installers with real isolated Git repositories."""
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], check=True,
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


class InstallerBranchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = self.root / "release-key"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(self.key)], check=True)
        self.public = " ".join(self.key.with_suffix(".pub").read_text().split()[:2])
        self.origin = self.root / "origin.git"
        self.seed = self.root / "seed"
        self.seed.mkdir()
        git(self.seed, "init", "-b", "main")
        git(self.seed, "config", "user.name", "Test")
        git(self.seed, "config", "user.email", "test@example.invalid")
        (self.seed / ".gitignore").write_text(".env\ndata/\nvenv/\n")
        (self.seed / "requirements.txt").write_text("kurigram[fast]==2.2.26\ntgcrypto\ncryptography>=44.0.0\npymongo\npg8000\n")
        (self.seed / "branch.txt").write_text("main\n")
        git(self.seed, "add", ".")
        git(self.seed, "commit", "-m", "main")
        git(self.seed, "switch", "-c", "dev")
        (self.seed / "branch.txt").write_text("dev\n")
        git(self.seed, "commit", "-am", "dev")
        self.origin.mkdir()
        git(self.origin, "init", "--bare", "-b", "main")
        git(self.seed, "remote", "add", "origin", str(self.origin))
        git(self.seed, "push", "origin", "main", "dev")
        self.sign("main")
        self.sign("dev")

    def sign(self, branch, key=None):
        commit = git(self.seed, "rev-parse", branch)
        tag = f"kitdev-release-{branch}-{commit}"
        git(self.seed, "-c", "gpg.format=ssh", "-c", f"user.signingkey={key or self.key}",
            "tag", "-s", "-m", f"Test release {branch}", tag, commit)
        git(self.seed, "push", "origin", f"refs/tags/{tag}")
        return commit

    def unsigned_next(self, branch="dev"):
        git(self.seed, "switch", branch)
        (self.seed / "branch.txt").write_text(git(self.seed, "rev-parse", "HEAD") + "\n")
        git(self.seed, "commit", "-am", "unsigned")
        git(self.seed, "push", "origin", branch)
        return git(self.seed, "rev-parse", branch)


    def clone(self, name):
        path = self.root / name
        git(self.root, "clone", "--single-branch", "--branch", "main", str(self.origin), str(path))
        (path / ".env").write_text("private-configuration\n")
        (path / "data").mkdir()
        (path / "data" / "state.json").write_text("test-state\n")
        (path / "venv" / "bin").mkdir(parents=True)
        python = path / "venv" / "bin" / "python"
        python.write_text("#!/bin/sh\nexit 0\n")
        python.chmod(0o700)
        return path

    def invoke(self, script, path, commands, mock_deps=True):
        env = dict(os.environ, KITDEV_DIR=str(path), KITDEV_REPO=str(self.origin),
                   KITDEV_TOKEN="", KITDEV_LANG="en", KITDEV_PLAIN="1", TMPDIR=str(self.root),
                   GIT_TERMINAL_PROMPT="0")
        bootstrap = '''
source <(sed '/^# ---------- arranque ----------/,$d' "$1")
confirm() { return 0; }
tmux() { return 1; }
'''
        if mock_deps:
            bootstrap += 'install_python_deps() { printf "%s\\n" "$(current_branch)" >> "$DIR/venv/deps-ran"; }\n'
        bootstrap += commands
        # Test copies use ephemeral public keys. Production has no test-mode key override.
        test_script = self.root / ("test-" + script)
        test_script.write_text(re.sub(r'^RELEASE_PUBLIC_KEY = "[^"]*"$',
                                      'RELEASE_PUBLIC_KEY = "' + self.public + '"',
                                      (ROOT / script).read_text(), flags=re.M))
        return subprocess.run(["bash", "-c", bootstrap, "_", str(test_script)],
                              env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def test_round_trip_single_branch_and_preserve_data(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(script=script):
                path = self.clone(script)
                r = self.invoke(script, path, "switch_branch dev")
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertEqual(git(path, "branch", "--show-current"), "dev")
                self.assertEqual(git(path, "rev-parse", "--abbrev-ref", "@{u}"), "origin/dev")
                self.assertEqual((path / "branch.txt").read_text(), "dev\n")
                self.assertEqual((path / ".env").read_text(), "private-configuration\n")
                self.assertEqual((path / "data/state.json").read_text(), "test-state\n")
                self.assertEqual((path / "venv/deps-ran").read_text(), "dev\n")
                r = self.invoke(script, path, "switch_branch main")
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertEqual(git(path, "branch", "--show-current"), "main")
                self.assertEqual((path / "branch.txt").read_text(), "main\n")

    def test_unsigned_branch_and_update_never_apply(self):
        self.unsigned_next()
        for script in ("install-termux.sh", "install-linux.sh"):
            path = self.clone("unsigned-" + script)
            old = git(path, "rev-parse", "HEAD")
            r = self.invoke(script, path, "switch_branch dev")
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertEqual(git(path, "rev-parse", "HEAD"), old)
            self.assertFalse((path / "venv/deps-ran").exists())
        self.unsigned_next("main")
        for script in ("install-termux.sh", "install-linux.sh"):
            # clone has received the unsigned tip; reset fixture only to preceding signed commit
            path = self.clone("update-" + script)
            git(path, "reset", "--hard", "HEAD^")
            old = git(path, "rev-parse", "HEAD")
            r = self.invoke(script, path, "update_kitdev")
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertEqual(git(path, "rev-parse", "HEAD"), old)
            self.assertFalse((path / "venv/deps-ran").exists())

    def test_signed_initial_checkout(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            path = self.root / ("fresh-" + script)
            r = self.invoke(script, path, "BRANCH=main; clone_repo")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertEqual((path / "branch.txt").read_text(), "main\n")
            self.assertEqual(git(path, "status", "--porcelain"), "")

    def test_unsigned_initial_checkout_never_materializes(self):
        self.unsigned_next("main")
        for script in ("install-termux.sh", "install-linux.sh"):
            path = self.root / ("fresh-bad-" + script)
            r = self.invoke(script, path, "BRANCH=main; clone_repo")
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertFalse((path / "branch.txt").exists())
            self.assertFalse((path / "requirements.txt").exists())

    def test_signed_update_applies_exact_commit(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            path = self.clone("valid-update-" + script)
            new = self.unsigned_next("main")
            self.sign("main")
            r = self.invoke(script, path, "confirm() { echo unexpected-confirmation; return 1; }; update_kitdev")
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertNotIn("unexpected-confirmation", r.stdout)
            self.assertEqual(git(path, "rev-parse", "HEAD"), new)
            self.assertTrue((path / "venv/deps-ran").exists())

    def test_start_recovers_exact_missing_tag_without_confirmation(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(script=script):
                path = self.clone("recover-" + script)
                head = git(path, "rev-parse", "HEAD")
                tag = f"kitdev-release-main-{head}"
                git(path, "tag", "-d", tag)
                r = self.invoke(script, path, "confirm() { return 1; }; release_current")
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertEqual(git(path, "rev-parse", tag + "^{commit}"), head)
                git(path, "remote", "set-url", "origin", str(self.root / "unavailable"))
                r = self.invoke(script, path, "confirm() { return 1; }; release_current")
                self.assertEqual(r.returncode, 0, r.stdout)

    def test_start_blocks_missing_tag_when_unavailable(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(script=script):
                path = self.clone("offline-no-tag-" + script)
                head = git(path, "rev-parse", "HEAD")
                git(path, "tag", "-d", f"kitdev-release-main-{head}")
                git(path, "remote", "set-url", "origin", str(self.root / "unavailable"))
                r = self.invoke(script, path, "release_current")
                self.assertNotEqual(r.returncode, 0, r.stdout)
                self.assertEqual(git(path, "rev-parse", "HEAD"), head)

    def test_dirty_worktree_is_never_discarded(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(script=script):
                path = self.clone("dirty-" + script)
                (path / "branch.txt").write_text("user change")
                r = self.invoke(script, path, "switch_branch dev")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("nothing was discarded", r.stdout)
                self.assertEqual(git(path, "branch", "--show-current"), "main")
                self.assertEqual((path / "branch.txt").read_text(), "user change")

    def test_protected_paths_are_not_overwritten(self):
        (self.seed / ".env").write_text("tracked conflict\n")
        git(self.seed, "add", "-f", ".env")
        git(self.seed, "commit", "-m", "bad tracked env")
        git(self.seed, "push", "origin", "dev")
        self.sign("dev")
        for script in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(script=script):
                path = self.clone("protected-" + script)
                r = self.invoke(script, path, "switch_branch dev")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("Canceled to protect your data", r.stdout)
                self.assertEqual(git(path, "branch", "--show-current"), "main")
                self.assertEqual((path / ".env").read_text(), "private-configuration\n")

    def test_failed_dependencies_not_reported_as_success(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(script=script):
                path = self.clone("deps-" + script)
                r = self.invoke(script, path, "install_python_deps() { return 1; }; switch_branch dev")
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual(git(path, "branch", "--show-current"), "dev")
                self.assertIn("dependencies are missing", r.stdout)

    def test_dependency_fallback_keeps_required_packages(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(script=script):
                path = self.clone("fallback-" + script)
                r = self.invoke(script, path, r"""
run() {
  case "${*: -1}" in
    "$DIR/requirements.txt") return 1 ;;
    *) cp "${*: -1}" "$DIR/venv/fallback.txt" ;;
  esac
}
install_python_deps
""", mock_deps=False)
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertEqual(
                    (path / "venv/fallback.txt").read_text().splitlines(),
                    ["kurigram==2.2.26", "cryptography>=44.0.0", "pymongo", "pg8000"],
                )

    def test_termux_uses_native_crypto_before_pip(self):
        path = self.clone("native-crypto")
        r = self.invoke("install-termux.sh", path, r"""
crypto_ready() {
  if [ "$1" = "$DIR/venv/bin/python" ]; then
    test -f "$DIR/venv/native-visible"
  else
    test -f "$DIR/venv/native-installed"
  fi
}
run() {
  shift
  if [ "$1" = pkg ]; then
    case "$2" in
      update) touch "$DIR/venv/pkg-updated" ;;
      upgrade)
        test -f "$DIR/venv/pkg-updated" || return 1
        touch "$DIR/venv/pkg-upgraded" ;;
      install)
        test -f "$DIR/venv/pkg-upgraded" || return 1
        [ "$*" = 'pkg install -y python-cryptography' ] || return 1
        touch "$DIR/venv/native-installed" ;;
      *) return 1 ;;
    esac
  elif [ "$2 $3 $4" = '-m venv --system-site-packages' ]; then
    test -f "$DIR/venv/native-installed" || return 1
    touch "$DIR/venv/native-visible"
  elif [ "$2 $3 $4" = '-m pip install' ]; then
    test -f "$DIR/venv/native-visible" || return 1
    touch "$DIR/venv/pip-ran"
  else
    return 1
  fi
}
install_python_deps
""", mock_deps=False)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue((path / "venv/pip-ran").exists())
        self.assertEqual((path / ".env").read_text(), "private-configuration\n")
        self.assertEqual((path / "data/state.json").read_text(), "test-state\n")

    def test_termux_invalid_crypto_blocks_pip_and_start(self):
        path = self.clone("broken-crypto")
        r = self.invoke("install-termux.sh", path, r"""
crypto_ready() { return 1; }
run() {
  shift
  if [ "$1" = pkg ]; then return 0; fi
  touch "$DIR/venv/unexpected-run"
  return 1
}
if install_python_deps; then exit 2; fi
if check_crypto_before_start; then exit 3; fi
test ! -f "$DIR/venv/unexpected-run"
""", mock_deps=False)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("cryptography >= 44 with Ed25519 is unavailable", r.stdout)

    def test_termux_declined_or_failed_upgrade_prevents_partial_install(self):
        for decline in (True, False):
            with self.subTest(decline=decline):
                path = self.clone("no-upgrade-" + str(decline))
                confirmation = "confirm() { return 1; }" if decline else ""
                r = self.invoke("install-termux.sh", path, confirmation + r"""
crypto_ready() { return 1; }
run() {
  shift
  case "$2" in
    update) return 0 ;;
    upgrade) return 1 ;;
    *) touch "$DIR/venv/unexpected-install"; return 0 ;;
  esac
}
if install_python_deps; then exit 2; fi
test ! -f "$DIR/venv/unexpected-install"
""", mock_deps=False)
                self.assertEqual(r.returncode, 0, r.stdout)

    def test_active_tmux_refuses_switch(self):
        for script in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(script=script):
                path = self.clone("running-" + script)
                r = self.invoke(script, path, "tmux() { return 0; }; switch_branch dev")
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("tmux session exists", r.stdout)
                self.assertEqual(git(path, "branch", "--show-current"), "main")


if __name__ == "__main__":
    unittest.main()
