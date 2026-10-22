# kitdev/__main__.py

import importlib
import pkgutil

from kitdev import plugins
from kitdev.core.client import app


def load_plugins():
    for module in pkgutil.iter_modules(plugins.__path__):
        importlib.import_module(f"kitdev.plugins.{module.name}")


def main():
    load_plugins()
    app.run()


if __name__ == "__main__":
    main()