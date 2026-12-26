"""Exercise real loader and synchronization with generated test-only signing keys."""
import asyncio
import copy
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT = Path(__file__).resolve().parents[1]


class OfficialPolicyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = {}
        self.runs = []
        self.notices = []
        self.errors = []
        self.key = Ed25519PrivateKey.generate()
        self.public = self.key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
        env = patch.dict(os.environ, {"KITDEV_ADDON_PUBLIC_KEY": self.public})
        env.start()
        self.addCleanup(env.stop)
        modules = patch.dict(sys.modules)
        modules.start()
        self.addCleanup(modules.stop)

        root = types.ModuleType("kitdev")
        core = types.ModuleType("kitdev.core")
        root.core = core
        plugins = types.ModuleType("kitdev.plugins")
        plugins.__path__ = []
        root.plugins = plugins
        sys.modules.update({"kitdev": root, "kitdev.core": core, "kitdev.plugins": plugins})

        def stub(name, **attrs):
            mod = types.ModuleType("kitdev.core." + name)
            mod.__dict__.update(attrs)
            sys.modules[mod.__name__] = mod
            setattr(core, name, mod)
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

        async def send_log(*args, **kwargs):
            self.notices.append((args, kwargs))

        config = types.ModuleType("kitdev.config")
        config.ADDONS = True
        config.ADDONS_CHANNEL = "official"
        sys.modules[config.__name__] = config
        stub("db", get_key=lambda key: None)
        stub("state", load=lambda: copy.deepcopy(self.data), save=save, runs=self.runs)
        stub("decorators", ADDON_PREFIX="kitdev_addon_", HELP={}, PLUGINS={}, forget=lambda module: None)
        stub("errors", report=lambda e, *a, **kw: self.errors.append(e))
        stub("logs", send_log=send_log)
        self.scanner = stub("scanner", MAX_SIZE=200 * 1024,
                            scan=lambda s: {"error": None, "commands": [], "findings": []})
        self.signatures = load("addon_signatures")
        self.policy = load("addon_policy")
        # Use ephemeral signing keys for tests; the production pin is never replaced on disk.
        self.release_pin = self.policy.OFFICIAL_PUBLIC_KEY_HEX
        self.policy.OFFICIAL_PUBLIC_KEY_HEX = self.public
        self.registry = load("addon_channels")
        self.loader = load("loader")
        self.loader.ADDONS_DIR = Path(self.tmp.name)
        load("addon_notices")
        self.addons = load("addons")

    def raw(self, version="1.0.0", label="first", name="paste", key=None, source=None):
        if source is None:
            source = f"from kitdev.core import state\nstate.runs.append({label!r})\n".encode()
        return self.signatures.sign(source, name, version, key or self.key)

    def startup(self, raw, name="paste"):
        path = self.loader.ADDONS_DIR / (name + ".py")
        path.write_bytes(raw)
        return self.loader.load_addon(path)

    async def sync(self, raw, name="paste", msg=1):
        async def download(*args, **kwargs):
            return types.SimpleNamespace(getvalue=lambda: raw)
        client = types.SimpleNamespace(download_media=download)
        message = types.SimpleNamespace(id=msg, edit_date=None, document=types.SimpleNamespace(file_size=len(raw)))
        return await self.addons._install_one(client, name, message)

    def test_runtime_official_status_is_not_stale_state(self):
        self.data[self.policy.TRACK_KEY] = {"paste": {"version": "1.0.0", "sha256": "old"}}
        self.assertEqual(self.loader.official_status(), ({}, set()))
        self.data.clear()
        self.assertTrue(self.startup(self.raw()))
        verified, blocked = self.loader.official_status()
        self.assertEqual(verified["paste"]["version"], "1.0.0")
        self.assertFalse(blocked)
        self.loader.unload_addon("paste")
        self.assertEqual(self.loader.official_status(), ({}, set()))
        self.assertFalse(self.startup(self.raw() + b"# modified"))
        self.assertEqual(self.loader.official_status(), ({}, {"paste"}))

    async def test_sync_log_deduplicates_rejection_and_reports_recovery(self):
        rejected = [("paste", "skip", ("signature", "private diagnostic"))]
        async def sync_rejected(client):
            return rejected
        with patch.object(self.addons, "sync", sync_rejected):
            await self.addons.run(None)
            await self.addons.run(None)
            self.assertEqual(len(self.notices), 1)
            self.assertIn("Bloqueado", self.notices[0][0][1])
            self.assertNotIn("private diagnostic", self.notices[0][0][1])
            self.assertIn("<table bordered compact>", self.notices[0][1]["rich_html"])
            await self.addons.run(None, quiet=False)
            self.assertEqual(len(self.notices), 2)
        self.assertTrue(self.startup(self.raw()))
        async def sync_installed(client):
            return [("paste", "new", ".paste")]
        with patch.object(self.addons, "sync", sync_installed):
            await self.addons.run(None)
        self.assertIn("Firma válida", self.notices[-1][0][1])
        self.assertIn("1.0.0", self.notices[-1][0][1])
        self.assertIn("SHA-256", self.notices[-1][0][1])
        with patch.object(self.addons, "sync", sync_rejected):
            await self.addons.run(None)
        self.assertEqual(len(self.notices), 4)

    def test_expected_signature_rejection_is_not_reported_as_crash(self):
        self.assertFalse(self.startup(b"unsigned"))
        self.assertFalse(self.errors)
        self.assertIn("Falta la cabecera", self.loader.FAILED["addon paste"])
        self.assertTrue(self.startup(self.raw()))
        self.assertFalse(self.loader.FAILED)
        self.assertEqual(self.loader.loaded_count(), 1)

    async def test_sync_rejection_marks_missing_addon_without_blocking_valid_live_version(self):
        signed = self.raw()
        self.assertEqual((await self.sync(signed))[0], "new")
        async def latest(client):
            return {"paste": object(), "quote": object()}, []
        async def rejected(client, name, message):
            return "skip", ("signature", "Falta la cabecera de firma o no es válida")
        with patch.object(self.addons, "_latest", latest), patch.object(self.addons, "_install_one", rejected):
            await self.addons.sync(None)
        verified, blocked = self.loader.official_status()
        self.assertEqual(set(verified), {"paste"})
        self.assertEqual(blocked, {"quote"})

    async def test_initial_sync_wait_is_bounded_and_reports_final_state(self):
        self.addons._initial_sync = asyncio.Event()
        self.assertEqual(await self.addons.wait_initial_sync(timeout=0.001), "pending")
        self.assertFalse(self.addons._initial_sync.is_set())
        async def initial(client):
            self.assertTrue(self.startup(self.raw()))
            return "complete"
        async def custom(client):
            pass
        mod = types.ModuleType("kitdev.core.custom_addons")
        mod.auto = custom
        with patch.dict(sys.modules, {"kitdev.core.custom_addons": mod}), \
             patch.object(self.addons, "_auto_official", initial), \
             patch.object(self.addons, "INITIAL_DELAY", 0):
            task = self.addons.start_auto(None)
            try:
                self.assertEqual(await self.addons.wait_initial_sync(timeout=1), "complete")
                verified, blocked = self.loader.official_status()
                self.assertEqual(set(verified), {"paste"})
                self.assertFalse(blocked)
            finally:
                self.addons.stop_auto()
                with self.assertRaises(asyncio.CancelledError):
                    await task

    async def test_initial_sync_failure_distinguished_from_success(self):
        async def failed(client):
            raise self.addons.SyncError("network")
        with patch.object(self.addons, "run", failed):
            self.assertEqual(await self.addons._auto_official(None), "failed")

    def test_startup_valid_remembers_version(self):
        self.assertTrue(self.startup(self.raw()))
        self.assertEqual(self.runs, ["first"])
        self.assertEqual(self.data[self.policy.TRACK_KEY]["paste"]["version"], "1.0.0")
        self.assertTrue(self.loader.addon_loaded("paste"))

    def test_startup_unsigned_blocked_even_without_state(self):
        raw = b"from kitdev.core import state\nstate.runs.append('unsigned')\n"
        self.assertFalse(self.startup(raw))
        self.assertFalse(self.runs)
        self.assertEqual((self.loader.ADDONS_DIR / "paste.py").read_bytes(), raw)

    def test_startup_missing_key_blocked_even_if_signed(self):
        self.policy.OFFICIAL_PUBLIC_KEY_HEX = ""
        self.assertFalse(self.startup(self.raw()))
        self.assertFalse(self.runs)

    def test_startup_tampered_and_wrong_key(self):
        self.assertFalse(self.startup(self.raw() + b"# changed"))
        self.assertFalse(self.startup(self.raw(key=Ed25519PrivateKey.generate())))
        self.assertFalse(self.runs)

    def test_startup_wrong_name(self):
        self.assertFalse(self.startup(self.raw(name="typewriter")))
        self.assertFalse(self.runs)

    def test_startup_rollback_and_reused_version(self):
        self.assertTrue(self.startup(self.raw("2.0.0")))
        self.loader.unload_addon("paste")
        self.assertFalse(self.startup(self.raw("1.0.0", "old")))
        self.assertFalse(self.startup(self.raw("2.0.0", "changed")))
        self.assertEqual(self.runs, ["first"])

    def test_startup_removed_file_is_not_executed(self):
        self.assertTrue(self.startup(self.raw()))
        self.loader.unload_addon("paste")
        self.addons.mark_removed("paste")
        self.assertFalse(self.startup(self.raw()))
        self.assertEqual(self.runs, ["first"])

    def test_untracked_legacy_manual_addon_still_loads(self):
        self.policy.OFFICIAL_PUBLIC_KEY_HEX = ""
        self.assertTrue(self.startup(b"from kitdev.core import state\nstate.runs.append('manual')", "personal"))
        self.assertEqual(self.runs, ["manual"])

    def test_release_pin_valid(self):
        self.policy.OFFICIAL_PUBLIC_KEY_HEX = self.release_pin
        self.assertEqual(len(self.policy.public_key()), 32)
        self.assertEqual(self.policy.public_key().hex(), self.release_pin)

    def test_invalid_pin_never_falls_back_to_environment(self):
        self.policy.OFFICIAL_PUBLIC_KEY_HEX = ""
        self.assertEqual(os.environ["KITDEV_ADDON_PUBLIC_KEY"], self.public)
        self.assertFalse(self.startup(self.raw()))
        self.assertFalse(self.runs)

    def test_pinned_key_cannot_be_overridden(self):
        self.policy.OFFICIAL_PUBLIC_KEY_HEX = self.public
        os.environ["KITDEV_ADDON_PUBLIC_KEY"] = Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
        self.assertTrue(self.startup(self.raw()))
        self.assertEqual(self.runs, ["first"])

    def test_startup_static_high_risk_blocked(self):
        self.scanner.scan = lambda s: {"error": None, "commands": [], "findings": [("high", 1, "risk")]}
        self.assertFalse(self.startup(self.raw()))
        self.assertFalse(self.runs)

    def test_startup_signed_unknown_name_is_verified(self):
        self.assertFalse(self.startup(self.raw(name="newaddon", key=Ed25519PrivateKey.generate()), "newaddon"))
        self.assertTrue(self.startup(self.raw(name="newaddon"), "newaddon"))
        self.assertEqual(self.runs, ["first"])

    async def test_sync_rejects_unsigned_and_missing_key(self):
        self.assertEqual((await self.sync(b"untrusted"))[1][0], "signature")
        self.policy.OFFICIAL_PUBLIC_KEY_HEX = ""
        self.assertEqual((await self.sync(self.raw()))[1][0], "signature")
        self.assertFalse(self.runs)
        self.assertFalse((self.loader.ADDONS_DIR / "paste.py").exists())

    async def test_sync_migrates_existing_legacy_official(self):
        self.data[self.policy.TRACK_KEY] = {"paste": {"msg": 1, "edit": 0}}
        path = self.loader.ADDONS_DIR / "paste.py"
        path.write_bytes(b"old unsigned")
        self.assertEqual((await self.sync(self.raw(), msg=2))[0], "updated")
        self.assertEqual(self.runs, ["first"])
        self.assertEqual(self.data[self.policy.TRACK_KEY]["paste"]["version"], "1.0.0")

    async def test_sync_noop_does_not_skip_unloaded_file(self):
        signed = self.raw()
        self.assertEqual((await self.sync(signed))[0], "new")
        self.assertEqual((await self.sync(signed))[0], "ok")
        self.loader.unload_addon("paste")
        self.assertEqual((await self.sync(signed))[0], "updated")
        self.assertEqual(self.runs, ["first", "first"])

    async def test_failed_update_restores_old_signed_bytes(self):
        signed = self.raw()
        self.assertEqual((await self.sync(signed))[0], "new")
        broken = self.raw("2.0.0", source=b"raise RuntimeError('load failed')\n")
        self.assertEqual((await self.sync(broken, msg=2))[1][0], "load")
        self.assertEqual((self.loader.ADDONS_DIR / "paste.py").read_bytes(), signed)
        self.assertEqual(self.data[self.policy.TRACK_KEY]["paste"]["version"], "1.0.0")
        self.assertEqual(self.runs, ["first", "first"])

    async def test_sync_rejects_rollback_after_uninstall(self):
        self.assertEqual((await self.sync(self.raw("2.0.0")))[0], "new")
        self.loader.unload_addon("paste")
        (self.loader.ADDONS_DIR / "paste.py").unlink()
        self.addons.mark_removed("paste")
        self.assertTrue(self.addons.clear_removed("paste"))
        self.assertEqual((await self.sync(self.raw("1.0.0", "old"), msg=2))[1][0], "signature")
        self.assertEqual(self.runs, ["first"])


if __name__ == "__main__":
    unittest.main()


