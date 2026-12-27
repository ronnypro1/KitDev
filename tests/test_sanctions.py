"""Regresiones de sanciones sin conectarse a Telegram ni leer una sesión."""
import ast
import logging
import importlib.util
import json
import sys
import unittest
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
ES = json.loads((ROOT / "kitdev/locales/es.json").read_text())
EN = json.loads((ROOT / "kitdev/locales/en.json").read_text())


class Status(Enum):
    MEMBER = 1
    RESTRICTED = 2
    BANNED = 3
    LEFT = 4
    ADMINISTRATOR = 5
    OWNER = 6


class ChatType(Enum):
    GROUP = 1
    SUPERGROUP = 2
    FORUM = 3
    CHANNEL = 4


class Channel(SimpleNamespace):
    pass


class ChannelForbidden(SimpleNamespace):
    pass


class UpdateChannelParticipant(SimpleNamespace):
    pass


class ChannelParticipantCreator(SimpleNamespace):
    pass


class ChannelParticipantLeft(SimpleNamespace):
    pass


def module(name, **kwargs):
    obj = ModuleType(name)
    obj.__dict__.update(kwargs)
    return obj


def load_sanctions():
    locale = ES
    send = AsyncMock()
    telegram = SimpleNamespace(types=SimpleNamespace(
        Channel=Channel, ChannelForbidden=ChannelForbidden,
        UpdateChannelParticipant=UpdateChannelParticipant,
        ChannelParticipantCreator=ChannelParticipantCreator,
        ChannelParticipantLeft=ChannelParticipantLeft,
    ))
    utils = SimpleNamespace(get_channel_id=lambda n: -1000000000000 - n,
                            timestamp_to_datetime=lambda n: datetime.fromtimestamp(n, timezone.utc))
    core = module("kitdev.core", settings=SimpleNamespace(get=lambda k: True),
                  tz=SimpleNamespace(local_time=lambda: "now", current=lambda: "UTC"))
    mods = {
        "pyrogram": module("pyrogram", raw=telegram, utils=utils),
        "pyrogram.enums": module("pyrogram.enums", ChatMemberStatus=Status, ChatType=ChatType),
        "pyrogram.types": module("pyrogram.types", Chat=SimpleNamespace, ChatMember=SimpleNamespace,
                                 ChatMemberUpdated=SimpleNamespace),
        "kitdev.core": core,
        "kitdev.core.i18n": module("kitdev.core.i18n", t=lambda k, **kw: locale[k].format(**kw)),
        "kitdev.core.logs": module("kitdev.core.logs", send_log=send),
    }
    spec = importlib.util.spec_from_file_location("sanctions_tested", ROOT / "kitdev/core/sanctions.py")
    obj = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, mods):
        spec.loader.exec_module(obj)
    return obj, send


class SanctionsTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.s, self.send = load_sanctions()
        self.me = SimpleNamespace(id=42, is_self=True)
        self.actor = SimpleNamespace(id=7, first_name="Admin", is_self=False)
        self.client = SimpleNamespace(me=self.me, get_chat_member=AsyncMock())
        self.chat = SimpleNamespace(id=-1000000000017, type=ChatType.SUPERGROUP, title="Test & chat")
        self.epoch = datetime.fromtimestamp(0, timezone.utc)

    def channel(self, banned=None, **kw):
        return Channel(id=17, title="Test & chat", megagroup=True, banned_rights=banned, **kw)

    def member(self, denied=()):
        return SimpleNamespace(status=Status.RESTRICTED if denied else Status.MEMBER, user=self.me,
                               permissions=SimpleNamespace(**{attr: key not in denied for attr, key in self.s.PERMS}),
                               until_date=self.epoch, restricted_by=self.actor)

    def update(self, old, new):
        return SimpleNamespace(chat=self.chat, from_user=self.actor, date=datetime.now(timezone.utc),
                               old_chat_member=old, new_chat_member=new)

    async def test_quick_revoke_restore_revoke_and_duplicate(self):
        normal, restricted = self.member(), self.member(("messages", "photos"))
        await self.s.notify(self.client, self.update(normal, restricted))
        await self.s.notify(self.client, self.update(normal, restricted))  # mismo evento duplicado
        await self.s.notify(self.client, self.update(restricted, normal))
        await self.s.notify(self.client, self.update(normal, restricted))  # nuevo cambio legítimo
        self.assertEqual(self.send.await_count, 3)
        titles = [call.args[1].split("\n")[0] for call in self.send.await_args_list]
        self.assertEqual(titles, [ES["sanc.title.permissions_removed"], ES["sanc.title.permissions_restored"],
                                  ES["sanc.title.permissions_removed"]])

    async def test_raw_channel_revoke_even_if_member_lookup_stale(self):
        await self.s._watch(self.client, self.channel(), baseline=True)
        self.client.get_chat_member.return_value = self.member()  # Telegram aún devuelve el estado anterior
        await self.s._watch(self.client, self.channel(SimpleNamespace(send_plain=True, send_photos=True, until_date=0)))
        self.assertEqual(self.send.await_count, 1)
        self.assertIn("No puedes", self.send.await_args.args[1])
        self.assertIn("Siempre", self.send.await_args.args[1])
        self.assertIn("Telegram no lo indica", self.send.await_args.args[1])
        await self.s._watch(self.client, self.channel())
        self.assertEqual(self.send.await_count, 2)
        self.assertIn("Ahora puedes", self.send.await_args.args[1])

    async def test_min_and_default_permissions_are_not_personal(self):
        await self.s._watch(self.client, self.channel(), baseline=True)
        await self.s._watch(self.client, self.channel(min=True, banned_rights_unused=True))
        await self.s._watch(self.client, self.channel(default_banned_rights=SimpleNamespace(send_plain=True)))
        self.assertEqual(self.send.await_count, 0)

    async def test_raw_participant_and_high_level_do_not_duplicate(self):
        normal, restricted = self.member(), self.member(("messages",))
        await self.s.notify(self.client, self.update(normal, restricted))
        update = UpdateChannelParticipant(channel_id=17, user_id=42, actor_id=7, date=1234,
                                          prev_participant=SimpleNamespace(),
                                          new_participant=SimpleNamespace(banned_rights=SimpleNamespace(send_plain=True, until_date=0)))
        await self.s.on_raw(self.client, update, {7: self.actor}, {17: self.channel()})
        self.assertEqual(self.send.await_count, 1)

    async def test_partial_changes_and_real_table(self):
        old, new = self.member(("messages", "photos")), self.member(("messages", "videos"))
        update = self.update(old, new)
        info = self.s.classify(update)
        rich = self.s.format_notice(info, rich=True)
        self.assertIn("<table bordered compact>", rich)
        self.assertIn("<tr>", rich)
        self.assertNotIn("<pre>", rich)
        self.assertEqual(rich.count("Fotos"), 1)
        self.assertEqual(rich.count("Videos"), 1)
        self.assertEqual(rich.count("Mensajes"), 1)
        self.assertIn("Test &amp; chat", rich)
        await self.s.notify(self.client, update)
        self.assertTrue(self.send.await_args.kwargs["disable_web_page_preview"])
        self.assertEqual(self.send.await_args.kwargs["rich_html"], rich)

    async def test_duration_only_and_expiry(self):
        # Epoch de Telegram: indefinido y nunca se considera una expiración automática.
        old = self.member(("messages",))
        self.assertIsNone(self.s._until(old))
        self.s._remember(self.chat.id, old)
        await self.s._watch(self.client, self.channel())
        self.assertEqual(self.send.await_count, 1)
        expired = self.member(("messages",))
        expired.until_date = datetime.now(timezone.utc) - timedelta(seconds=2)
        self.s._remember(self.chat.id, expired)
        await self.s._watch(self.client, self.channel())
        self.assertEqual(self.send.await_count, 1)

    def test_native_date_in_both_formats_and_duration(self):
        date = datetime(2026, 12, 21, 4, 22, tzinfo=timezone.utc)
        until = date + timedelta(hours=1)
        info = dict(kind="restrict", chat=self.chat, actor=self.actor,
                    denied=["messages"], date=date, until=until)
        with patch.object(self.s.time, "time", return_value=date.timestamp()):
            for rich in (False, True):
                notice = self.s.format_notice(info, rich=rich)
                self.assertIn(f'<tg-time unix="{int(date.timestamp())}" format="Dt">21/12/2026 04:22</tg-time>', notice)
                self.assertIn(f'<tg-time unix="{int(until.timestamp())}" format="Dt">21/12/2026 05:22</tg-time>', notice)
            offset = date.astimezone(timezone(timedelta(hours=-5)))
            self.assertEqual(self.s._date_html(date), self.s._date_html(offset))
            info["until"] = None
            notice = self.s.format_notice(info, rich=True)
            self.assertIn("Siempre", notice)
            self.assertEqual(notice.count("<tg-time "), 1)
            out_of_range = date + timedelta(days=1099)
            self.assertNotIn("<tg-time", self.s._date_html(out_of_range))

    def test_missing_timezone_data_preserves_date_format(self):
        date = datetime(2026, 12, 21, 4, 22, tzinfo=timezone.utc)
        with patch.object(self.s.tz, "current", return_value="America/Guayaquil"), \
                patch.object(self.s, "ZoneInfo", side_effect=OSError("timezone unavailable")):
            self.assertEqual(self.s._local(date), "21/12/2026 04:22")
        with patch.object(self.s, "ZoneInfo", side_effect=AssertionError("UTC must not load zone data")):
            self.assertEqual(self.s._local(date), "21/12/2026 04:22")

    def test_absent_date_uses_current_time(self):
        from datetime import datetime as real_datetime
        before = int(real_datetime.now(timezone.utc).timestamp())
        rendered = self.s._date_html(None)
        after = int(real_datetime.now(timezone.utc).timestamp())
        self.assertRegex(rendered, r'^<tg-time unix="[0-9]+" format="Dt">')
        stamp = int(rendered.split('"')[1])
        self.assertLessEqual(before, stamp)
        self.assertLessEqual(stamp, after)

    def test_locales_have_matching_keys(self):
        self.assertEqual({k for k in ES if k.startswith("sanc.")}, {k for k in EN if k.startswith("sanc.")})


