# kitdev/core/checks.py

import difflib
import re

import pyrogram
from dotenv import dotenv_values, find_dotenv

from kitdev import config
from kitdev.core.logs import log

API_HASH_RE = re.compile(r"[0-9a-fA-F]{32}")
SESSION_RE = re.compile(r"[A-Za-z0-9_-]+=*")
TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")

SESSION_HINT = "Genera una nueva con: python3 gen_session.py"

TESTED_KURIGRAM = "2.2.26"

KNOWN = ("API_ID", "API_HASH", "SESSION_STRING", "PREFIX", "BOT_TOKEN", "LOG_CHAT_ID")

# Nombres alternativos comunes. Las mayúsculas, guiones y guiones bajos
# se ignoran al comparar, y los errores de tecleo se detectan aparte.
ALIASES = {
    "API_ID": ("APP_ID", "TELEGRAM_API_ID"),
    "API_HASH": ("APP_HASH", "TELEGRAM_API_HASH"),
    "SESSION_STRING": ("SESSION", "STRING_SESSION", "PYROGRAM_SESSION", "KURIGRAM_SESSION"),
    "PREFIX": ("PREFIJO", "CMD_PREFIX", "COMMAND_PREFIX", "HANDLER", "HNDLR"),
    "BOT_TOKEN": ("TOKEN", "ASSISTANT_TOKEN", "BOT_API_TOKEN"),
    "LOG_CHAT_ID": ("LOG_CHANNEL", "LOG_CHAT", "LOG_GROUP", "LOG_GROUP_ID", "LOG_CHANNEL_ID", "LOGGER_ID"),
}

RPC_ERRORS = {
    "API_ID_INVALID": "API_ID o API_HASH incorrectos: no corresponden a una app de my.telegram.org",
    "AUTH_KEY_UNREGISTERED": f"La SESSION_STRING ya no es válida (se cerró o se copió mal). {SESSION_HINT}",
    "AUTH_KEY_INVALID": f"La SESSION_STRING no es válida. {SESSION_HINT}",
    "SESSION_REVOKED": f"La sesión se cerró desde Telegram. {SESSION_HINT}",
    "SESSION_EXPIRED": f"La sesión expiró. {SESSION_HINT}",
    "AUTH_KEY_DUPLICATED": f"La misma sesión se usa en dos lugares a la vez. Usa una sesión por instalación. {SESSION_HINT}",
    "USER_DEACTIVATED": "La cuenta de Telegram está desactivada",
    "USER_DEACTIVATED_BAN": "Telegram baneó esta cuenta",
}


def _normalize(name):
    return re.sub(r"[^A-Z0-9]", "", name.upper())


def _env_keys():
    path = find_dotenv()
    return list(dotenv_values(path)) if path else []


def _find_typos():
    """Devuelve {nombre_mal_escrito: nombre_correcto} con las claves desconocidas del .env."""
    typos = {}
    for key in _env_keys():
        if key in KNOWN:
            continue
        norm = _normalize(key)
        for name in KNOWN:
            options = [_normalize(name)] + [_normalize(a) for a in ALIASES.get(name, ())]
            if norm in options or difflib.get_close_matches(norm, options, n=1, cutoff=0.8):
                typos[key] = name
                break
    return typos


def find_problems(typos):
    def hint(name):
        for wrong, right in typos.items():
            if right == name:
                return f" (encontré {wrong}: renómbrala a {name})"
        return ""

    problems = []

    if not config.API_ID_RAW:
        problems.append(f"API_ID: falta{hint('API_ID')}. Cópialo de my.telegram.org")
    elif not re.fullmatch(r"\d+", config.API_ID_RAW):
        problems.append("API_ID: debe ser un número, solo dígitos (sin comillas ni espacios)")

    if not config.API_HASH:
        problems.append(f"API_HASH: falta{hint('API_HASH')}. Cópialo de my.telegram.org")
    elif not API_HASH_RE.fullmatch(config.API_HASH):
        problems.append(
            f"API_HASH: debe tener 32 caracteres hexadecimales (tiene {len(config.API_HASH)})"
        )

    session = config.SESSION_STRING
    if not session:
        problems.append(f"SESSION_STRING: falta{hint('SESSION_STRING')}. {SESSION_HINT}")
    elif not SESSION_RE.fullmatch(session):
        problems.append(
            "SESSION_STRING: tiene caracteres no válidos (¿copiaste los acentos graves ` o espacios?)"
        )
    elif len(session) < 200:
        problems.append(
            f"SESSION_STRING: parece incompleta (tiene {len(session)} caracteres). Cópiala entera"
        )

    if len(config.PREFIX) > 3 or any(c.isspace() for c in config.PREFIX):
        problems.append("PREFIX: debe tener de 1 a 3 caracteres y sin espacios")

    if config.LOG_CHAT_ID_RAW and not re.fullmatch(r"-?\d+", config.LOG_CHAT_ID_RAW):
        problems.append(
            "LOG_CHAT_ID: debe ser un número entero, por ejemplo -1001234567890 (o déjalo vacío)"
        )

    if config.BOT_TOKEN and not TOKEN_RE.fullmatch(config.BOT_TOKEN):
        problems.append(
            "BOT_TOKEN: formato inválido, debe verse como 123456789:ABC... (o déjalo vacío)"
        )

    return problems


def report_problems():
    """Revisa el .env y termina el programa si hay variables faltantes o mal escritas."""
    typos = _find_typos()
    problems = find_problems(typos)

    for wrong, right in typos.items():
        if not any(f"encontré {wrong}:" in p for p in problems):
            log.warning(
                "%s: nombre no reconocido, se ignora. ¿Quisiste decir %s?", wrong, right
            )

    if not problems:
        return
    if not find_dotenv():
        log.error("No se encontró el archivo .env. Créalo con: cp .env.example .env")
    log.error("Revisa tu archivo .env:")
    for problem in problems:
        log.error("  - %s", problem)
    raise SystemExit(1)


def explain_rpc_error(error):
    code = getattr(error, "ID", "")
    reason = RPC_ERRORS.get(code, f"{code or type(error).__name__}: {error}")
    log.error("Telegram rechazó el inicio de sesión: %s", reason)


def _version_tuple(version):
    return tuple(int(n) for n in re.findall(r"\d+", version)[:3])


def warn_kurigram_version():
    current = pyrogram.__version__
    if current == TESTED_KURIGRAM:
        return
    if _version_tuple(current) < _version_tuple(TESTED_KURIGRAM):
        log.warning(
            "Kurigram %s es antigua y algunas funciones (como .help con foto) "
            "pueden fallar. Actualiza con: pip install -r requirements.txt",
            current,
        )
    else:
        log.warning(
            "KitDev está probado con Kurigram %s y tienes %s. "
            "Si algo falla, vuelve con: pip install -r requirements.txt",
            TESTED_KURIGRAM,
            current,
        )