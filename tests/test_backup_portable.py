"""Keyless owner-confirmed SQLite portability; no raw SQL or privileged data."""
import asyncio
import gzip
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kitdev.core import dbexport, portable_backup as portable, store


class PortableBackup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = store.SqliteBackend(self.root / "source/data/kitdev.sqlite3")
        self.dest = store.SqliteBackend(self.root / "dest/data/kitdev.sqlite3")
        for backend in (self.source, self.dest):
            backend.init_sync()
            self.addCleanup(backend.close)
        self.source.import_rows("gbans", [{"user_id": 42, "reason": "sample", "created_at": 1}])
        self.source.import_rows("sudo", [{"user_id": 99, "level": "full", "added_at": 1}])
        self.source.import_rows("whispers", [{"token": "test-whisper", "target": "test", "text": "sample", "created_at": 1}])
        self.dest.import_rows("gbans", [{"user_id": 11, "created_at": 2}])
        self.dest.import_rows("sudo", [{"user_id": 77, "level": "sudo", "added_at": 2}])
        self.dest.import_state('{"settings":{"bot_token":"test-only"}}')
        self.owner = 123

    def create(self):
        with patch.object(store, "_backend", self.source):
            path, rows, size = asyncio.run(portable.create(self.owner))
        self.addCleanup(path.unlink, missing_ok=True)
        return path, rows, size

    def test_roundtrip_without_key_preserves_privileged_data(self):
        with patch.dict("os.environ", {"BACKUP_ENCRYPTION_KEY": ""}):
            path, rows, size = self.create()
            self.assertEqual(path.suffix, portable.SUFFIX)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(rows, 1)
            with gzip.open(path, "rt") as f:
                raw = json.load(f)
            self.assertEqual(set(raw["tables"]), set(portable.TABLES))
            self.assertNotIn("settings", raw)
            self.assertNotIn("sudo", raw["tables"])
            self.assertNotIn("whispers", raw["tables"])
            self.assertNotIn("contacts", raw["tables"])
            export = portable.read(path, self.owner)
            with patch.object(store, "_backend", self.dest):
                previous = asyncio.run(portable.apply(export))
            self.assertEqual(self.dest.read_tables(["gbans"])["gbans"][0]["user_id"], 42)
            self.assertEqual(self.dest.read_tables(["sudo"])["sudo"][0]["user_id"], 77)
            self.assertIn("test-only", self.dest.read_state())
            with sqlite3.connect(previous / "kitdev.sqlite3") as conn:
                self.assertEqual(conn.execute("SELECT user_id FROM gbans").fetchone(), (11,))

    def test_wrong_owner_and_untrusted_fields_rejected(self):
        path, _, _ = self.create()
        with self.assertRaises(dbexport.ExportError):
            portable.read(path, 999)
        with gzip.open(path, "rt") as f:
            data = json.load(f)
        for field, value in (("sudo", []), ("unknown", [])):
            changed = {**data, "tables": {**data["tables"], field: value}}
            with self.assertRaises(dbexport.ExportError):
                portable._validate(changed, self.owner)
        data["tables"]["gbans"][0]["sql"] = "sample"
        with self.assertRaises(dbexport.ExportError):
            portable._validate(data, self.owner)
        self.assertEqual(self.dest.read_tables(["gbans"])["gbans"][0]["user_id"], 11)

    def test_invalid_constraints_and_atomic_rollback(self):
        path, _, _ = self.create()
        export = portable.read(path, self.owner)
        export.tables["afk"] = [{"id": 2, "since": 0}]
        with self.assertRaises(sqlite3.IntegrityError):
            portable._replace(self.dest, export)
        self.assertEqual(self.dest.read_tables(["gbans"])["gbans"][0]["user_id"], 11)

    def test_bad_archive_and_duplicate_keys_rejected(self):
        path = self.root / "invalid.kitdb"
        path.write_bytes(b"not an archive")
        with self.assertRaises(dbexport.ExportError):
            portable.read(path, self.owner)
        with gzip.open(path, "wt") as f:
            f.write('{"kitdev_portable":1,"kitdev_portable":1}')
        with self.assertRaises(dbexport.ExportError):
            portable.read(path, self.owner)


if __name__ == "__main__":
    unittest.main()
