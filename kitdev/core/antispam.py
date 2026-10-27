# kitdev/core/antispam.py

import unicodedata

MIN_CHARS = 3  # caracteres de un alfabeto bloqueado para dar la alarma

# código -> (nombre, prefijos del nombre Unicode de sus caracteres)
SCRIPTS = {
    "zh": ("Chino", ("CJK UNIFIED", "CJK COMPATIBILITY IDEOGRAPH")),
    "ar": ("Árabe", ("ARABIC",)),
    "ru": ("Ruso", ("CYRILLIC",)),
}
CODES = tuple(SCRIPTS)


def label(code):
    return SCRIPTS[code][0]


def detect(text, enabled):
    """Devuelve el código del primer alfabeto bloqueado con MIN_CHARS o más caracteres, o None."""
    counts = {}
    for char in text:
        if ord(char) < 0x0370:  # latín, números y símbolos básicos
            continue
        name = unicodedata.name(char, "")
        for code, (_, prefixes) in SCRIPTS.items():
            if code in enabled and name.startswith(prefixes):
                counts[code] = counts.get(code, 0) + 1
                if counts[code] >= MIN_CHARS:
                    return code
                break
    return None