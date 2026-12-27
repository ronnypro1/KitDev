"""Regression checks for accidental inclusion of sensitive files."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PublicationHygiene(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"), "Git required")
    def test_local_sensitive_files_are_ignored(self):
        samples = [
            ".env", "nested/.env.prod", "data/private.db", "nested/live.session",
            "nested/live.session-journal", "nested/private.pem",
            "nested/local.sqlite3", "nested/local.sqlite3-wal",
            "nested/local.db", "nested/local.db-shm", "nested/output.log",
            "nested/output.log.1", "nested/pg.dump", "nested/db.sql.gz",
            "nested/config.bak", "nested/.pgpass", "nested/.netrc",
            ".gitleaks-report.json",
        ]
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run(["git", "init", "-q", temp], check=True)
            shutil.copyfile(ROOT / ".gitignore", Path(temp) / ".gitignore")
            for name in samples:
                with self.subTest(name=name):
                    result = subprocess.run(["git", "-C", temp, "check-ignore", "-q", name])
                    self.assertEqual(result.returncode, 0, name)
            result = subprocess.run(["git", "-C", temp, "check-ignore", "-q", ".env.example"])
            self.assertEqual(result.returncode, 1, ".env.example must remain trackable")

    def test_conflicting_or_identifying_screenshots_not_distributed(self):
        for name in ("atlas-ips.png", "termux-ejecucion.png"):
            self.assertFalse((ROOT / "assets" / name).exists())
            for path in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]:
                self.assertNotIn(name, path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
