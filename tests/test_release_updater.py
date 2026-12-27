"""Test update authorization and exact-target application without a Telegram session."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from kitdev.core import release_signatures

ROOT = Path(__file__).resolve().parents[1]


def isolated(*names, **env):
    tree = ast.parse((ROOT / "kitdev/core/updater.py").read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name in names]
    for n in nodes:
        n.decorator_list = []
    namespace = dict(asyncio=asyncio, release_signatures=release_signatures, **env)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<updater>", "exec"), namespace)
    return namespace


class ReleaseUpdaterTests(unittest.IsolatedAsyncioTestCase):
    async def test_owner_only_and_old_button_rejected(self):
        run = AsyncMock()
        show = AsyncMock()
        env = isolated("_on_update", _ctx={"owner_id": 123}, _update=run, _show=show,
                       t=lambda key: key)
        q = SimpleNamespace(from_user=SimpleNamespace(id=456), data="upd:run:"+"a"*40,
                            answer=AsyncMock())
        await env["_on_update"](None, q)
        run.assert_not_awaited()
        q.from_user.id = 123
        q.data = "upd:run"
        await env["_on_update"](None, q)
        run.assert_not_awaited()
        q.data = "upd:run:"+"a"*40
        await env["_on_update"](None, q)
        run.assert_awaited_once_with(None, q, "a"*40)

    async def test_local_deployment_recovers_missing_exact_tag(self):
        from unittest.mock import patch
        sha = "a"*40
        git = AsyncMock(side_effect=[(0, "main", ""), (0, sha, ""),
                                     (0, sha, ""), (0, "main", "")])
        env = isolated("_local_release_commit", _git=git, REPO_DIR=ROOT, log=Mock())
        with patch.object(release_signatures, "check_clean") as clean, patch.object(
            release_signatures, "verify_release", return_value="verified"
        ) as verify:
            self.assertEqual(sha, await env["_local_release_commit"]())
            verify.assert_called_once_with(ROOT, "main", sha, recover_missing=True)
            self.assertEqual(clean.call_count, 2)

    async def test_local_deployment_never_reports_unverified_tag_as_valid(self):
        from unittest.mock import patch
        sha = "a"*40
        git = AsyncMock(side_effect=[(0, "main", ""), (0, sha, "")])
        log = Mock()
        env = isolated("_local_release_commit", _git=git, REPO_DIR=ROOT, log=log)
        with patch.object(release_signatures, "check_clean"), patch.object(
            release_signatures, "verify_release", side_effect=release_signatures.ReleaseError("Git fetch failed (128)")
        ):
            self.assertIsNone(await env["_local_release_commit"]())
        log.warning.assert_called_once()

    async def test_local_deployment_rejects_branch_change(self):
        from unittest.mock import patch
        sha = "a"*40
        git = AsyncMock(side_effect=[(0, "main", ""), (0, sha, ""),
                                     (0, sha, ""), (0, "dev", "")])
        env = isolated("_local_release_commit", _git=git, REPO_DIR=ROOT, log=Mock())
        with patch.object(release_signatures, "check_clean"), patch.object(
            release_signatures, "verify_release", return_value="verified"
        ):
            self.assertIsNone(await env["_local_release_commit"]())

    async def test_pull_rejects_bad_signature(self):
        from unittest.mock import patch
        git = AsyncMock(return_value=(0, "dev", ""))
        env = isolated("pull", _git=git, REPO_DIR=ROOT, log=Mock(), PULL_TIMEOUT=10)
        with patch.object(release_signatures, "check_clean"), patch.object(
            release_signatures, "verify_release", side_effect=release_signatures.ReleaseError("bad signature")
        ):
            self.assertEqual((False, "bad signature"),
                             await env["pull"]({"target": "a"*40, "branch": "dev"}))
        self.assertEqual(git.await_count, 1)

    async def test_apply_exact_reviewed_sha(self):
        from unittest.mock import patch
        target = "a"*40
        git = AsyncMock(side_effect=[(0,"dev",""),(0,"dev",""),(128,"",""),(0,"",""),
                                     (0,"",""),(0,target,"")])
        env = isolated("pull", _git=git, REPO_DIR=ROOT, log=Mock(), PULL_TIMEOUT=10)
        with patch.object(release_signatures, "check_clean"), patch.object(
            release_signatures, "verify_release", return_value="verified"
        ) as verify:
            self.assertEqual((True,target), await env["pull"]({"target": target, "branch":"dev"}))
        verify.assert_called_once_with(ROOT,"dev",target,fetch=True)
        self.assertEqual(git.await_args_list[4].args[-1],target)
        self.assertIn("--ff-only",git.await_args_list[4].args)
        self.assertNotIn("pull",git.await_args_list[4].args)
