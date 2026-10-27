# kitdev/core/loader.py

import importlib
import importlib.util
import logging
import pkgutil
import sys
from pathlib import Path

from kitdev import plugins
from kitdev.core.decorators import ADDON_PREFIX, forget
from kitdev.core.errors import report

log = logging.getLogger("kitdev")

ADDONS_DIR = Path("data/addons")

FAILED = {}  # nombre del plugin -> motivo del fallo


def plugin_names():
    return sorted(m.name for m in pkgutil.iter_modules(plugins.__path__))


def addon_files():
    return sorted(ADDONS_DIR.glob("*.py")) if ADDONS_DIR.is_dir() else []


def _guard(label, func):
    """Ejecuta una carga. Si falla, el userbot sigue y se anota el motivo."""
    try:
        func()
    except (Exception, SystemExit) as e:
        FAILED[label] = f"{type(e).__name__}: {e}"[:200]
        report(e, f"cargar {label}", notify=False)
        return False
    FAILED.pop(label, None)
    return True


def load_plugin(name):
    ok = _guard(
        f"plugin {name}",
        lambda: importlib.import_module(f"kitdev.plugins.{name}"),
    )
    if not ok:
        forget(f"kitdev.plugins.{name}")
    return ok


def load_addon(path):
    name = path.stem
    module_name = f"{ADDON_PREFIX}{name}"

    def run():
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)

    ok = _guard(f"addon {name}", run)
    if not ok:
        forget(module_name)
        sys.modules.pop(module_name, None)
    return ok


def unload_addon(name):
    module_name = f"{ADDON_PREFIX}{name}"
    forget(module_name)
    sys.modules.pop(module_name, None)
    FAILED.pop(f"addon {name}", None)