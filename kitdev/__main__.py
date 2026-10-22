# kitdev/__main__.py

import importlib
import pkgutil

from pyrogram import idle

from kitdev import __version__, plugins
from kitdev.core.client import app
from kitdev.core.logs import log, send_log, setup_logging


def load_plugins():
    for module in pkgutil.iter_modules(plugins.__path__):
        importlib.import_module(f"kitdev.plugins.{module.name}")
        log.info("Plugin cargado: %s", module.name)


async def main():
    await app.start()
    me = await app.get_me()
    log.info("KitDev v%s iniciado como %s", __version__, me.first_name)
    await send_log(f"✅ **KitDev v{__version__} iniciado**")
    await idle()
    log.info("Deteniendo KitDev...")
    await send_log("🛑 **KitDev detenido**")
    await app.stop()


if __name__ == "__main__":
    setup_logging()
    load_plugins()
    app.run(main())