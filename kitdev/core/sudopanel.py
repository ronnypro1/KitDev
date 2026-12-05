# kitdev/core/sudopanel.py

"""Panel de sudo en los ajustes del asistente: ver, añadir, subir, bajar y quitar a quien tiene sudo.

Es un mensaje rico con una tabla compacta y botones con color (verde = añadir, azul = sudo, rojo = fullsudo
o quitar). Si Telegram no lo admite se usa el mismo panel con texto normal y botones inline de color.
Solo lo puede usar el dueño: un fullsudo entra al resto de los ajustes pero no a esta sección.
Los comandos `.addsudo`, `.fullsudo`, `.delsudo` y `.listsudo` hacen lo mismo y comparten la lógica (core/sudo.py).
Desde «🛠 Comandos de sudo» eliges qué comandos puede usar un sudo normal (un fullsudo puede todos); la lista se
guarda en el ajuste `sudo_commands` y la leen tanto el userbot como el modo administrador del asistente.
"""

import logging
import time

from pyrogram import enums
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from kitdev.config import SUDO_PREFIX
from kitdev.core import inline, sudo
from kitdev.core.i18n import t

log = logging.getLogger("kitdev")

MAX_SHOWN = 40  # personas que caben en el panel
PENDING_SECONDS = 300  # tiempo para confirmar un fullsudo
LABEL_MAX = 18
RED, GREEN, BLUE = enums.ButtonStyle.DANGER, enums.ButtonStyle.SUCCESS, enums.ButtonStyle.PRIMARY
PLAIN = enums.ButtonStyle.DEFAULT

_pending = {}  # id -> (nombre, @usuario, hora): fullsudo que espera la confirmación del dueño


def _btn(text, data, style=PLAIN):
    return InlineKeyboardButton(text, callback_data=data, style=style)


def _short(name):
    return name if len(name) <= LABEL_MAX else name[: LABEL_MAX - 1] + "…"


def _row(user_id):
    return next((row for row in sudo.rows() if row[0] == user_id), None)


# ---------- pantallas: (HTML rico, texto normal, teclado) ----------


def main_screen():
    current = sudo.rows()[:MAX_SHOWN]
    title = t("sp.title", count=len(current))
    intro = t("sp.intro", prefix=SUDO_PREFIX)
    body = f"<p>{title}</p><p>{intro}</p>" + (sudo.table_html(current) if current else f'<p>{t("sp.empty")}</p>')
    plain = f"{title}\n\n{intro}\n\n" + (sudo.plain_lines(current) if current else t("sp.empty"))
    people = [
        _btn(
            ("👑 " if user_level == sudo.FULL else "🔑 ") + _short(name or str(user_id)),
            f"set:sudo:u:{user_id}",
            RED if user_level == sudo.FULL else BLUE,
        )
        for user_id, user_level, name, _, _ in current
    ]
    rows = [people[i : i + 2] for i in range(0, len(people), 2)]
    rows.append([_btn(t("sp.add_sudo"), "set:sudo:add:sudo", GREEN), _btn(t("sp.add_full"), "set:sudo:add:full", RED)])
    rows.append([_btn(t("sp.cmds_btn"), "set:sudo:cmds", BLUE)])
    rows.append([_btn(t("back"), "set:home")])
    return body, plain, InlineKeyboardMarkup(rows)


def person_screen(user_id):
    row = _row(user_id)
    if row is None:
        return main_screen()
    _, user_level, name, username, _ = row
    lines = [sudo.who(user_id, name)]
    if username:
        lines.append(f"@{username}")
    lines.append(t("sp.level", level=t("sudo.level_" + user_level)))
    body = "<p>" + "<br>".join(lines) + "</p>"
    if user_level == sudo.FULL:
        change = _btn(t("sp.down_btn"), f"set:sudo:down:{user_id}", BLUE)
    else:
        change = _btn(t("sp.up_btn"), f"set:sudo:full:{user_id}", RED)
    markup = InlineKeyboardMarkup(
        [[change, _btn(t("sp.del_btn"), f"set:sudo:del:{user_id}", RED)], [_btn(t("back"), "set:sudo")]]
    )
    return body, "\n".join(lines), markup


