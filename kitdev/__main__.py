# kitdev/__main__.py

import importlib
import pkgutil

from kitdev import plugins
from kitdev.core.client import app
from kitdev.core.logs import log, setup_logging


def load_plugins():
    for module in pkgutil.iter_modules(plugins.__path__):
        importlib.import_module(f"kitdev.plugins.{module.name}")
        log.info("Plugin cargado: %s", module.name)


if __name__ == "__main__":
    setup_logging()
    load_plugins()
    app.run()