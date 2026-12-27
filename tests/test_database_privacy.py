"""Regression tests for the local/remote data privacy boundary."""
import ast
import asyncio
import contextlib
import io
import json
import os
from pathlib import Path
import sqlite3
import ssl
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from kitdev.core import release_signatures, secrets, state, store
from kitdev.core.private_storage import StoragePrivacyError, protect_sqlite
from kitdev import migrate

ROOT = Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def temp_cwd():
    old = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            yield Path(tmp)
        finally:
            os.chdir(old)


@unittest.skipUnless(os.name == "posix", "POSIX file permission semantics")
class LocalPrivacyTests(unittest.TestCase):
    def test_sqlite_and_companions_private_even_with_open_umask(self):
        with temp_cwd(), patch.object(state, "_remote", None):
            old = os.umask(0)
            try:
                data = Path("data")
                data.mkdir(mode=0o777)
                b = store.SqliteBackend()
                b.init_sync()
                b.conn.execute("INSERT INTO gbans VALUES (1, 'name', 'reason', 123)")
                b.conn.commit()
                self.assertEqual(data.stat().st_mode & 0o777, 0o700)
                for suffix in ("", "-wal", "-shm"):
                    self.assertEqual(Path(str(b.path) + suffix).stat().st_mode & 0o777, 0o600)
                state.save({"secret": "private"})
                state.save({"secret": "new"})
                for filename in ("state.json", "state.json.bak"):
                    self.assertEqual((data / filename).stat().st_mode & 0o777, 0o600)
                b.close()
            finally:
                os.umask(old)

    def test_existing_db_and_auxiliary_files_are_tightened(self):
        with temp_cwd():
            path = Path("data/kitdev.sqlite3")
            path.parent.mkdir()
            for suffix in ("", "-wal", "-shm", "-journal"):
                target = Path(str(path) + suffix)
                target.touch()
                target.chmod(0o644)
            protect_sqlite(path)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            for suffix in ("", "-wal", "-shm", "-journal"):
                self.assertEqual(Path(str(path) + suffix).stat().st_mode & 0o777, 0o600)

    def test_alternate_parent_permissions_unchanged(self):
        with temp_cwd():
            parent = Path("exports")
            parent.mkdir(mode=0o755)
            parent.chmod(0o755)
            protect_sqlite(parent / "test.db", create=True)
            self.assertEqual(parent.stat().st_mode & 0o777, 0o755)

    def test_symlink_and_hardlink_not_followed(self):
        with temp_cwd():
            target = Path("outside.txt")
            target.write_text("untouched")
            target.chmod(0o644)
            path = Path("data/kitdev.sqlite3")
            path.parent.mkdir()
            path.symlink_to(target.absolute())
            with self.assertRaises(StoragePrivacyError):
                protect_sqlite(path, create=True)
            self.assertEqual(target.stat().st_mode & 0o777, 0o644)
            path.unlink()
            os.link(target, path)
            with self.assertRaises(StoragePrivacyError):
                protect_sqlite(path, create=True)
            self.assertEqual(target.read_text(), "untouched")

    def test_state_symlink_not_overwritten(self):
        with temp_cwd(), patch.object(state, "_remote", None):
            state.STATE_FILE.parent.mkdir()
            outside = Path("outside")
            outside.write_text("{}")
            state.STATE_FILE.symlink_to(outside.absolute())
            with self.assertRaises(StoragePrivacyError):
                state.save({"private": True})
            self.assertEqual(outside.read_text(), "{}")

    def test_migration_uses_unique_private_state_temp(self):
        with temp_cwd():
            b = store.SqliteBackend()
            b.init_sync()
            fixed = Path("data/state.json.tmp")
            target = Path("outside")
            target.write_text("unchanged")
            fixed.symlink_to(target.absolute())
            b.import_state('{"safe": 1}')
            self.assertEqual(target.read_text(), "unchanged")
            self.assertEqual(json.loads(b.read_state()), {"safe": 1})
            self.assertEqual(b.state_path().stat().st_mode & 0o777, 0o600)
            b.close()


