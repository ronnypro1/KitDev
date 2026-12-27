"""Dependency lock and image-parser regressions; no network or Telegram required."""
import gzip
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools import install_dependencies as deps

ROOT = Path(__file__).resolve().parents[1]


class DependencyLock(unittest.TestCase):
    def test_every_runtime_distribution_has_exact_version_and_hash(self):
        lock = (ROOT / "requirements.txt").read_text()
        rows = [x for x in lock.splitlines() if x and not x.startswith(("#", "--"))]
        self.assertEqual(len(rows), 17)
        for row in rows:
            self.assertRegex(row, r"^[\w.-]+(?:\[fast\])?==[\w.]+")
            found = re.findall(r"--hash=sha256:([a-f0-9]{64})(?: |$)", row)
            self.assertTrue(found, row)
            self.assertEqual(row.count("--hash="), len(found))
        self.assertIn("--require-hashes", lock)

    def test_kurigram_runtime_warning_matches_locked_version(self):
        lock = (ROOT / "requirements.txt").read_text()
        checks = (ROOT / "kitdev/core/checks.py").read_text()
        pinned = re.search(r"^kurigram\[fast\]==([^\s]+)", lock, re.M)
        tested = re.search(r'^TESTED_KURIGRAM = "([^"]+)"$', checks, re.M)
        self.assertIsNotNone(pinned)
        self.assertIsNotNone(tested)
        self.assertEqual(pinned.group(1), tested.group(1))

    def test_fallback_only_removes_optional_or_native_packages(self):
        lock = (ROOT / "requirements.txt").read_text()
        base = deps.filtered_lock(lock, fast=False)
        self.assertNotIn("kurigram[fast]", base)
        self.assertNotIn("tgcrypto==", base)
        self.assertNotIn("uvloop==", base)
        self.assertIn("cryptography==51.0.1", base)
        expected = [x for x in lock.splitlines() if not x.startswith(("tgcrypto==", "uvloop=="))]
        self.assertEqual(base.splitlines(), [x.replace("kurigram[fast]", "kurigram", 1) for x in expected])
        native = deps.filtered_lock(lock, fast=False, native=True)
        self.assertNotIn("cryptography==", native)
        self.assertNotIn("cffi==", native)
        self.assertNotIn("pycparser==", native)
        self.assertIn("Pillow==13.0.0", native)
        self.assertIn("--require-hashes", native)


class StickerSafety(unittest.TestCase):
    def test_png_and_webp_allowed_but_tiff_rejected(self):
        from PIL import Image
        from kitdev.core import stickers
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for fmt in ("PNG", "TIFF"):
                source = p / (fmt + ".img")
                Image.new("RGB", (32, 32), "red").save(source, fmt)
                if fmt == "PNG":
                    stickers.static_webp(source, p / "out.webp")
                    stickers.webp_to_png(p / "out.webp", p / "out.png")
                    self.assertTrue((p / "out.png").exists())
                else:
                    with self.assertRaises(stickers.StickerError):
                        stickers.static_webp(source, p / "bad.webp")
            with patch.object(stickers, "MAX_IMAGE_PIXELS", 100):
                with self.assertRaises(stickers.StickerError):
                    stickers.static_webp(p / "PNG.img", p / "bad.webp")

    def test_tgs_decompression_is_bounded(self):
        from kitdev.core import stickers
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "large.tgs"
            p.write_bytes(gzip.compress(b" " * (4 * 1024 * 1024 + 1)))
            with self.assertRaises(stickers.StickerError):
                stickers.read_tgs(p)

class QuoteLock(unittest.TestCase):
    def test_custom_repo_requires_exact_commit(self):
        import os
        import subprocess
        script = ROOT / "install-quote-api.sh"
        env = {**os.environ, "QUOTE_REPO": "https://example.invalid/quote.git",
               "QUOTE_COMMIT": "", "KITDEV_PLAIN": "1", "KITDEV_LANG": "en"}
        result = subprocess.run(["bash", "-c", 'source "$1"; get_repo', "_", str(script)],
                                env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("full quote-api SHA", result.stdout)

    def test_high_npm_advisory_blocks_install(self):
        import os
        import subprocess
        script = ROOT / "install-quote-api.sh"
        cmd = '''source "$1"
        npm() {
          printf '%s\n' "$*" >&2
          return 1
        }
        audit_npm_lock'''
        result = subprocess.run(["bash", "-c", cmd, "_", str(script)],
                                env={**os.environ, "KITDEV_LANG": "en", "KITDEV_PLAIN": "1"},
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--package-lock-only --ignore-scripts", result.stderr)
        self.assertNotIn("npm ci", result.stderr)


if __name__ == "__main__":
    unittest.main()
