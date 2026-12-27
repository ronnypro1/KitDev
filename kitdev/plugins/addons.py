# kitdev/plugins/addons.py

import html

from kitdev.config import ADDONS_CHANNEL
from kitdev.core import cmdprefix
from kitdev.core import addon_channels, addons, custom_addons, loader
from kitdev.core.decorators import cmd
from kitdev.core.devmode import dev_only
from kitdev.core.i18n import current, t
from kitdev.core.secrets import redact


def _line(name, kind, data):
    if kind == "new":
        return t("addons.line_new", name=name, commands=html.escape(data or "-"))
    if kind == "updated":
        return t("addons.line_updated", name=name)
    why, extra = data
    reason = t(f"addons.r_{why}", extra=html.escape(redact(extra or "")), prefix=cmdprefix.current())
    return t("addons.line_skip", name=html.escape(name), reason=reason)


@dev_only
async def _sync(client, message):
    if not addons.enabled():
        await message.edit_text(t("addons.sync_off", prefix=cmdprefix.current()))
        return
    await message.edit_text(t("addons.syncing", channel=ADDONS_CHANNEL))
    try:
        results = await addons.run(client, quiet=False)
    except addons.SyncError as e:
        await message.edit_text(t("addons.sync_error", channel=ADDONS_CHANNEL, error=html.escape(redact(e))))
        return
    if not results:
        await message.edit_text(t("addons.sync_none"))
        return
    lines = "\n".join(_line(*item) for item in results)
    await message.edit_text(t("addons.sync_done", lines=lines))


@dev_only
async def _install(client, message):
    name = message.command[2].lower()
    if not addons.NAME_RE.fullmatch(name):
        await message.edit_text(t("addons.bad_name"))
        return
    if not addons.clear_removed(name) and (loader.ADDONS_DIR / f"{name}.py").exists():
        await message.edit_text(t("addons.already", name=name))
        return
    await _sync(client, message)


def _lang(es, en):
    return en if current() == "en" else es


def _owner(message):
    user = getattr(message, "from_user", None)
    return bool(user and user.is_self and message.outgoing and not getattr(message, "sudo_level", None))


def _channel_usage():
    p = cmdprefix.current() + "addons channel"
    return _lang(
        "<b>Canales de addons externos</b>\n\n"
        f"<code>{p} list</code> — listar\n"
        f"<code>{p} add @canal</code> — registrar (también ID -100…)\n"
        f"<code>{p} sync ID confirm</code> — instalar/actualizar el canal\n"
        f"<code>{p} install ID nombre confirm</code> — instalar o restaurar uno\n"
        f"<code>{p} auto ID on confirm</code> — autorizar sincronización automática\n"
        f"<code>{p} auto ID off</code> — desactivar\n"
        f"<code>{p} remove ID</code> — desvincular sin borrar archivos\n\n"
        "⚠️ Los addons externos ejecutan código con los permisos de tu cuenta. "
        "Autoriza únicamente canales de confianza.",
        "<b>Third-party addon channels</b>\n\n"
        f"<code>{p} list</code> — list\n"
        f"<code>{p} add @channel</code> — register (or -100… ID)\n"
        f"<code>{p} sync ID confirm</code> — install/update channel addons\n"
        f"<code>{p} install ID name confirm</code> — install or restore one\n"
        f"<code>{p} auto ID on confirm</code> — authorize automatic sync\n"
        f"<code>{p} auto ID off</code> — disable\n"
        f"<code>{p} remove ID</code> — unlink without deleting files\n\n"
        "⚠️ External addons run with your account permissions. Only authorize channels you trust.",
    )


@dev_only
async def _channel(client, message, args):
    if not _owner(message):
        return
    if not args or args == ["help"]:
        await message.edit_text(_channel_usage())
        return
    action = args[0].lower()
    try:
        if action == "list" and len(args) == 1:
            channels = addon_channels.channels()
            lines = [
                f"• {html.escape(entry['title'])} · <code>{key}</code> · "
                + ("Auto: ON" if entry.get("auto") else "Auto: OFF")
                for key, entry in sorted(channels.items())
            ]
            await message.edit_text(_lang("<b>Canales externos</b>", "<b>External channels</b>") + "\n\n" + ("\n".join(lines[:30]) or t("none")))
            return
        if action == "add" and len(args) == 2:
            channel_id = await custom_addons.register(client, args[1])
            await message.edit_text(_lang("Canal registrado. Auto desactivado.", "Channel registered. Auto disabled.") + f"\n<code>{channel_id}</code>")
            return
        if len(args) < 2:
            await message.edit_text(_channel_usage())
            return
        channel_id = int(args[1])
        if str(channel_id) not in addon_channels.channels():
            raise ValueError(_lang("Canal no registrado.", "Channel not registered."))
        if action == "remove" and len(args) == 2:
            addon_channels.remove(channel_id)
            await message.edit_text(_lang("Canal desvinculado. Los addons instalados y su origen se conservan.", "Channel unlinked. Installed addons and provenance are preserved."))
            return
        if action == "auto" and args[2:] in (["on", "confirm"], ["off"]):
            enabled = args[2] == "on"
            addon_channels.set_auto(channel_id, enabled)
            await message.edit_text(_lang("Sincronización automática: ", "Automatic sync: ") + ("ON" if enabled else "OFF"))
            return
        if action == "sync" and args[2:] == ["confirm"]:
            name = None
        elif action == "install" and len(args) == 4 and args[3] == "confirm" and addons.NAME_RE.fullmatch(args[2]):
            name = args[2]
        else:
            await message.edit_text(_channel_usage())
            return
        await message.edit_text(_lang("Revisando addons externos…", "Checking external addons…"))
        results = await custom_addons.sync(client, channel_id, name=name)
        lines = addons.summary(results)
        await message.edit_text(html.escape("\n".join(lines)[:3500]) if lines else t("addons.sync_none"))
    except (ValueError, addons.SyncError) as e:
        await message.edit_text(html.escape(redact(e)[:300]))
    except Exception:
        await message.edit_text(_lang("No se pudo acceder al canal. Comprueba que tu cuenta sea miembro y que el ID sea correcto.", "Could not access the channel. Check your membership and the channel ID."))


@cmd("addons", "Muestra los addons instalados y busca nuevos en el canal oficial")
async def addons_cmd(client, message):
    if not _owner(message):
        return
    raw_args = message.command[1:]
    args = [a.lower() for a in raw_args]
    if args[:1] in (["channel"], ["channels"]):
        await _channel(client, message, raw_args[1:])
        return
    if args[:1] == ["sync"]:
        await _sync(client, message)
        return
    if args[:1] == ["install"]:
        if len(args) < 2:
            await message.edit_text(t("addons.install_usage", prefix=cmdprefix.current()))
            return
        await _install(client, message)
        return
    tracked = addons._tracked()
    names = [path.stem for path in loader.addon_files()]
    external = addon_channels.tracked()
    shown = ", ".join(f"<code>{n}</code>" + (" 🌐" if n in tracked else " ⚠️" if n in external else "") for n in names) or t("none")
    on = addons.enabled()
    hint = "" if on else "\n\n" + t("addons.off_hint", prefix=cmdprefix.current())
    await message.edit_text(
        t(
            "addons.status",
            channel=ADDONS_CHANNEL,
            state=t("state.on") if on else t("state.off"),
            count=len(names),
            list=shown,
            prefix=cmdprefix.current(),
            hint=hint + "\n\n" + _lang("Canales externos:", "External channels:") + f" <code>{cmdprefix.current()}addons channel</code>",
        )
    )


