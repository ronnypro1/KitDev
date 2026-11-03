# kitdev/plugins/info.py

import html
import io
import re

from pyrogram.enums import GiftType, UserStatus
from pyrogram.types import LinkPreviewOptions, ReplyParameters

from kitdev.config import PREFIX
from kitdev.core import emoji
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t

NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
MAX_GIFTS = 40  # regalos que muestra .gifts (más no caben en un mensaje)
CAPTION_LIMIT = 1000  # el límite de Telegram es 1024 caracteres visibles (las etiquetas HTML no cuentan)

# etiqueta -> nombre del emoji en core/emoji.py (premium si la cuenta tiene Premium, normal si no)
ICONS = {
    "info.name": "info_name",
    "info.id": "info_id",
    "info.username": "info_username",
    "info.more_usernames": "info_usernames",
    "info.dc": "info_dc",
    "info.phone": "info_phone",
    "info.status": "info_status",
    "info.language": "info_language",
    "info.flags": "info_flags",
    "info.emoji_status": "info_emoji_status",
    "info.birthday": "info_birthday",
    "info.channel": "info_channel",
    "info.bot_users": "info_bot_users",
    "info.stories": "info_stories",
    "info.gifts": "info_gifts",
    "info.rating": "info_rating",
    "info.business_hours": "info_hours",
    "info.business_location": "info_location",
    "info.business_intro": "info_intro",
    "info.common": "info_common",
    "info.photos": "info_photos",
    "info.bio": "info_bio",
}

STATUS_KEYS = {
    UserStatus.ONLINE: "info.status_online",
    UserStatus.RECENTLY: "info.status_recently",
    UserStatus.LAST_WEEK: "info.status_week",
    UserStatus.LAST_MONTH: "info.status_month",
    UserStatus.LONG_AGO: "info.status_long_ago",
}


async def _try(coro, default=None):
    """Datos opcionales: si Telegram no los da (privacidad, permisos), se omiten."""
    try:
        return await coro
    except Exception:
        return default


async def _resolve(client, message):
    """Quién: ID o @usuario del comando, a quien respondes, el chat privado o tú."""
    if len(message.command) > 1:
        ref = message.command[1].strip().lstrip("@").replace("https://t.me/", "")
        return await client.get_users(int(ref) if ref.lstrip("-").isdigit() else ref)
    reply = message.reply_to_message
    if reply and reply.from_user:
        return await client.get_users(reply.from_user.id)
    if message.chat.type.value == "private":
        return await client.get_users(message.chat.id)
    return await client.get_users("me")


def _row(label, value):
    return f"{emoji.e(ICONS[label])} <b>{t(label)}:</b> {value}"


def _visible_len(text):
    """Largo del texto tal como se ve (sin etiquetas HTML): es lo que cuenta Telegram en un pie de foto."""
    return len(html.unescape(re.sub(r"<[^>]+>", "", text)))


async def _sync_premium(client):
    """Si la cuenta tiene Premium ahora (aunque al arrancar no), se usan los emojis premium."""
    if emoji.is_premium():
        return
    me = await _try(client.get_me())
    if getattr(me, "is_premium", False):
        emoji.set_premium(True)


def _status(user):
    key = STATUS_KEYS.get(user.status)
    if user.status == UserStatus.OFFLINE and user.last_online_date:
        return t("info.status_offline", date=user.last_online_date.strftime("%Y-%m-%d %H:%M"))
    return t(key) if key else None


def _flags(user, chat):
    verification = user.verification_status
    flags = (
        ("info.flag_self", user.is_self),
        ("info.flag_premium", user.is_premium),
        ("info.flag_verified", verification and verification.is_verified),
        ("info.flag_scam", verification and verification.is_scam),
        ("info.flag_fake", verification and verification.is_fake),
        ("info.flag_bot", user.is_bot),
        ("info.flag_deleted", user.is_deleted),
        ("info.flag_restricted", user.is_restricted),
        ("info.flag_support", user.is_support),
        ("info.flag_contact", user.is_contact),
        ("info.flag_mutual", user.is_mutual_contact),
        ("info.flag_close", user.is_close_friend),
        ("info.flag_blocked", getattr(chat, "is_blocked", None)),
    )
    return " · ".join(t(key) for key, on in flags if on)


def _usernames(user):
    """Username principal y los demás (coleccionables) con su estado."""
    main = user.username
    extra = []
    for item in user.usernames or []:
        if item.username == main:
            continue
        mark = t("info.collectible") if not item.editable else ""
        if item.active is False:
            mark = (mark + " " if mark else "") + t("info.inactive")
        extra.append(f"@{item.username}" + (f" ({mark})" if mark else ""))
    return main, extra


