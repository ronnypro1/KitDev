"""Offline tests for custom-channel trust and provenance; no Telegram account required."""
import copy
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class CustomAddonTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = {}
        self.loads = []
        self.failure = None
        self.modules = patch.dict(sys.modules)
        self.modules.start()
        self.addCleanup(self.modules.stop)
        root = types.ModuleType("kitdev")
        core = types.ModuleType("kitdev.core")
        root.core = core
        sys.modules.update({"kitdev": root, "kitdev.core": core})

        def stub(name, **attrs):
            mod = types.ModuleType(name)
            mod.__dict__.update(attrs)
            sys.modules[name] = mod
            if name.startswith("kitdev.core."):
                setattr(core, name.rsplit(".", 1)[-1], mod)
            return mod

        def load(name):
            spec = importlib.util.spec_from_file_location("kitdev.core." + name, ROOT / "kitdev/core" / (name + ".py"))
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            setattr(core, name, module)
            spec.loader.exec_module(module)
            return module

        def save(data):
            self.data = copy.deepcopy(data)

        def load_addon(path):
            self.loads.append(path.read_bytes())
            if path.read_bytes() == self.failure:
                self.loader.FAILED["addon " + path.stem] = "test failure"
                return False
            return True

        async def send_log(*args):
            pass

        self.loader = stub("kitdev.core.loader", ADDONS_DIR=Path(self.tmp.name), FAILED={},
                           plugin_names=lambda: ["native"], unload_addon=lambda name: None,
                           load_addon=load_addon)
        stub("kitdev.config", ADDONS=True, ADDONS_CHANNEL="official")
        stub("kitdev.core.db", get_key=lambda key: None)
        stub("kitdev.core.state", load=lambda: copy.deepcopy(self.data), save=save)
        self.scanner = stub("kitdev.core.scanner", MAX_SIZE=1024,
                            scan=lambda s: {"error": None, "commands": [], "findings": []})
        stub("kitdev.core.decorators", HELP={}, PLUGINS={})
        stub("kitdev.core.errors", report=lambda *a, **kw: None)
        stub("kitdev.core.logs", send_log=send_log)
        self.registry = load("addon_channels")
        load("addon_signatures")
        load("addon_policy")
        load("addon_notices")
        self.addons = load("addons")
        self.custom = load("custom_addons")
        self.registry.register(-1001, "One", -1000)
        self.registry.register(-1002, "Two", -1000)

    async def install(self, name="test", channel=-1001, data=b"x=1\n", automatic=False, restore=False, msg=1, official=()):
        async def download(*a, **kw):
            return types.SimpleNamespace(getvalue=lambda: data)
        client = types.SimpleNamespace(download_media=download)
        message = types.SimpleNamespace(id=msg, edit_date=None, document=types.SimpleNamespace(file_size=len(data)))
        return await self.custom._install_one(client, channel, name, message, set(official), automatic, restore)

    async def test_auto_requires_opt_in(self):
        self.assertEqual((await self.install(automatic=True))[1][0], "disabled")
        self.registry.set_auto(-1001, True)
        self.assertEqual((await self.install(automatic=True))[0], "new")

    async def test_collisions(self):
        self.assertEqual((await self.install(name="native"))[1][0], "builtin")
        self.assertEqual((await self.install(name="official", official=["official"]))[1][0], "official")
        (self.loader.ADDONS_DIR / "manual.py").write_bytes(b"manual")
        self.assertEqual((await self.install(name="manual"))[1][0], "manual")
        self.assertEqual((await self.install())[0], "new")
        self.assertEqual((await self.install(channel=-1002))[1][0], "channel")

    async def test_update_rollback_and_exact_bytes(self):
        original = b"x=1\r\n"
        self.assertEqual((await self.install(data=original))[0], "new")
        self.failure = b"broken"
        self.assertEqual((await self.install(data=self.failure, msg=2))[1][0], "load")
        self.assertEqual((self.loader.ADDONS_DIR / "test.py").read_bytes(), original)
        self.assertEqual(self.loads[-1], original)
        self.assertEqual(self.registry.tracked()["test"]["msg"], 1)
        self.assertEqual((await self.install(data=b"x=2", msg=2))[0], "updated")

    async def test_remove_preserves_source(self):
        await self.install()
        self.addons.mark_removed("test")
        (self.loader.ADDONS_DIR / "test.py").unlink()
        self.assertEqual((await self.install())[0], "ok")
        self.registry.remove(-1001)
        self.assertEqual((await self.install(channel=-1002))[1][0], "channel")
        self.registry.register(-1001, "One", -1000)
        self.assertEqual((await self.install(restore=True))[0], "new")

    async def test_official_tombstone_keeps_version(self):
        self.data[self.addons.TRACK_KEY] = {"signed": {"version": "2.0.0", "sha256": "abc"}}
        self.addons.mark_removed("signed")
        self.assertTrue(self.addons.clear_removed("signed"))
        self.assertEqual(self.addons._tracked()["signed"]["version"], "2.0.0")
        self.assertTrue(self.addons.reserved("signed"))

    async def test_reject_official_signature_envelope_in_external_channel(self):
        result = await self.install(data=b"# kitdev-signature-v1 {}\nx=1")
        self.assertEqual(result[1][0], "official")
        self.assertFalse(self.loads)

    async def test_high_risk_and_stale_post(self):
        self.scanner.scan = lambda s: {"error": None, "commands": [], "findings": [("high", 1, "test")]}
        self.assertEqual((await self.install())[1][0], "review")
        self.scanner.scan = lambda s: {"error": None, "commands": [], "findings": []}
        await self.install(msg=2)
        self.assertEqual((await self.install(msg=1))[1][0], "older")

    async def test_fail_closed_if_official_unavailable(self):
        async def get_chat(ref):
            raise RuntimeError("unavailable")
        client = types.SimpleNamespace(get_chat=get_chat)
        with self.assertRaises(RuntimeError):
            await self.custom.sync(client, -1001)
        self.assertFalse(self.loads)

    async def test_reject_official_and_non_channel_registration(self):
        with self.assertRaises(ValueError):
            self.registry.register(-1000, "Official", -1000)

        async def get_chat(ref):
            return types.SimpleNamespace(id=-1000 if ref == "official" else -1003,
                                         title=ref, type="channel" if ref == "official" else "group")
        with self.assertRaises(ValueError):
            await self.custom.register(types.SimpleNamespace(get_chat=get_chat), "group")


if __name__ == "__main__":
    unittest.main()


