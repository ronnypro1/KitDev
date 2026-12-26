# kitdev/plugins/sudo.py

from pyrogram.handlers import MessageHandler

from kitdev.core import cmdprefix
from kitdev.core import inline, sudo
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.i18n import t

GROUP_NUM = -2  # antes que PM Permit (-1) y el resto: el comando de un sudo no debe pasar por sus filtros
MAX_SHOWN = 40


async def _target(client, message):
    """Persona del comando: (id, nombre, @usuario, es_bot) o None.

    Sirve la persona a la que respondes, un @usuario o un ID (ver sudo.resolve_ref).
    """
    reply = message.reply_to_message
    if reply and reply.from_user:
        return sudo.user_info(reply.from_user)
    args = message.command[1:]
    return await sudo.resolve_ref(client, args[0]) if args else None


async def _grant(client, message, new_level):
    target = await _target(client, message)
    if target is None:
        name = "addsudo" if new_level == sudo.SUDO else "fullsudo"
        await message.edit_text(t("sudo.no_target", prefix=cmdprefix.current(), command=name))
        return
    user_id, name, username, is_bot = target
    if user_id == client.me.id:
        await message.edit_text(t("sudo.not_self"))
        return
    if is_bot:
        await message.edit_text(t("sudo.is_bot"))
        return
    before = sudo.level(user_id)
    if new_level == sudo.FULL and before != sudo.FULL:
        async def grant_full(update):
            if sudo.level(user_id) != before:
                return t("sp.toast_expired")
            key, _ = await sudo.grant(user_id, new_level, name, username)
            return t(key, who=sudo.who(user_id, name))
        if not await inline.ask_confirm(
            client, message, t("sp.confirm", who=sudo.who(user_id, name)), grant_full,
            yes_label=t("sp.yes_full"), no_label=t("cancel"),
            cancelled_text=t("security.cancelled"), working_text=t("security.working"),
        ):
            await message.edit_text(t("security.confirm_required"))
        return
    key, _ = await sudo.grant(user_id, new_level, name, username)
    await message.edit_text(t(key, who=sudo.who(user_id, name)))


@cmd("addsudo", f"Da sudo a una persona: {cmdprefix.current()}addsudo [@usuario|ID] o respondiendo a su mensaje")
async def addsudo(client, message):
    await _grant(client, message, sudo.SUDO)


@cmd("fullsudo", f"Da fullsudo (acceso completo) a una persona: {cmdprefix.current()}fullsudo [@usuario|ID] o respondiendo")
async def fullsudo(client, message):
    await _grant(client, message, sudo.FULL)


@cmd("delsudo", f"Quita el sudo o fullsudo a una persona: {cmdprefix.current()}delsudo [@usuario|ID] o respondiendo")
async def delsudo(client, message):
    target = await _target(client, message)
    args = message.command[1:]
    if target is None and args and not message.reply_to_message:
        user_id = sudo.find_by_username(args[0])  # ya no se resuelve en Telegram, pero estaba en la lista
        target = (user_id, None, None, False) if user_id else None
    if target is None:
        await message.edit_text(t("sudo.no_target", prefix=cmdprefix.current(), command="delsudo"))
        return
    user_id, name, _, _ = target
    stored = {row[0]: row[2] for row in sudo.rows()}
    who = sudo.who(user_id, name or stored.get(user_id))
    if await sudo.remove(user_id):
        await message.edit_text(t("sudo.removed", who=who))
    else:
        await message.edit_text(t("sudo.not_in_list", who=who))


@cmd("listsudo", "Lista a las personas con sudo y fullsudo (tabla)")
async def listsudo(client, message):
    rows = sudo.rows()
    if not rows:
        await message.edit_text(t("sudo.empty"))
        return
    rows = (await sudo.refresh(client, rows))[:MAX_SHOWN]
    title = f'<p>{t("sudo.list_title", count=len(rows))}</p>'
    if await inline.send_rich_html(client, message, title + sudo.table_html(rows)):
        return  # tabla rica enviada por el asistente
    await message.edit_text((t("sudo.list_title", count=len(rows)) + "\n\n" + sudo.plain_lines(rows))[:4000])  # sin asistente


# El comando de un sudo se ejecuta con tu cuenta (ver core/sudo.py)
_handler = MessageHandler(sudo.on_message, sudo.command_filter())
app.add_handler(_handler, group=GROUP_NUM)
HANDLERS.setdefault(__name__, []).append(_handler)
