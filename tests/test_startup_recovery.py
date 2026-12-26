"""Offline checks for passwordless sudo and transient assistant failures."""
import ast
import asyncio
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import urllib.error

ROOT = Path(__file__).resolve().parents[1]


def isolated(path, names, env):
    tree = ast.parse((ROOT / path).read_text())
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), path, "exec"), env)
    return env


class LinuxInstallerTests(unittest.TestCase):
    def run_shell(self, commands):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, HOME=tmp, KITDEV_DIR=tmp + "/KitDev",
                       KITDEV_LANG="en", KITDEV_PLAIN="1", TMPDIR=tmp)
            script = '''source <(sed '/^# ---------- arranque ----------/,$d' "$1")
id() { if [ "$1" = -u ]; then printf '1000\\n'; else printf 'test\\n'; fi; }
info() { printf '%s\\n' "$*"; }
warn() { printf '%s\\n' "$*"; }
'''
            r = subprocess.run(["bash", "-c", script+commands, "_", str(ROOT/"install-linux.sh")],
                               env=env, text=True, capture_output=True, timeout=10)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            return r.stdout

    def test_passwordless_never_runs_sudo_validation(self):
        output = self.run_shell('''
sudo() { printf '%s\\n' "$*" >> "$HOME/sudo.calls"; [ "$*" = "-n true" ]; }
confirm() { echo UNEXPECTED_PROMPT; return 1; }
require_admin || exit 9
[ "$SUDO" = "sudo -n" ] || exit 8
[ "$(cat "$HOME/sudo.calls")" = "-n true" ] || exit 7
echo OK
''')
        self.assertIn("OK", output)
        self.assertNotIn("UNEXPECTED_PROMPT", output)

    def test_unattended_without_sudo_does_not_prompt(self):
        output = self.run_shell('''
sudo() { [ "$*" = "-n true" ] && return 1; echo UNEXPECTED_SUDO; return 1; }
confirm() { echo UNEXPECTED_PROMPT; return 1; }
if require_admin; then exit 9; fi
echo SKIPPED
''')
        self.assertIn("SKIPPED", output)
        self.assertNotIn("UNEXPECTED_PROMPT", output)
        self.assertNotIn("UNEXPECTED_SUDO", output)

    def test_package_filter(self):
        output = self.run_shell('''
PM=apt
dpkg-query() {
 case "${@: -1}" in
   nano | git) printf 'install ok installed';;
   *) return 1;;
 esac
}
mapfile -t pkgs < <(pm_optional_packages nano ffmpeg)
mapfile -t pkgs < <(pm_missing_packages "${pkgs[@]}")
printf 'OPTIONAL=%s\\n' "${pkgs[*]}"
mapfile -t pkgs < <(pm_missing_packages git openssh-client)
printf 'CORE=%s\\n' "${pkgs[*]}"
''')
        self.assertIn("OPTIONAL=ffmpeg", output)
        self.assertIn("CORE=openssh-client", output)

    def test_skips_optional_when_no_admin(self):
        output = self.run_shell('''
detect_pm() { PM=apt; }
find_python() { PYBIN=python3; }
has_venv() { return 0; }
command() { if [ "$1" = -v ] && [ "$2" = nano ]; then return 1; fi; return 0; }
ffmpeg() { return 0; }
pm_has_package() { return 1; }
confirm() { echo "CHOSEN:$*"; return 0; }
require_admin() { return 1; }
run() { echo UNEXPECTED_INSTALL; return 1; }
install_packages || exit 9
echo CONTINUED
''')
        self.assertIn("nano", output)
        self.assertIn("CONTINUED", output)
        self.assertNotIn("UNEXPECTED_INSTALL", output)


