# kitdev/core/decorators.py

from pyrogram import filters
from pyrogram.handlers import MessageHandler

from kitdev.core import cmdprefix
from kitdev.core import cmdfilter
from kitdev.core.client import app
from kitdev.core.errors import safe

ADDON_PREFIX = "kitdev_addon_"

HELP = {}  # comando -> descripción
PLUGINS = {}  # plugin -> {"kind": "plugin" | "addon", "commands": {comando: descripción}}
HANDLERS = {}  # módulo -> manejadores registrados (para poder quitarlos)
FUNCS = {}  # comando -> función ya protegida; así sudo (core/sudo.py) puede ejecutarla


def _plugin_info(module):
    if module.startswith(ADDON_PREFIX):
        return module[len(ADDON_PREFIX):], "addon"
    return module.rsplit(".", 1)[-1], "plugin"


def cmd(name, desc=""):
    HELP[name] = desc

    def decorator(func):
        module = func.__module__
        plugin, kind = _plugin_info(module)
        entry = PLUGINS.setdefault(plugin, {"kind": kind, "commands": {}})
        entry["commands"][name] = desc
        wrapped = safe(f"{cmdprefix.current()}{name}", reply="edit")(func)
        FUNCS.setdefault(name, wrapped)  # si dos módulos repiten el nombre, gana el primero, como en tus comandos
        handler = MessageHandler(
            wrapped, filters.me & cmdfilter.command(name, prefixes=cmdprefix.current)
        )
        app.add_handler(handler)
        HANDLERS.setdefault(module, []).append(handler)
        return wrapped

    return decorator


def forget(module):
    """Quita los comandos de un módulo (al desinstalar o si falla su carga)."""
    plugin, _ = _plugin_info(module)
    info = PLUGINS.pop(plugin, None)
    for name in (info or {}).get("commands", {}):
        HELP.pop(name, None)
    for name, func in list(FUNCS.items()):
        if func.__module__ == module:
            del FUNCS[name]
    for handler in HANDLERS.pop(module, []):
        try:
            app.remove_handler(handler)
        except Exception:
            pass