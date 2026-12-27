# kitdev/core/autosend.py

"""Mensajes que KitDev envía solo con tu cuenta (avisos de PM Permit, respuestas del AFK).

Así los demás plugins saben que no los escribiste tú: ni deben quitarte el AFK ni aceptar a alguien
solo porque "le escribiste primero".
"""

from kitdev.core.cache import TTLCache

WINDOW = 5  # segundos tras un envío automático en un chat en los que un saliente ahí no cuenta como tuyo

_ids = TTLCache(4096, 300)
_at = TTLCache(4096, WINDOW)


def mark(chat_id, message_id):
    """Anota un mensaje concreto que KitDev acaba de enviar."""
    _ids.add((chat_id, message_id))


def window(chat_id):
    """Anota que KitDev está enviando algo en ese chat: durante unos segundos, un saliente ahí no cuenta como tuyo.

    Sirve para el instante en que el mensaje ya salió pero todavía no se conoce su id.
    """
    _at.add(chat_id)


def is_auto(chat_id, message_id):
    """¿Este mensaje saliente lo envió KitDev solo?"""
    return (chat_id, message_id) in _ids or chat_id in _at
