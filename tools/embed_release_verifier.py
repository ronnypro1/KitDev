"""Keep the standalone installers' trust verifier identical to the Python module."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
module = (root / "kitdev/core/release_signatures.py").read_text()
start = "# BEGIN EMBEDDED RELEASE VERIFIER\n"
end = "# END EMBEDDED RELEASE VERIFIER\n"
for name in ("install-linux.sh", "install-termux.sh"):
    path = root / name
    content = path.read_text()
    before, remaining = content.split(start, 1)
    _, after = remaining.split(end, 1)
    path.write_text(before + start + module + end + after)
