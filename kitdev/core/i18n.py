# kitdev/core/i18n.py

import json
import re
from pathlib import Path

from kitdev.core import settings

LOCALES_DIR = Path(__file__).resolve().parents[1] / "locales"
DEFAULT = "es"
LANGS = {"es": "🇪🇸 Español", "en": "🇬🇧 English"}

_cache = {}


def _load(code):
    if code not in _cache:
        try:
            _cache[code] = json.loads((LOCALES_DIR / f"{code}.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            _cache[code] = {}
    return _cache[code]


def current():
    code = settings.get("lang")
    return code if code in LANGS else DEFAULT


def _fill(text, kwargs):
    if not kwargs:
        return text
    # Una sola pasada: solo cambia {nombre} si viene en kwargs; deja el resto
    # (por ejemplo {me} o {e:alive}) tal cual
    return re.sub(
        r"\{(\w+)\}",
        lambda m: str(kwargs[m.group(1)]) if m.group(1) in kwargs else m.group(0),
        text,
    )


def lookup(key, default=None, /, **kwargs):
    """Texto en el idioma actual (o en español); `default` si la clave no existe."""
    text = _load(current()).get(key) or _load(DEFAULT).get(key)
    return _fill(text, kwargs) if text else default


def t(key, /, **kwargs):
    """Texto en el idioma actual; si falta, usa español; si tampoco, devuelve la clave."""
    return lookup(key, key, **kwargs)
