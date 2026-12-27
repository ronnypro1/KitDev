import asyncio
import os
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from kitdev.core import autosend, backup, contacts, diagnostics, settings, state, store, stickers
from kitdev.core.cache import TTLCache
from kitdev.core.private_storage import StoragePrivacyError


class CacheTests(unittest.TestCase):
    def test_expiry_and_oldest_eviction(self):
        cache = TTLCache(2, 5)
        with patch("kitdev.core.cache.time.monotonic", return_value=100):
            cache.add(1)
            cache.add(2)
            cache.add(3)
            self.assertNotIn(1, cache)
            self.assertIn(3, cache)
        with patch("kitdev.core.cache.time.monotonic", return_value=106):
            self.assertEqual(len(cache), 0)

    def test_autosend_bound(self):
        for i in range(10000):
            autosend.window(i)
            autosend.mark(i, i)
        self.assertLessEqual(len(autosend._at), 4096)
        self.assertLessEqual(len(autosend._ids), 4096)
        self.assertTrue(autosend.is_auto(9999, 9999))

    def test_state_cache_external_replace_and_copy_and_permissions(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(state, "STATE_FILE", Path(temp) / "state.json"), patch.object(state, "_remote", None):
            state.save({"settings": {"spam_scripts": ["ru"]}})
            self.assertEqual(settings.get("spam_scripts"), ["ru"])
            with patch.object(state, "_read", wraps=state._read) as read:
                returned = settings.get("spam_scripts")
                returned.append("ar")
                self.assertEqual(settings.get("spam_scripts"), ["ru"])
                self.assertEqual(read.call_count, 0)
            replacement = Path(temp) / "new"
            replacement.write_text('{"settings":{"spam_scripts":["en"]}}')
            replacement.replace(state.STATE_FILE)
            self.assertEqual(settings.get("spam_scripts"), ["en"])
            if os.name == "posix":
                state.STATE_FILE.chmod(0o644)
                self.assertEqual(settings.get("spam_scripts"), ["en"])
                self.assertEqual(state.STATE_FILE.stat().st_mode & 0o777, 0o600)
                state.STATE_FILE.unlink()
                state.STATE_FILE.symlink_to(Path(temp) / "missing")
                with self.assertRaises(StoragePrivacyError):
                    settings.get("spam_scripts")


class AsyncPerformanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_sqlite_lock_does_not_block_telegram_loop(self):
        with tempfile.TemporaryDirectory() as temp:
            db = store.SqliteBackend(Path(temp) / "db.sqlite3")
            await db.init()
            ready, release = threading.Event(), threading.Event()
            def hold():
                with sqlite3.connect(db.path) as connection:
                    connection.execute("BEGIN IMMEDIATE")
                    ready.set()
                    release.wait(3)
            thread = threading.Thread(target=hold)
            thread.start()
            try:
                self.assertTrue(await asyncio.to_thread(ready.wait, 2))
                job = asyncio.create_task(db.put("pm_map", {"chat_id": 1, "message_id": 2, "user_id": 3, "created_at": 4}))
                await asyncio.sleep(0.03)
                self.assertFalse(job.done())
                release.set()
                await job
                self.assertEqual(await db.count("pm_map"), 1)
                plan = db.conn.execute("EXPLAIN QUERY PLAN SELECT COUNT(*) FROM pm_map WHERE created_at < 9").fetchall()
                self.assertIn("INDEX", str(plan))
            finally:
                release.set()
                thread.join()
                db.close()

    async def test_contacts_retry_and_no_duplicate_pending(self):
        old = int(time.time()) - contacts.FULL_EVERY - 100
        with patch.object(contacts.store, "first", AsyncMock(return_value={"full_at": old, "full_try": int(time.time())})):
            self.assertFalse(await contacts._needs_full(42))
        entered = asyncio.Event()
        async def fetch(*args):
            entered.set()
            await asyncio.Event().wait()
        with patch.object(contacts, "CONTACTS_PROFILE", "full"), patch.object(contacts, "record", AsyncMock()), patch.object(contacts, "_needs_full", AsyncMock(return_value=True)), patch.object(contacts, "_fetch_full", side_effect=fetch) as run:
            await asyncio.gather(*(contacts.capture(None, SimpleNamespace(id=42), "pm") for _ in range(20)))
            await asyncio.wait_for(entered.wait(), 1)
            self.assertEqual(run.call_count, 1)
            await contacts.stop()
            self.assertFalse(contacts._tasks)
            self.assertFalse(contacts._inflight)

    async def test_cancelled_backup_cleans_generated_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.kitbak"
            entered, release = threading.Event(), threading.Event()
            def create():
                entered.set()
                release.wait(2)
                path.write_bytes(b"encrypted test placeholder")
                return path, 1, 26
            with patch.object(backup, "create_backup", side_effect=create):
                task = asyncio.create_task(backup.create_async())
                self.assertTrue(await asyncio.to_thread(entered.wait, 1))
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                release.set()
                for _ in range(50):
                    await asyncio.sleep(.01)
                    if not path.exists() and task.done():
                        # Ensure the worker has had time to finish even if it has not written yet.
                        await asyncio.sleep(.05)
                        break
                self.assertFalse(path.exists())

    async def test_diagnostics_timeout_and_cpu_sample(self):
        self.assertIsNone(await diagnostics.latency(lambda: asyncio.sleep(1), timeout=.01))
        cpu, lag = await diagnostics.sample()
        self.assertGreaterEqual(cpu, 0)
        self.assertGreaterEqual(lag, 0)

    async def test_subprocess_timeout(self):
        import sys
        with self.assertRaisesRegex(stickers.StickerError, "timeout"):
            await stickers._run(sys.executable, "-c", "import time; time.sleep(10)", timeout=.05)


if __name__ == "__main__":
    unittest.main()
