"""Offline regression tests for color routing and the native global-ban table."""
import ast
import html
import json
import re
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1]


def load_functions(path, names, ns, assignments=()):
    tree = ast.parse((ROOT / path).read_text())
    nodes = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
            node.decorator_list = []
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in assignments for target in node.targets
        ):
            nodes.append(node)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), path, "exec"), ns)
    return ns


class ColorsTests(unittest.TestCase):
    def test_palette(self):
        ns = load_functions("kitdev/core/welcome.py", {"_style", "_btn", "_menu", "_lang_menu"},
                            dict(re=re, t=lambda k: k, RED="red", GREEN="green", BLUE="blue",
                                 InlineKeyboardButton=lambda text, **kw: SimpleNamespace(text=text, **kw),
                                 InlineKeyboardMarkup=lambda rows: rows,
                                 i18n=SimpleNamespace(current=lambda: "es", LANGS={"es": "Español", "en": "English"})),
                            ("_RE_BACK", "_RE_RED", "_SENSITIVE_BUTTONS"))
        colors = {b.callback_data: b.style for row in ns["_menu"]() for b in row}
        self.assertEqual(colors, {"menu:language": "green", "menu:settings": "green",
                                 "menu:stats": "blue", "menu:broadcast": "red",
                                 "menu:timezone": "green", "avatar:change": "green"})
        self.assertEqual([row[0].style for row in ns["_lang_menu"]()], ["red", "green", "blue"])
        for data, color in (("set:pm", "green"), ("set:pm:on", "green"), ("set:pm:off", "red"),
                            ("set:sudo", "red"), ("set:db", "red"), ("set:home", "blue")):
            self.assertEqual(ns["_style"]("label", data), color)
        self.assertEqual(ns["_style"]("✅ Madrid", "tz:set:Europe/Madrid"), "red")


class GlobalBanTableTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.rows = [(i, f"User <{i}>", 'A & B <script>', 1700000000) for i in range(1, 13)]
        translations = json.loads((ROOT / "kitdev/locales/es.json").read_text())
        self.inline = SimpleNamespace(send_rich_html=AsyncMock(return_value=True))
        self.ns = load_functions("kitdev/plugins/gban.py", {"_mention", "_list_page", "gbans_cmd"},
                                 dict(html=html, datetime=datetime, PAGE_SIZE=10, MAX_REASON=200,
                                      t=lambda key, **kw: translations[key].format(**kw),
                                      _prefix=lambda message: ",", gban=SimpleNamespace(all_rows=lambda: self.rows),
                                      inline=self.inline, ParseMode=SimpleNamespace(HTML="html")))
        self.message = SimpleNamespace(command=["gbans"], edit_text=AsyncMock())

    async def test_native_table_and_escaping(self):
        await self.ns["gbans_cmd"](object(), self.message)
        rich = self.inline.send_rich_html.await_args.args[2]
        self.assertIn("<table bordered compact>", rich)
        self.assertEqual(rich.count("<tr>"), 11)
        self.assertIn("User &lt;1&gt;", rich)
        self.assertIn("A &amp; B &lt;script&gt;", rich)
        self.assertNotIn("<script>", rich)
        self.assertIn(",gbans 2", rich)
        self.message.edit_text.assert_not_awaited()

    async def test_page_two_fallback(self):
        self.message.command.append("2")
        self.inline.send_rich_html.return_value = False
        await self.ns["gbans_cmd"](object(), self.message)
        plain = self.message.edit_text.await_args.args[0]
        self.assertIn("User &lt;11&gt;", plain)
        self.assertIn("User &lt;12&gt;", plain)
        self.assertNotIn("User &lt;10&gt;", plain)
        self.assertEqual(self.message.edit_text.await_args.kwargs["parse_mode"], "html")

    async def test_invalid_page(self):
        self.message.command.append("3")
        await self.ns["gbans_cmd"](object(), self.message)
        self.inline.send_rich_html.assert_not_awaited()
        self.message.edit_text.assert_awaited_once()

    async def test_empty_list(self):
        self.rows.clear()
        await self.ns["gbans_cmd"](object(), self.message)
        self.inline.send_rich_html.assert_not_awaited()
        self.message.edit_text.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
