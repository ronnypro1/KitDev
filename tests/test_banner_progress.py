import importlib.util
import io
import logging
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


class BannerProgressTests(unittest.TestCase):
    def _banner(self):
        path = Path(__file__).resolve().parents[1] / "kitdev/core/banner.py"
        spec = importlib.util.spec_from_file_location("banner_progress_test", path)
        banner = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"pyrogram": types.SimpleNamespace(__version__="test")}):
            spec.loader.exec_module(banner)
        return banner

    def test_logging_starts_on_new_line_and_filter_is_removed(self):
        banner = self._banner()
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

    def test_global_progress_waits_for_delivery_and_never_regresses(self):
        banner = self._banner()
        out = io.StringIO()
        handler = logging.StreamHandler(out)
        root = logging.getLogger()
        root.addHandler(handler)
        self.addCleanup(root.removeHandler, handler)
        with patch.object(banner, "animated", return_value=True), \
             patch.object(banner, "_enable_ansi"), patch.object(banner.time, "sleep"), \
             patch.object(sys, "stdout", out):
            try:
                banner.startup_begin()
                self.assertTrue(handler.filters)
                banner.startup_plugin(25, 26, "Cargando typewriter")
                banner.startup_step(60, "26 de 26 plugins cargados")
                self.assertIn("60% 26 de 26 plugins cargados", out.getvalue())
                banner.startup_step(80, "Asistente listo")
                banner.startup_step(70, "Otra tarea")
                self.assertIn("80% Otra tarea", out.getvalue())
                banner.startup_step(100, "Última confirmación")
                self.assertIn("99% Última confirmación", out.getvalue())
                self.assertNotIn("100%", out.getvalue())
                banner.startup_finish(True)
                banner.startup_abort("No repetir")
                self.assertEqual(out.getvalue().count("100%"), 1)
                self.assertIn("100% Despliegue completado", out.getvalue())
                self.assertFalse(handler.filters)
                self.assertTrue(out.getvalue().endswith("\033[?25h"))
            finally:
                banner.startup_abort()

    def test_failed_delivery_and_interruption_do_not_print_100(self):
        banner = self._banner()
        out = io.StringIO()
        with patch.object(banner, "animated", return_value=True), \
             patch.object(banner, "_enable_ansi"), patch.object(banner.time, "sleep"), \
             patch.object(sys, "stdout", out):
            try:
                banner.startup_begin()
                banner.startup_step(96, "Enviando tabla")
                banner.startup_finish(False)
                self.assertIn("96% Despliegue sin confirmar", out.getvalue())
                banner.startup_begin()
                banner.startup_abort("Arranque interrumpido")
                self.assertIn("Arranque interrumpido", out.getvalue())
                self.assertNotIn("100%", out.getvalue())
                self.assertTrue(out.getvalue().endswith("\033[?25h"))
            finally:
                banner.startup_abort()

    def test_warnings_are_preserved_in_plain_console(self):
        banner = self._banner()
        out = io.StringIO()
        with patch.object(banner, "animated", return_value=False), patch.object(sys, "stdout", out):
            banner.startup_begin()
            banner.startup_step(92, "Detalles listos", warning=True)
            banner.startup_finish(True)
        self.assertEqual(out.getvalue(), "100% Despliegue completado con avisos\n")
