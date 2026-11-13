# kitdev/plugins/sudo.py

import html

from pyrogram.handlers import MessageHandler

from kitdev.config import PREFIX
from kitdev.core import inline, sudo
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.i18n import t

GROUP_NUM = -2  # antes que PM Permit (-1) y el resto: el comando de un sudo no debe pasar por sus filtros
MAX_SHOWN = 40


def _full_name(user):
    return " ".join(filter(None, [getattr(user, "first_name", None), getattr(user, "last_name", None)])).strip() or None


def _mention(user_id, name):
    return f'<a href="tg://user?id={user_id}">{html.escape(name or str(user_id))}</a>'


def _who(user_id, name):
    return f"{_mention(user_id, name)} (<code>{user_id}</code>)"


async def _target(client, message):
    """Persona del comando: (id, nombre, @usuario, es_bot) o None.

    Sirve la persona a la que respondes, un @usuario o un ID. Con un ID que esta sesión aún no ha visto
    basta el número.
    """
    reply = message.reply_to_message
    if reply and reply.from_user:
        user = reply.from_user
    else:
        args = message.command[1:]
        if not args:
            return None
        ref = args[0].lstrip("@")
        if ref.isdigit():
            try:
                user = await client.get_users(int(ref))
            except Exception:
                return int(ref), None, None, False
        else:
            try:
                user = await client.get_users(ref)
            except Exception:
                return None
    if isinstance(user, list):
        return None
    return user.id, _full_name(user), getattr(user, "username", None), bool(user.is_bot)


async def _grant(client, message, new_level):
    target = await _target(client, message)
    if target is None:
        name = "addsudo" if new_level == sudo.SUDO else "fullsudo"
        await message.edit_text(t("sudo.no_target", prefix=PREFIX, command=name))
        return
    user_id, name, username, is_bot = target
    if user_id == client.me.id:
        await message.edit_text(t("sudo.not_self"))
        return
    if is_bot:
        await message.edit_text(t("sudo.is_bot"))
        return
    who = _who(user_id, name)
    previous = sudo.level(user_id)
    if previous == new_level:
        await message.edit_text(t("sudo.already_full" if new_level == sudo.FULL else "sudo.already_sudo", who=who))
        return
    sudo.add(user_id, new_level, name, username)
    if previous is None:
        key = "sudo.added_full" if new_level == sudo.FULL else "sudo.added"
    else:
        key = "sudo.changed_full" if new_level == sudo.FULL else "sudo.changed_sudo"
    await message.edit_text(t(key, who=who))


@cmd("addsudo", f"Da sudo a una persona: {PREFIX}addsudo [@usuario|ID] o respondiendo a su mensaje")
async def addsudo(client, message):
    await _grant(client, message, sudo.SUDO)


@cmd("fullsudo", f"Da fullsudo (acceso completo) a una persona: {PREFIX}fullsudo [@usuario|ID] o respondiendo")
async def fullsudo(client, message):
    await _grant(client, message, sudo.FULL)


@cmd("delsudo", f"Quita el sudo o fullsudo a una persona: {PREFIX}delsudo [@usuario|ID] o respondiendo")
async def delsudo(client, message):
    target = await _target(client, message)
    args = message.command[1:]
    if target is None and args and not message.reply_to_message:
        user_id = sudo.find_by_username(args[0])  # ya no se resuelve en Telegram, pero estaba en la lista
        target = (user_id, None, None, False) if user_id else None
    if target is None:
        await message.edit_text(t("sudo.no_target", prefix=PREFIX, command="delsudo"))
        return
    user_id, name, _, _ = target
    stored = {row[0]: row[2] for row in sudo.rows()}
    who = _who(user_id, name or stored.get(user_id))
    if sudo.remove(user_id):
        await message.edit_text(t("sudo.removed", who=who))
    else:
        await message.edit_text(t("sudo.not_in_list", who=who))


async def _refresh(client, rows):
    """Pone al día nombre y @usuario de quienes figuran en la lista."""
    try:
        users = await client.get_users([row[0] for row in rows])
    except Exception:
        return sudo.rows()  # alguno no se resuelve: se muestra lo guardado
    for user in users if isinstance(users, list) else [users]:
        sudo.set_info(user.id, _full_name(user), getattr(user, "username", None))
    return sudo.rows()


def _table_html(rows):
    keys = ("pmp.col_name", "pmp.col_id", "pmp.col_user", "sudo.col_level")
    head = "".join(f'<td align="left" valign="middle"><b>{t(key)}</b></td>' for key in keys)
    body = "".join(
        f'<tr><td align="left" valign="middle">{_mention(user_id, name)}</td>'
        f'<td align="left" valign="middle"><code>{user_id}</code></td>'
        f'<td align="left" valign="middle">{"@" + html.escape(username) if username else "—"}</td>'
        f'<td align="left" valign="middle">{t("sudo.level_" + level)}</td></tr>'
        for user_id, level, name, username, _ in rows
    )
    return f'<p>{t("sudo.list_title", count=len(rows))}</p><table bordered compact><tr>{head}</tr>{body}</table>'


def _plain_lines(rows):
    return "\n".join(
        f"• {_mention(user_id, name)} · <code>{user_id}</code>"
        + (f" · @{html.escape(username)}" if username else "")
        + f" · {t('sudo.level_' + level)}"
        for user_id, level, name, username, _ in rows
    )


@cmd("listsudo", "Lista a las personas con sudo y fullsudo (tabla)")
async def listsudo(client, message):
    rows = sudo.rows()
    if not rows:
        await message.edit_text(t("sudo.empty"))
        return
    rows = (await _refresh(client, rows))[:MAX_SHOWN]
    if await inline.send_rich_html(client, message, _table_html(rows)):
        return  # tabla rica enviada por el asistente
    await message.edit_text((t("sudo.list_title", count=len(rows)) + "\n\n" + _plain_lines(rows))[:4000])  # sin asistente


# El comando de un sudo se ejecuta con tu cuenta (ver core/sudo.py)
_handler = MessageHandler(sudo.on_message, sudo.command_filter())
app.add_handler(_handler, group=GROUP_NUM)
HANDLERS.setdefault(__name__, []).append(_handler)