class RichDeliveryTest(unittest.IsolatedAsyncioTestCase):
    def functions(self, path, names, env):
        tree = ast.parse((ROOT / path).read_text())
        nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
        exec(compile(ast.Module(body=nodes, type_ignores=[]), path, "exec"), env)
        return env

    async def test_bot_api_sends_rich_message(self):
        api = AsyncMock()
        env = self.functions("kitdev/core/assistant.py", {"bot_send_rich"}, {"_api": api, "json": json})
        await env["bot_send_rich"]("token", -1, "<table bordered compact></table>")
        self.assertEqual(api.await_args.args[1], "sendRichMessage")
        self.assertTrue(json.loads(api.await_args.kwargs["rich_message"])["skip_entity_detection"])

    async def test_rich_delivery_fallback_only_when_rejected(self):
        bot_send = AsyncMock()
        rich = AsyncMock()
        client = SimpleNamespace(send_rich_message=rich)
        env = self.functions("kitdev/core/logs.py", {"_send_rich_notice"}, {
            "bot_send_rich": bot_send, "add_bot_to_chat": AsyncMock(), "HTTPError": HTTPError,
            "RPCError": type("RPCError", (Exception,), {}), "log": logging.getLogger("test"),
        })
        sender = env["_send_rich_notice"]
        self.assertTrue(await sender(client, "token", "bot", 1, "<p>Test</p>"))
        self.assertEqual(rich.await_count, 0)
        bot_send.side_effect = HTTPError("https://example.invalid", 400, "unsupported", {}, None)
        with patch.dict(sys.modules, {"pyrogram.types": module("pyrogram.types", InputRichMessage=SimpleNamespace)}):
            self.assertTrue(await sender(client, "token", "bot", 1, "<p>Test</p>"))
        self.assertEqual(rich.await_count, 1)
        bot_send.side_effect = TimeoutError()
        self.assertIsNone(await sender(client, "token", "bot", 1, "<p>Test</p>"))
        self.assertEqual(rich.await_count, 1)  # no reenviar si pudo haber sido entregado


if __name__ == "__main__":
    unittest.main()
