# kitdev/plugins/pmpermit.py

import asyncio
import html
import io
import time

from pyrogram import filters
from pyrogram.handlers import MessageHandler

from kitdev.core import cmdprefix
from kitdev.core import autosend, emoji, pmpermit, settings
from kitdev.core.assistant import get_assistant
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.errors import report, safe
from kitdev.core.i18n import t
from kitdev.core import inline
from kitdev.core.inline import send_pm_permit

MAX_TABLE = 30  # con más personas que estas, la lista se envía como archivo .txt

COOLDOWN = 3  # segundos: varios mensajes seguidos (álbum, ráfaga) cuentan como un solo aviso

SELF_SEND = 10  # segundos tras enviar un aviso en los que un saliente en ese chat no cuenta como tuyo

_last = {}  # usuario -> momento del último aviso
_locks = {}
_notice_id = {}  # usuario -> id del último aviso enviado (para borrarlo al mandar el siguiente)
_sent_at = {}  # chat -> momento en que PM Permit envió algo ahí


async def _owner_name(client):
    me = await client.get_me()
    return " ".join(filter(None, [me.first_name, me.last_name])).strip()[:40]


async def _send_direct(client, chat_id, user_id, info, warns, limit):
    """Envía el aviso con tu propia cuenta (con la media configurada, si hay). Devuelve el id o None.

    Con Premium el texto lleva los emojis premium; si Telegram lo rechaza, se reintenta con los normales.
    """
    template = settings.get("pmp_text") or pmpermit.default_text()
    media = pmpermit._media()
    for custom in ([None, False] if pmpermit.uses_custom(template) else [False]):
        text = pmpermit.render(template, info["first_name"], user_id, warns, limit, info["owner_name"], custom=custom)
        try:
            if media:
                send = {"photo": client.send_photo, "video": client.send_video, "animation": client.send_animation}[media["type"]]
                sent = await send(chat_id, media["path"], caption=pmpermit._cut(text, 1000))
            else:
                sent = await client.send_message(chat_id, text)
            autosend.mark(chat_id, sent.id)
            return sent.id
        except Exception as e:
            if custom is False:
                report(e, "aviso de PM Permit con tu cuenta", notify=False)
                return None
    return None


async def _warn(client, message, user):
    limit = int(settings.get("pmp_limit"))
    warns = (await pmpermit.get(user.id))[1]
    if warns >= limit:
        old = _notice_id.pop(user.id, None)
        _sent_at[message.chat.id] = time.time()
        try:
            # El último aviso se reemplaza por el de "bloqueado" y luego se bloquea
            await client.send_message(message.chat.id, t("pmp.block_notice", limit=limit))
            if old:
                await client.delete_messages(message.chat.id, old)
        except Exception as e:
            report(e, "aviso de bloqueo de PM Permit", notify=False)
        await pmpermit.block(client, user.id, f"superó los {limit} avisos sin ser aceptado")
        return
    warns = await pmpermit.add_warn(user.id)
    info = {
        "first_name": user.first_name,
        "warns": warns,
        "limit": limit,
        "owner_name": await _owner_name(client),
    }
    pmpermit.PENDING[user.id] = info
    old = _notice_id.pop(user.id, None)
    _sent_at[message.chat.id] = time.time()
    autosend.window(message.chat.id)
    direct = pmpermit.mode() == "userbot"
    try:
        if direct:  # lo envía tu cuenta: emojis premium, pero sin botones
            sent = await _send_direct(client, message.chat.id, user.id, info, warns, limit)
        else:
            sent = await send_pm_permit(client, message.chat.id, user.id)
    finally:
        pmpermit.PENDING.pop(user.id, None)
        _sent_at[message.chat.id] = time.time()
        autosend.window(message.chat.id)
    if sent and old:
        try:
            await client.delete_messages(message.chat.id, old)  # el aviso anterior sale sobrando
        except Exception as e:
            report(e, "borrar el aviso anterior de PM Permit", notify=False)
    if sent and sent is not True:
        _notice_id[user.id] = sent
    if not sent and not direct:
        # Sin bot o sin inline: el mismo texto, sin botones (lo envía tu cuenta, así que puede llevar emojis premium)
        text = pmpermit.render(
            settings.get("pmp_text") or pmpermit.default_text(),
            info["first_name"], user.id, warns, limit, info["owner_name"], custom=emoji.is_premium(),
        )
        autosend.mark(message.chat.id, (await client.send_message(message.chat.id, text)).id)


