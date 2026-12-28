"""Encrypted backups, real SQLite WAL snapshot, legacy input and rollback."""
import asyncio
import ast
import logging
from contextlib import aclosing
from types import SimpleNamespace
import gzip
import io
import json
import os
import sqlite3
import stat
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from kitdev.core import backup, backup_crypto as crypto, dbexport, secrets


class BackupSecurity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.key = crypto.new_key()
        self.env = patch.dict(os.environ, {crypto.KEY_NAME: self.key})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.data = self.root / "data"
        self.data.mkdir(mode=0o700)
        self.pending = self.root / "restore-pending.tar.gz"
        p = patch.multiple(backup, DATA=self.data, PENDING=self.pending)
        p.start()
        self.addCleanup(p.stop)

    def test_roundtrip_nonce_and_authentication(self):
        inp = self.root / "source"
        inp.write_bytes(b"private payload" * 1000)
        out = crypto.private_temp(directory=self.root)
        out2 = crypto.private_temp(directory=self.root)
        for file in (out, out2):
            crypto.encrypt(inp, file, crypto.TAR, max_payload=100000)
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
            self.assertNotIn(b"private payload", file.read_bytes())
            with crypto.plaintext(file, crypto.TAR, max_payload=100000) as plain:
                self.assertEqual(inp.read_bytes(), plain.read_bytes())
            self.assertFalse(plain.exists())
        self.assertNotEqual(out.read_bytes(), out2.read_bytes())
        with patch.dict(os.environ, {crypto.KEY_NAME: crypto.new_key()}):
            with self.assertRaisesRegex(crypto.CryptoError, "auth"):
                with crypto.plaintext(out, crypto.TAR, max_payload=100000):
                    self.fail("unauthenticated plaintext")
        raw = bytearray(out.read_bytes())
        raw[-1] ^= 1
        out.write_bytes(raw)
        with self.assertRaisesRegex(crypto.CryptoError, "auth"):
            with crypto.plaintext(out, crypto.TAR, max_payload=100000):
                self.fail("tampered payload")
        with self.assertRaisesRegex(crypto.CryptoError, "wrong_kind"):
            with crypto.plaintext(out2, crypto.DB, max_payload=100000):
                self.fail("wrong kind")

    def test_key_required_and_saved_privately(self):
        (self.data / "state.json").write_text("{}")
        with patch.dict(os.environ, {crypto.KEY_NAME: ""}):
            with self.assertRaisesRegex(backup.BackupError, "key_missing"):
                backup.create_backup()
            with self.assertRaisesRegex(dbexport.ExportError, "key_missing"):
                dbexport.write({"tables": {}, "settings": {}})
        env = self.root / ".env"
        env.write_text("PREFIX=.\n")
        crypto.save_key(env, self.key)
        self.assertEqual(stat.S_IMODE(env.stat().st_mode), 0o600)
        self.assertIn(self.key, env.read_text())
        self.assertNotIn(self.key, secrets.redact(self.key))
        self.assertFalse(crypto.save_key(env, crypto.new_key()))
        self.assertIn(self.key, env.read_text())

    def test_real_sqlite_wal_and_secret_exclusion(self):
        db = self.data / "kitdev.sqlite3"
        c = sqlite3.connect(db)
        self.addCleanup(c.close)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("CREATE TABLE samples (id INTEGER PRIMARY KEY, text TEXT)")
        c.execute("INSERT INTO samples VALUES(1, 'saved')")
        c.commit()
        (self.data / "state.json").write_text(json.dumps({"theme": "green", "bot_token":"fake", "session_string":"no", "nested":{"API_HASH":"no"}}))
        for name in (".env", "test.session", "private.pem", "autobackup.json"):
            (self.data / name).write_text("secret")
        (self.data / "link").symlink_to(self.root / "outside")
        (self.root / "outside").write_text("secret")
        os.link(self.root / "outside",self.data / "hardlink")
        file, count, _ = backup.create_backup()
        self.addCleanup(file.unlink, missing_ok=True)
        self.assertEqual(file.suffix, ".kitbak")
        self.assertEqual(count, 2)
        self.assertEqual(backup.inspect(file)[0], 2)
        with crypto.plaintext(file, crypto.TAR, max_payload=backup.MAX_PAYLOAD) as tar:
            with tarfile.open(tar, "r:gz") as archive:
                self.assertEqual(set(archive.getnames()), {"data/kitdev.sqlite3", "data/state.json"})
        c.close()
        (self.data / "state.json").write_text('{"old":1}')
        backup.stage_pending(file)
        with self.assertRaisesRegex(backup.BackupError, "pending"):
            backup.stage_pending(file)
        self.assertTrue(backup.apply_pending())
        self.assertEqual(json.loads((self.data / "state.json").read_text()), {"theme":"green","bot_token":"fake","nested":{}})
        with sqlite3.connect(self.data / "kitdev.sqlite3") as restored:
            self.assertEqual(restored.execute("SELECT text FROM samples").fetchone(), ("saved",))
        self.assertEqual(stat.S_IMODE(self.data.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((self.data / "state.json").stat().st_mode), 0o600)
        self.assertEqual(len(list(self.root.glob("data.old-*"))), 1)

    def legacy(self, entries):
        path = self.root / "legacy.tar.gz"
        with tarfile.open(path, "w:gz") as tar:
            for name, value in entries:
                entry = tarfile.TarInfo(name)
                entry.size = len(value)
                tar.addfile(entry, io.BytesIO(value))
        return path

    def test_legacy_rejects_unsafe_and_corrupt(self):
        for entries, code in [
            ([("data/state.json", b"{}"), ("data/../x", b"bad")], "unsafe"),
            ([("data/state.json", b"{}"), ("data/state.json", b"{}")], "unsafe"),
            ([("data/state.json", b"[]")], "bad_data"),
            ([("data/kitdev.sqlite3", b"not sqlite")], "bad_data"),
        ]:
            with self.subTest(code=code):
                with self.assertRaisesRegex(backup.BackupError, code):
                    backup.inspect(self.legacy(entries))
        legacy = self.legacy([("data/state.json", b'{"API_HASH":"secret","language":"es"}'), ("data/.env", b"secret")])
        self.assertEqual(backup.inspect(legacy)[0], 1)
        backup.stage_pending(legacy)
        self.assertTrue(backup.apply_pending())
        self.assertFalse((self.data / ".env").exists())
        self.assertEqual(json.loads((self.data / "state.json").read_text()), {"language":"es"})

    def test_legacy_does_not_restore_executable_addons_or_trust(self):
        legacy = self.legacy([
            ("data/state.json", b'{"language":"es","bot_token":"fake","addon_custom_channels":{"-1":{"auto":true}}}'),
            ("data/addons/untrusted.py", b"raise RuntimeError()"),
            ("data/other.txt", b"safe"),
        ])
        backup.stage_pending(legacy)
        self.assertTrue(backup.apply_pending())
        self.assertFalse((self.data / "addons/untrusted.py").exists())
        self.assertEqual((self.data / "other.txt").read_bytes(), b"safe")
        self.assertEqual(json.loads((self.data / "state.json").read_text()), {"language": "es"})

    def test_failed_restore_keeps_old_data(self):
        (self.data / "state.json").write_text('{"old":1}')
        file, _, _ = backup.create_backup()
        self.addCleanup(file.unlink, missing_ok=True)
        backup.stage_pending(file)
        with patch.dict(os.environ, {crypto.KEY_NAME: crypto.new_key()}):
            self.assertFalse(backup.apply_pending())
        self.assertEqual((self.data / "state.json").read_text(), '{"old":1}')
        self.assertEqual(len(list(self.root.glob("restore-pending.failed-*"))), 1)

    def test_remote_export_and_legacy_validation(self):
        data = {"kitdev_export": 1, "tables": {"gbans":[{"user_id":123,"name":"name","reason":"test","created_at":1}]}, "settings":{"api_hash":"private", "language":"es"}}
        path, rows, _ = dbexport.write(data)
        self.addCleanup(path.unlink, missing_ok=True)
        self.assertEqual(rows, 1)
        self.assertEqual(dbexport.read(path).settings, {"language":"es"})
        with patch.dict(os.environ, {crypto.KEY_NAME:crypto.new_key()}):
            with self.assertRaisesRegex(dbexport.ExportError, "auth"):
                dbexport.read(path)
        old = self.root / "legacy.json.gz"
        with gzip.open(old,"wt") as f:
            json.dump(data,f)
        self.assertEqual(dbexport.read(old).rows, 1)
        data["tables"]["gbans"] *= 2
        with self.assertRaisesRegex(dbexport.ExportError,"bad_rows"):
            dbexport.validate(data)

    def test_encrypted_backup_captions_use_actual_newlines(self):
        locales = Path(__file__).resolve().parents[1] / "kitdev/locales"
        for language in ("es", "en"):
            data = json.loads((locales / (language + ".json")).read_text())
            for caption in ("backup.caption", "backup.r_caption", "ab.caption"):
                self.assertIn("\n", data[caption])
                self.assertNotIn(r"\n", data[caption])
            caption = data["ab.caption"].format(marker="#kitdev_backup", version="0.1.0", files=7, size="127.5 KB")
            self.assertEqual(caption.splitlines()[1], "#kitdev_backup")

    def test_automatic_no_key_no_upload_and_no_legacy_downgrade(self):
        # Load only the relevant functions, without needing Telegram credentials
        # or a connection to the real service.
        source = Path(__file__).resolve().parents[1] / "kitdev/core/autobackup.py"
        names = {"send", "_fetch", "_mine"}
        nodes = [n for n in ast.parse(source.read_text()).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
        log = logging.getLogger("kitdev.test")
        client = SimpleNamespace(send_document=AsyncMock(), start=AsyncMock(), stop=AsyncMock(),
                                 get_chat=AsyncMock(), download_media=AsyncMock())
        marker = "#kitdev_backup"
        messages = [
            SimpleNamespace(document=SimpleNamespace(file_name="new.kitbak", file_size=20), from_user=SimpleNamespace(is_self=True), caption=marker),
            SimpleNamespace(document=SimpleNamespace(file_name="old.tar.gz", file_size=20), from_user=SimpleNamespace(is_self=True), caption=marker),
        ]
        async def search(*args, **kwargs):
            for message in messages:
                yield message
        client.search_messages = search
        env = dict(backup=backup, crypto=crypto, remote=lambda: False, enabled=lambda: True, log=log,
                   Client=lambda *a, **kw: client, API_ID=0, API_HASH="", LOG_CHAT_ID=0, SESSION_STRING="",
                   enums=SimpleNamespace(MessagesFilter=SimpleNamespace(DOCUMENT=1)), MARKER=marker, SCOPED_MARKER="#kitdev2_backup",
                   aclosing=aclosing, Path=Path, asyncio=asyncio)
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), "exec"), env)
        with patch.dict(os.environ, {crypto.KEY_NAME: ""}):
            self.assertEqual(asyncio.run(env["send"](client, force=True)), "key_missing")
            client.send_document.assert_not_awaited()
            with self.assertRaisesRegex(backup.BackupError, "key_missing"):
                asyncio.run(env["_fetch"](self.root / "download"))
            client.download_media.assert_not_awaited()
        # The newest file is encrypted but authentication fails. Never use the
        # older legacy file in its place.
        (self.data / "state.json").write_text("{}")
        path, _, _ = backup.create_backup()
        self.addCleanup(path.unlink, missing_ok=True)
        async def download(message, file_name):
            Path(file_name).write_bytes(path.read_bytes())
            return file_name
        client.download_media.side_effect = download
        with patch.dict(os.environ, {crypto.KEY_NAME: crypto.new_key()}):
            with self.assertRaisesRegex(backup.BackupError, "auth"):
                asyncio.run(env["_fetch"](self.root / "download"))
            self.assertEqual(client.download_media.await_count, 1)
        # Even with no newer encrypted archive, a legacy-only history must stop
        # startup without downloading or applying an unauthenticated archive.
        messages.pop(0)
        client.download_media.reset_mock()
        with self.assertRaisesRegex(backup.BackupError, "bad_data"):
            asyncio.run(env["_fetch"](self.root / "download"))
        client.download_media.assert_not_awaited()

    def test_restore_mode_new_preserves_original_key_and_blocks_populated(self):
        from dotenv import dotenv_values
        env = self.root / ".env"
        env.write_text(f"PREFIX=.\n{crypto.KEY_NAME}={self.key}\nAUTO_RESTORE=true\n")
        crypto.set_mode(env, "new")
        config = dotenv_values(env)
        self.assertEqual(config["AUTO_RESTORE"], "false")
        self.assertNotEqual(config[crypto.KEY_NAME], self.key)
        self.assertEqual(config["PREFIX"], ".")
        saved = list(self.root.glob(".env.backup-key-*"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(dotenv_values(saved[0])[crypto.KEY_NAME], self.key)
        self.assertEqual(stat.S_IMODE(saved[0].stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(env.stat().st_mode), 0o600)
        (self.data / "state.json").write_text("{}")
        before = env.read_bytes()
        with self.assertRaisesRegex(crypto.CryptoError, "data_exists"):
            crypto.set_mode(env, "new")
        with self.assertRaisesRegex(crypto.CryptoError, "data_exists"):
            crypto.set_mode(env, "restore", self.key)
        self.assertEqual(env.read_bytes(), before)
        crypto.set_mode(env, "restore")
        self.assertEqual(dotenv_values(env)["AUTO_RESTORE"], "true")
        self.assertEqual(dotenv_values(env)[crypto.KEY_NAME], config[crypto.KEY_NAME])

    def test_restore_mode_pending_and_remote_protected(self):
        env = self.root / ".env"
        env.write_text(f"{crypto.KEY_NAME}={self.key}\nDATABASE_URL=postgresql://localhost/db\n")
        with self.assertRaisesRegex(crypto.CryptoError, "data_exists"):
            crypto.set_mode(env, "new")
        env.write_text(f"{crypto.KEY_NAME}={self.key}\n")
        self.pending.write_bytes(b"pending")
        with self.assertRaisesRegex(crypto.CryptoError, "data_exists"):
            crypto.set_mode(env, "new")

    def test_scoped_backup_prune_never_touches_legacy_or_other_key(self):
        source = Path(__file__).resolve().parents[1] / "kitdev/core/autobackup.py"
        names = {"_mine", "_prune"}
        nodes = [n for n in ast.parse(source.read_text()).body
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
        scope = crypto.scope_tag()
        with patch.dict(os.environ, {crypto.KEY_NAME: crypto.new_key()}):
            other = crypto.scope_tag()
        self.assertNotEqual(scope, other)
        self.assertNotIn(self.key, scope)
        def msg(i, caption):
            return SimpleNamespace(id=i, caption=caption, document=SimpleNamespace(file_name="x.kitbak"),
                                   from_user=SimpleNamespace(is_self=True))
        history = [msg(i, f"#kitdev2_backup {scope}") for i in range(1, 8)]
        history += [msg(20, "#kitdev_backup"), msg(21, f"#kitdev2_backup {other}")]
        async def search(*args, **kwargs):
            for m in history:
                yield m
        client = SimpleNamespace(search_messages=search, delete_messages=AsyncMock())
        env = dict(crypto=crypto, MARKER="#kitdev_backup", SCOPED_MARKER="#kitdev2_backup", KEEP=5,
                   enums=SimpleNamespace(MessagesFilter=SimpleNamespace(DOCUMENT=1)), log=logging.getLogger("test"))
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), "exec"), env)
        asyncio.run(env["_prune"](client, 123))
        client.delete_messages.assert_awaited_once_with(123, [2, 1])

    def test_scoped_restore_matches_key_and_refuses_foreign_or_damaged(self):
        source = Path(__file__).resolve().parents[1] / "kitdev/core/autobackup.py"
        nodes = [n for n in ast.parse(source.read_text()).body
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in {"_mine", "_fetch"}]
        (self.data / "state.json").write_text("{}")
        archive, _, _ = backup.create_backup()
        self.addCleanup(archive.unlink, missing_ok=True)
        scope = crypto.scope_tag()
        with patch.dict(os.environ, {crypto.KEY_NAME: crypto.new_key()}):
            foreign_scope = crypto.scope_tag()
        def msg(i, caption):
            return SimpleNamespace(id=i, document=SimpleNamespace(file_name="x.kitbak", file_size=20),
                                   from_user=SimpleNamespace(is_self=True), caption=caption)
        own = msg(2, f"#kitdev2_backup {scope}")
        foreign = msg(3, f"#kitdev2_backup {foreign_scope}")
        legacy = msg(1, "#kitdev_backup")
        history = [foreign, own, legacy]
        async def search(*args, query, **kwargs):
            for m in history:
                if query in m.caption.split():
                    yield m
        async def download(message, file_name):
            Path(file_name).write_bytes(b"bad" if message is own and broken[0] else archive.read_bytes())
            return file_name
        broken = [False]
        client = SimpleNamespace(search_messages=search, download_media=AsyncMock(side_effect=download),
                                 start=AsyncMock(), stop=AsyncMock(), get_chat=AsyncMock())
        env = dict(backup=backup, crypto=crypto, log=logging.getLogger("test"), Client=lambda *a, **kw: client,
                   API_ID=0, API_HASH="", LOG_CHAT_ID=123, SESSION_STRING="", MARKER="#kitdev_backup",
                   SCOPED_MARKER="#kitdev2_backup", enums=SimpleNamespace(MessagesFilter=SimpleNamespace(DOCUMENT=1)),
                   aclosing=aclosing, Path=Path, asyncio=asyncio)
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), "exec"), env)
        target = self.root / "download"
        self.assertIs(asyncio.run(env["_fetch"](target))[1], own)
        broken[0] = True
        client.download_media.reset_mock()
        with self.assertRaisesRegex(backup.BackupError, "auth"):
            asyncio.run(env["_fetch"](target))
        client.download_media.assert_awaited_once()
        history[:] = [foreign]
        client.download_media.reset_mock()
        with self.assertRaisesRegex(backup.BackupError, "auth"):
            asyncio.run(env["_fetch"](target))
        client.download_media.assert_not_awaited()
        history[:] = [legacy]
        self.assertIs(asyncio.run(env["_fetch"](target))[1], legacy)

    def test_new_mode_skips_auto_restore(self):
        source = Path(__file__).resolve().parents[1] / "kitdev/core/autobackup.py"
        node = next(n for n in ast.parse(source.read_text()).body
                    if isinstance(n, ast.FunctionDef) and n.name == "restore_if_empty")
        fetch = AsyncMock()
        env = dict(AUTO_RESTORE=False, LOG_CHAT_ID=123, _fresh=lambda: True, remote=lambda: False,
                   log=logging.getLogger("test"), _fetch=fetch)
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), "exec"), env)
        self.assertFalse(env["restore_if_empty"]())
        fetch.assert_not_awaited()

    def test_installer_mode_is_exposed_and_cancellation_propagates(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("install-linux.sh", "install-termux.sh"):
            text = (root / name).read_text()
            self.assertIn("backup-mode) need_installed && configure_backup_key --mode", text)
            self.assertIn("configure_backup_key --install-mode || return 1", text)
            self.assertIn("configure_all || return 1", text)

    def test_remote_rollback_decision(self):
        export = dbexport.Export({"gbans":[]}, {"new": True})
        previous = dbexport.Export({"gbans":[{"user_id":1}]}, {"old": True})
        for backend, outcomes, expected in [
            ("postgres", [RuntimeError()], "unchanged"),
            ("mongo", [RuntimeError(), None], "rolled_back"),
            ("mongo", [RuntimeError(), RuntimeError()], "rollback_failed"),
        ]:
            with self.subTest(backend=backend, expected=expected), patch.object(dbexport.store, "backend") as b, patch.object(dbexport,"apply", new_callable=AsyncMock) as apply:
                b.return_value.name = backend
                apply.side_effect = outcomes
                self.assertEqual(asyncio.run(dbexport.apply_with_rollback(export, previous)), expected)
                if expected == "rolled_back":
                    self.assertEqual(apply.call_args.args[0].settings, previous.settings)


if __name__ == "__main__":
    unittest.main()