async def _emoji_status(client, status):
    """El emoji de estado. Devuelve (texto, sticker).

    Con Premium se envía el emoji personalizado en sí. Sin Premium Telegram solo deja enviar su
    emoji normal, así que el emoji sale como enlace a su pack y se manda aparte su sticker.
    """
    parts, sticker = [], None
    if status.custom_emoji_id:
        char = "⭐"  # si no se puede saber el emoji, este queda de respaldo
        stickers = await _try(client.get_custom_emoji_stickers([str(status.custom_emoji_id)]))
        if stickers:
            sticker = stickers[0]
            char = getattr(sticker, "emoji", None) or char
        if emoji.is_premium():
            sticker = None  # el emoji va en el texto: no hace falta el sticker aparte
            parts.append(f'<emoji id="{status.custom_emoji_id}">{html.escape(char)}</emoji>')
        else:
            pack = getattr(sticker, "set_name", None)
            shown = html.escape(char)
            parts.append(f'<a href="https://t.me/addemoji/{pack}">{shown}</a>' if pack else shown)
            parts.append(f"<code>{status.custom_emoji_id}</code>")
    label = status.title or status.name
    if label:
        parts.append(html.escape(label))
    if status.until_date:
        parts.append(t("info.until", date=status.until_date.strftime("%Y-%m-%d %H:%M")))
    return " ".join(parts) or t("yes"), sticker


def _clock(minute):
    minute %= 7 * 24 * 60
    return f"{(minute % 1440) // 60:02d}:{minute % 60:02d}"


