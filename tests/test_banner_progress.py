import importlib.util
import io
import logging
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


class BannerProgressTests(unittest.TestCase):
    def test_logging_starts_on_new_line_and_filter_is_removed(self):
        path = Path(__file__).resolve().parents[1] / "kitdev/core/banner.py"
        spec = importlib.util.spec_from_file_location("banner_progress_test", path)
        banner = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"pyrogram": types.SimpleNamespace(__version__="test")}):
            spec.loader.exec_module(banner)
        out = io.StringIO()
        root = logging.getLogger()
        handler = logging.StreamHandler(out)
        root.addHandler(handler)
        self.addCleanup(root.removeHandler, handler)
        with patch.object(banner, "animated", return_value=True), \
             patch.object(banner, "_enable_ansi"), \
             patch.object(banner.time, "sleep"), patch.object(sys, "stdout", out):
            progress = banner.Progress(2)
            try:
                progress.update(1, "Cargando addon")
                handler.handle(logging.LogRecord("test", logging.WARNING, "", 1, "Firma válida", (), None))
                self.assertIn("\033[K\nFirma válida\n", out.getvalue())
                progress.update(2, "Cargando otro")
                progress.close("2 de 2 plugins cargados")
                self.assertFalse(handler.filters)
                self.assertIn("100% 2 de 2 plugins cargados", out.getvalue())
            finally:
                progress.close()
