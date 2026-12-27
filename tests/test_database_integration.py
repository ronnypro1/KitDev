"""Real storage contract tests, using only disposable databases.

SQLite runs everywhere. Remote tests are opt-in, connect to loopback only,
and create randomly named databases using CI-only credentials. Never consume
DATABASE_URL, Telegram credentials, or an installed user's database.
"""
import ast
import asyncio
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from kitdev.core import backup, backup_crypto as crypto, dbexport, state, store

REMOTE = os.environ.get("KITDEV_RUN_REMOTE_INTEGRATION") == "1"
USER = "kitdev_ci"
PASSWORD = "kitdev_ci_only"
UID = 6_000_000_001


def port(variable):
    value = int(os.environ[variable])
    if not 1 <= value <= 65535:
        raise ValueError("Invalid test port")
    return value


def until_ready(connect):
    """Allow fresh containers time to finish authentication/bootstrap."""
    deadline = time.monotonic() + 90
    while True:
        try:
            return connect()
        except Exception:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)


def generated_database():
    return "kitdev_ci_" + uuid4().hex


class StorageContract:
    async def test_crud_projection_and_parallel_increments(self):
        b = self.backend
        doc = {"user_id": UID, "first_name": "Fixture", "joined_at": 100}
        self.assertTrue(await b.insert("users", doc))
        self.assertFalse(await b.insert("users", doc, ignore=True))
        await b.upsert("users", {**doc, "first_name": "Renamed", "blocked": 1},
                       update=["first_name"])
        self.assertEqual(await b.find("users", {"user_id": UID}, fields=["first_name", "blocked"]),
                         [{"first_name": "Renamed", "blocked": 0}])
        for uid in range(UID + 1, UID + 5):
            await b.put("users", {"user_id": uid, "joined_at": 100})
        self.assertEqual(await b.find("users", order=[("user_id", "asc")], offset=1, limit=2,
                                      fields=["user_id"]),
                         [{"user_id": UID + 1}, {"user_id": UID + 2}])
        self.assertEqual(await b.find("users", limit=0), [])
        self.assertEqual(await b.count("users", {"blocked": 0}), 5)
        self.assertEqual(await b.delete("users", {"user_id": (">", UID)}), 4)

        await b.put("pmp", {"user_id": UID, "updated_at": 100})
        results = await asyncio.gather(*(
            b.update("pmp", {"user_id": UID}, inc={"warns": 1}) for _ in range(32)
        ))
        self.assertEqual(results, [1] * 32)
        self.assertEqual(await b.find("pmp", {"user_id": UID}, fields=["warns"]), [{"warns": 32}])
        ids = await asyncio.gather(*(
            b.insert("warns", {"chat_id": -1001234567890, "user_id": UID, "created_at": 100})
            for _ in range(8)
        ))
        self.assertEqual(len(set(ids)), 8)
        self.assertTrue(all(i > 0 for i in ids))

    async def test_pmpermit_expiry_and_index(self):
        # Execute the actual storage-only function, without importing Telegram.
        path = Path(__file__).resolve().parents[1] / "kitdev/core/pmpermit.py"
        nodes = [n for n in ast.parse(path.read_text()).body
                 if isinstance(n, ast.AsyncFunctionDef) and n.name == "purge_expired"]
        scope = {"store": store, "time": time, "_cutoff": lambda: 100}
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), scope)
        b = self.backend
        for uid, status, seen, updated in (
            (1, "approved", 99, 200), (2, "approved", None, 99),
            (3, "approved", 100, 50), (4, "approved", None, 100),
            (5, "pending", 99, 50), (6, "approved", 101, 50),
        ):
            await b.put("pmp", {"user_id": uid, "status": status,
                                "seen_at": seen, "updated_at": updated})
        with patch.object(store, "_backend", b):
            self.assertEqual(await scope["purge_expired"](), 2)
            self.assertEqual(await scope["purge_expired"](), 0)
        rows = await b.find("pmp", order=[("user_id", "asc")], fields=["status"])
        self.assertEqual([row["status"] for row in rows],
                         ["pending", "pending", "approved", "approved", "pending", "approved"])
        self.assert_index()

    async def test_encrypted_backup_restore(self):
        b = self.backend
        await b.put("users", {"user_id": UID, "first_name": "Saved", "joined_at": 100})
        await b.insert("warns", {"chat_id": -1001, "user_id": UID, "created_at": 100})
        with patch.dict(os.environ, {crypto.KEY_NAME: crypto.new_key()}):
            await self.restore_backup()
        self.assertEqual(await self.backend.find("users", fields=["first_name"]),
                         [{"first_name": "Saved"}])
        self.assertEqual(await self.backend.count("warns"), 1)
        self.assertEqual(json.loads(self.backend.read_state()), {"theme": "green"})

    async def remote_backup(self):
        b = self.backend
        payload = {"theme": "green", "session_string": "not-a-real-session"}
        b.import_state(json.dumps(payload))
        with patch.object(store, "_backend", b), patch.object(state, "_remote", None):
            # Use actual persisted settings and the real encrypted export/restore API.
            remote = state._Remote(b.state_collection())
            with patch.object(state, "_remote", remote):
                path, rows, _, _ = await dbexport.create()
                self.addCleanup(path.unlink, missing_ok=True)
                self.assertTrue(crypto.encrypted(path))
                self.assertEqual(rows, 2)
                exported = dbexport.read(path)
                self.assertEqual(exported.settings, {"theme": "green"})
                await b.delete("users", {"user_id": UID})
                await b.delete("warns", {})
                b.import_state('{"theme":"changed"}')
                await dbexport.apply(exported)
                self.assertEqual(state.load(), {"theme": "green"})


