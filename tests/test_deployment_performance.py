"""Offline regressions: cache reuse, fallbacks and non-blocking deployment."""
import ast
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace, ModuleType
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.error import HTTPError

from kitdev.core import deployment_media, addon_notices

ROOT = Path(__file__).resolve().parents[1]


def rejected(code):
    return HTTPError("https://example.invalid", code, "test", {}, None)


def reply(kind, file_id):
    media = {"file_id": file_id}
    return {"ok": True, "result": {"message_id": 42, kind: [media] if kind == "photo" else media}}


class FileIdTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "media.json"
        self.patcher = patch.object(deployment_media, "CACHE_PATH", self.path)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.token = "123456:private-test-token"

    async def test_upload_then_reuse_and_scope(self):
        upload = AsyncMock(return_value=reply("animation", "cached-file"))
        send_id = AsyncMock(return_value=reply("animation", "cached-file"))
        await deployment_media.send_cached(self.token, "animation", b"mp4", send_id, upload)
        await deployment_media.send_cached(self.token, "animation", b"mp4", send_id, upload)
        upload.assert_awaited_once()
        send_id.assert_awaited_once_with("cached-file")
        self.assertNotIn("private-test-token", self.path.read_text())
        await deployment_media.send_cached("777777:other-token", "animation", b"mp4", send_id, upload)
        await deployment_media.send_cached(self.token, "animation", b"changed", send_id, upload)
        self.assertEqual(upload.await_count, 3)

    async def test_rejected_id_refreshes_and_uncertain_send_does_not_upload(self):
        upload = AsyncMock(return_value=reply("photo", "old"))
        send_id = AsyncMock()
        await deployment_media.send_cached(self.token, "photo", b"png", send_id, upload)
        send_id.side_effect = rejected(400)
        upload.return_value = reply("photo", "new")
        await deployment_media.send_cached(self.token, "photo", b"png", send_id, upload)
        self.assertEqual(upload.await_count, 2)
        send_id.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            await deployment_media.send_cached(self.token, "photo", b"png", send_id, upload)
        self.assertEqual(upload.await_count, 2)
        send_id.side_effect = None
        send_id.return_value = reply("photo", "new")
        await deployment_media.send_cached(self.token, "photo", b"png", send_id, upload)
        send_id.assert_awaited_with("new")

    async def test_corrupt_cache_recovers(self):
        self.path.write_text("not json")
        upload = AsyncMock(return_value=reply("animation", "new"))
        await deployment_media.send_cached(self.token, "animation", b"gif", AsyncMock(), upload)
        self.assertEqual(len(json.loads(self.path.read_text())), 1)


class RenderCacheTests(unittest.TestCase):
    def test_warm_restart_reuses_mp4_gif_png_and_other_counts(self):
        with patch.dict(sys.modules, {"pyrogram": SimpleNamespace(__version__="test")}):
            from kitdev.core import consolepic as c
        with tempfile.TemporaryDirectory() as tmp, patch.object(c, "CACHE_DIR", Path(tmp)), \
             patch.object(c.ffm, "working", return_value=True), \
             patch.object(c, "render_console_mp4", return_value=b"\x00\x00\x00\x20ftypmp42") as mp4, \
             patch.object(c, "render_console_gif", return_value=b"GIF89a123456") as gif, \
             patch.object(c, "render_console", return_value=b"\x89PNG\r\n\x1a\n0000") as png:
            first = c.get_deployment_media("0.1.0", "2.2.26", "3.14", 26)
            second = c.get_deployment_media("0.1.0", "2.2.26", "3.14", 26)
            self.assertEqual(first, second)
            for render in (mp4, gif, png):
                render.assert_called_once()
            c.get_deployment_media("0.1.0", "2.2.26", "3.14", 25)
            c.get_deployment_media("0.1.0", "2.2.26", "3.14", 26)
            self.assertEqual(mp4.call_count, 2)
            self.assertEqual(gif.call_count, 2)
            self.assertEqual(png.call_count, 2)


class DeployPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def test_slow_git_does_not_delay_report_and_button_is_added_later(self):
        await self._run_pipeline()

    async def test_unconfirmed_deployment_notice_does_not_complete(self):
        await self._run_pipeline(failed="notice")

    async def test_unconfirmed_verification_table_does_not_complete(self):
        await self._run_pipeline(failed="report")

    async def test_lookup_recovers_before_verification_report(self):
        await self._run_pipeline(recover=True)

    async def _run_pipeline(self, failed=None, recover=False):
        from kitdev import core
        count = 25
        ready = asyncio.Event()
        media_started = asyncio.Event()
        report_sent = asyncio.Event()
        events = []
        fake_banner = SimpleNamespace(startup_step=Mock(), startup_finish=Mock(),
                                      startup_abort=Mock(), show_ready=AsyncMock())

        async def prepare(args):
            events.append(("media", args[-1]))
            media_started.set()
            return [(str(args[-1]) + ".mp4", b"data")], None

        async def sync():
            nonlocal count
            await media_started.wait()
            count = 26
            return "complete"

        async def check():
            await ready.wait()
            return {"verified": True}

        async def send(client, caption, **kwargs):
            fake_banner.startup_finish.assert_not_called()
            events.append(("send", kwargs))
            if kwargs.get("rich_html"):
                report_sent.set()
                if failed == "report":
                    return None
            elif failed == "notice":
                return None
            return SimpleNamespace(chat_id=-100123, bot_message_id=42)

        fake_addons = SimpleNamespace(wait_initial_sync=sync, enabled=lambda: True)
        fake_client = ModuleType("kitdev.core.client")
        fake_client._visible = lambda text: text
        client = SimpleNamespace(get_me=AsyncMock(return_value=SimpleNamespace(first_name="Test", last_name="", id=1)))
        bot_api = AsyncMock()
        tree = ast.parse((ROOT / "kitdev/core/updater.py").read_text())
        nodes = [n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "announce"]
        env = dict(asyncio=asyncio, time=time, html=__import__("html"), json=json, log=Mock(), __version__="test",
                   pyrogram=SimpleNamespace(__version__="test"), platform=SimpleNamespace(python_version=lambda: "3.14"),
                   loader=SimpleNamespace(loaded_count=lambda: count, official_status=lambda: ({}, set()), CREDIT_URL="https://t.me/test"),
                   store=SimpleNamespace(db_label=lambda: "SQLite"), t=lambda key, **kw: key, current=lambda: "es",
                   _prepare_deployment_media=prepare, _local_release_commit=AsyncMock(return_value="a"*40),
                   _check_background=check, get_assistant=AsyncMock(side_effect=[(None, None), ("12345:test", "bot")]) if recover else AsyncMock(return_value=("12345:test", "bot")),
                   _update_markup=lambda: {"inline_keyboard": [[{"text": "Actualizar", "callback_data": "upd:show"}]]},
                   send_log=send, bot_api=bot_api)
        exec(compile(ast.Module(body=nodes, type_ignores=[]), "<announce>", "exec"), env)
        with patch.dict(sys.modules, {"kitdev.core.client": fake_client}), \
             patch.object(core, "addons", fake_addons, create=True), \
             patch.object(core, "banner", fake_banner, create=True):
            task = asyncio.create_task(env["announce"](client))
            try:
                await asyncio.wait_for(report_sent.wait(), 2)
                self.assertFalse(task.done())
                sends = [v for kind, v in events if kind == "send"]
                self.assertEqual(sends[0]["animation"][0][0], "26.mp4")
                self.assertIsNone(sends[0]["reply_markup"])
                self.assertTrue(sends[0]["reuse_media"])
                self.assertEqual(sends[1]["chat_id"], None if failed == "notice" else -100123)
                self.assertIn("<table bordered compact>", sends[1]["rich_html"])
                self.assertEqual(env["get_assistant"].await_count, 2 if recover else 1)
                fake_banner.startup_finish.assert_called_once_with(failed is None)
                fake_banner.show_ready.assert_awaited_once()
                bot_api.assert_not_awaited()
                ready.set()
                await asyncio.wait_for(task, 2)
                if failed == "notice":
                    bot_api.assert_not_awaited()
                else:
                    self.assertEqual(bot_api.await_args.args[1], "editMessageReplyMarkup")
                    self.assertEqual(bot_api.await_args.kwargs["message_id"], 42)
            finally:
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
