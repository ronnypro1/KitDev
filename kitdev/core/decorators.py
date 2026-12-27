# kitdev/core/decorators.py

from pyrogram import filters
from pyrogram.handlers import MessageHandler

import functools

from kitdev.core import autodelete, cmdprefix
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


def cmd(name, desc="", keep=None):
    """Registra un comando. `keep`: True conserva su respuesta aunque esté activado el autoborrado, False la borra;
    sin indicar, la conservan los comandos que muestran información (autodelete.KEEP) y los de los addons."""
    def decorator(func):
        module = func.__module__
        plugin, kind = _plugin_info(module)
        if kind == "addon" and name in HELP:
            raise ValueError(f"Comando ya registrado: {name}")
        HELP[name] = desc
        entry = PLUGINS.setdefault(plugin, {"kind": kind, "commands": {}})
        entry["commands"][name] = desc
        keep_reply = autodelete.keeps(name, kind, keep)

        @functools.wraps(func)
        async def run(client, message):
            from kitdev.core import sudo
            from kitdev.core.access import actor_id, chat_id
            from kitdev.core.i18n import t
            if name in sudo.OWNER_ONLY:
                owner = getattr(getattr(client, "me", None), "id", None)
                if owner is None or actor_id(message) != owner or getattr(message, "sudo_level", None):
                    return
                if name in {"dev", "setdb", "getdb", "deldb", "listdb", "diagnostico"} and chat_id(message) != owner:
                    await message.edit_text(t("security.saved_only"))
                    return
            await func(client, message)
            autodelete.done(keep_reply, message)  # solo si terminó bien: safe atrapa los errores antes de llegar aquí

        wrapped = safe(f"{cmdprefix.current()}{name}", reply="edit")(run)
        FUNCS.setdefault(name, wrapped)  # si dos módulos repiten el nombre, gana el primero, como en tus comandos
        handler = MessageHandler(
            autodelete.entry(wrapped), filters.me & cmdfilter.command(name, prefixes=cmdprefix.current)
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
