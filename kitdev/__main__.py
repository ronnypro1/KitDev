# kitdev/__main__.py

import importlib
import pkgutil

from pyrogram.errors import RPCError

from kitdev import plugins
from kitdev.core.banner import Progress, show_banner
from kitdev.core.checks import (
    explain_rpc_error,
    report_problems,
    warn_kurigram_version,
)
from kitdev.core.logs import log, setup_logging


def load_plugins():
    names = sorted(m.name for m in pkgutil.iter_modules(plugins.__path__))
    progress = Progress(len(names))
    try:
        for step, name in enumerate(names, 1):
            progress.update(step, f"Cargando plugin {name}")
            importlib.import_module(f"kitdev.plugins.{name}")
        progress.close(f"{len(names)} plugins cargados")
    finally:
        progress.close()
    log.info("Plugins: %s", ", ".join(names))


def main():
    setup_logging()
    show_banner()
    report_problems()
    warn_kurigram_version()

    # El cliente se crea al importarlo, por eso se importa después de revisar el .env
    from kitdev.core.client import app

    load_plugins()
    log.info("Conectando con Telegram...")
    try:
        app.run()
    except RPCError as e:
        explain_rpc_error(e)
        raise SystemExit(1)


if __name__ == "__main__":
    main()