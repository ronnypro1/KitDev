"""Real isolated Git repositories and throwaway SSH Ed25519 keys."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from kitdev.core import release_signatures as r

ROOT = Path(__file__).resolve().parents[1]

def git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], check=True,
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.strip()


class ReleaseSignatureTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-b", "main")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.invalid")
        (self.repo / "project.txt").write_text("trusted")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "Initial")
        self.sha = git(self.repo, "rev-parse", "HEAD")
        self.key = self.root / "key"
        self.other = self.root / "other"
        for key in (self.key, self.other):
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
        public = " ".join(self.key.with_suffix(".pub").read_text().split()[:2])
        self.patch = patch.object(r, "RELEASE_PUBLIC_KEY", public)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def sign(self, branch="main", key=None, commit=None):
        commit = commit or self.sha
        tag = r.tag_name(branch, commit)
        git(self.repo, "-c", "gpg.format=ssh", "-c", f"user.signingkey={key or self.key}",
            "tag", "-s", "-m", "test release", tag, commit)
        return tag

    def test_valid_signature(self):
        tag = self.sign()
        self.assertEqual(tag, r.verify_release(self.repo, "main", self.sha))

    def clone_without_tags(self):
        clone = self.root / "clone"
        git(self.root, "clone", "--no-tags", str(self.repo), str(clone))
        return clone

    def test_recover_missing_tag_then_verify_offline(self):
        tag = self.sign()
        clone = self.clone_without_tags()
        with self.assertRaises(r.ReleaseError):
            r.verify_release(clone, "main", self.sha)
        self.assertEqual(tag, r.verify_release(clone, "main", self.sha, recover_missing=True))
        # Once cached, no network or access to origin is needed.
        git(clone, "remote", "set-url", "origin", str(self.root / "unavailable"))
        self.assertEqual(tag, r.verify_release(clone, "main", self.sha, recover_missing=True))
        self.assertEqual(self.sha, git(clone, "rev-parse", "HEAD"))

    def test_recovery_rejects_remote_without_signed_tag(self):
        clone = self.clone_without_tags()
        with self.assertRaises(r.ReleaseError):
            r.verify_release(clone, "main", self.sha, recover_missing=True)
        self.assertEqual(self.sha, git(clone, "rev-parse", "HEAD"))

    def test_recovery_never_replaces_invalid_local_tag(self):
        tag = self.sign()
        clone = self.clone_without_tags()
        git(clone, "tag", tag, self.sha)
        with self.assertRaises(r.ReleaseError):
            r.verify_release(clone, "main", self.sha, recover_missing=True)
        self.assertEqual(self.sha, git(clone, "rev-parse", tag))

    def test_recovery_rejects_wrong_signer(self):
        self.sign(key=self.other)
        clone = self.clone_without_tags()
        with self.assertRaises(r.ReleaseError):
            r.verify_release(clone, "main", self.sha, recover_missing=True)

    def test_missing_unsigned_and_wrong_key(self):
        with self.assertRaises(r.ReleaseError):
            r.verify_release(self.repo, "main", self.sha)
        tag = r.tag_name("main", self.sha)
        git(self.repo, "tag", tag, self.sha)
        with self.assertRaises(r.ReleaseError):
            r.verify_release(self.repo, "main", self.sha)
        git(self.repo, "tag", "-d", tag)
        self.sign(key=self.other)
        with self.assertRaises(r.ReleaseError):
            r.verify_release(self.repo, "main", self.sha)

    def test_relabelled_dev_tag_does_not_authenticate_main(self):
        dev_tag = self.sign("dev")
        git(self.repo, "update-ref", "refs/tags/" + r.tag_name("main", self.sha),
            git(self.repo, "rev-parse", dev_tag))
        with self.assertRaises(r.ReleaseError):
            r.verify_release(self.repo, "main", self.sha)

    def test_signed_tag_cannot_authenticate_another_commit(self):
        tag = self.sign()
        (self.repo / "project.txt").write_text("changed")
        git(self.repo, "commit", "-am", "Changed")
        sha = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "update-ref", "refs/tags/" + r.tag_name("main", sha), git(self.repo, "rev-parse", tag))
        with self.assertRaises(r.ReleaseError):
            r.verify_release(self.repo, "main", sha)

    def test_embedded_verifiers_match_module(self):
        expected = (ROOT / "kitdev/core/release_signatures.py").read_text()
        for path in ("install-linux.sh", "install-termux.sh"):
            content = (ROOT / path).read_text()
            self.assertEqual(content.split("# BEGIN EMBEDDED RELEASE VERIFIER\n", 1)[1]
                             .split("# END EMBEDDED RELEASE VERIFIER\n", 1)[0], expected)

    def test_dirty_or_protected_data_blocks(self):
        r.check_clean(self.repo, self.sha)
        (self.repo / "project.txt").write_text("local changes")
        with self.assertRaises(r.ReleaseError):
            r.check_clean(self.repo, self.sha)
        (self.repo / "project.txt").write_text("trusted")
        (self.repo / ".env").write_text("fixture")
        git(self.repo, "add", ".env")
        git(self.repo, "commit", "-m", "Protected path")
        with self.assertRaises(r.ReleaseError):
            r.check_clean(self.repo, git(self.repo, "rev-parse", "HEAD"))

    def test_unconfigured_key_fails_closed(self):
        self.sign()
        with patch.object(r, "RELEASE_PUBLIC_KEY", "__KITDEV_RELEASE_PUBLIC_KEY__"):
            with self.assertRaises(r.ReleaseError):
                r.verify_release(self.repo, "main", self.sha)