@safe("PM Permit", reply=None)
async def _on_incoming(client, message):
    user = message.from_user
    if user is None or user.is_bot or user.is_self or getattr(user, "is_support", False):
        return
    status = (await pmpermit.get(user.id))[0]  # aquí también se quita una aceptación caducada
    if status == "approved":
        await pmpermit.touch(user)  # te escribió: su caducidad vuelve a empezar (aunque PM Permit esté apagado)
    if not settings.get("pmp_enabled") or status != "pending":
        return  # aceptado (pasa) o rechazado (se ignora en silencio)
    lock = _locks.setdefault(user.id, asyncio.Lock())
    async with lock:
        if time.time() - _last.get(user.id, 0) < COOLDOWN:
            return
        if (await pmpermit.get(user.id))[0] != "pending":
            return
        _last[user.id] = time.time()
        await _warn(client, message, user)
        _last[user.id] = time.time()


@safe("PM Permit (mensaje saliente)", reply=None)
async def _on_outgoing(client, message):
    """Si escribes tú primero a alguien, se le acepta solo."""
    if message.via_bot or not settings.get("pmp_enabled"):
        return  # los mensajes del propio PM Permit salen "vía bot": no cuentan
    if message.chat and autosend.is_auto(message.chat.id, message.id):
        return  # lo envió KitDev solo (aviso de PM Permit o respuesta del AFK)
    if message.chat and (
        message.id in _notice_id.values()
        or time.time() - _sent_at.get(message.chat.id, 0) < SELF_SEND
    ):
        return  # es el aviso del propio PM Permit (a veces llega sin la marca "vía bot")
    chat = message.chat
    if chat is None or (message.from_user and chat.id == message.from_user.id):
        return  # mensajes guardados
    if (message.text or "").startswith(cmdprefix.current()) or await pmpermit.is_manual(chat.id):
        return  # un comando no cuenta, ni si lo desaprobaste tú (solo .aprobar o el botón)
    if (await pmpermit.get(chat.id))[0] != "approved":
        await pmpermit.approve(chat.id, *_info(chat))


def _info(entity):
    """(nombre, @usuario) de un usuario o de un chat privado."""
    name = " ".join(filter(None, [getattr(entity, "first_name", None), getattr(entity, "last_name", None)])).strip()
    return name or None, getattr(entity, "username", None)


def _who(user_id, name, username=None):
    """La persona para mostrar en un mensaje: nombre y ID (en monoespaciado)."""
    shown = f"{html.escape(name)} (<code>{user_id}</code>)" if name else f"<code>{user_id}</code>"
    return shown + (f" @{html.escape(username)}" if username else "")


async def _target(client, message):
    """Persona a la que se refiere el comando: (id, nombre, @usuario) o None.

    Sirve cualquier ID o @usuario, escrito en cualquier chat (no hace falta estar en su privado), a quien
    respondes, o el chat privado donde lo escribes. Con un ID no hace falta conocer a la persona.
    """
    if len(message.command) > 1:
        ref = message.command[1].lstrip("@")
        if ref.lstrip("-").isdigit():
            user_id = int(ref)
            try:
                return (user_id, *_info(await client.get_users(user_id)))
            except Exception:
                return user_id, None, None  # persona que esta sesión aún no ha visto: basta con el ID
        try:
            user = await client.get_users(ref)
        except Exception:
            return None
        return (user.id, *_info(user))
    if message.reply_to_message and message.reply_to_message.from_user:
        user = message.reply_to_message.from_user
        return (user.id, *_info(user))
    if message.chat.type.value == "private":
        return (message.chat.id, *_info(message.chat))
    return None


async def _approve(client, message):
    target = await _target(client, message)
    if target is None:
        await message.edit_text(t("pmp.cmd_usage"))
        return
    await pmpermit.approve(*target)
    await message.edit_text(t("pmp.cmd_approved_who", who=_who(*target)))


async def _disapprove(client, message):
    target = await _target(client, message)
    if target is None:
        await message.edit_text(t("pmp.cmd_usage"))
        return
    user_id = target[0]
    await pmpermit.reset(user_id)
    _notice_id.pop(user_id, None)
    _last.pop(user_id, None)
    await message.edit_text(t("pmp.cmd_disapproved_who", who=_who(*target)))


async def _fill_missing(client, rows):
    """Completa nombre y @usuario de quienes aún no los tienen (aceptados antes de guardarlos)."""
    missing = [row[0] for row in rows if not row[1]]
    for start in range(0, len(missing), 100):
        chunk = missing[start : start + 100]
        try:
            users = await client.get_users(chunk)
        except Exception:
            users = []
            for user_id in chunk[:30]:  # si el lote falla por una persona, se prueba de una en una
                try:
                    users.append(await client.get_users(user_id))
                except Exception:
                    pass
        for user in users if isinstance(users, list) else [users]:
            await pmpermit.set_info(user.id, *_info(user))
    return await pmpermit.approved_rows() if missing else rows


