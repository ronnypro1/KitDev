"""Regression tests for the diagnostic's private rich message and fallback."""
import ast
import html
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, patch


class DiagnosticTableTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Isolate the renderer from Telegram sessions and plugin registration.
        path = Path(__file__).resolve().parents[1] / "kitdev/plugins/diagnostico.py"
        tree = ast.parse(path.read_text())
        fn = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "_send_report")
        namespace = {"html": html, "enums": SimpleNamespace(ParseMode=SimpleNamespace(HTML="html"))}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(path), "exec"), namespace)
        self.send = namespace["_send_report"]
        self.client = object()
        self.message = SimpleNamespace(edit_text=AsyncMock())
        self.inline = SimpleNamespace(send_rich_html=AsyncMock(return_value=True))
        self.core = ModuleType("kitdev.core")
        self.core.inline = self.inline

    async def test_compact_bordered_and_escaped(self):
        with patch.dict(sys.modules, {"kitdev.core": self.core}):
            await self.send(self.client, self.message, "KitDev & diagnóstico", [("RAM <RSS>", "589.9 MiB"), ("CPU", "1%")])
        args = self.inline.send_rich_html.await_args.args
        self.assertIs(args[0], self.client)
        self.assertIs(args[1], self.message)
        self.assertIn("<table bordered compact>", args[2])
        self.assertEqual(args[2].count("<tr>"), 2)
        self.assertIn("KitDev &amp; diagnóstico", args[2])
        self.assertIn("RAM &lt;RSS&gt;", args[2])
        self.message.edit_text.assert_not_awaited()

    async def test_fallback_when_rich_unavailable(self):
        self.inline.send_rich_html.return_value = False
        with patch.dict(sys.modules, {"kitdev.core": self.core}):
            await self.send(self.client, self.message, "KitDev", [("RAM", "589.9 MiB")])
        self.message.edit_text.assert_awaited_once_with("<b>KitDev</b>\n\n<b>RAM:</b> 589.9 MiB", parse_mode="html")

    async def test_fallback_when_assistant_raises(self):
        self.inline.send_rich_html.side_effect = RuntimeError("assistant unavailable")
        with patch.dict(sys.modules, {"kitdev.core": self.core}):
            await self.send(self.client, self.message, "KitDev", [("RAM", "589.9 MiB")])
        self.message.edit_text.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
