# kitdev/core/tz.py

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from kitdev.core import settings

FORMAT = "%d/%m/%Y %H:%M"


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
