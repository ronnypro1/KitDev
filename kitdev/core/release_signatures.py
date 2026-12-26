"""Verify exact KitDev releases using maintainer-owned SSH Ed25519 signed Git tags.

This module must be executed from an already trusted installation. It never trusts
a key, helper or tag message obtained from the candidate checkout.
"""
from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path
import re
import subprocess
import tempfile

# Separate trust root from the official addon signing key.
RELEASE_PUBLIC_KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICvUaOq8aFmqqTe0PUir/52+3+30mgRkJWZfkLFrmk6S"
BRANCHES = frozenset(("main", "dev"))
SHA_PATTERN = re.compile(r"[0-9a-f]{40}")
TAG_PREFIX = "kitdev-release"
RECOVERY_TIMEOUT = 12  # A missing local tag must not stall deployment indefinitely.


class ReleaseError(ValueError):
    pass


def tag_name(branch: str, commit: str) -> str:
    if branch not in BRANCHES or not SHA_PATTERN.fullmatch(commit):
        raise ReleaseError("Unsupported release branch or invalid commit ID")
    return f"{TAG_PREFIX}-{branch}-{commit}"


def git_environment(*, fetch: bool = False) -> dict:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    token = env.pop("KITDEV_GIT_TOKEN", "").strip()
    if token and fetch:
        # Only the official GitHub HTTPS URL gets the explicitly configured
        # read-only token. Never put it in argv, the remote URL or git config.
        scope = "http.https://github.com/ronnypro1/KitDev.git."
        header = "Authorization: Basic " + base64.b64encode(
            f"x-access-token:{token}".encode()
        ).decode("ascii")
        i = int(env.get("GIT_CONFIG_COUNT", "0"))
        for key, value in ((scope + "extraHeader", ""), (scope + "extraHeader", header),
                           (scope + "followRedirects", "false")):
            env[f"GIT_CONFIG_KEY_{i}"] = key
            env[f"GIT_CONFIG_VALUE_{i}"] = value
            i += 1
        env["GIT_CONFIG_COUNT"] = str(i)
    return env


def git(repo: Path, *args: str, timeout: int = 30) -> str:
    env = git_environment(fetch=bool(args and args[0] == "fetch"))
    try:
        result = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(repo), *args],
            env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReleaseError("Git unavailable or timed out") from exc
    if result.returncode:
        # Git transport errors can contain credentials. Never forward raw stderr to Telegram.
        raise ReleaseError(f"Git {args[0]} failed ({result.returncode})")
    return result.stdout.strip()


def verify_release(
    repo: Path, branch: str, commit: str, *, fetch: bool = False, recover_missing: bool = False,
) -> str:
    """Authenticate the exact release with the pinned key; never replace an invalid local tag.

    Recovery is only for a missing local ref (e.g. a legacy installer or a no-tags clone).
    It fetches the exact tag, not a branch, with a short noninteractive timeout.
    """
    name = tag_name(branch, commit)
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]+={0,2}", RELEASE_PUBLIC_KEY):
        raise ReleaseError("Release signing public key is not configured")
    ref = f"refs/tags/{name}"
    if fetch:
        git(repo, "fetch", "--no-tags", "origin", f"{ref}:{ref}", timeout=120)
    elif recover_missing:
        local_refs = git(repo, "for-each-ref", "--format=%(refname)", ref).splitlines()
        if ref not in local_refs:
            # No force refspec: a conflicting local tag is never silently replaced.
            git(repo, "fetch", "--no-tags", "origin", f"{ref}:{ref}", timeout=RECOVERY_TIMEOUT)
    oid = git(repo, "rev-parse", "--verify", ref)
    if not SHA_PATTERN.fullmatch(oid) or git(repo, "cat-file", "-t", oid) != "tag":
        raise ReleaseError("Release requires an annotated signed tag")
    # The signed tag's internal name is bound to the reviewed branch and commit.
    # Checking the ref/peeled commit alone would permit relabeling a dev tag as main.
    header = git(repo, "cat-file", "-p", oid).splitlines()[:3]
    if header != [f"object {commit}", "type commit", f"tag {name}"]:
        raise ReleaseError("Signed tag does not identify the exact branch and commit")
    if git(repo, "cat-file", "-t", commit) != "commit":
        raise ReleaseError("Release target is not a commit")
    with tempfile.TemporaryDirectory(prefix="kitdev-release-") as d:
        allowed = Path(d) / "allowed_signers"
        allowed.write_text(f"kitdev-release namespaces=\"git\" {RELEASE_PUBLIC_KEY}\n", encoding="ascii")
        try:
            git(repo, "-c", "gpg.format=ssh", "-c", "gpg.ssh.program=ssh-keygen",
                "-c", f"gpg.ssh.allowedSignersFile={allowed}",
                "-c", "gpg.minTrustLevel=fully", "verify-tag", oid)
        except ReleaseError as exc:
            raise ReleaseError("Release signature is invalid or signer is not trusted") from exc
    return name


def check_clean(repo: Path, commit: str) -> None:
    """Reject tracked modifications and versioned private/runtime paths before updating."""
    if git(repo, "status", "--porcelain", "--untracked-files=normal"):
        raise ReleaseError("Local changes or untracked files; preserve them before updating")
    for revision in ("HEAD", commit):
        if git(repo, "ls-tree", "-r", "--name-only", revision, "--", ".env", "data", "venv"):
            raise ReleaseError("A release tracks protected local data")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify a signed KitDev Git release")
    parser.add_argument("branch", choices=sorted(BRANCHES))
    parser.add_argument("commit")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--fetch", action="store_true")
    modes.add_argument("--recover-missing", action="store_true",
                       help="Fetch the exact tag only if it is absent locally (no prompts)")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    try:
        print("Verified:", verify_release(args.repo, args.branch, args.commit, fetch=args.fetch,
                                          recover_missing=args.recover_missing))
    except ReleaseError as exc:
        parser.exit(1, f"Blocked: {exc}\n")


if __name__ == "__main__":
    main()
