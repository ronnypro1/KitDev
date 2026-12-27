"""Regression tests for recipient identity, legacy restores and private installer settings."""
import asyncio
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from kitdev.core import whisper, secrets


class WhisperPrivacy(unittest.IsolatedAsyncioTestCase):
    async def test_random_tokens_and_recipient_binding(self):
        user = SimpleNamespace(id=12345, username="Original", is_deleted=False)
        client = SimpleNamespace(get_users=AsyncMock(return_value=user))
        self.assertEqual(await whisper.resolve(client, "@original"), "12345")
        self.assertIsNone(await whisper.resolve(client, "@other"))
        self.assertEqual(await whisper.resolve(client, "12345"), "12345")
        self.assertIsNone(await whisper.resolve(client, "0"))
        user.username = "NewName"
        self.assertTrue(whisper.allowed("12345", user))
        self.assertFalse(whisper.allowed("@original", SimpleNamespace(id=77777, username="original")))
        self.assertFalse(whisper.allowed("12345", SimpleNamespace(id=77777, username="original")))
        with patch.object(whisper.store, "insert", new_callable=AsyncMock) as insert, patch.object(whisper, "purge", new_callable=AsyncMock):
            insert.return_value = True
            a = await whisper.create("12345", "same text")
            b = await whisper.create("12345", "same text")
            self.assertNotEqual(a, b)
            self.assertLess(len("wh:view:" + a), 64)
            self.assertEqual(insert.call_args.args[1]["target"], "12345")
            with self.assertRaises(ValueError):
                await whisper.create("@original", "text")

    async def test_expiry_deletes_record(self):
        with patch.object(whisper.store, "first", new_callable=AsyncMock) as first, patch.object(whisper, "delete", new_callable=AsyncMock) as delete:
            first.return_value = {"created_at": 0}
            self.assertIsNone(await whisper.get("expired"))
            delete.assert_awaited_once_with("expired")

    def test_filter_masks_secret_before_truncation(self):
        token = "123456789:" + "A" * 35
        with patch.dict(os.environ, {"BOT_TOKEN": token}):
            msg = secrets.redact("exception: " + token)
            self.assertNotIn(token, msg)
            self.assertIn("***", msg)


class QuoteInstaller(unittest.TestCase):
    def test_shared_token_removed_and_private_write(self):
        script = Path(__file__).resolve().parents[1] / "install-quote-api.sh"
        with tempfile.TemporaryDirectory() as tmp:
            kit = Path(tmp) / "kit"
            quote = Path(tmp) / "quote"
            kit.mkdir()
            quote.mkdir()
            token = "123456789:" + "A" * 35
            independent = "987654321:" + "B" * 35
            (kit / ".env").write_text(f'BOT_TOKEN="{token}"\n')
            (quote / ".env").write_text(f"export BOT_TOKEN = {token}\nPORT=3000\nBOT_TOKEN={token}\n")
            env = {**os.environ, "KITDEV_DIR": str(kit), "QUOTE_DIR": str(quote), "QUOTE_BOT_TOKEN": independent,
                   "KITDEV_PLAIN": "1", "KITDEV_LANG": "en"}
            result = subprocess.run(["bash", "-c", 'source "$1"; prepare_token && configure', "test", str(script)],
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            value = (quote / ".env").read_text()
            self.assertNotIn(token, value)
            self.assertEqual(value.count("BOT_TOKEN="), 1)
            self.assertIn(independent, value)
            self.assertIn(token, (kit / ".env").read_text())
            self.assertEqual(stat.S_IMODE((quote / ".env").stat().st_mode), 0o600)
            self.assertNotIn(independent, result.stdout)
            (quote / ".env").unlink()
            (quote / ".env").symlink_to(kit / ".env")
            result = subprocess.run(["bash", "-c", 'source "$1"; prepare_token', "test", str(script)], env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(token, (kit / ".env").read_text())


if __name__ == "__main__":
    unittest.main()
