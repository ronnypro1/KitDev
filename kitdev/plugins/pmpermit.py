# kitdev/plugins/pmpermit.py

import asyncio
import time

from pyrogram import filters
from pyrogram.handlers import MessageHandler

from kitdev.config import PREFIX
from kitdev.core import pmpermit, settings
from kitdev.core.assistant import get_assistant
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.errors import report, safe
from kitdev.core.i18n import t
from kitdev.core.inline import send_pm_permit

COOLDOWN = 3  # segundos: varios mensajes seguidos (álbum, ráfaga) cuentan como un solo aviso

SELF_SEND = 10  # segundos tras enviar un aviso en los que un saliente en ese chat no cuenta como tuyo

_last = {}  # usuario -> momento del último aviso
_locks = {}
_notice_id = {}  # usuario -> id del último aviso enviado (para borrarlo al mandar el siguiente)
_sent_at = {}  # chat -> momento en que PM Permit envió algo ahí


async def _owner_name(client):
    me = await client.get_me()
    return " ".join(filter(None, [me.first_name, me.last_name])).strip()[:40]


async def _warn(client, message, user):
    limit = int(settings.get("pmp_limit"))
    warns = pmpermit.get(user.id)[1]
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
    warns = pmpermit.add_warn(user.id)
    info = {
        "first_name": user.first_name,
        "warns": warns,
        "limit": limit,
        "owner_name": await _owner_name(client),
    }
    pmpermit.PENDING[user.id] = info
    old = _notice_id.pop(user.id, None)
    _sent_at[message.chat.id] = time.time()
    try:
        sent = await send_pm_permit(client, message.chat.id, user.id)
    finally:
        pmpermit.PENDING.pop(user.id, None)
        _sent_at[message.chat.id] = time.time()
    if sent and old:
        try:
            await client.delete_messages(message.chat.id, old)  # el aviso anterior sale sobrando
        except Exception as e:
            report(e, "borrar el aviso anterior de PM Permit", notify=False)
    if sent and sent is not True:
        _notice_id[user.id] = sent
    if not sent:
        # Sin bot o sin inline: el mismo texto, sin botones
        text = pmpermit.render(
            settings.get("pmp_text") or pmpermit.default_text(),
            info["first_name"], user.id, warns, limit, info["owner_name"],
        )
        await client.send_message(message.chat.id, text)


@safe("PM Permit", reply=None)
async def _on_incoming(client, message):
    user = message.from_user
    if not settings.get("pmp_enabled") or user is None:
        return
    if user.is_bot or user.is_self or getattr(user, "is_support", False):
        return
    if pmpermit.get(user.id)[0] != "pending":
        return  # aceptado (pasa) o rechazado (se ignora en silencio)
    lock = _locks.setdefault(user.id, asyncio.Lock())
    async with lock:
        if time.time() - _last.get(user.id, 0) < COOLDOWN:
            return
        if pmpermit.get(user.id)[0] != "pending":
            return
        _last[user.id] = time.time()
        await _warn(client, message, user)
        _last[user.id] = time.time()


@safe("PM Permit (mensaje saliente)", reply=None)
async def _on_outgoing(client, message):
    """Si escribes tú primero a alguien, se le acepta solo."""
    if message.via_bot or not settings.get("pmp_enabled"):
        return  # los mensajes del propio PM Permit salen "vía bot": no cuentan
    if message.chat and (
        message.id in _notice_id.values()
        or time.time() - _sent_at.get(message.chat.id, 0) < SELF_SEND
    ):
        return  # es el aviso del propio PM Permit (a veces llega sin la marca "vía bot")
    chat = message.chat
    if chat is None or (message.from_user and chat.id == message.from_user.id):
        return  # mensajes guardados
    if (message.text or "").startswith(PREFIX) or pmpermit.is_manual(chat.id):
        return  # un comando no cuenta, ni si lo desaprobaste tú (solo .aprobar o el botón)
    if pmpermit.get(chat.id)[0] != "approved":
        pmpermit.approve(chat.id)


async def _target(client, message):
    """Persona a la que se refiere el comando: ID o @usuario, a quien respondes o el chat privado."""
    if len(message.command) > 1:
        ref = message.command[1].lstrip("@")
        try:
            return (await client.get_users(int(ref) if ref.lstrip("-").isdigit() else ref)).id
        except Exception:
            return None
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user.id
    if message.chat.type.value == "private":
        return message.chat.id
    return None


async def _approve(client, message):
    user_id = await _target(client, message)
    if user_id is None:
        await message.edit_text(t("pmp.cmd_usage"))
        return
    pmpermit.approve(user_id)
    await message.edit_text(t("pmp.cmd_approved"))


async def _disapprove(client, message):
    user_id = await _target(client, message)
    if user_id is None:
        await message.edit_text(t("pmp.cmd_usage"))
        return
    pmpermit.reset(user_id)
    _notice_id.pop(user_id, None)
    _last.pop(user_id, None)
    await message.edit_text(t("pmp.cmd_disapproved"))


@cmd("approve", "Acepta a alguien en tu privado (PM Permit)")
async def approve(client, message):
    await _approve(client, message)


@cmd("aprobar", "Acepta a alguien en tu privado (PM Permit)")
async def aprobar(client, message):
    await _approve(client, message)


@cmd("disapprove", "Quita la aceptación de alguien (PM Permit)")
async def disapprove(client, message):
    await _disapprove(client, message)


@cmd("desaprobar", "Quita la aceptación de alguien (PM Permit)")
async def desaprobar(client, message):
    await _disapprove(client, message)


for _func, _filter in (
    (_on_incoming, filters.private & filters.incoming),
    (_on_outgoing, filters.private & filters.outgoing),
):
    _handler = MessageHandler(_func, _filter)
    app.add_handler(_handler, group=-1)
    HANDLERS.setdefault(__name__, []).append(_handler)