def confirm_screen(user_id, name):
    text = t("sp.confirm", who=sudo.who(user_id, name))
    markup = InlineKeyboardMarkup(
        [[_btn(t("sp.yes_full"), f"set:sudo:yes:{user_id}", GREEN), _btn(t("cancel"), "set:sudo", RED)]]
    )
    return f"<p>{text}</p>", text, markup


def prompt_screen(new_level):
    text = t("sp.prompt_full" if new_level == sudo.FULL else "sp.prompt_sudo")
    markup = InlineKeyboardMarkup([[_btn(t("cancel"), "set:sudo", RED)]])
    return f"<p>{text}</p>", text, markup


# ---------- comandos que puede usar un sudo ----------


def _counts():
    """(activados, total) de todos los comandos que se pueden dar."""
    groups = sudo.eligible()
    names = {name for _, commands in groups for name in commands}
    return len(names & sudo.allowed_commands()), len(names)


def cmds_screen():
    on, total = _counts()
    title = t("sp.cmds_title", on=on, total=total)
    mode = t("sp.cmds_custom" if sudo.is_custom() else "sp.cmds_default")
    intro = t("sp.cmds_intro", prefix=SUDO_PREFIX, mode=mode)
    allowed = sudo.allowed_commands()
    buttons = [
        _btn(f"{plugin} · {len(allowed.intersection(names))}/{len(names)}", f"set:sudo:cp:{plugin}", BLUE)
        for plugin, names in sudo.eligible()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    if sudo.is_custom():
        rows.append([_btn(t("sp.cmds_reset"), "set:sudo:rs", RED)])
    rows.append([_btn(t("back"), "set:sudo")])
    return f"<p>{title}</p><p>{intro}</p>", f"{title}\n\n{intro}", InlineKeyboardMarkup(rows)


def group_screen(plugin):
    names = next((commands for name, commands in sudo.eligible() if name == plugin), None)
    if names is None:
        return cmds_screen()
    allowed = sudo.allowed_commands()
    title = t("sp.cmds_group_title", plugin=plugin, on=len(allowed.intersection(names)), total=len(names))
    intro = t("sp.cmds_group_intro", prefix=SUDO_PREFIX)
    buttons = [
        _btn(("✅ " if name in allowed else "▫️ ") + name, f"set:sudo:tg:{name}", GREEN if name in allowed else PLAIN)
        for name in names
    ]
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    rows.append([_btn(t("back"), "set:sudo:cmds")])
    return f"<p>{title}</p><p>{intro}</p>", f"{title}\n\n{intro}", InlineKeyboardMarkup(rows)


def risky_screen(command, plugin):
    text = t("sp.cmds_risky", command=f"{SUDO_PREFIX}{command}")
    markup = InlineKeyboardMarkup(
        [[_btn(t("sp.cmds_yes"), f"set:sudo:ok:{command}", GREEN), _btn(t("cancel"), f"set:sudo:cp:{plugin}", RED)]]
    )
    return f"<p>{text}</p>", text, markup


def _plugin_of(command):
    return next((plugin for plugin, names in sudo.eligible() if command in names), None)


# ---------- mostrar ----------


async def show(callback_query, screen, edit):
    """Edita el mensaje del panel: rico si se puede y, si no, texto normal (`edit` lo pasa welcome)."""
    body, plain, markup = screen
    if inline.rich_available():
        try:
            rich, below = inline.rich_html(body, markup)
            await callback_query.edit_message_text(rich_message=rich, reply_markup=below)
            return
        except Exception as e:
            if getattr(e, "ID", "") == "MESSAGE_NOT_MODIFIED":
                return
            log.warning("El panel de sudo no pudo ser un mensaje rico, se usa texto normal: %s", e)
    await edit(callback_query, plain, markup)


async def send(message, screen):
    """Responde con el panel como mensaje nuevo (rico si se puede, si no texto normal)."""
    body, plain, markup = screen
    if inline.rich_available():
        try:
            rich, below = inline.rich_html(body, markup)
            await message.reply_rich(rich, reply_markup=below)
            return
        except Exception as e:
            log.warning("El panel de sudo no pudo ser un mensaje rico, se usa texto normal: %s", e)
    await message.reply_text(plain, reply_markup=markup)


# ---------- acciones ----------


def _remember(user_id, name, username):
    now = time.time()
    for key in [k for k, v in _pending.items() if now - v[2] > PENDING_SECONDS]:
        del _pending[key]
    _pending[user_id] = (name, username, now)


async def handle(callback_query, args, *, edit, wait_for):
    """Botones `set:sudo[:acción[:dato]]`. Devuelve el aviso corto (o None)."""
    action = args[0] if args else None
    arg = args[1] if len(args) > 1 else None
    toast = None
    user_id = int(arg) if arg and arg.lstrip("-").isdigit() else None
    if action == "u" and user_id is not None:
        await show(callback_query, person_screen(user_id), edit)
        return None
    if action == "cmds":
        await show(callback_query, cmds_screen(), edit)
        return None
    if action == "cp" and arg:
        await show(callback_query, group_screen(arg), edit)
        return None
    if action in ("tg", "ok") and arg:
        plugin = _plugin_of(arg)
        if plugin is None:
            await show(callback_query, cmds_screen(), edit)
            return t("sp.toast_cmd_gone")
        if action == "tg" and arg in sudo.RISKY and arg not in sudo.allowed_commands():
            await show(callback_query, risky_screen(arg, plugin), edit)  # darlo pide confirmación
            return None
        was_on = arg in sudo.allowed_commands()
        if action == "tg" or not was_on:  # "ok" confirma darlo: si ya estaba dado (doble toque) no se cambia nada
            sudo.toggle(arg)
        now_on = (not was_on) if action == "tg" else True
        toast = t("sp.toast_cmd_on" if now_on else "sp.toast_cmd_off", command=arg)
        await show(callback_query, group_screen(plugin), edit)
        return toast
    if action == "rs":
        sudo.reset_commands()
        await show(callback_query, cmds_screen(), edit)
        return t("sp.toast_cmd_reset")
    if action == "add" and arg in (sudo.SUDO, sudo.FULL):
        wait_for(f"sudo_add:{arg}")
        await show(callback_query, prompt_screen(arg), edit)
        return None
    if action == "full" and user_id is not None:
        row = _row(user_id)
        if row is None:
            toast = t("sp.toast_gone")
        else:
            _remember(user_id, row[2], row[3])
            await show(callback_query, confirm_screen(user_id, row[2]), edit)
            return None
    elif action == "yes" and user_id is not None:
        name, username, at = _pending.pop(user_id, (None, None, 0))
        row = _row(user_id)
        if row is None and time.time() - at > PENDING_SECONDS:
            toast = t("sp.toast_expired")  # caducó la confirmación
        else:
            if row is not None and name is None:
                name, username = row[2], row[3]
            await sudo.grant(user_id, sudo.FULL, name, username)
            toast = t("sp.toast_full")
    elif action == "down" and user_id is not None:
        if sudo.level(user_id):
            await sudo.grant(user_id, sudo.SUDO)
            toast = t("sp.toast_sudo")
    elif action == "del" and user_id is not None:
        toast = t("sp.toast_del") if await sudo.remove(user_id) else t("sp.toast_gone")
    await show(callback_query, main_screen(), edit)
    return toast


async def save_add(message, new_level, *, userbot, owner_id, reset_wait):
    """Respuesta del dueño al pedirle a quién dar sudo: @usuario, ID o un mensaje reenviado de esa persona."""
    origin = getattr(message, "forward_origin", None)
    sender = getattr(origin, "sender_user", None)
    if sender is not None:
        target = sudo.user_info(sender)
    else:
        words = (message.text or "").split()
        target = await sudo.resolve_ref(userbot, words[0]) if words else None
    if target is None:
        await message.reply_text(t("sp.err_notfound"))  # sigue esperando otra respuesta
        return
    user_id, name, username, is_bot = target
    if user_id == owner_id:
        await message.reply_text(t("sudo.not_self"))
        return
    if is_bot:
        await message.reply_text(t("sudo.is_bot"))
        return
    reset_wait()
    if new_level == sudo.FULL and sudo.level(user_id) != sudo.FULL:
        _remember(user_id, name, username)  # el fullsudo se confirma con botones antes de darlo
        await send(message, confirm_screen(user_id, name))
        return
    key, _ = await sudo.grant(user_id, new_level, name, username)
    await message.reply_text(t(key, who=sudo.who(user_id, name)))
    await send(message, main_screen())