class RemotePrivacyTests(unittest.TestCase):
    def test_remote_postgres_tls_default(self):
        ctx = store.parse_postgres_url("postgresql://user:secret@db.example.test/database")["ssl_context"]
        self.assertIsInstance(ctx, ssl.SSLContext)
        self.assertTrue(ctx.check_hostname)
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)

    def test_local_postgres_unchanged_and_explicit_legacy_warns(self):
        self.assertIsNone(store.parse_postgres_url("postgresql://localhost/db")["ssl_context"])
        self.assertIsNone(store.parse_postgres_url("postgresql://[::1]/db")["ssl_context"])
        with self.assertLogs("kitdev", "WARNING") as log:
            self.assertIs(store.parse_postgres_url("postgresql://user:secret@example.test/db?sslmode=require")["ssl_context"], True)
        self.assertNotIn("secret", str(log.output))

    def test_mongo_defaults_and_explicit_insecure_warns(self):
        self.assertEqual(store.mongo_tls_options("mongodb://localhost:27017/db"), {})
        self.assertEqual(store.mongo_tls_options("mongodb://[::1]:27017/db"), {})
        self.assertEqual(store.mongo_tls_options("mongodb://user:secret@localhost,db.example.test/db"), {"tls": True})
        self.assertEqual(store.mongo_tls_options("mongodb+srv://user:secret@db.example.test/db"), {"tls": True})
        with self.assertLogs("kitdev", "WARNING") as log:
            self.assertEqual(store.mongo_tls_options("mongodb://user:secret@db.example.test/db?tls=false"), {})
        self.assertNotIn("secret", str(log.output))

    def test_driver_error_details_hidden(self):
        async def run():
            b = SimpleNamespace(find=AsyncMock(side_effect=sqlite3.IntegrityError("private row text")))
            with patch.object(store, "_backend", b):
                with self.assertRaises(store.DatabaseOperationError) as error:
                    await store.find("contacts")
            self.assertNotIn("private row text", str(error.exception))
            self.assertTrue(error.exception.__suppress_context__)
        asyncio.run(run())

    def test_corrupt_remote_settings_are_not_silently_overwritten(self):
        collection = Mock()
        for invalid in ("bad json", "[]", None):
            collection.find_one.return_value = {"json": invalid}
            with self.assertRaises(ValueError):
                state._Remote(collection)
            collection.replace_one.assert_not_called()

    def test_remote_constructor_does_not_print_credentials(self):
        with patch.object(store, "MongoBackend", side_effect=ValueError("user:password")):
            with self.assertRaises(SystemExit) as error:
                store.open_remote("mongodb://user:password@db.test/db")
        self.assertNotIn("password", str(error.exception))


class MigrationTests(unittest.TestCase):
    def test_dry_run_does_not_create_existing_sqlite_tables(self):
        with temp_cwd():
            path = Path("existing.db")
            with sqlite3.connect(path) as conn:
                conn.execute("CREATE TABLE example (id INTEGER)")
            backend, _ = migrate.open_destination(str(path), path, True)
            self.assertEqual(migrate.migrate(backend, {"gbans": []}, None, dry_run=True, out=lambda _: None), 0)
            with sqlite3.connect(path) as conn:
                names = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            self.assertEqual(names, [("example",)])

    def test_migrate_checks_settings_readback(self):
        b = Mock()
        b.counts.return_value = {}
        b.read_tables.return_value = {}
        b.read_state.return_value = '{"changed": true}'
        self.assertEqual(migrate.migrate(b, {}, {"original": True}, out=lambda _: None), 1)

    def test_env_migration_escapes_quotes_and_rejects_newlines(self):
        import re
        from dotenv import dotenv_values
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("PREFIX=.\nDATABASE_URL=old\nMONGO_URI=old\n")
            env = ast_module("kitdev/core/dbmigrate.py", {"set_database_url"},
                             dict(env_file=lambda: str(path), Path=Path, re=re, os=os, tempfile=tempfile))
            uri = "postgresql://user:quote'back\\slash@db.test/db"
            self.assertTrue(env["set_database_url"](uri))
            self.assertEqual(dotenv_values(path)["DATABASE_URL"], uri)
            self.assertEqual(dotenv_values(path)["MONGO_URI"], "")
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                env["set_database_url"]("postgresql://db.test/db\nBOT_TOKEN=wrong")
            self.assertEqual(before, path.read_bytes())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_remote_db_suffix_is_not_a_file(self):
        self.assertFalse(migrate.is_sqlite_spec("postgresql://user:secret@db.test/prod.db"))