def _hours(work):
    """Horario semanal de un negocio: un tramo por línea ("Lun 09:00–18:00")."""
    days = [t(f"info.day_{n}") for n in range(7)]
    spans = []
    for item in sorted(work.working_hours or [], key=lambda i: i.start_minute):
        day = (item.start_minute // 1440) % 7
        spans.append(f"{days[day]} {_clock(item.start_minute)}–{_clock(item.end_minute)}")
    if not spans:
        return None
    head = f"{work.timezone}"
    if work.is_open_now is not None:
        head += " · " + t("info.open_now" if work.is_open_now else "info.closed_now")
    return head + "\n" + "\n".join(f"   {span}" for span in spans)


def _stories(user, chat):
    """Estado de historias: cuántas hay activas y si están fijadas, ocultas o no disponibles."""
    parts = []
    stories = getattr(chat, "stories", None)
    try:
        count = len(stories) if stories else 0
    except TypeError:
        count = 0
    if count:
        parts.append(t("info.stories_active", count=count))
    for key, attr in (
        ("info.stories_pinned", "is_pinned_stories_available"),
        ("info.stories_hidden", "is_stories_hidden"),
        ("info.stories_unavailable", "is_stories_unavailable"),
    ):
        if getattr(chat, attr, None) or getattr(user, attr, None):
            parts.append(t(key))
    return " · ".join(parts)


def _rating(rating):
    if rating is None:
        return None
    if rating.next_level_rating:
        return t("info.rating_value", level=rating.level, rating=rating.rating, next=rating.next_level_rating)
    return t("info.rating_max", level=rating.level, rating=rating.rating)


async def collect(client, user):
    """Arma el texto con todo lo que Telegram deja ver de esa cuenta."""
    await _sync_premium(client)
    chat = await _try(client.get_chat(user.id))
    sticker = None
    name = html.escape(" ".join(filter(None, [user.first_name, user.last_name])) or "—")
    link = f'<a href="tg://user?id={user.id}">{name}</a>'  # el nombre es el enlace a su perfil
    lines = [_row("info.name", link), _row("info.id", f"<code>{user.id}</code>")]

    main, extra = _usernames(user)
    lines.append(_row("info.username", f"@{main}" if main else t("info.none")))
    if extra:
        lines.append(_row("info.more_usernames", ", ".join(extra)))

    dc = user.dc_id or getattr(chat, "dc_id", None)
    lines.append(_row("info.dc", f"DC{dc}" if dc else t("info.dc_unknown")))
    if user.phone_number:
        lines.append(_row("info.phone", f"<code>+{user.phone_number.lstrip('+')}</code>"))
    status = _status(user)
    if status:
        lines.append(_row("info.status", status))
    if user.language_code:
        lines.append(_row("info.language", html.escape(user.language_code)))
    flags = _flags(user, chat)
    if flags:
        lines.append(_row("info.flags", flags))
    if user.emoji_status:
        status_text, sticker = await _emoji_status(client, user.emoji_status)
        lines.append(_row("info.emoji_status", status_text))

    birthday = getattr(chat, "birthday", None)
    if birthday:
        date = f"{birthday.day:02d}/{birthday.month:02d}" + (f"/{birthday.year}" if birthday.year else "")
        lines.append(_row("info.birthday", date))
    channel = getattr(chat, "personal_channel", None)
    if channel and getattr(channel, "username", None):
        lines.append(_row("info.channel", f"@{channel.username}"))
    if user.is_bot and getattr(user, "active_users_count", None):
        lines.append(_row("info.bot_users", str(user.active_users_count)))

    stories = _stories(user, chat)
    if stories:
        lines.append(_row("info.stories", stories))
    gifts = getattr(chat, "gift_count", None)
    if gifts:
        lines.append(_row("info.gifts", f"{gifts} · <code>{PREFIX}gifts</code>"))
    rating = _rating(getattr(chat, "rating", None))
    if rating:
        lines.append(_row("info.rating", rating))
    work = getattr(chat, "business_work_hours", None)
    hours = _hours(work) if work else None
    if hours:
        lines.append(_row("info.business_hours", hours))
    place = getattr(chat, "business_location", None)
    address = getattr(place, "address", None)
    if address:
        lines.append(_row("info.business_location", html.escape(address)))
    intro = getattr(chat, "business_intro", None)
    intro_text = " — ".join(filter(None, [getattr(intro, "title", None), getattr(intro, "text", None)]))
    if intro_text:
        lines.append(_row("info.business_intro", html.escape(intro_text)))

    if not user.is_self and not user.is_bot:
        common = await _try(client.get_common_chats(user.id))
        if common is not None:
            lines.append(_row("info.common", str(len(common))))
    photos = await _try(client.get_chat_photos_count(user.id))
    if photos is not None:
        lines.append(_row("info.photos", str(photos)))
    bio = getattr(chat, "bio", None)
    if bio:
        lines.append(_row("info.bio", html.escape(bio)))
    return "\n".join(lines), chat, sticker


async def _photo(client, user, chat):
    """Foto de perfil pública (la que Telegram te deja ver) o None."""
    photo = getattr(chat, "photo", None) or user.photo
    if not photo:
        return None
    return await _try(client.download_media(photo.big_file_id, in_memory=True))


async def _send_status_sticker(client, message, sticker):
    """Sin Premium no puedes enviar el emoji animado en el texto: se manda su sticker aparte."""
    if sticker is None:
        return
    await _try(client.send_sticker(message.chat.id, sticker.file_id))


@cmd("info", "Muestra la información pública de un usuario")
async def info(client, message):
    await message.edit_text(t("info.searching"))
    try:
        user = await _resolve(client, message)
    except Exception:
        await message.edit_text(t("info.not_found"))
        return
    text, chat, sticker = await collect(client, user)
    photo = await _photo(client, user, chat)
    if not photo:
        await message.edit_text(text, link_preview_options=NO_PREVIEW)
        await _send_status_sticker(client, message, sticker)
        return
    if isinstance(photo, io.BytesIO):
        photo.name = "perfil.jpg"
    caption = text if _visible_len(text) <= CAPTION_LIMIT else None
    reply = getattr(message.reply_to_message, "id", None)
    sent = await client.send_photo(
        message.chat.id,
        photo,
        caption=caption,
        reply_parameters=ReplyParameters(message_id=reply) if reply else None,
    )
    if caption is None:
        await client.send_message(
            message.chat.id, text, reply_parameters=ReplyParameters(message_id=sent.id)
        )
    await message.delete()
    await _send_status_sticker(client, message, sticker)


def _who(chat):
    if chat is None:
        return None
    return html.escape(getattr(chat, "title", None) or getattr(chat, "first_name", None) or "") or None


def _gift_line(gift):
    pin = "📌 " if gift.is_pinned else ""
    if gift.type == GiftType.UPGRADED:
        title = html.escape(gift.title or gift.name or "?")
        number = f" #{gift.unique_gift_number}" if gift.unique_gift_number else ""
        label = f'<a href="https://t.me/nft/{gift.name}">{title}{number}</a>' if gift.name else f"{title}{number}"
        extra = [html.escape(gift.model.name)] if gift.model and gift.model.name else []
    else:
        emoji = getattr(gift.sticker, "emoji", None) or "🎁"
        label = html.escape(emoji)
        extra = [f"{gift.star_count}⭐"] if gift.star_count else []
    sender = None if gift.is_name_hidden else _who(gift.sender)
    if sender:
        extra.append(t("info.gift_from", name=sender))
    return f"• {pin}{label}" + (f" — {' · '.join(extra)}" if extra else "")


async def gifts_text(client, user):
    """Regalos que la persona muestra en su perfil (los destacados primero, como los pone Telegram)."""
    await _sync_premium(client)
    gifts = []
    try:
        async for gift in client.get_chat_gifts(user.id, limit=MAX_GIFTS + 1):
            gifts.append(gift)
    except Exception:
        return t("info.gifts_error")
    if not gifts:
        return t("info.gifts_none")
    name = html.escape(" ".join(filter(None, [user.first_name, user.last_name])) or str(user.id))
    shown = gifts[:MAX_GIFTS]
    count = len(shown) if len(gifts) <= MAX_GIFTS else f"{MAX_GIFTS}+"
    lines = [f"{emoji.e('info_gifts')} " + t("info.gifts_title", name=name, count=count), ""]
    lines += [_gift_line(gift) for gift in shown]
    if len(gifts) > MAX_GIFTS:
        lines.append(t("info.gifts_more", max=MAX_GIFTS))
    return "\n".join(lines)[:4000]


@cmd("gifts", "Muestra los regalos de un usuario")
async def gifts_cmd(client, message):
    await message.edit_text(t("info.searching"))
    try:
        user = await _resolve(client, message)
    except Exception:
        await message.edit_text(t("info.not_found"))
        return
    await message.edit_text(await gifts_text(client, user), link_preview_options=NO_PREVIEW)
