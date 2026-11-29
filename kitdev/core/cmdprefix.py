# kitdev/core/cmdprefix.py

"""El prefijo de los comandos: el del .env, o el que el dueño elija en los ajustes del asistente.

Se lee cada vez que hace falta (no al importar el módulo), así que cambiarlo en los ajustes vale al instante,
sin reiniciar. Si no hay uno elegido en los ajustes, manda el del .env (`PREFIX`, por defecto «.»).
"""

import unicodedata

from kitdev import config
from kitdev.core import settings

KEY = "prefix"
MAX_LEN = 3  # caracteres (no unidades UTF-16): un emoji cuenta como uno
_BAD = {"Cc", "Cs", "Co", "Cn"}  # control, suplente, uso privado, sin asignar


def valid(value):
    """De 1 a 3 caracteres, sin espacios ni saltos de línea ni caracteres de control o sin asignar.

    Se admiten símbolos y emojis de cualquier parte de Unicode (incluidos los de dos unidades UTF-16, como 🔥 o 𑂅)
    y sus partes invisibles (variante de emoji, unión de emojis).
    """
    return (
        isinstance(value, str)
        and 1 <= len(value) <= MAX_LEN
        and not any(c.isspace() or unicodedata.category(c) in _BAD for c in value)
    )


def default():
    """El prefijo del .env."""
    return config.PREFIX


def custom():
    """El que se eligió en los ajustes del asistente, o None."""
    value = settings.get(KEY)
    return value if valid(value) else None


def current():
    return custom() or default()


def set_custom(value):
    settings.put(KEY, value)


def reset():
    """Vuelve al prefijo del .env."""
    settings.reset(KEY)
