# main.py

import importlib
import pkgutil

import plugins
from core.client import app

for module in pkgutil.iter_modules(plugins.__path__):
    importlib.import_module(f"plugins.{module.name}")

app.run()