"""Regressions from the public Termux installation (no Telegram/PyPI needed)."""
import asyncio
import os
import importlib.util
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from kitdev.core.lifecycle import run_client
from tools import install_dependencies as deps

ROOT = Path(__file__).resolve().parents[1]


class AcceleratorTests(unittest.TestCase):
    def install_with_results(self, platform, results, native=False):
        calls = []
        results = iter(results)

        def call(args):
            content = Path(args[-1]).read_text() if "-r" in args else None
            calls.append((args, content))
            return next(results)

        with patch.object(deps.sys, "platform", platform), \
                patch.object(deps, "native_crypto_ready", return_value=native), \
                patch.object(deps.subprocess, "call", side_effect=call):
            result = deps.install(termux=platform == "android")
        return result, calls

    def test_android_uses_signed_tgcrypto_without_implicit_kuricrypt_or_uvloop(self):
        result, calls = self.install_with_results("android", [0, 0, 0], native=True)
        self.assertEqual(result, 0)
        self.assertEqual(len(calls), 3)
        core, tgcrypto, check = calls
        self.assertIn("kurigram==2.2.28", core[1])
        for name in ("kurigram[fast]", "kuricrypt", "tgcrypto==", "uvloop==", "cryptography=="):
            self.assertNotIn(name, core[1])
        self.assertIn("Pillow==13.0.0", core[1])
        lock = (ROOT / "requirements.txt").read_text()
        original = next(line for line in lock.splitlines() if line.startswith("tgcrypto=="))
        self.assertIn(original, tgcrypto[1].splitlines())
        self.assertIn("--require-hashes", tgcrypto[0])
        self.assertNotIn("--only-binary=:all:", tgcrypto[0])
        self.assertEqual(check[0][-1], "check")

    def test_uvloop_failure_does_not_remove_or_retry_tgcrypto(self):
        result, calls = self.install_with_results("linux", [0, 0, 1, 0])
        self.assertEqual(result, 0)
        self.assertEqual(len(calls), 4)
        self.assertIn("tgcrypto==", calls[1][1])
        self.assertNotIn("uvloop==", calls[1][1])
        self.assertIn("uvloop==", calls[2][1])
        self.assertNotIn("tgcrypto==", calls[2][1])
        self.assertEqual(calls[-1][0][-1], "check")

    def test_tgcrypto_failure_does_not_block_uvloop(self):
        result, calls = self.install_with_results("linux", [0, 1, 0, 0])
        self.assertEqual(result, 0)
        self.assertIn("uvloop==", calls[2][1])

    def test_required_failure_stops_before_optional_install(self):
        result, calls = self.install_with_results("android", [7], native=True)
        self.assertEqual(result, 7)
        self.assertEqual(len(calls), 1)

    def test_pip_check_failure_is_not_hidden(self):
        result, calls = self.install_with_results("android", [0, 0, 2])
        self.assertEqual(result, 2)

    def test_optional_missing_or_duplicate_lock_rejected(self):
        for data in ("", "tgcrypto==1\ntgcrypto==2\n"):
            with self.assertRaises(ValueError):
                deps.optional_lock(data, "tgcrypto")


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_handler_is_not_replaced_or_restored_as_none(self):
        client = AsyncMock()
        installed = {}

        def set_handler(number, handler):
            old = installed.get(number, signal.default_int_handler)
            self.assertIsNotNone(handler)
            self.assertEqual(number, signal.SIGINT)
            installed[number] = handler
            return old

        async def start():
            installed[signal.SIGINT](signal.SIGINT, None)

        client.start.side_effect = start
        with patch("kitdev.core.lifecycle.signal.getsignal",
                   side_effect=lambda number: signal.default_int_handler if number == signal.SIGINT else None), \
                patch("kitdev.core.lifecycle.signal.signal", side_effect=set_handler):
            await asyncio.wait_for(run_client(client), 1)
        client.start.assert_awaited_once()
        client.stop.assert_awaited_once()
        self.assertIs(installed[signal.SIGINT], signal.default_int_handler)

    async def test_stop_on_coroutine_cancellation_after_start(self):
        client = AsyncMock()
        started = asyncio.Event()

        async def start():
            started.set()

        client.start.side_effect = start
        task = asyncio.create_task(run_client(client))
        await started.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        client.stop.assert_awaited_once()

    async def test_start_failure_is_not_reported_as_success(self):
        client = AsyncMock()
        client.start.side_effect = RuntimeError("offline")
        with self.assertRaisesRegex(RuntimeError, "offline"):
            await run_client(client)
        client.stop.assert_not_awaited()

    @unittest.skipUnless(os.name == "posix", "POSIX process signals")
    async def test_real_sigint_and_sigterm(self):
        code = """
import asyncio
import os
import signal
import sys
from kitdev.core.lifecycle import run_client
class Client:
    async def start(self):
        print("START", flush=True)
        asyncio.get_running_loop().call_soon(os.kill, os.getpid(), getattr(signal, sys.argv[1]))
    async def stop(self):
        print("STOP", flush=True)
asyncio.run(run_client(Client()))
print("EXIT", flush=True)
"""
        for name in ("SIGINT", "SIGTERM"):
            with self.subTest(signal=name):
                result = subprocess.run([sys.executable, "-c", code, name], cwd=ROOT,
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), ["START", "STOP", "EXIT"])


class KurigramRunnerTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("pyrogram"), "Kurigram is not installed")
    def test_actual_kurigram_loop_runner_calls_custom_lifecycle(self):
        # Use the real pinned Kurigram loop runner, without a Telegram connection.
        # Kurigram 2.2.28 Client.run() only accepts keyword options, not a coroutine.
        code = """
import asyncio
import os
import signal
from kitdev.core.lifecycle import run
class Client:
    def run(self):
        raise AssertionError("Client.run must not be used for a custom coroutine")
    async def start(self):
        print("START", flush=True)
        asyncio.get_running_loop().call_soon(os.kill, os.getpid(), signal.SIGINT)
    async def stop(self):
        print("STOP", flush=True)
run(Client())
print("EXIT", flush=True)
"""
        result = subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines()[-3:], ["START", "STOP", "EXIT"])


class SpinnerTests(unittest.TestCase):
    def test_sleep_disappearing_waits_for_real_command_and_keeps_exit_status(self):
        commands = r'''
source <(sed '/^# ---------- arranque ----------/,$d' "$1")
ANIM=1
sleep() {
    printf 'called\n' >> "$HOME/calls"
    printf 'sleep: No such file or directory\n' >&2
    return 127
}
run "package upgrade" bash -c 'command sleep 0.1; printf completed; exit 7'
rc=$?
[ "$rc" = 7 ] || exit 9
[ "$(cat "$HOME/calls")" = called ] || exit 8
grep -q completed "$LOG" || exit 6
printf 'CHECKED\n'
'''
        for name in ("install-termux.sh", "install-linux.sh"):
            with self.subTest(installer=name), tempfile.TemporaryDirectory() as tmp:
                env = dict(os.environ, HOME=tmp, TMPDIR=tmp, KITDEV_PLAIN="1", KITDEV_LANG="en")
                result = subprocess.run(["bash", "-c", commands, "_", str(ROOT / name)],
                                        env=env, capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn("No such file or directory", result.stderr)
                self.assertIn("CHECKED", result.stdout)