class GitPrivacyTests(unittest.TestCase):
    def test_token_only_in_fetch_http_scope(self):
        token = "github_pat_" + "a" * 30
        with patch.dict(os.environ, {"KITDEV_GIT_TOKEN": token}, clear=True):
            normal = release_signatures.git_environment()
            fetch = release_signatures.git_environment(fetch=True)
            self.assertNotIn("KITDEV_GIT_TOKEN", normal)
            self.assertNotIn("KITDEV_GIT_TOKEN", fetch)
            self.assertNotIn("GIT_CONFIG_COUNT", normal)
            with tempfile.TemporaryDirectory() as tmp:
                def get(url):
                    return subprocess.run(["git", "config", "--get-urlmatch", "http.extraHeader", url],
                                          cwd=tmp, env={**fetch, "PATH": os.defpath}, capture_output=True, text=True)
                self.assertIn("Authorization: Basic ", get("https://github.com/ronnypro1/KitDev.git").stdout)
                for url in ("https://example.test/ronnypro1/KitDev.git", "https://github.com/other/repo.git",
                            "https://github.com/ronnypro1/KitDev.git.evil"):
                    self.assertNotIn("Authorization", get(url).stdout)
            self.assertNotIn(token, secrets.redact(token))
        self.assertEqual(fetch["GIT_CONFIG_VALUE_2"], "false")


def ast_module(filename, names, env):
    """Load only the functions under test, without importing Telegram or connecting."""
    tree = ast.parse((ROOT / filename).read_text())
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec"), env)
    return env


class GbanTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_participant_retry_and_keep_list(self):
        class RPCError(Exception):
            pass
        class Invalid(RPCError):
            ID = "PARTICIPANT_ID_INVALID"
        class PeerIdInvalid(RPCError):
            pass
        class Admin(RPCError):
            pass
        class NoPerm(RPCError):
            pass
        async def retry(method, *args):
            return await method(*args)
        log = Mock()
        env = ast_module("kitdev/core/gban.py", {"_participant_unavailable", "ban_in"},
                         dict(asyncio=asyncio, RPCError=RPCError, PeerIdInvalid=PeerIdInvalid, UserAdminInvalid=Admin, UserCreator=Admin,
                              ChatAdminRequired=NoPerm, RightForbidden=NoPerm, retry_flood=retry, log=log))
        client = SimpleNamespace(ban_chat_member=AsyncMock(side_effect=[Invalid(), Invalid()]), get_users=AsyncMock())
        self.assertEqual(await env["ban_in"](client, 1, 2), "unavailable")
        self.assertEqual(client.ban_chat_member.await_count, 2)
        client.get_users.assert_awaited_once_with(2)
        log.warning.assert_not_called()
        client.ban_chat_member = AsyncMock(side_effect=[Invalid(), None])
        self.assertEqual(await env["ban_in"](client, 1, 2), "ok")
        client.ban_chat_member = AsyncMock(side_effect=NoPerm())
        self.assertEqual(await env["ban_in"](client, 1, 2), "noperm")


