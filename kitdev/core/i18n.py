# kitdev/core/i18n.py

import json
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


def t(key, **kwargs):
    """Texto en el idioma actual; si falta, usa español; si tampoco, devuelve la clave."""
    text = _load(current()).get(key) or _load(DEFAULT).get(key) or key
    return text.format(**kwargs) if kwargs else text