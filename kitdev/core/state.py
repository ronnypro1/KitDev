# kitdev/core/state.py

import atexit
import copy
import json
import logging
import os
import threading
from pathlib import Path

STATE_FILE = Path("data/state.json")

log = logging.getLogger("kitdev")

_remote = None  # con MongoDB: los ajustes viven en la base, con una copia en memoria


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


class _Remote:
    """Los ajustes en una colección de MongoDB (un solo documento).

    Se leen de la copia en memoria (rápido y síncrono, como el archivo) y cada cambio se guarda en la base
    desde un hilo aparte, juntando los cambios seguidos en una sola escritura.
    """

    DOC = "state"

    def __init__(self, collection):
        self.collection = collection
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.dirty = False
        self.cache = self._fetch()
        self.thread = threading.Thread(target=self._run, name="kitdev-state", daemon=True)
        self.thread.start()

    def _fetch(self):
        row = self.collection.find_one({"_id": self.DOC})
        if row is None:
            return {}
        try:
            data = json.loads(row.get("json", "{}"))
        except ValueError:
            log.warning("Los ajustes guardados en MongoDB están dañados: se empieza con ajustes vacíos")
            return {}
        return data if isinstance(data, dict) else {}

    def is_empty(self):
        return self.collection.find_one({"_id": self.DOC}) is None

    def load(self):
        with self.lock:
            return copy.deepcopy(self.cache)

    def save(self, data):
        with self.lock:
            self.cache = copy.deepcopy(data)
            self.dirty = True
        self.wake.set()

    def _write(self):
        with self.lock:
            if not self.dirty:
                return True
            payload = json.dumps(self.cache)
            self.dirty = False
        try:
            self.collection.replace_one({"_id": self.DOC}, {"_id": self.DOC, "json": payload}, upsert=True)
            return True
        except Exception as e:
            log.warning("No pude guardar los ajustes en MongoDB (se reintenta): %s", e)
            with self.lock:
                self.dirty = True
            return False

    def _run(self):
        while True:
            self.wake.wait()
            self.wake.clear()
            if not self._write():
                threading.Event().wait(5)
                self.wake.set()

    def flush(self):
        """Guarda ya lo pendiente (al cerrar)."""
        self._write()


def use_remote(collection):
    """Pasa los ajustes a una colección de MongoDB (lo hace store.bootstrap al arrancar)."""
    global _remote
    was_empty = collection.find_one({"_id": _Remote.DOC}) is None
    _remote = _Remote(collection)
    if was_empty and STATE_FILE.exists():
        log.warning(
            "Hay ajustes locales en %s y ninguno en MongoDB: se empieza sin ellos. "
            "Para llevarlos, usa: python -m kitdev.migrate",
            STATE_FILE,
        )
    return _remote


def flush():
    if _remote is not None:
        _remote.flush()


def is_remote():
    return _remote is not None


atexit.register(flush)


def load():
    if _remote is not None:
        return _remote.load()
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
    if _remote is not None:
        _remote.save(data)
        return
    # Antes de reemplazar, la versión actual (si es válida) pasa a ser la copia de seguridad
    try:
        _write(_backup(), _read(STATE_FILE))
    except (OSError, ValueError):
        pass
    _write(STATE_FILE, data)
