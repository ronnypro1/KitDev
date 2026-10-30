# kitdev/core/tz.py

import unicodedata
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from kitdev.core import settings

FORMAT = "%d/%m/%Y %H:%M"
# nombres antiguos o repetidos que no se ofrecen al buscar
SKIP = ("Etc/", "US/", "Brazil/", "Canada/", "Chile/", "Mexico/", "SystemV/", "posix/", "right/")


def valid(name):
    """Devuelve el nombre oficial de la zona (America/Guayaquil) o None si no existe."""
    name = (name or "").strip()
    if not name:
        return None
    try:
        return ZoneInfo(name).key
    except (ZoneInfoNotFoundError, ValueError, OSError):
        pass
    wanted = name.lower().replace(" ", "_")
    return next((zone for zone in available_timezones() if zone.lower() == wanted), None)


def current():
    return valid(settings.get("timezone")) or "UTC"


def now():
    try:
        return datetime.now(ZoneInfo(current()))
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return datetime.now(timezone.utc)  # sin base de datos de zonas: UTC


def local_time():
    return now().strftime(FORMAT)


def _norm(text):
    """Minúsculas, sin tildes y con guiones bajos: 'São Paulo' -> 'sao_paulo'."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.strip().lower().replace(" ", "_")


def search(query):
    """Zonas que coinciden con lo escrito: nombre completo, ciudad, inicio de ciudad o parte del nombre."""
    wanted = _norm(query or "")
    if not wanted or len(wanted) > 64:
        return []
    zones = sorted(
        z for z in available_timezones() if (z == "UTC" or "/" in z) and not z.startswith(SKIP)
    )
    steps = (
        lambda z: _norm(z) == wanted,
        lambda z: _norm(z.split("/")[-1]) == wanted,
        lambda z: _norm(z.split("/")[-1]).startswith(wanted),
        lambda z: wanted in _norm(z),
    )
    for step in steps:
        found = [z for z in zones if step(z)]
        if found:
            return found
    return []
