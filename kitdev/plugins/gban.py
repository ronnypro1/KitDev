# kitdev/plugins/gban.py

import asyncio
import html
import time
from collections import Counter
from datetime import datetime

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus, ChatType, ParseMode
from pyrogram.errors import RPCError
from pyrogram.handlers import ChatMemberUpdatedHandler, MessageHandler

from kitdev.core import cmdprefix
from kitdev.core import gban, inline
from kitdev.core.client import app
from kitdev.core.decorators import HANDLERS, cmd
from kitdev.core.errors import safe
from kitdev.core.i18n import t
from kitdev.core.logs import send_log

MAX_REASON = 200
PAGE_SIZE = 10
GROUP_NUM = 5  # grupo de manejadores propio: así no estorba a los demás plugins
RECENT = 20  # segundos sin volver a actuar sobre la misma persona en el mismo chat

_recent = {}  # (chat, usuario) -> momento de la última acción


# ---------- ayudas ----------


def _prefix(message):
    return getattr(message, "prefix", cmdprefix.current())


def _name(user):
    return " ".join(filter(None, [user.first_name, user.last_name])).strip() or str(user.id)


def _mention(user_id, name):
    return f'<a href="tg://user?id={user_id}">{html.escape(name or str(user_id))}</a>'


async def _resolve(client, message):
    """Persona objetivo: la del mensaje al que respondes, o @usuario / ID. Devuelve (usuario, resto)."""
    args = message.command[1:]
    reply = message.reply_to_message
    if reply and reply.from_user:
        return reply.from_user, args
    if not args:
        await message.edit_text(t("admin.no_target", prefix=_prefix(message), cmd=message.command[0]))
        return None, None
    raw = args[0]
    try:
        user = await client.get_users(int(raw) if raw.lstrip("-").isdigit() else raw)
    except (RPCError, KeyError, ValueError):
        user = None
    if not user or isinstance(user, list):
        await message.edit_text(t("admin.user_not_found"))
        return None, None
    return user, args[1:]


async def _progress(message, text):
    try:
        await message.edit_text(text)
    except RPCError:
        pass


# ---------- comandos ----------


async def _apply(client, user, reason, update):
    """Banea de verdad: guarda en la lista y banea en todos los grupos. Devuelve el texto final."""
    await gban.add(user.id, _name(user), reason)
    mention = _mention(user.id, _name(user))
    groups = await gban.admin_groups(client, force=True)
    if not groups:
        return t("gban.no_groups", user=mention)
    stats = Counter()
    for index, (chat_id, _) in enumerate(groups, 1):
        stats[await gban.ban_in(client, chat_id, user.id)] += 1
        if index % 10 == 0 and index < len(groups):
            await update(t("gban.progress", user=mention, done=index, total=len(groups)))
        await asyncio.sleep(gban.PAUSE)
    extra = ""
    if stats["noperm"] or stats["admin"] or stats["fail"]:
        extra = "\n" + t("gban.skipped", noperm=stats["noperm"], admin=stats["admin"], fail=stats["fail"])
    if stats["unavailable"]:
        extra += "\n" + t("gban.unavailable", count=stats["unavailable"])
    shown = t("admin.reason", reason=html.escape(reason)) if reason else ""
    text = t("gban.done", user=mention, ok=stats["ok"], total=len(groups)) + (f"\n{shown}" if shown else "") + extra
    await send_log(client, text, html_text=True)  # queda constancia aunque el mensaje efímero desaparezca
    return text


@cmd("gban", f"Banea a un usuario de todos tus grupos (pide confirmación): {cmdprefix.current()}gban [@usuario|ID] [motivo]")
async def gban_cmd(client, message):
    user, rest = await _resolve(client, message)
    if user is None:
        return
    if user.is_self:
        await message.edit_text(t("admin.not_self"))
        return
    rest = list(rest)
    skip_confirm = "-y" in rest and not getattr(message, "sudo_level", None)  # con -y se banea sin preguntar
    if "-y" in rest:
        rest.remove("-y")
    reason = " ".join(rest).strip()[:MAX_REASON]
    mention = _mention(user.id, _name(user))

    async def run(update):
        return await _apply(client, user, reason, update)

    if not skip_confirm:
        shown = "\n" + t("admin.reason", reason=html.escape(reason)) if reason else ""
        asked = await inline.ask_confirm(
            client,
            message,
            t("gban.confirm", user=mention, id=user.id, reason=shown),
            run,
            yes_label=t("gban.yes_btn"),
            no_label=t("gban.no_btn"),
            cancelled_text=t("gban.cancelled", user=mention),
            working_text=t("gban.working", user=mention),
        )
        if not asked:
            await message.edit_text(t("gban.need_yes", prefix=_prefix(message), cmd=message.command[0]))
        return

    async def update(text):
        await _progress(message, text)

    await message.edit_text(t("gban.working", user=mention))
    await message.edit_text(await run(update))


@cmd("ungban", f"Quita el baneo global y desbanea en tus grupos: {cmdprefix.current()}ungban [@usuario|ID]")
async def ungban_cmd(client, message):
    user, _ = await _resolve(client, message)
    if user is None:
        return
    mention = _mention(user.id, _name(user))
    if not await gban.remove(user.id):
        await message.edit_text(t("gban.not_listed", user=mention))
        return
    groups = await gban.admin_groups(client, force=True)
    undone = 0
    for chat_id, _ in groups:
        if await gban.unban_in(client, chat_id, user.id):
            undone += 1
        await asyncio.sleep(gban.PAUSE)
    await message.edit_text(t("gban.removed", user=mention, count=undone))