class ContactPrivacyTests(unittest.IsolatedAsyncioTestCase):
    def env(self, profile):
        from datetime import date, datetime
        from enum import Enum
        fake_store = SimpleNamespace(first=AsyncMock(return_value=None), put=AsyncMock())
        log = Mock()
        env = dict(CONTACTS_PROFILE=profile, BASIC_FIELDS=("first_name", "last_name", "username", "is_bot"),
                   FULL_FIELDS=("first_name", "last_name", "username", "is_bot", "language_code",
                                "is_premium", "dc_id", "phone_number", "bio", "birthday"),
                   store=fake_store, _lock=asyncio.Lock(), log=log, json=json,
                   time=SimpleNamespace(time=lambda: 100), _tasks=set(), _needs_full=AsyncMock(return_value=False),
                   Enum=Enum, date=date, datetime=datetime, Object=SimpleNamespace, MAX_DEPTH=6, SKIP=set())
        return ast_module("kitdev/core/contacts.py", {"_plain", "snapshot", "_birthday", "record", "capture"}, env)

    async def test_basic_contact_no_phone_bio_or_full_request(self):
        env = self.env("basic")
        user = SimpleNamespace(id=42, first_name="Name", phone_number="private", bio="private bio",
                               raw="message body", username="username")
        await env["capture"](None, user, "pm")
        row = env["store"].put.await_args.args[1]
        self.assertEqual(row["pm_count"], 1)
        self.assertIsNone(row["phone_number"])
        self.assertNotIn("private", row["data"])
        self.assertNotIn("raw", row["data"])
        env["_needs_full"].assert_not_awaited()

    async def test_off_does_not_record(self):
        env = self.env("off")
        await env["capture"](None, SimpleNamespace(id=42), "pm")
        env["store"].first.assert_not_awaited()
        env["store"].put.assert_not_awaited()

    async def test_full_allowlist_no_arbitrary_metadata(self):
        env = self.env("full")
        user = SimpleNamespace(id=42, first_name="Name", phone_number="private", raw="message body",
                               access_hash=123456, pinned_message="message text")
        await env["capture"](None, user, "pm")
        row = env["store"].put.await_args.args[1]
        self.assertEqual(row["phone_number"], "private")
        self.assertNotIn("access_hash", row["data"])
        self.assertNotIn("message", row["data"])

    async def test_basic_upgrade_preserves_existing_expanded_data(self):
        env = self.env("basic")
        env["store"].first.return_value = {"data": '{"phone_number":"old"}', "phone_number": "old"}
        await env["capture"](None, SimpleNamespace(id=42, first_name="Name", phone_number="new"), "pm")
        row = env["store"].put.await_args.args[1]
        self.assertEqual(row["phone_number"], "old")
        self.assertNotIn("new", row["data"])


class InstallerPrivacyTests(unittest.TestCase):
    def test_hash_defaults_never_echo(self):
        for name in ("install-linux.sh", "install-termux.sh"):
            script = (ROOT / name).read_text()
            self.assertIn('ask_valid "$(m ask_api_hash)" valid_api_hash "$(m err_api_hash)" "$cur" secret', script)
            self.assertIn('ask_secret "$prompt"', script)
            self.assertIn('REPLY="${REPLY:-$def}"', script)

    def test_env_write_is_private_and_does_not_follow_predictable_temp(self):
        import re
        for name in ("install-linux.sh", "install-termux.sh"):
            script = (ROOT / name).read_text()
            body = re.search(r"^env_set\(\) \(.*?^\)$", script, re.M | re.S).group()
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                target = folder / "outside"
                target.write_text("untouched")
                (folder / ".env.tmp").symlink_to(target)
                result = subprocess.run(["bash", "-c", body + '\nDIR="$1"; ENV_FILE="$DIR/.env"; umask 000; env_set API_HASH hidden-test-value', "test", tmp],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((folder / ".env").read_text(), "API_HASH=hidden-test-value\n")
                self.assertEqual((folder / ".env").stat().st_mode & 0o777, 0o600)
                self.assertEqual(target.read_text(), "untouched")
                self.assertNotIn("hidden-test-value", result.stdout)

    def test_git_auth_diagnostic_is_sanitized(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".git").mkdir()
            log = Mock()
            git = AsyncMock(side_effect=[(0, "main", ""), (0, "origin/main", ""),
                                         (128, "", "fatal: could not read Username for https://secret@github.com")])
            env = ast_module("kitdev/core/updater.py", {"check", "_check"},
                             dict(REPO_DIR=repo, log=log, _git=git, release_signatures=release_signatures,
                                  _check_lock=asyncio.Lock()))
            self.assertIsNone(asyncio.run(env["check"]()))
            self.assertIn("no autorizó", str(log.info.call_args))
            self.assertNotIn("secret@", str(log.info.call_args))


if __name__ == "__main__":
    unittest.main()
