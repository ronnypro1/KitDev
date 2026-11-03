# kitdev/core/emoji.py

"""Emojis de KitDev.

Cada entrada es: nombre -> (emoji normal, ID del emoji premium).
Deja el ID vacío ("") para usar siempre el emoji normal.
El emoji premium solo se usa si la cuenta tiene Telegram Premium.
"""

EMOJIS = {
    "alive": ("⚡", "5402168680467414372"),
    "uptime": ("⏱️", "5382194935057372936"),
    "python": ("🐍", "5846169660654886186"),
    "kurigram": ("📦", "5460883851226137278"),
    "info_name": ("👤", "6095658693062302048"),
    "info_id": ("🆔", "5197593250650680436"),
    "info_username": ("🔗", "5920099684340207968"),
    "info_usernames": ("🏷", "5325957011240675544"),
    "info_dc": ("🌐", "6165782710003437195"),
    "info_status": ("🕒", "5323715991794903532"),
    "info_language": ("🌍", "5395558210402807000"),
    "info_flags": ("🏷", "5325957011240675544"),
    "info_emoji_status": ("😀", "5260632384029621402"),
    "info_birthday": ("🎂", "5460667097111617388"),
    "info_channel": ("📺", "5857134218240332023"),
    "info_bot_users": ("👥", "5206595480628248396"),
    "info_stories": ("📖", "5449577822265840863"),
    "info_gifts": ("🎁", "5334901035821461029"),
    "info_rating": ("⭐️", "6068642386697786172"),
    "info_hours": ("⏰", "5474236556657058566"),
    "info_location": ("📍", "5379971078300904438"),
    "info_intro": ("💼", "6172319100472138742"),
    "info_common": ("👥", "5206595480628248396"),
    "info_photos": ("🖼", "5244476168760999055"),
    "info_bio": ("📝", "5361812789797070028"),
}

# Secciones de .info: nombre del emoji -> clave de su etiqueta (se pueden cambiar en Ajustes → Emojis)
INFO_LABELS = {
    "info_name": "info.name",
    "info_id": "info.id",
    "info_username": "info.username",
    "info_usernames": "info.more_usernames",
    "info_dc": "info.dc",
    "info_status": "info.status",
    "info_language": "info.language",
    "info_flags": "info.flags",
    "info_emoji_status": "info.emoji_status",
    "info_birthday": "info.birthday",
    "info_channel": "info.channel",
    "info_bot_users": "info.bot_users",
    "info_stories": "info.stories",
    "info_gifts": "info.gifts",
    "info_rating": "info.rating",
    "info_hours": "info.business_hours",
    "info_location": "info.business_location",
    "info_intro": "info.business_intro",
    "info_common": "info.common",
    "info_photos": "info.photos",
    "info_bio": "info.bio",
}

_premium = False
_overrides = None  # emojis elegidos por el dueño: nombre -> [emoji normal, ID premium o ""]


def set_premium(value):
    global _premium
    _premium = bool(value)


def is_premium():
    return _premium


def _custom():
    global _overrides
    if _overrides is None:
        from kitdev.core import settings

        _overrides = {k: list(v) for k, v in settings.get("emoji_overrides").items()}
    return _overrides


def current(name):
    """(emoji normal, ID premium) en uso: el elegido por el dueño o el de por defecto."""
    return tuple(_custom().get(name) or EMOJIS[name])


def default(name):
    return EMOJIS[name]


def is_custom(name):
    return name in _custom()


def custom_count():
    return len(_custom())


def _save():
    from kitdev.core import settings

    settings.put("emoji_overrides", _custom())


def set_custom(name, char, premium_id=""):
    if name not in EMOJIS:
        raise KeyError(name)
    _custom()[name] = [char, str(premium_id or "")]
    _save()


def reset(name):
    if _custom().pop(name, None) is not None:
        _save()


def reset_all():
    _custom().clear()
    _save()


def reload():
    """Vuelve a leer los emojis elegidos (por ejemplo si cambió state.json)."""
    global _overrides
    _overrides = None


def e(name):
    """Devuelve el emoji en HTML: premium si la cuenta lo tiene y hay ID, normal si no."""
    normal, premium_id = current(name)
    if _premium and str(premium_id).isdigit():
        return f'<emoji id="{premium_id}">{normal}</emoji>'
    return normal