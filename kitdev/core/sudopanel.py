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
import secrets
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

_pending = {}  # id -> pending fullsudo grant
_risk_pending = {}  # actor -> (target, command, nonce, expiry)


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
    keyboard = []
    if user_level == sudo.FULL:
        change = _btn(t("sp.down_btn"), f"set:sudo:down:{user_id}", BLUE)
    else:
        change = _btn(t("sp.up_btn"), f"set:sudo:full:{user_id}", RED)
        on, total = _counts(user_id)
        lines.append(t("sp.person_cmds", mode=t("sp.pcmds_own" if sudo.has_personal(user_id) else "sp.pcmds_general"), on=on, total=total))
        keyboard.append([_btn(t("sp.person_cmds_btn"), _data(user_id, "cmds"), BLUE)])
    body = "<p>" + "<br>".join(lines) + "</p>"
    keyboard += [[change, _btn(t("sp.del_btn"), f"set:sudo:del:{user_id}", RED)], [_btn(t("back"), "set:sudo")]]
    markup = InlineKeyboardMarkup(keyboard)
    return body, "\n".join(lines), markup


def confirm_screen(user_id, name, nonce):
    text = t("sp.confirm", who=sudo.who(user_id, name))
    markup = InlineKeyboardMarkup(
        [[_btn(t("sp.yes_full"), f"set:sudo:yes:{user_id}:{nonce}", GREEN), _btn(t("cancel"), "set:sudo", RED)]]
    )
    return f"<p>{text}</p>", text, markup


def prompt_screen(new_level):
    text = t("sp.prompt_full" if new_level == sudo.FULL else "sp.prompt_sudo")
    markup = InlineKeyboardMarkup([[_btn(t("cancel"), "set:sudo", RED)]])
    return f"<p>{text}</p>", text, markup


# ---------- comandos que puede usar un sudo ----------


PERSONAL = {"cmds": "pc", "cp": "pp", "tg": "pt", "ok": "po", "rs": "pr"}  # acción general -> la de una persona


def _label(name):
    """Cómo se ve un comando en el panel (la opción de snips no es un comando con prefijo)."""
    return sudo.SNIP_SEND_LABEL if name == sudo.SNIP_SEND else name


def _data(uid, action, *rest):
    """callback_data de una acción de comandos: general (set:sudo:cp:admin) o de una persona (set:sudo:pp:<ID>:admin)."""
    if uid is None:
        return ":".join(("set:sudo", action, *rest))
    return ":".join(("set:sudo", PERSONAL[action], str(uid), *rest))


def _back(uid):
    return "set:sudo" if uid is None else f"set:sudo:u:{uid}"


def _who(uid):
    row = _row(uid)
    return sudo.who(uid, row[2] if row else None)


def _counts(uid=None):
    """(activados, total) de todos los comandos que se pueden dar."""
    names = {name for _, commands in sudo.eligible() for name in commands}
    return len(names & sudo.allowed_commands(uid)), len(names)


