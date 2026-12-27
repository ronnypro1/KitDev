"""Concurrency, recovery and query regressions without a live remote service."""
import ast
import asyncio
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, Mock, patch

from kitdev.core import store


class RemoteExecutorTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled_caller_does_not_release_running_worker(self):
        executor = store._RemoteExecutor(1, "test-db", max_waiting=1, queue_timeout=1)
        entered, release = threading.Event(), threading.Event()

        def slow():
            entered.set()
            release.wait(3)
            raise ValueError("simulated failure")

        first = asyncio.create_task(executor.submit(slow))
        try:
            self.assertTrue(await asyncio.to_thread(entered.wait, 2))
            first.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await first
            queued = asyncio.create_task(executor.submit(lambda: 42))
            await asyncio.sleep(0)
            self.assertFalse(queued.done())
            with self.assertRaisesRegex(store.DatabaseOperationError, "ocupada"):
                await executor.submit(lambda: 99)
            release.set()
            self.assertEqual(await queued, 42)
        finally:
            release.set()
            executor.close()

    async def test_queue_timeout_does_not_run_job_or_leak_permits(self):
        executor = store._RemoteExecutor(1, "test-db", queue_timeout=0.03)
        entered, release = threading.Event(), threading.Event()
        called = Mock()
        first = asyncio.create_task(executor.submit(lambda: (entered.set(), release.wait(3))))
        try:
            self.assertTrue(await asyncio.to_thread(entered.wait, 2))
            with self.assertRaisesRegex(store.DatabaseOperationError, "agotado"):
                await executor.submit(called)
            called.assert_not_called()
            release.set()
            await first
            self.assertEqual(await executor.submit(lambda: 7), 7)
        finally:
            release.set()
            executor.close()

    async def test_cancel_queued_job(self):
        executor = store._RemoteExecutor(1, "test-db")
        entered, release = threading.Event(), threading.Event()
        called = Mock()
        first = asyncio.create_task(executor.submit(lambda: (entered.set(), release.wait(3))))
        try:
            self.assertTrue(await asyncio.to_thread(entered.wait, 2))
            queued = asyncio.create_task(executor.submit(called))
            await asyncio.sleep(0)
            queued.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await queued
            release.set()
            await first
            self.assertEqual(await executor.submit(lambda: 9), 9)
            called.assert_not_called()
        finally:
            release.set()
            executor.close()

    async def test_mongo_four_workers_and_pg_one(self):
        mongo = store.MongoBackend("mongodb://localhost/db", database="db", client=MagicMock())
        pg = store.PostgresBackend("postgresql://localhost/db", connect=Mock())
        for backend, limit in ((mongo, 4), (pg, 1)):
            with self.subTest(backend=backend.name):
                entered, release = threading.Event(), threading.Event()
                lock = threading.Lock()
                active = peak = 0

                def count(*args):
                    nonlocal active, peak
                    with lock:
                        active += 1
                        peak = max(peak, active)
                        if active == limit:
                            entered.set()
                    release.wait(3)
                    with lock:
                        active -= 1
                    return 1

                with patch.object(backend, "_count", side_effect=count):
                    jobs = [asyncio.create_task(backend.count("users")) for _ in range(8)]
                    try:
                        self.assertTrue(await asyncio.to_thread(entered.wait, 2))
                        self.assertLessEqual(peak, limit)
                    finally:
                        release.set()
                        self.assertEqual(await asyncio.gather(*jobs), [1] * 8)
                        backend.close()
                    self.assertEqual(peak, limit)