class AssistantRecoveryTests(unittest.IsolatedAsyncioTestCase):
    def env(self, side_effect, bot_token="test-token", state=None):
        api = AsyncMock(side_effect=side_effect)
        env = dict(asyncio=SimpleNamespace(Lock=asyncio.Lock, sleep=AsyncMock(),
                                           CancelledError=asyncio.CancelledError),
                   time=SimpleNamespace(monotonic=Mock(return_value=100.0)),
                   urllib=urllib, _api=api, _cache={}, _lookup_lock=asyncio.Lock(),
                   _next_lookup=0.0, _creation_failed=False, BOT_TOKEN=bot_token,
                   report=Mock(), log=Mock(), state=state)
        return isolated("kitdev/core/assistant.py", {"_lookup_username", "get_assistant"}, env)

    async def test_transient_getme_recovers_before_negative_cache(self):
        env = self.env([urllib.error.URLError("offline"), {"result":{"username":"assistant_bot"}}])
        self.assertEqual(await env["get_assistant"](object()), ("test-token", "assistant_bot"))
        self.assertEqual(env["_api"].await_count, 2)
        self.assertEqual(await env["get_assistant"](object()), ("test-token", "assistant_bot"))
        self.assertEqual(env["_api"].await_count, 2)

    async def test_exhausted_failure_can_recover_after_cooldown(self):
        env = self.env([urllib.error.URLError("offline"), TimeoutError(),
                        {"result":{"username":"assistant_bot"}}])
        self.assertEqual(await env["get_assistant"](object()), (None,None))
        self.assertEqual(env["_cache"], {})
        self.assertEqual(await env["get_assistant"](object()), (None,None))
        self.assertEqual(env["_api"].await_count, 2)
        env["time"].monotonic.return_value = 103.0
        self.assertEqual(await env["get_assistant"](object()), ("test-token","assistant_bot"))

    async def test_concurrent_lookup_only_once(self):
        env = self.env([{"result":{"username":"assistant_bot"}}])
        first, second = await asyncio.gather(env["get_assistant"](object()), env["get_assistant"](object()))
        self.assertEqual(first, second)
        env["_api"].assert_awaited_once()

    async def test_no_repeated_botfather_creation(self):
        env = self.env([], bot_token="", state=SimpleNamespace(load=Mock(return_value={})))
        env["_create_bot"] = AsyncMock(side_effect=TimeoutError)
        self.assertEqual(await env["get_assistant"](object()),(None,None))
        env["time"].monotonic.return_value = 999.0
        self.assertEqual(await env["get_assistant"](object()),(None,None))
        env["_create_bot"].assert_awaited_once()

    async def test_permanent_error_does_not_retry_immediately(self):
        error = urllib.error.HTTPError("https://example.invalid", 401, "unauthorized", {}, None)
        env = self.env([error])
        self.assertEqual(await env["get_assistant"](object()), (None,None))
        env["_api"].assert_awaited_once()

    async def test_rich_notice_after_transient_startup_getme(self):
        from dataclasses import dataclass
        env = self.env([urllib.error.URLError("offline"), {"result":{"username":"assistant_bot"}}])
        @dataclass
        class Delivery:
            chat_id: int
        rich = AsyncMock(return_value=True)
        env.update(LogDelivery=Delivery, get_log_chat=AsyncMock(return_value=-100123),
                   _send_rich_notice=rich, _to_html=str, report=Mock())
        isolated("kitdev/core/logs.py", {"send_log"}, env)
        client = SimpleNamespace(send_message=AsyncMock())
        result = await env["send_log"](client, "fallback", html_text=True,
                                       rich_html="<table bordered compact></table>")
        self.assertEqual(result.chat_id, -100123)
        rich.assert_awaited_once_with(client, "test-token", "assistant_bot", -100123,
                                     "<table bordered compact></table>")
        client.send_message.assert_not_awaited()

    async def test_background_assistant_recovers_once(self):
        start = AsyncMock(side_effect=[False, True])
        async def safe_call(label, awaitable, **kwargs):
            return await awaitable
        sleep = AsyncMock()
        env = dict(asyncio=SimpleNamespace(sleep=sleep), safe_call=safe_call, log=Mock())
        isolated("kitdev/core/client.py", {"_recover_assistant"}, env)
        with patch.dict(sys.modules, {"kitdev.core.inline": SimpleNamespace(start_bot=start)}):
            await env["_recover_assistant"](object())
        self.assertEqual(start.await_count, 2)
        self.assertEqual([c.args[0] for c in sleep.await_args_list], [2, 5])
        env["log"].warning.assert_not_called()

    async def test_userbot_fallback_uses_new_preview_options(self):
        from dataclasses import dataclass
        @dataclass
        class Delivery:
            chat_id: int
        env = dict(LogDelivery=Delivery, get_log_chat=AsyncMock(return_value=-100123),
                   get_assistant=AsyncMock(return_value=(None,None)), _to_html=str,
                   ParseMode=SimpleNamespace(HTML="html"), LinkPreviewOptions=lambda **kw: kw,
                   report=Mock())
        isolated("kitdev/core/logs.py", {"send_log"}, env)
        client = SimpleNamespace(send_message=AsyncMock())
        await env["send_log"](client, "https://example.invalid", disable_web_page_preview=True)
        self.assertEqual(client.send_message.await_args.kwargs, {"link_preview_options":{"is_disabled":True}})
        await env["send_log"](client, "message")
        self.assertEqual(client.send_message.await_args.kwargs, {})
