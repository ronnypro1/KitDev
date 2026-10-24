# kitdev/__main__.py

import importlib
import pkgutil

from pyrogram.errors import RPCError

from kitdev import plugins
from kitdev.core.checks import (
    explain_rpc_error,
    report_problems,
    warn_kurigram_version,
)
from kitdev.core.logs import log, setup_logging


def load_plugins():
    for module in pkgutil.iter_modules(plugins.__path__):
        importlib.import_module(f"kitdev.plugins.{module.name}")
        log.info("Plugin cargado: %s", module.name)


def main():
    setup_logging()
    report_problems()
    warn_kurigram_version()

    # El cliente se crea al importarlo, por eso se importa después de revisar el .env
    from kitdev.core.client import app

    load_plugins()
    try:
        app.run()
    except RPCError as e:
        explain_rpc_error(e)
        raise SystemExit(1)


if __name__ == "__main__":
    main()