"""Maintainer-only helper: sign an explicitly reviewed remote commit, never auto-push."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kitdev.core import release_signatures as release


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branch", choices=sorted(release.BRANCHES))
    parser.add_argument("commit", help="Full reviewed SHA of origin/main or origin/dev")
    parser.add_argument("--key", type=Path, default=Path.home() / ".config/kitdev-signing/release_ed25519")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        name = release.tag_name(args.branch, args.commit)
        repo = args.repo.resolve()
        key = args.key.expanduser().resolve()
        if not key.is_file():
            raise release.ReleaseError("Private release key not found")
        if release.git(repo, "rev-parse", "--verify", f"refs/remotes/origin/{args.branch}") != args.commit:
            raise release.ReleaseError("Reviewed SHA is not the fetched origin branch tip")
        ref = f"refs/tags/{name}"
        # Never overwrite existing tags; a valid tag can be published on retry.
        present = subprocess.run(["git", "-C", str(repo), "show-ref", "--verify", "--quiet", ref]).returncode == 0
        if not present:
            print(release.git(repo, "show", "-s", "--format=%H%n%s", args.commit))
            print(f"Branch: {args.branch}. Only sign this if you reviewed its code.")
            if input("Type the full commit SHA to authorize: ").strip() != args.commit:
                raise release.ReleaseError("Signing canceled")
            subprocess.run(["git", "--no-replace-objects", "-C", str(repo),
                            "-c", "gpg.format=ssh", "-c", "gpg.ssh.program=ssh-keygen",
                            "-c", f"user.signingkey={key}", "tag", "-s", "-m",
                            f"KitDev official release {args.branch} {args.commit}", name, args.commit], check=True)
        release.verify_release(repo, args.branch, args.commit)
    except (release.ReleaseError, OSError, subprocess.CalledProcessError, EOFError) as exc:
        parser.exit(1, f"Blocked: {exc}\n")
    print(f"Verified: {name}")
    print("Publish only after verification:")
    print(f"git push origin {ref}")


if __name__ == "__main__":
    main()
