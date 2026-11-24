# kitdev/config.py

import os

from dotenv import load_dotenv

load_dotenv(override=True)


def _get(name):
    return os.getenv(name, "").strip()


def _int(value):
    try:
        return int(value)
    except ValueError:
        return 0


API_ID_RAW = _get("API_ID")
API_ID = _int(API_ID_RAW)
API_HASH = _get("API_HASH")
SESSION_STRING = _get("SESSION_STRING")
PREFIX = _get("PREFIX") or "."
SUDO_PREFIX = _get("SUDO_PREFIX") or "!"  # prefijo de quien tiene sudo: así no se confunde con tus comandos
BOT_TOKEN = _get("BOT_TOKEN")
LOG_CHAT_ID_RAW = _get("LOG_CHAT_ID")
LOG_CHAT_ID = _int(LOG_CHAT_ID_RAW)
DEV_MODE = _get("DEV_MODE").lower() in ("1", "true", "yes", "si", "sí", "on")
DEV_KEY = _get("DEV_KEY")
ADDONS = _get("ADDONS").lower() in ("1", "true", "yes", "si", "sí", "on")
ADDONS_CHANNEL = _get("ADDONS_CHANNEL").lstrip("@") or "addons_kitdevs"
# Con el disco vacío y LOG_CHAT_ID fijo, restaura la última copia automática del grupo de logs (false = nunca)
AUTO_RESTORE = _get("AUTO_RESTORE").lower() not in ("0", "false", "no", "off")
# Base de datos: vacía = SQLite en data/; mongodb://... o mongodb+srv://... = MongoDB (local o Atlas);
# postgresql://... o postgres://... = PostgreSQL (local, Supabase, Neon...)
DATABASE_URL = _get("DATABASE_URL") or _get("MONGO_URI")
DATABASE_NAME = _get("DATABASE_NAME")  # nombre de la base en MongoDB (por defecto, el de la URI o «kitdev»); en PostgreSQL va en la URI