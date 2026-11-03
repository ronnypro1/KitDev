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

_premium = False


def set_premium(value):
    global _premium
    _premium = bool(value)


def is_premium():
    return _premium


def e(name):
    """Devuelve el emoji en HTML: premium si la cuenta lo tiene y hay ID, normal si no."""
    normal, premium_id = EMOJIS[name]
    if _premium and str(premium_id).isdigit():
        return f'<emoji id="{premium_id}">{normal}</emoji>'
    return normal