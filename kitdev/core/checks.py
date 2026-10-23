# kitdev/core/checks.py

import re

from dotenv import find_dotenv

from kitdev import config
from kitdev.core.logs import log

API_HASH_RE = re.compile(r"[0-9a-fA-F]{32}")
SESSION_RE = re.compile(r"[A-Za-z0-9_-]+=*")
TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")

SESSION_HINT = "Genera una nueva con: python3 gen_session.py"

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


def find_problems():
    problems = []

    if not config.API_ID_RAW:
        problems.append("API_ID: falta. Cópialo de my.telegram.org")
    elif not re.fullmatch(r"\d+", config.API_ID_RAW):
        problems.append("API_ID: debe ser un número, solo dígitos (sin comillas ni espacios)")

    if not config.API_HASH:
        problems.append("API_HASH: falta. Cópialo de my.telegram.org")
    elif not API_HASH_RE.fullmatch(config.API_HASH):
        problems.append(
            f"API_HASH: debe tener 32 caracteres hexadecimales (tiene {len(config.API_HASH)})"
        )

    session = config.SESSION_STRING
    if not session:
        problems.append(f"SESSION_STRING: falta. {SESSION_HINT}")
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
    problems = find_problems()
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