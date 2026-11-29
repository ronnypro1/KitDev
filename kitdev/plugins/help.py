# kitdev/plugins/help.py

import html

from pyrogram.types import LinkPreviewOptions

from kitdev.core import cmdprefix
from kitdev.core import loader
from kitdev.core.decorators import HELP, PLUGINS, cmd
from kitdev.core.i18n import lookup, t
from kitdev.core.inline import send_help


def _find(query):
    """Plugin por su nombre (con o sin .py); si no, el plugin que tenga ese comando."""
    query = query.lower().removesuffix(".py").lstrip(cmdprefix.current())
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
    note = loader.help_note(name, info["kind"], cmdprefix.current())
    if note:
        lines += [note, ""]
    for names, desc in loader.command_groups(info["kind"], commands, cmdprefix.current()):
        shown = " / ".join(f"<code>{cmdprefix.current()}{html.escape(c)}</code>" for c in names)
        lines.append(f"• {shown} — {html.escape(desc)}")
    credit = loader.help_credit(name, info["kind"])
    if credit:
        lines += ["", credit]
    return "\n".join(lines)[:4000]


@cmd("help", "Muestra el menú de ayuda con foto y botones, o los comandos de un plugin")
async def help_cmd(client, message):
    if len(message.command) > 1:
        name = _find(message.command[1])
        if name:
            await message.edit_text(plugin_text(name), link_preview_options=LinkPreviewOptions(is_disabled=True))
        else:
            names = ", ".join(f"<code>{html.escape(n)}</code>" for n in sorted(PLUGINS))
            await message.edit_text(
                t("help.plugin_not_found", name=html.escape(message.command[1]), list=names, prefix=cmdprefix.current())
            )
        return
    if not getattr(message, "sudo_level", None) and await send_help(client, message):
        return  # con sudo no hay menú con botones: solo tú puedes pulsarlos
    # Sin el asistente no hay menú: se muestra un resumen que siempre cabe en un mensaje
    def names(kind):
        found = sorted(n for n, info in PLUGINS.items() if info["kind"] == kind)
        return found, ", ".join(f"<code>{html.escape(n)}</code>" for n in found) or t("none")

    plugins, plugin_list = names("plugin")
    addons, addon_list = names("addon")
    await message.edit_text(
        t(
            "help.overview",
            plugins=len(plugins),
            plugin_list=plugin_list,
            addons=len(addons),
            addon_list=addon_list,
            commands=len(HELP),
            prefix=cmdprefix.current(),
        )
    )