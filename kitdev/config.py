# kitdev/config.py

import os

from dotenv import find_dotenv, load_dotenv

_env_file = find_dotenv()
if _env_file and os.name == "posix":
    try:
        # Only alter a regular file owned by this process; respect read-only deployments.
        info = os.stat(_env_file, follow_symlinks=False)
        import stat
        if stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid():
            os.chmod(_env_file, 0o600)
    except OSError:
        pass
load_dotenv(_env_file or None, override=True)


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
CONTACTS_PROFILE = _get("CONTACTS_PROFILE").lower() or "basic"
if CONTACTS_PROFILE not in {"basic", "full", "off"}:
    CONTACTS_PROFILE = "basic"
DATABASE_NAME = _get("DATABASE_NAME")  # nombre de la base en MongoDB (por defecto, el de la URI o «kitdev»); en PostgreSQL va en la URI