def _list_page(rows, page, prefix):
    """Native compact table and equivalent classic HTML, without cutting tags."""
    total = len(rows)
    pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
    page_rows = rows[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
    title = t("gban.list_header", count=total)
    headings = [html.escape(t(f"gban.col_{key}")) for key in ("user", "date", "reason")]
    header = "".join(f'<td align="left"><b>{label}</b></td>' for label in headings)
    cells = []
    lines = [title, ""]
    for user_id, name, reason, created in page_rows:
        day = datetime.fromtimestamp(created).strftime("%Y-%m-%d")
        # Bound names independently of the reason; escape all stored text.
        label = " ".join(str(name or user_id).split())
        if len(label) > 64:
            label = label[:63] + "…"
        mention = _mention(int(user_id), label)
        uid = f"<code>{int(user_id)}</code>"
        reason = html.escape(str(reason or "")[:MAX_REASON])
        cells.append(
            f'<tr><td align="left" valign="middle">{mention}<br>{uid}</td>'
            f'<td align="left" valign="middle">{day}</td>'
            f'<td align="left" valign="middle">{reason or "—"}</td></tr>'
        )
        lines.append(f"• {mention} ({uid}) · {day}" + (f"\n   {reason}" if reason else ""))
    footer = ""
    if pages > 1:
        footer = t("gban.page", page=page, pages=pages)
        if page < pages:
            footer += " · " + t("gban.next_page", command=html.escape(f"{prefix}gbans {page + 1}"))
        elif page > 1:
            footer += " · " + t("gban.next_page", command=html.escape(f"{prefix}gbans 1"))
        lines += ["", footer]
    rich = f'<p>{title}</p><table bordered compact><tr>{header}</tr>{"".join(cells)}</table>'
    if footer:
        rich += f"<p>{footer}</p>"
    return rich, "\n".join(lines)


@cmd("gbans", "Muestra la lista de baneos globales: gbans [página]")
async def gbans_cmd(client, message):
    rows = gban.all_rows()
    if not rows:
        await message.edit_text(t("gban.empty"))
        return
    pages = (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE
    args = message.command[1:]
    try:
        page = int(args[0]) if args else 1
    except ValueError:
        page = 0
    if len(args) > 1 or not 1 <= page <= pages:
        await message.edit_text(t("gban.invalid_page", pages=pages))
        return
    rich, plain = _list_page(rows, page, _prefix(message))
    try:
        if await inline.send_rich_html(client, message, rich):
            return
    except Exception:
        pass  # if the assistant is unavailable, keep the same list in ordinary HTML
    await message.edit_text(plain, parse_mode=ParseMode.HTML)


@cmd("gbansync", "Revisa ahora todos tus grupos y vuelve a banear a quien lo haya perdido")
async def gbansync_cmd(client, message):
    if not gban.ids():
        await message.edit_text(t("gban.empty"))
        return
    await message.edit_text(t("gban.sync_running"))
    checked, fixed = await gban.sweep(client)
    await message.edit_text(t("gban.sync_done", groups=checked, fixed=len(fixed)))


# ---------- cuando aparece alguien de la lista ----------


async def _enforce(client, chat, user, message=None, joined=False):
    """Banea al instante a alguien de la lista que aparece en un grupo donde puedes banear."""
    if user is None or user.is_self or not gban.is_gbanned(user.id):
        return
    if chat.type not in gban.GROUPS or not gban.known_group(chat.id):
        return
    key = (chat.id, user.id)
    now = time.time()
    if now - _recent.get(key, 0) < RECENT:
        return
    _recent[key] = now
    if len(_recent) > 500:
        for old in [k for k, ts in _recent.items() if now - ts > RECENT]:
            _recent.pop(old, None)
    result = await gban.ban_in(client, chat.id, user.id)
    if result != "ok":
        return
    deleted = False
    if message is not None and not joined:
        try:
            await client.delete_messages(chat.id, message.id)
            deleted = True
        except RPCError:
            pass
    row = gban.get(user.id)
    reason = row[1] if row else ""
    text = t(
        "gban.log_blocked",
        user=_mention(user.id, _name(user)),
        id=user.id,
        action=t("gban.act_join") if joined else t("gban.act_write"),
        chat=html.escape(chat.title or str(chat.id)),
    )
    if reason:
        text += "\n" + t("admin.reason", reason=html.escape(reason))
    if deleted:
        text += "\n" + t("gban.log_deleted")
    await send_log(client, text, html_text=True)


@safe("gban", reply=None)
async def _on_message(client, message):
    joined = {u.id: u for u in (message.new_chat_members or [])}
    for user in joined.values():
        await _enforce(client, message.chat, user, joined=True)
    sender = message.from_user
    if sender and sender.id not in joined:
        await _enforce(client, message.chat, sender, message)


@safe("gban", reply=None)
async def _on_member(client, update):
    new = update.new_chat_member
    if not new or not new.user:
        return
    if new.status in (ChatMemberStatus.MEMBER, ChatMemberStatus.RESTRICTED):
        await _enforce(client, update.chat, new.user, joined=True)


_handlers = [
    MessageHandler(_on_message, filters.group & ~filters.me),
    ChatMemberUpdatedHandler(_on_member),
]
for _handler in _handlers:
    app.add_handler(_handler, group=GROUP_NUM)
    HANDLERS.setdefault(__name__, []).append(_handler)
