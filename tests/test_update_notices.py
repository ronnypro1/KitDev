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
        self.render = AsyncMock(return_value=b"png")
        self.add = AsyncMock()
        self.env = self.make_env()

    def save(self, data):
        self.data = copy.deepcopy(data)

    def make_env(self):
        return isolated("_notify_update", "_notice_markup", "_notice_record",
                        _busy=False, _notice_lock=asyncio.Lock(), state=self.state,
                        bot_send_photo=self.send, get_assistant=AsyncMock(return_value=("token", "bot")),
                        get_log_chat=AsyncMock(return_value=-100123), _render_update=self.render,
                        _caption=lambda row: "Verified " + row["target"], t=lambda key: key, _GUIDE_URL='https://darkangelbots.dev/kitdev/docs/index.html', _REPO_URL='https://github.com/ronnypro1/KitDev', _GITHUB_ICON='5933540612694347912',
                        add_bot_to_chat=self.add, log=Mock())

    async def test_photo_green_button_exact_commit_and_restart_dedupe(self):
        post = self.env["_notify_update"]
        self.assertEqual(await asyncio.gather(post(None, info()), post(None, info())), [True, False])
        self.send.assert_awaited_once()
        args = self.send.await_args.args
        self.assertEqual(args[1:4], (-100123, "kitdev-update.png", b"png"))
        self.assertEqual(self.send.await_args.kwargs["reply_markup"]["inline_keyboard"][0][0],
                         {"text": "⬆️ upd.run_btn", "callback_data": "upd:run:" + SHA, "style": "success"})
        links = self.send.await_args.kwargs["reply_markup"]["inline_keyboard"][1]
        self.assertEqual(links[0]["url"], "https://github.com/ronnypro1/KitDev/commit/" + SHA)
        self.assertEqual(links[0]["style"], "primary")
        self.assertEqual(links[0]["icon_custom_emoji_id"], "5933540612694347912")
        self.assertEqual(links[1]["url"], "https://darkangelbots.dev/kitdev/docs/index.html")
        self.assertEqual(self.data["unrelated"], {"example": 5})
        # Same persisted state, fresh watcher / process.
        self.assertFalse(await self.make_env()["_notify_update"](None, info()))
        self.assertTrue(await self.make_env()["_notify_update"](None, info("b" * 40)))
        self.assertEqual(self.send.await_count, 2)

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
        self.assertNotIn("icon_custom_emoji_id", self.send.await_args_list[2].kwargs["reply_markup"]["inline_keyboard"][1][0])
        self.assertEqual(self.send.await_args_list[2].kwargs["reply_markup"]["inline_keyboard"][0][0]["style"], "success")
        self.assertEqual(len(self.send.await_args.kwargs["reply_markup"]["inline_keyboard"][1]), 2)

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
