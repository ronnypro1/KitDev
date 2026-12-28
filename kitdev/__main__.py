# kitdev/__main__.py

import sys
import os

if sys.version_info < (3, 11):
    raise SystemExit("KitDev requires Python 3.11+ (recommended 3.12). Migrate the virtual environment first.")

from pyrogram.errors import RPCError

from kitdev.core import banner
from kitdev.core.banner import show_banner
from kitdev.core.checks import (
    explain_rpc_error,
    report_problems,
    warn_kurigram_version,
)
from kitdev.core.logs import log, setup_logging


def load_plugins():
    from kitdev.core import loader

    entries = [("plugin", name) for name in loader.plugin_names()]
    entries += [("addon", path) for path in loader.addon_files()]
    loaded = []
    for step, (kind, item) in enumerate(entries, 1):
        label = item if kind == "plugin" else item.stem
        banner.startup_plugin(step - 1, len(entries), f"Cargando {kind} {label}")
        if kind == "plugin":
            ok = loader.load_plugin(item)
        else:
            ok = loader.load_addon(item)
        if ok:
            loaded.append((kind, item))
    banner.startup_step(60, f"{len(loaded)} de {len(entries)} plugins cargados",
                        warning=len(loaded) != len(entries))
    banner.LOADED = len(loaded)
    names = [item if kind == "plugin" else f"{item.stem} (addon)" for kind, item in loaded]
    log.info("Plugins: %s", ", ".join(names))
    verified, blocked = loader.official_status()
    log.info("Firmas oficiales locales (antes de sincronizar): %d verificadas · %d bloqueadas", len(verified), len(blocked))
    for label, reason in loader.FAILED.items():
        if label.startswith("addon ") and label[6:] in blocked:
            continue
        log.warning("No se cargó %s: %s", label, reason)


def _main():
    if os.name == "posix":
        os.umask(0o077)
    setup_logging()
    from kitdev.core.backup import apply_pending, PENDING, DATA

    from pathlib import Path
    from kitdev.core.private_storage import private_directory
    if Path("data").exists() or Path("data").is_symlink():
        private_directory("data")
    pending = PENDING.exists() or PENDING.is_symlink()
    if pending and not apply_pending() and not any((DATA / n).exists() for n in ("kitdev.sqlite3", "state.json")):
        raise SystemExit("Restauración fallida; no se iniciará una base vacía.")
    show_banner()
    banner.startup_begin()
    try:
        report_problems()
        warn_kurigram_version()
        from kitdev.core import autobackup, store

        # Restaurar antes de abrir la base, para no ocultar una instalación vacía.
        autobackup.restore_if_empty()
        private_directory("data")
        store.bootstrap()
        banner.startup_step(10, "Base de datos lista · cargando plugins")

        from kitdev.core.client import app

        load_plugins()
        log.info("Conectando con Telegram...")
        from kitdev.core.lifecycle import run_client

        app.run(run_client(app))
    except RPCError as e:
        explain_rpc_error(e)
        raise SystemExit(1)
    finally:
        banner.startup_abort()


def main():
    from kitdev.core.runtime_lock import BUSY_EXIT, RuntimeLockError, instance_lock

    try:
        with instance_lock():
            _main()
    except RuntimeLockError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(BUSY_EXIT) from None


if __name__ == "__main__":
    main()