def _table_html(rows):
    head = "".join(
        f'<td align="left" valign="middle"><b>{t(key)}</b></td>' for key in ("pmp.col_name", "pmp.col_id", "pmp.col_user")
    )
    body = "".join(
        f'<tr><td align="left" valign="middle">{html.escape(name) if name else "—"}</td>'
        f'<td align="left" valign="middle"><code>{user_id}</code></td>'
        f'<td align="left" valign="middle">{"@" + html.escape(username) if username else "—"}</td></tr>'
        for user_id, name, username, _ in rows
    )
    return f'<p>{t("pmp.list_title", count=len(rows))}</p><table bordered compact><tr>{head}</tr>{body}</table>'


def _plain_lines(rows):
    return "\n".join(
        f"• {html.escape(name) if name else '—'} · <code>{user_id}</code>"
        + (f" · @{html.escape(username)}" if username else "")
        for user_id, name, username, _ in rows
    )


async def _list(client, message):
    rows = await _fill_missing(client, await pmpermit.approved_rows())
    if not rows:
        await message.edit_text(t("pmp.list_empty"))
        return
    thread = getattr(message, "message_thread_id", None)
    if len(rows) > MAX_TABLE:  # demasiadas para un mensaje: archivo de texto
        lines = [f"{t('pmp.col_name')} | {t('pmp.col_id')} | {t('pmp.col_user')}"]
        lines += [f"{name or '—'} | {user_id} | {'@' + username if username else '—'}" for user_id, name, username, _ in rows]
        buffer = io.BytesIO("\n".join(lines).encode("utf-8"))
        extra = {"message_thread_id": thread} if thread else {}
        await client.send_document(
            message.chat.id, buffer, file_name="aprobados.txt", caption=t("pmp.list_file_caption", count=len(rows)), **extra
        )
        await message.delete()
        return
    if await inline.send_rich_html(client, message, _table_html(rows)):
        return  # tabla rica enviada por el asistente
    await message.edit_text(t("pmp.list_title", count=len(rows)) + "\n\n" + _plain_lines(rows))  # sin asistente


async def _disapprove_all(client, message):
    count = len(await pmpermit.approved_rows())
    if not count:
        await message.edit_text(t("pmp.list_empty"))
        return

    async def run(update):
        removed = await pmpermit.disapprove_all()
        _notice_id.clear()
        _last.clear()
        return t("pmp.all_done", count=removed)

    if "-y" in message.command[1:] and not getattr(message, "sudo_level", None):  # solo el dueño puede omitir
        await message.edit_text(await run(None))
        return
    asked = await inline.ask_confirm(
        client,
        message,
        t("pmp.all_confirm", count=count),
        run,
        yes_label=t("pmp.all_yes_btn"),
        no_label=t("pmp.all_no_btn"),
        cancelled_text=t("pmp.all_cancelled"),
        working_text=t("pmp.all_working"),
    )
    if not asked:
        await message.edit_text(t("pmp.all_need_yes", prefix=cmdprefix.current(), cmd=message.command[0]))


@cmd("approve", "Acepta a alguien (PM Permit): [@usuario|ID]")
async def approve(client, message):
    await _approve(client, message)


@cmd("aprobar", "Acepta a alguien (PM Permit): [@usuario|ID]")
async def aprobar(client, message):
    await _approve(client, message)


@cmd("disapprove", "Quita la aceptación de alguien (PM Permit): [@usuario|ID]")
async def disapprove(client, message):
    await _disapprove(client, message)


@cmd("desaprobar", "Quita la aceptación de alguien (PM Permit): [@usuario|ID]")
async def desaprobar(client, message):
    await _disapprove(client, message)


@cmd("approved", "Lista a las personas aceptadas (tabla; archivo .txt si son muchas)")
async def approved(client, message):
    await _list(client, message)


@cmd("aprobados", "Lista a las personas aceptadas (tabla; archivo .txt si son muchas)")
async def aprobados(client, message):
    await _list(client, message)


@cmd("alldisapprove", "Quita la aceptación a todas las personas (pide confirmación)")
async def alldisapprove(client, message):
    await _disapprove_all(client, message)


@cmd("alldesaprobar", "Quita la aceptación a todas las personas (pide confirmación)")
async def alldesaprobar(client, message):
    await _disapprove_all(client, message)


for _func, _filter in (
    (_on_incoming, filters.private & filters.incoming),
    (_on_outgoing, filters.private & filters.outgoing),
):
    _handler = MessageHandler(_func, _filter)
    app.add_handler(_handler, group=-1)
    HANDLERS.setdefault(__name__, []).append(_handler)