class SQLiteIntegration(StorageContract, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / "data"
        self.path = self.data / "kitdev.sqlite3"
        self.backend = store.SqliteBackend(self.path)
        self.addCleanup(self.backend.close)
        await self.backend.init()

    def assert_index(self):
        fields = [row[2] for row in self.backend.conn.execute("PRAGMA index_info(pmp_status_updated)")]
        self.assertEqual(fields, ["status", "seen_at", "updated_at"])

    async def restore_backup(self):
        b = self.backend
        b.import_state('{"theme":"green","session_string":"not-a-real-session"}')
        with patch.multiple(backup, DATA=self.data, PENDING=self.root / "restore-pending.tar.gz"):
            path, _, _ = backup.create_backup()
            self.addCleanup(path.unlink, missing_ok=True)
            self.assertTrue(crypto.encrypted(path))
            self.assertGreater(backup.inspect(path)[0], 0)
            await b.delete("users", {"user_id": UID})
            await b.delete("warns", {})
            b.import_state('{"theme":"changed"}')
            b.close()
            backup.stage_pending(path)
            self.assertTrue(backup.apply_pending())
            self.backend = store.SqliteBackend(self.path)
            self.addCleanup(self.backend.close)
            await self.backend.init()


@unittest.skipUnless(REMOTE, "requires disposable MongoDB and PostgreSQL containers")
class MongoIntegration(StorageContract, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from pymongo import MongoClient
        p = port("KITDEV_TEST_MONGO_PORT")
        self.uri = f"mongodb://{USER}:{PASSWORD}@127.0.0.1:{p}/?authSource=admin"
        self.database = generated_database()

        def connect():
            client = MongoClient(self.uri, appname="KitDevCIControl", serverSelectionTimeoutMS=1000)
            try:
                client.admin.command("ping")
            except Exception:
                client.close()
                raise
            return client

        self.control = await asyncio.to_thread(until_ready, connect)
        self.addCleanup(self.control.close)
        self.addCleanup(self.control.drop_database, self.database)
        self.backend = store.MongoBackend(self.uri, database=self.database)
        self.addCleanup(self.backend.close)
        await self.backend.init()

    def assert_index(self):
        indexes = self.backend.db["pmp"].index_information()
        self.assertIn([("status", 1), ("seen_at", 1), ("updated_at", 1)],
                      [entry["key"] for entry in indexes.values()])

    async def restore_backup(self):
        await self.remote_backup()

    async def test_reconnect_after_server_closes_socket(self):
        await self.backend.put("users", {"user_id": UID, "joined_at": 100})
        # Mongo test command is enabled only on the disposable CI container.
        # Scope failpoint to KitDev's client, never the independent control client.
        result = self.control.admin.command({
            "configureFailPoint": "failCommand", "mode": {"times": 1},
            "data": {"failCommands": ["find"], "closeConnection": True, "appName": "KitDev"},
        })
        try:
            self.assertEqual(await self.backend.find("users", fields=["user_id"]), [{"user_id": UID}])
            self.control.admin.command({
                "waitForFailPoint": "failCommand", "timesEntered": result["count"] + 1,
                "maxTimeMS": 5000,
            })
        finally:
            self.control.admin.command({"configureFailPoint": "failCommand", "mode": "off"})


@unittest.skipUnless(REMOTE, "requires disposable MongoDB and PostgreSQL containers")
class PostgresIntegration(StorageContract, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import pg8000.dbapi
        p = port("KITDEV_TEST_PG_PORT")
        self.database = generated_database()

        def connect():
            conn = pg8000.dbapi.connect(user=USER, password=PASSWORD, host="127.0.0.1",
                                       port=p, database="postgres", ssl_context=False, timeout=2)
            conn.autocommit = True
            return conn

        self.control = await asyncio.to_thread(until_ready, connect)
        self.addCleanup(self.control.close)

        def sql(statement):
            cursor = self.control.cursor()
            try:
                cursor.execute(statement)
            finally:
                cursor.close()

        # Database name is generated locally (ASCII prefix + hexadecimal UUID).
        sql(f'CREATE DATABASE "{self.database}"')
        self.addCleanup(sql, f'DROP DATABASE "{self.database}"')
        uri = f"postgresql://{USER}:{PASSWORD}@127.0.0.1:{p}/{self.database}?sslmode=disable"
        self.backend = store.PostgresBackend(uri)
        self.addCleanup(self.backend.close)
        await asyncio.to_thread(self.backend.init_sync)
        await self.backend.init()

    def assert_index(self):
        def read(cur):
            cur.execute("SELECT indexdef FROM pg_indexes WHERE schemaname = current_schema() "
                        "AND indexname = 'pmp_status_updated'")
            return cur.fetchone()
        result = self.backend._do(read, read_only=True)
        self.assertIsNotNone(result)
        self.assertIn("(status, seen_at, updated_at)", result[0])

    async def restore_backup(self):
        await self.remote_backup()

    async def test_reconnect_after_server_terminates_session(self):
        b = self.backend
        await b.put("users", {"user_id": UID, "joined_at": 100})

        def pid(cur):
            cur.execute("SELECT pg_backend_pid()")
            return cur.fetchone()[0]

        old_pid = b._do(pid, read_only=True)
        cursor = self.control.cursor()
        try:
            cursor.execute("SELECT pg_terminate_backend(%s)", [old_pid])
            self.assertTrue(cursor.fetchone()[0])
        finally:
            cursor.close()
        self.assertEqual(await b.find("users", fields=["user_id"]), [{"user_id": UID}])
        self.assertNotEqual(b._do(pid, read_only=True), old_pid)
        self.assertEqual(await b.count("users"), 1)
