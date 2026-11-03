# kitdev/plugins/help.py

import html

from kitdev.config import PREFIX
from kitdev.core.decorators import HELP, PLUGINS, cmd
from kitdev.core.i18n import lookup, t
from kitdev.core.inline import send_help


def _find(query):
    """Plugin por su nombre (con o sin .py); si no, el plugin que tenga ese comando."""
    query = query.lower().removesuffix(".py").lstrip(PREFIX)
    if query in PLUGINS:
        return query
    for name, info in PLUGINS.items():
        if query in info["commands"]:
            return name
    return None


def plugin_text(name):
    """Comandos del plugin con sus descripciones (traducidas en los plugins incluidos)."""
    info = PLUGINS[name]
    commands = sorted(info["commands"].items())
    icon = "📦" if info["kind"] == "plugin" else "🧩"
    lines = [t("help.header", icon=icon, name=html.escape(name), count=len(commands)), ""]
    note = lookup(f"plugin.{name}", prefix=PREFIX) if info["kind"] == "plugin" else None
    if note:
        lines += [note, ""]
    for command, desc in commands:
        if info["kind"] == "plugin":
            desc = lookup(f"cmd.{command}", desc, prefix=PREFIX)
        lines.append(f"• <code>{PREFIX}{html.escape(command)}</code> — {html.escape(desc)}")
    return "\n".join(lines)[:4000]


@cmd("help", "Muestra el menú de ayuda con foto y botones, o los comandos de un plugin")
async def help_cmd(client, message):
    if len(message.command) > 1:
        name = _find(message.command[1])
        if name:
            await message.edit_text(plugin_text(name))
        else:
            names = ", ".join(f"<code>{html.escape(n)}</code>" for n in sorted(PLUGINS))
            await message.edit_text(
                t("help.plugin_not_found", name=html.escape(message.command[1]), list=names, prefix=PREFIX)
            )
        return
    if await send_help(client, message):
        return
    lines = [
        f"<code>{PREFIX}{name}</code> - {html.escape(desc)}"
        for name, desc in sorted(HELP.items())
    ]
    await message.edit_text("<b>Comandos de KitDev</b>\n\n" + "\n".join(lines))