class PostgresRecoveryTests(unittest.TestCase):
    def backend(self, *connections):
        connect = Mock(side_effect=connections)
        backend = store.PostgresBackend("postgresql://localhost/db", connect=connect)
        self.addCleanup(backend.close)
        return backend, connect

    def test_no_replay_after_uncertain_commit(self):
        old, new = MagicMock(), MagicMock()
        old.commit.side_effect = OSError("network")
        backend, connect = self.backend(old, new)
        write = Mock(return_value=1)
        with self.assertRaises(OSError):
            backend._do(write)
        write.assert_called_once()
        old.close.assert_called_once()
        self.assertIsNone(backend.conn)
        self.assertEqual(connect.call_count, 1)
        self.assertEqual(backend._do(Mock(return_value=2)), 2)
        self.assertEqual(connect.call_count, 2)

    def test_read_reconnects_and_retries(self):
        old, new = MagicMock(), MagicMock()
        backend, connect = self.backend(old, new)
        old.cursor.return_value.execute.side_effect = OSError("network")
        new.cursor.return_value.fetchone.return_value = (17,)
        self.assertEqual(backend._count("users", None), 17)
        self.assertEqual(connect.call_count, 2)
        old.close.assert_called_once()
        new.commit.assert_called_once()

    def test_failed_idle_probe_retries_before_write(self):
        old, new = MagicMock(), MagicMock()
        old.cursor.return_value.execute.side_effect = OSError("network")
        backend, connect = self.backend(new)
        backend.conn = old
        backend.last_used = time.monotonic() - 60
        write = Mock(return_value=3)
        self.assertEqual(backend._do(write), 3)
        write.assert_called_once_with(new.cursor.return_value)
        old.cursor.return_value.close.assert_called_once()
        old.close.assert_called_once()
        connect.assert_called_once()

    def test_non_connection_error_rolls_back_not_retried(self):
        conn = MagicMock()
        backend, connect = self.backend(conn)
        write = Mock(side_effect=ValueError("invalid"))
        with self.assertRaises(ValueError):
            backend._do(write)
        write.assert_called_once()
        conn.rollback.assert_called_once()
        connect.assert_called_once()


class MongoOptionsTests(unittest.TestCase):
    def test_defaults_and_explicit_overrides(self):
        options = store._mongo_client_options("mongodb://localhost/db")
        self.assertEqual(options["maxPoolSize"], 8)
        self.assertEqual(options["socketTimeoutMS"], 60000)
        self.assertEqual(options["waitQueueTimeoutMS"], 15000)
        custom = store._mongo_client_options("mongodb://db.example.test/db?sockettimeoutms=0&MAXPOOLSIZE=30")
        self.assertNotIn("socketTimeoutMS", custom)
        self.assertNotIn("maxPoolSize", custom)
        self.assertTrue(custom["tls"])
        self.assertNotIn("maxPoolSize", store._mongo_client_options("mongodb://localhost/db?minPoolSize=20"))

    def test_zero_limit_does_not_fetch_all_documents(self):
        client = MagicMock()
        backend = store.MongoBackend("mongodb://localhost/db", database="db", client=client)
        self.addCleanup(backend.close)
        self.assertEqual(backend._find("users", None, None, 0, 0, None), [])
        backend.db["users"].find.assert_not_called()

    def test_pmp_index_exists(self):
        client = MagicMock()
        backend = store.MongoBackend("mongodb://localhost/db", database="db", client=client)
        self.addCleanup(backend.close)
        backend.ensure_indexes()
        backend.db["pmp"].create_index.assert_any_call([("status", 1), ("seen_at", 1), ("updated_at", 1)])
        self.assertTrue(any("(status, seen_at, updated_at)" in sql for sql in store.PG_DDL["pmp"]))


class ExpiryTests(unittest.IsolatedAsyncioTestCase):
    async def test_purge_filters_server_side_with_legacy_fallback(self):
        # Load only this function; Telegram is not needed for a database test.
        source = Path(__file__).resolve().parents[1] / "kitdev/core/pmpermit.py"
        body = [node for node in ast.parse(source.read_text()).body
                if isinstance(node, ast.AsyncFunctionDef) and node.name == "purge_expired"]
        env = {"store": store, "time": time, "_cutoff": lambda: 100}
        exec(compile(ast.Module(body=body, type_ignores=[]), str(source), "exec"), env)
        with tempfile.TemporaryDirectory() as tmp:
            backend = store.SqliteBackend(Path(tmp) / "test.db")
            try:
                await backend.init()
                with patch.object(store, "_backend", backend):
                    for uid, status, seen, updated in (
                        (1, "approved", 99, 150), (2, "approved", None, 99),
                        (3, "approved", 101, 99), (4, "approved", None, 100),
                        (5, "pending", 99, 99), (6, "approved", 100, 99),
                    ):
                        await store.put("pmp", {"user_id": uid, "status": status,
                                                 "seen_at": seen, "updated_at": updated})
                    with patch.object(store, "find", side_effect=AssertionError("must not fetch users")):
                        self.assertEqual(await env["purge_expired"](), 2)
                        self.assertEqual(await env["purge_expired"](), 0)
                        env["_cutoff"] = lambda: None
                        self.assertEqual(await env["purge_expired"](), 0)
                    rows = await store.find("pmp", order=[("user_id", "asc")])
                    self.assertEqual([r["status"] for r in rows],
                                     ["pending", "pending", "approved", "approved", "pending", "approved"])
                    self.assertIn("pmp_status_updated", {
                        row[1] for row in backend.conn.execute("PRAGMA index_list(pmp)")
                    })
            finally:
                backend.close()
