"""Portable SQLite recovery with different installation keys."""
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kitdev.core import backup, backup_crypto as crypto, backup_recovery as recovery


class PortableRecovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = self.root / "data"
        self.data.mkdir()
        self.pending = self.root / "restore-pending.tar.gz"
        self.cached = self.root / ".kitdev-recovery.kitbak"
        for obj, attrs in ((backup, {"DATA": self.data, "PENDING": self.pending}),
                           (recovery, {"RECOVERY": self.cached})):
            p = patch.multiple(obj, **attrs)
            p.start()
            self.addCleanup(p.stop)
        from kitdev import config  # load configuration before overriding the test key
        self.old_key, self.new_key = crypto.new_key(), crypto.new_key()
        p = patch.dict(os.environ, {crypto.KEY_NAME: self.old_key})
        p.start()
        self.addCleanup(p.stop)
        with sqlite3.connect(self.data / "kitdev.sqlite3") as conn:
            conn.execute("CREATE TABLE sample (value TEXT)")
            conn.execute("INSERT INTO sample VALUES ('original')")
        self.source, _, _ = backup.create_backup()
        self.addCleanup(self.source.unlink, missing_ok=True)
        os.environ[crypto.KEY_NAME] = self.new_key
        with sqlite3.connect(self.data / "kitdev.sqlite3") as conn:
            conn.execute("UPDATE sample SET value='destination'")

    def value(self):
        with sqlite3.connect(self.data / "kitdev.sqlite3") as conn:
            return conn.execute("SELECT value FROM sample").fetchone()[0]

    def test_recover_with_original_key_keeps_destination_key(self):
        with self.assertRaisesRegex(backup.BackupError, "auth"):
            backup.inspect(self.source)
        recovery.remember(self.source)
        self.assertEqual(self.cached.read_bytes(), self.source.read_bytes())
        self.assertEqual(self.cached.stat().st_mode & 0o777, 0o600)
        self.assertTrue(recovery.stage(self.cached, self.old_key, lambda *_: True))
        self.assertEqual(self.value(), "destination")
        self.assertEqual(os.environ[crypto.KEY_NAME], self.new_key)
        self.assertEqual(backup.inspect(self.pending)[0], 1)
        self.assertTrue(backup.apply_pending())
        self.assertEqual(self.value(), "original")
        previous = next(self.root.glob("data.old-*")) / "kitdev.sqlite3"
        with sqlite3.connect(previous) as conn:
            self.assertEqual(conn.execute("SELECT value FROM sample").fetchone()[0], "destination")
        self.assertEqual(os.environ[crypto.KEY_NAME], self.new_key)

    def test_wrong_key_damaged_file_or_cancel_never_stage(self):
        with self.assertRaisesRegex(crypto.CryptoError, "auth"):
            recovery.stage(self.source, self.new_key, lambda *_: True)
        recovery.remember(self.source)
        damaged = bytearray(self.cached.read_bytes())
        damaged[-1] ^= 1
        self.cached.write_bytes(damaged)
        with self.assertRaisesRegex(crypto.CryptoError, "auth"):
            recovery.stage(self.cached, self.old_key, lambda *_: True)
        self.assertFalse(recovery.stage(self.source, self.old_key, lambda *_: False))
        self.assertFalse(self.pending.exists())
        self.assertEqual(self.value(), "destination")

    def test_existing_pending_not_replaced_and_legacy_rejected(self):
        self.pending.write_bytes(b"previous")
        with self.assertRaisesRegex(backup.BackupError, "pending"):
            recovery.stage(self.source, self.old_key, lambda *_: True)
        self.assertEqual(self.pending.read_bytes(), b"previous")
        self.pending.unlink()
        self.cached.write_bytes(b"not encrypted")
        with self.assertRaisesRegex(backup.BackupError, "format"):
            recovery.stage(self.cached, self.old_key, lambda *_: True)
        self.assertFalse(self.pending.exists())


if __name__ == "__main__":
    unittest.main()
