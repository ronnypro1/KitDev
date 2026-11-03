# kitdev/core/state.py

import json
import logging
import os
from pathlib import Path

STATE_FILE = Path("data/state.json")

log = logging.getLogger("kitdev")


def _backup():
    return STATE_FILE.with_name(STATE_FILE.name + ".bak")


def _read(path):
    """Lee un JSON de estado. Falla si no existe, está dañado o no es un objeto."""
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError("el estado no es un objeto JSON")
    return data


def _chmod(path):
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _write(path, data):
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data))
    _chmod(tmp)
    os.replace(tmp, path)


def load():
    _chmod(STATE_FILE)
    try:
        return _read(STATE_FILE)
    except FileNotFoundError:
        return {}
    except (ValueError, OSError):
        return _recover()


def _recover():
    """El archivo principal está dañado: se guarda aparte y se restaura la última copia buena."""
    damaged = STATE_FILE.with_name(STATE_FILE.name + ".corrupt")
    try:
        os.replace(STATE_FILE, damaged)
    except OSError:
        pass
    try:
        data = _read(_backup())
    except (OSError, ValueError):
        log.warning("%s estaba dañado y no hay copia válida: se empieza con ajustes vacíos", STATE_FILE)
        return {}
    _write(STATE_FILE, data)
    log.warning(
        "%s estaba dañado: se restauró la última copia (el archivo dañado quedó en %s)",
        STATE_FILE,
        damaged,
    )
    return data


def save(data):
    # Antes de reemplazar, la versión actual (si es válida) pasa a ser la copia de seguridad
    try:
        _write(_backup(), _read(STATE_FILE))
    except (OSError, ValueError):
        pass
    _write(STATE_FILE, data)