def cmds_screen(uid=None):
    on, total = _counts(uid)
    if uid is None:
        title = t("sp.cmds_title", on=on, total=total)
        mode = t("sp.cmds_custom" if sudo.is_custom() else "sp.cmds_default")
        intro = t("sp.cmds_intro", prefix=SUDO_PREFIX, mode=mode)
        if sudo.personal_count():
            intro += " " + t("sp.cmds_personal_note", count=sudo.personal_count())
        reset = sudo.is_custom()
    else:
        title = t("sp.pcmds_title", who=_who(uid), on=on, total=total)
        mode = t("sp.pcmds_own" if sudo.has_personal(uid) else "sp.pcmds_general")
        intro = t("sp.pcmds_intro", who=_who(uid), prefix=SUDO_PREFIX, mode=mode)
        reset = sudo.has_personal(uid)
    allowed = sudo.allowed_commands(uid)
    buttons = [
        _btn(f"{plugin} · {len(allowed.intersection(names))}/{len(names)}", _data(uid, "cp", plugin), BLUE)
        for plugin, names in sudo.eligible()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    if reset:
        rows.append([_btn(t("sp.cmds_reset" if uid is None else "sp.pcmds_reset"), _data(uid, "rs"), RED)])
    rows.append([_btn(t("back"), _back(uid))])
    return f"<p>{title}</p><p>{intro}</p>", f"{title}\n\n{intro}", InlineKeyboardMarkup(rows)


def group_screen(plugin, uid=None):
    names = next((commands for name, commands in sudo.eligible() if name == plugin), None)
    if names is None:
        return cmds_screen(uid)
    allowed = sudo.allowed_commands(uid)
    on = len(allowed.intersection(names))
    if uid is None:
        title = t("sp.cmds_group_title", plugin=plugin, on=on, total=len(names))
    else:
        title = t("sp.pcmds_group_title", plugin=plugin, who=_who(uid), on=on, total=len(names))
    intro = t("sp.cmds_group_intro", prefix=SUDO_PREFIX)
    buttons = [
        _btn(("✅ " if name in allowed else "▫️ ") + _label(name), _data(uid, "tg", name), GREEN if name in allowed else PLAIN)
        for name in names
    ]
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    rows.append([_btn(t("back"), _data(uid, "cmds"))])
    return f"<p>{title}</p><p>{intro}</p>", f"{title}\n\n{intro}", InlineKeyboardMarkup(rows)


def risky_screen(command, plugin, uid, nonce):
    if uid is None:
        text = t("sp.cmds_risky", command=f"{SUDO_PREFIX}{_label(command)}")
    else:
        text = t("sp.pcmds_risky", command=f"{SUDO_PREFIX}{_label(command)}", who=_who(uid))
    markup = InlineKeyboardMarkup(
        [[_btn(t("sp.cmds_yes"), _data(uid, "ok", command, nonce), GREEN), _btn(t("cancel"), _data(uid, "cp", plugin), RED)]]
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


def _remember(user_id, name, username, actor):
    now = time.time()
    for key in [k for k, v in _pending.items() if now - v[2] > PENDING_SECONDS]:
        del _pending[key]
    nonce = secrets.token_hex(8)
    _pending[user_id] = (name, username, now, actor, nonce, sudo.level(user_id))
    return nonce


async def handle(callback_query, args, *, edit, wait_for):
    """Botones `set:sudo[:acción[:dato]]`. Devuelve el aviso corto (o None)."""
    action = args[0] if args else None
    arg = args[1] if len(args) > 1 else None
    toast = None
    user_id = int(arg) if arg and arg.lstrip("-").isdigit() else None
    if action != "yes":
        for key, value in list(_pending.items()):
            if value[3] == callback_query.from_user.id:
                _pending.pop(key, None)
    if action == "u" and user_id is not None:
        await show(callback_query, person_screen(user_id), edit)
        return None
    uid = None
    personal_action = {v: k for k, v in PERSONAL.items()}.get(action)
    if personal_action:  # comandos de una sola persona: set:sudo:<pc|pp|pt|po|pr>:<ID>[:dato]
        row = _row(user_id) if user_id is not None else None
        if row is None or row[1] != sudo.SUDO:
            await show(callback_query, main_screen(), edit)  # ya no está o es fullsudo (tiene todos)
            return t("sp.toast_gone")
        uid, action = user_id, personal_action
        arg = args[2] if len(args) > 2 else None
    if action == "cmds":
        await show(callback_query, cmds_screen(uid), edit)
        return None
    if action == "cp" and arg:
        await show(callback_query, group_screen(arg, uid), edit)
        return None
    actor = callback_query.from_user.id
    if action != "ok":
        _risk_pending.pop(actor, None)
    if action in ("tg", "ok") and arg:
        plugin = _plugin_of(arg)
        if plugin is None:
            await show(callback_query, cmds_screen(uid), edit)
            return t("sp.toast_cmd_gone")
        if action == "tg" and arg in sudo.RISKY and arg not in sudo.allowed_commands(uid):
            nonce = secrets.token_hex(6)
            _risk_pending[actor] = (uid, arg, nonce, time.time() + PENDING_SECONDS)
            await show(callback_query, risky_screen(arg, plugin, uid, nonce), edit)
            return None
        if action == "ok":
            nonce = args[3 if uid is not None else 2] if len(args) > (3 if uid is not None else 2) else None
            pending = _risk_pending.get(actor)
            if not pending or pending[:3] != (uid, arg, nonce) or pending[3] < time.time():
                return t("sp.toast_expired")
            _risk_pending.pop(actor, None)
        was_on = arg in sudo.allowed_commands(uid)
        if action == "tg" or not was_on:  # "ok" confirma darlo: si ya estaba dado (doble toque) no se cambia nada
            sudo.toggle(arg, uid)
        now_on = (not was_on) if action == "tg" else True
        toast = t("sp.toast_cmd_on" if now_on else "sp.toast_cmd_off", command=_label(arg))
        await show(callback_query, group_screen(plugin, uid), edit)
        return toast
    if action == "rs":
        sudo.reset_commands(uid)
        await show(callback_query, cmds_screen(uid), edit)
        return t("sp.toast_cmd_reset" if uid is None else "sp.toast_pcmd_reset")
    if action == "add" and arg in (sudo.SUDO, sudo.FULL):
        wait_for(f"sudo_add:{arg}")
        await show(callback_query, prompt_screen(arg), edit)
        return None
    if action == "full" and user_id is not None:
        row = _row(user_id)
        if row is None:
            toast = t("sp.toast_gone")
        else:
            nonce = _remember(user_id, row[2], row[3], callback_query.from_user.id)
            await show(callback_query, confirm_screen(user_id, row[2], nonce), edit)
            return None
    elif action == "yes" and user_id is not None:
        entry = _pending.get(user_id)
        nonce = args[2] if len(args) > 2 else None
        if (not entry or entry[3] != callback_query.from_user.id or entry[4] != nonce
                or time.time() - entry[2] > PENDING_SECONDS or entry[5] != sudo.level(user_id)):
            toast = t("sp.toast_expired")
        else:
            _pending.pop(user_id)
            await sudo.grant(user_id, sudo.FULL, entry[0], entry[1])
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
        nonce = _remember(user_id, name, username, message.from_user.id)
        await send(message, confirm_screen(user_id, name, nonce))
        return
    key, _ = await sudo.grant(user_id, new_level, name, username)
    await message.reply_text(t(key, who=sudo.who(user_id, name)))
    await send(message, main_screen())
