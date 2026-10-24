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