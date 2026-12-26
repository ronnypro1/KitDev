"""The maintainer can change the PEM passphrase without changing signing identity."""
import stat
import contextlib
import io
import sys
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from kitdev.core.addon_signatures import sign, verify
from tools.sign_addon import change_password, main


class SigningPasswordTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "key.pem"
        self.key = Ed25519PrivateKey.generate()
        self.old = b"old-password-for-test"
        self.new = b"new-password-for-test"
        self.original = self.key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(self.old))
        self.path.write_bytes(self.original)

    def test_reencrypt_preserves_identity_and_signature(self):
        expected = self.key.public_key().public_bytes_raw()
        signed = sign(b"x=1\n", "example", "1.0.0", self.key)
        self.assertEqual(change_password(self.path, self.old, self.new), expected)
        updated = serialization.load_pem_private_key(self.path.read_bytes(), password=self.new)
        self.assertEqual(updated.public_key().public_bytes_raw(), expected)
        self.assertEqual(verify(signed, "example", expected)[1], b"x=1\n")
        with self.assertRaises(ValueError):
            serialization.load_pem_private_key(self.path.read_bytes(), password=self.old)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_wrong_password_preserves_original(self):
        with self.assertRaises(ValueError):
            change_password(self.path, b"incorrect", self.new)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_same_or_short_password_preserves_original(self):
        for rejected in (self.old, b"short"):
            with self.assertRaises(ValueError):
                change_password(self.path, self.old, rejected)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_cli_rejects_wrong_current_password_before_prompting_for_new(self):
        stderr = io.StringIO()
        with patch.object(sys, "argv", ["sign_addon", "passwd", str(self.path)]), \
                patch("tools.sign_addon.getpass", return_value="incorrect") as prompt, \
                contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit):
                main()
        self.assertEqual(prompt.call_count, 1)
        self.assertIn("Current password is incorrect", stderr.getvalue())
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_symlink_rejected(self):
        link = self.path.parent / "link.pem"
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            change_password(link, self.old, self.new)
        self.assertEqual(self.path.read_bytes(), self.original)


if __name__ == "__main__":
    unittest.main()
