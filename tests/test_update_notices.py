"""Automatic signed release notices and owner-authorized update UX (offline)."""
import ast
import asyncio
import copy
import html
import json
import re
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.error import HTTPError

from kitdev.core import carbon, release_signatures
from kitdev.core.secrets import redact

ROOT = Path(__file__).resolve().parents[1]
SHA = "a" * 40


def isolated(*names, **values):
    source = (ROOT / "kitdev/core/updater.py").read_text()
    nodes = [n for n in ast.parse(source).body
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    env = {"asyncio": asyncio, "html": html, "HTTPError": HTTPError,
           "release_signatures": release_signatures, **values}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<updater>", "exec"), env)
    return env


def info(target=SHA):
    return {"target": target, "branch": "main", "release_tag": release_signatures.tag_name("main", target),
            "requirements": False, "ahead": 0, "behind": 1}


def rejected(code):
    return HTTPError("https://example.invalid", code, "rejected", {}, None)


class NoticeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data = {"unrelated": {"example": 5}}
        self.state = SimpleNamespace(load=lambda: copy.deepcopy(self.data), save=self.save)
        self.send = AsyncMock(return_value={"ok": True, "result": {"message_id": 42}})
        self.rich_send = AsyncMock(side_effect=rejected(400))
        self.render = AsyncMock(return_value=b"png")
        self.add = AsyncMock()
        self.env = self.make_env()

    def save(self, data):
        self.data = copy.deepcopy(data)

    def make_env(self):
        return isolated("_notify_update", "_notice_markup", "_notice_record", "_announcement_url",
                        _busy=False, _notice_lock=asyncio.Lock(), state=self.state,
                        bot_send_photo=self.send, bot_send_rich_photo=self.rich_send,
                        _rich_caption=lambda row, premium: "premium" if premium else "plain rich",
                        _rich_photo_id=lambda message: "photo-id", _rich_emoji_count=lambda message: (4,4), get_assistant=AsyncMock(return_value=("token", "bot")),
                        get_log_chat=AsyncMock(return_value=-100123), _render_update=self.render,
                        _caption=lambda row: "Verified " + row["target"], t=lambda key: key, _GUIDE_URL='https://darkangelbots.dev/kitdev/docs/index.html', _REPO_URL='https://github.com/ronnypro1/KitDev', _GITHUB_ICON='5933540612694347912',
                        add_bot_to_chat=self.add, log=Mock())

    async def test_rich_notice_records_photo_and_deduplicates(self):
        self.rich_send.side_effect = None
        self.rich_send.return_value = {"ok": True, "result": {"message_id": 42}}
        post = self.env["_notify_update"]
        self.assertTrue(await post(None, info()))
        self.assertFalse(await self.make_env()["_notify_update"](None, info()))
        self.rich_send.assert_awaited_once_with("token", -100123, b"png", "premium")
        self.send.assert_not_awaited()
        self.assertEqual(self.data["release_notices"]["main"]["photo_id"], "photo-id")
        self.assertEqual(self.data["release_notices"]["main"]["rich_id"], 42)

    async def test_rich_premium_rejected_retries_native_without_premium(self):
        self.rich_send.side_effect = [rejected(400), {"ok": True, "result": {"message_id": 42}}]
        self.assertTrue(await self.env["_notify_update"](None, info()))
        self.assertEqual(self.rich_send.await_args.args[-1], "plain rich")
        self.send.assert_not_awaited()

    async def test_rich_uncertain_does_not_fall_back_or_duplicate(self):
        self.rich_send.side_effect = TimeoutError
        self.assertFalse(await self.env["_notify_update"](None, info()))
        self.assertFalse(await self.make_env()["_notify_update"](None, info()))
        self.rich_send.assert_awaited_once()
        self.send.assert_not_awaited()

    async def test_photo_green_button_exact_commit_and_restart_dedupe(self):
        post = self.env["_notify_update"]
        self.assertEqual(await asyncio.gather(post(None, info()), post(None, info())), [True, False])
        self.send.assert_awaited_once()
        args = self.send.await_args.args
        self.assertEqual(args[1:4], (-100123, "kitdev-update.png", b"png"))
        self.assertEqual(self.send.await_args.kwargs["reply_markup"]["inline_keyboard"][0][0],
                         {"text": "⬆️ upd.run_btn", "callback_data": "upd:run:" + SHA, "style": "success"})
        rows = self.send.await_args.kwargs["reply_markup"]["inline_keyboard"]
        self.assertEqual(rows[1], [{"text": "📢 upd.announcement_btn", "url": "https://darkangelbots.dev/api/kitdev/announcement/" + SHA, "style": "danger"}])
        links = rows[2]
        self.assertEqual(links[0]["url"], "https://github.com/ronnypro1/KitDev/commit/" + SHA)
        self.assertEqual(links[0]["style"], "primary")
        self.assertEqual(links[0]["icon_custom_emoji_id"], "5933540612694347912")
        self.assertEqual(links[1]["url"], "https://darkangelbots.dev/kitdev/docs/index.html")
        self.assertEqual(self.data["unrelated"], {"example": 5})
        # Same persisted state, fresh watcher / process.
        self.assertFalse(await self.make_env()["_notify_update"](None, info()))
        self.assertTrue(await self.make_env()["_notify_update"](None, info("b" * 40)))
        self.assertEqual(self.send.await_count, 2)

    async def test_announcement_only_for_stable_and_exact_sha(self):
        markup = self.env["_notice_markup"]
        self.assertEqual(len(markup(SHA, branch="dev")["inline_keyboard"]), 2)
        self.assertEqual(len(markup("a" * 7, branch="main")["inline_keyboard"]), 2)
        fallback = markup(SHA, level=0, branch="main")["inline_keyboard"][1][0]
        self.assertNotIn("style", fallback)
        self.assertTrue(fallback["url"].endswith(SHA))

    async def test_missing_signature_or_missing_assistant_never_posts(self):
        row = info()
        row["release_tag"] = "unsigned"
        self.assertFalse(await self.env["_notify_update"](None, row))
        self.env["get_assistant"].return_value = (None, None)
        self.assertFalse(await self.env["_notify_update"](None, info()))
        self.send.assert_not_awaited()
        self.render.assert_not_awaited()

    async def test_uncertain_send_not_duplicated(self):
        self.send.side_effect = TimeoutError
        self.assertFalse(await self.env["_notify_update"](None, info()))
        self.send.side_effect = None
        self.assertFalse(await self.make_env()["_notify_update"](None, info()))
        self.send.assert_awaited_once()

    async def test_definite_rejection_retries_later(self):
        self.send.side_effect = rejected(429)
        self.assertFalse(await self.env["_notify_update"](None, info()))
        self.send.side_effect = None
        self.assertTrue(await self.env["_notify_update"](None, info()))

    async def test_missing_bot_and_plain_style_fallback(self):
        self.send.side_effect = [rejected(403), rejected(400), rejected(400),
                                 {"ok": True, "result": {"message_id": 42}}]
        self.assertTrue(await self.env["_notify_update"](None, info()))
        self.add.assert_awaited_once()
        self.assertNotIn("style", self.send.await_args.kwargs["reply_markup"]["inline_keyboard"][0][0])
        self.assertNotIn("icon_custom_emoji_id", self.send.await_args_list[2].kwargs["reply_markup"]["inline_keyboard"][2][0])
        self.assertEqual(self.send.await_args_list[2].kwargs["reply_markup"]["inline_keyboard"][0][0]["style"], "success")
        self.assertEqual(len(self.send.await_args.kwargs["reply_markup"]["inline_keyboard"][2]), 2)

    async def test_new_log_chat_receives_notice(self):
        self.assertTrue(await self.env["_notify_update"](None, info()))
        self.env["get_log_chat"].return_value = -100456
        self.assertTrue(await self.env["_notify_update"](None, info()))
        self.assertEqual(self.send.await_count, 2)

    async def test_carbon_renderer_real_png(self):
        row = {**info(), "upstream": "origin/main", "commits": [
            {"hash": "abcdef0", "author": "KitDev", "ago": "now", "subject": "feat: signed release"}
        ]}
        env = isolated("_render_update", carbon=carbon, redact=redact,
                       t=lambda key, **kw: key, _summary_lines=lambda info: ["Documentation improvements"])
        png = await env["_render_update"](row)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

    async def test_localized_notice_and_carbon_hide_raw_git_subjects(self):
        source = (ROOT / "kitdev/core/updater.py").read_text()
        mappings = {}
        for node in ast.parse(source).body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in ("_SUMMARY_SCOPES", "_SUMMARY_TYPES"):
                    mappings[name] = ast.literal_eval(node.value)
        row = {**info(), "branch": "dev", "commits": [
            {"subject": "Merge pull request 42"},
            {"subject": "docs(updater): token setup"},
            {"subject": "fix(database): private connection"},
            {"subject": "fix(database): duplicate issue"},
            {"subject": "<script>private raw content</script>"},
        ]}
        for lang in ("es", "en"):
            strings = json.loads((ROOT / "kitdev/locales" / (lang + ".json")).read_text())
            env = isolated("_summary_lines", "_caption", "_render_update",
                           re=re, carbon=carbon, **mappings,
                           t=lambda k, **kw: strings[k].format(**kw))
            lines = env["_summary_lines"](row)
            self.assertEqual(lines, [strings["upd.summary_documentation"],
                                     strings["upd.summary_database"], strings["upd.summary_general"]])
            caption = env["_caption"](row)
            self.assertIn("<blockquote expandable>", caption)
            self.assertIn(SHA[:7], caption)
            self.assertNotIn(SHA, caption)
            self.assertNotIn("private raw content", caption)
            self.assertNotIn("token setup", caption)
            self.assertLess(len(caption), 1024)
            self.assertTrue((await env["_render_update"](row)).startswith(b"\x89PNG\r\n\x1a\n"))

    async def test_real_rich_html_includes_media_table_and_native_buttons(self):
        strings = json.loads((ROOT / "kitdev/locales/es.json").read_text())
        env = isolated("_rich_caption", "_rich_buttons", "_rich_icon", "_rich_photo_id", "_rich_emoji_count", "_announcement_url",
                       _summary_lines=lambda row: ["Mejoras"], t=lambda key: strings[key],
                       _RICH_PHOTO='<img src="tg://photo?id=carbon"/>',
                       _KITDEV_ICON="5285197050047135180", _SHIELD_ICON="5197288647275071607",
                       _GITHUB_ICON="5933540612694347912", _GUIDE_ICON="5310035610424057860",
                       _REPO_URL="https://github.com/ronnypro1/KitDev", _GUIDE_URL="https://darkangelbots.dev/kitdev/docs/index.html")
        body = env["_rich_caption"](info())
        self.assertIn('<table bordered compact>', body)
        self.assertEqual(body.count("<tr>"), 4)
        self.assertIn('<blockquote expandable>', body)
        self.assertIn('tg://photo?id=carbon', body)
        self.assertEqual(body.count("<tg-button-row>"), 3)
        self.assertIn('style="danger" url="https://darkangelbots.dev/api/kitdev/announcement/' + SHA, body)
        dev = env["_rich_caption"]({**info(), "branch": "dev"})
        self.assertEqual(dev.count("<tg-button-row>"), 2)
        self.assertNotIn("/api/kitdev/announcement/", dev)
        self.assertIn('data="upd:rich:' + SHA + '"', body)
        self.assertIn('emoji-id="5310035610424057860"', body)
        self.assertIn('emoji-id="5933540612694347912"', body)
        self.assertNotIn("<tg-emoji", env["_rich_caption"](info(), premium=False))
        self.assertEqual(env["_rich_emoji_count"]({"rich_message":{"blocks":[
            {"type":"custom_emoji","custom_emoji_id":"5933540612694347912"},
            {"type":"custom_emoji","custom_emoji_id":"5933540612694347912"},
            {"type":"custom_emoji","custom_emoji_id":"5310035610424057860"}]}}), (2,4))
        self.assertEqual(env["_rich_photo_id"]({"rich_message":{"blocks":[
            {"type":"photo","photo":[{"file_id":"small"},{"file_id":"large"}]}]}}), "large")

    async def test_multipart_rich_photo_payload(self):
        import secrets
        import urllib.request
        source = (ROOT / "kitdev/core/assistant.py").read_text()
        nodes = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                 and n.name in ("_rich_photo_payload", "_send_rich_photo_request")]
        env = {"secrets":secrets, "urllib":__import__("urllib"), "json":json}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),"<assistant>","exec"),env)
        with patch("urllib.request.urlopen") as send:
            send.return_value.__enter__.return_value.read.return_value = b'{"ok":true}'
            env["_send_rich_photo_request"]("token", -100123, b"PNG", '<img src="tg://photo?id=carbon"/>')
            request=send.call_args.args[0]
            self.assertTrue(request.full_url.endswith("/sendRichMessage"))
            self.assertIn(b'attach://carbon', request.data)
            self.assertIn(b'name="rich_message"', request.data)
            self.assertIn(b'name="carbon"; filename="kitdev-update.png"', request.data)

    async def test_watcher_does_not_install_and_can_cancel(self):
        hit = asyncio.Event()
        async def notify(*args):
            hit.set()
        env = isolated("watch_updates", UPDATE_START_DELAY=0, UPDATE_INTERVAL=600,
                       _busy=False, _check_background=AsyncMock(return_value=info()),
                       _notify_update=AsyncMock(side_effect=notify), random=SimpleNamespace(uniform=lambda *a: 0),
                       log=Mock())
        client = SimpleNamespace()
        task = asyncio.create_task(env["watch_updates"](client))
        await asyncio.wait_for(hit.wait(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        env["_notify_update"].assert_awaited_once_with(client, info())


class SignedCheckTests(unittest.IsolatedAsyncioTestCase):
    def env(self, git):
        return isolated("_check", _git=git, REPO_DIR=ROOT, log=Mock(),
                        FIELD="\x1f", RECORD="\x1e", MAX_COMMITS=30, _ago=lambda x: "now")

    async def test_inaccessible_private_origin_does_not_offer_update(self):
        git = AsyncMock(side_effect=[(0, "main", ""), (0, "origin/main", ""),
                                     (128, "", "could not read username")])
        env = self.env(git)
        # AST fixture uses a temporary fake checkout path for this offline test.
        with patch.object(Path, "exists", return_value=True):
            self.assertIsNone(await env["_check"]())

    async def test_unverified_target_is_never_returned(self):
        git = AsyncMock(side_effect=[(0, "main", ""), (0, "origin/main", ""),
                                     (0, "", ""), (0, SHA, ""), (0, "0 1", "")])
        env = self.env(git)
        with patch.object(Path, "exists", return_value=True), patch.object(
            release_signatures, "verify_release", side_effect=release_signatures.ReleaseError("invalid")
        ):
            self.assertIsNone(await env["_check"]())


class UpdateClickTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.message = SimpleNamespace(edit_caption=AsyncMock())
        self.query = SimpleNamespace(answer=AsyncMock(), message=self.message)
        self.pull = AsyncMock(return_value=(True, SHA))
        self.restart = AsyncMock()
        self.env = isolated("_update", "_edit_update", _busy=False, check=AsyncMock(return_value=info()),
                            pull=self.pull, t=lambda key, **kw: key, _run_keyboard=lambda target: target,
                            _ctx={"userbot": "owner"}, _tasks=set(), _restart_soon=self.restart,
                            send_log=AsyncMock(), _git=AsyncMock(return_value=(0, SHA[:7], "")),
                            install_requirements=AsyncMock(return_value=(True, "")), redact=str, log=Mock())

    async def test_stale_target_cannot_apply(self):
        self.env["check"].return_value = info("b" * 40)
        await self.env["_update"](None, self.query, SHA)
        self.pull.assert_not_awaited()
        self.restart.assert_not_awaited()
        self.message.edit_caption.assert_awaited_with("upd.review_again", reply_markup=None)

    async def test_edits_existing_photo_and_restarts_even_if_final_edit_fails(self):
        self.message.edit_caption.side_effect = RuntimeError("edit unavailable")
        await self.env["_update"](None, self.query, SHA)
        await asyncio.sleep(0)
        self.pull.assert_awaited_once_with(info())
        self.restart.assert_awaited_once_with("owner")
        self.assertEqual(self.message.edit_caption.await_args_list[0].args[0], "upd.working")
        self.assertEqual(self.message.edit_caption.await_args_list[-1].args[0], "upd.done")

    async def test_transient_check_retains_retry_button(self):
        self.env["check"].return_value = None
        await self.env["_update"](None, self.query, SHA)
        self.message.edit_caption.assert_awaited_with("upd.retry_check", reply_markup=SHA)
        self.pull.assert_not_awaited()

    async def test_pip_failure_never_restarts(self):
        row = info()
        row["requirements"] = True
        self.env["check"].return_value = row
        self.env["install_requirements"].return_value = (False, "pip exit code 1")
        await self.env["_update"](None, self.query, SHA)
        self.restart.assert_not_awaited()
        self.message.edit_caption.assert_awaited_with("upd.pip_failed", reply_markup=None)


class RichEditTests(unittest.IsolatedAsyncioTestCase):
    async def test_rich_edit_reuses_photo_and_message_id(self):
        edit = AsyncMock()
        message = SimpleNamespace(chat=SimpleNamespace(id=-100123), id=42, edit_caption=AsyncMock())
        env = isolated("_edit_update", get_assistant=AsyncMock(return_value=("token","bot")),
                       _ctx={"userbot":"owner"}, state=SimpleNamespace(load=lambda:{
                           "release_notices":{"main":{"target":SHA,"chat":"-100123","rich_id":42,"photo_id":"photo-id"}}
                       }), _RICH_PHOTO='<img src="tg://photo?id=carbon"/>',
                       _rich_buttons=lambda target,premium,**kwargs: "retry " + target,
                       bot_edit_rich_notice=edit, log=Mock())
        await env["_edit_update"](message,"working",rich_target=SHA,reply_markup=None)
        edit.assert_awaited_once_with("token",-100123,42,'<img src="tg://photo?id=carbon"/>working',"photo-id")
        message.edit_caption.assert_not_awaited()
        await env["_edit_update"](message,"retry",rich_target=SHA,reply_markup=True)
        self.assertIn("retry "+SHA,edit.await_args.args[3])
