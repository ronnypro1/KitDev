import ast
import asyncio
import io
import logging
import os
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from kitdev.core.access import ActorFlows, confirmation_status, own_private
from kitdev.core.secrets import RedactingFormatter, redact

ROOT = Path(__file__).resolve().parents[1]


class PermissionTests(unittest.TestCase):
    def test_owner_only_cannot_be_delegated(self):
        tree = ast.parse((ROOT / "kitdev/core/sudo.py").read_text())
        names = {"OWNER_ONLY", "SUDO", "FULL", "allowed", "_clean", "LEGACY"}
        pieces = []
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                sub.id in names for target in node.targets for sub in ast.walk(target) if isinstance(sub, ast.Name)
            ) or isinstance(node, ast.FunctionDef) and node.name in names:
                pieces.append(node)
        namespace = {"allowed_commands": lambda uid: {"backup", "restore", "dev", "restart"}, "SNIP_SEND": "sendsnip"}
        exec(compile(ast.Module(body=pieces, type_ignores=[]), "<policy>", "exec"), namespace)
        for role in ["sudo", "full"]:
            for command in ["backup", "restore", "dev", "getdb", "setdb", "deldb", "listdb", "diagnostico", "migrate", "fullsudo", "install", "uninstall", "addons"]:
                self.assertFalse(namespace["allowed"](role, command, 17), (role, command))
            self.assertTrue(namespace["allowed"](role, "restart", 17))
        self.assertFalse(namespace["allowed"](None, "restart", 17))

    def test_confirmation_is_bound_and_expires(self):
        entry = {"actor": 1, "chat": -10, "at": time.time()}
        self.assertEqual(confirmation_status(entry, 2, -10, "yes", True, 30), "denied")
        self.assertEqual(confirmation_status(entry, 1, -11, "yes", True, 30), "denied")
        self.assertEqual(confirmation_status(entry, 1, -10, "go", True, 30), "denied")
        self.assertEqual(confirmation_status(entry, 1, -10, "yes", False, 30), "denied")
        self.assertEqual(confirmation_status(entry, 1, -10, "yes", True, 30), "ok")
        self.assertEqual(confirmation_status(None, 1, -10, "yes", True, 30), "expired")
        entry["at"] -= 31
        self.assertEqual(confirmation_status(entry, 1, -10, "yes", True, 30), "expired")

    def test_private_callback(self):
        actor = SimpleNamespace(id=5)
        self.assertTrue(own_private(SimpleNamespace(from_user=actor, message=SimpleNamespace(chat=SimpleNamespace(id=5)))))
        self.assertFalse(own_private(SimpleNamespace(from_user=actor, message=SimpleNamespace(chat=SimpleNamespace(id=-5)))))
        self.assertFalse(own_private(SimpleNamespace(from_user=actor, message=None)))

    def test_flow_isolation(self):
        flows = ActorFlows()
        async def run():
            entered = asyncio.Event()
            finish = asyncio.Event()
            @flows.bound
            async def handler(client, event):
                flows.current().update(mode=str(event.from_user.id), until=time.time()+60)
                if event.from_user.id == 1:
                    entered.set()
                    await finish.wait()
                    self.assertEqual(flows.current()["mode"], "1")
                else:
                    await entered.wait()
                    self.assertEqual(flows.current()["mode"], "2")
                    flows.reset()
                    finish.set()
            await asyncio.gather(*(handler(None, SimpleNamespace(from_user=SimpleNamespace(id=i))) for i in (1, 2)))
        asyncio.run(run())

    def test_credentials_and_traceback_redacted_preserving_hash(self):
        uri = "postgresql://user:password@localhost/db"
        token = "123456789:" + "a"*35
        pat = "github_pat_" + "a"*40
        digest = "a"*64
        fake_dev_key = "private-" + "key-123"  # Deliberately synthetic test fixture.
        with patch.dict(os.environ, {"DEV_KEY": fake_dev_key}):
            result = redact(f"{uri} {token} {pat} {fake_dev_key} {digest}")
            self.assertEqual(result, f"*** *** *** *** {digest}")
            handler = logging.StreamHandler(io.StringIO())
            handler.setFormatter(RedactingFormatter("%(message)s"))
            logger = logging.Logger("security-test")
            logger.addHandler(handler)
            try:
                raise ValueError(uri)
            except ValueError:
                logger.exception("failed: %s", token)
            output = handler.stream.getvalue()
            self.assertNotIn(uri, output)
            self.assertNotIn(token, output)
            self.assertIn("ValueError", output)
