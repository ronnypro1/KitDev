# kitdev/core/state.py

import atexit
import copy
import json
import logging
import os
import threading
import tempfile
from pathlib import Path

from kitdev.core.private_storage import prepare_parent, private_file

STATE_FILE = Path("data/state.json")

log = logging.getLogger("kitdev")

_local_lock = threading.RLock()
_local_signature = None
_local_cache = None

_remote = None  # con una base remota (MongoDB o PostgreSQL): los ajustes viven en la base, con una copia en memoria


def _backup():
    return STATE_FILE.with_name(STATE_FILE.name + ".bak")


def _read(path):
    """Lee un JSON de estado. Falla si no existe, está dañado o no es un objeto."""
    private_file(path)
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError("el estado no es un objeto JSON")
    return data


def _write(path, data):
    prepare_parent(path)
    private_file(path)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, prefix=path.name + ".", delete=False) as handle:
            tmp = Path(handle.name)
            json.dump(data, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


class _Remote:
    """Los ajustes en una base remota: un solo documento en una colección de MongoDB o una fila en PostgreSQL.

    Se leen de la copia en memoria (rápido y síncrono, como el archivo) y cada cambio se guarda en la base
    desde un hilo aparte, juntando los cambios seguidos en una sola escritura.
    """

    DOC = "state"

    def __init__(self, collection):
        self.collection = collection
        self.lock = threading.Lock()  # protege cache y dirty
        self.write_lock = threading.Lock()  # una sola escritura a la base a la vez (también al restaurar una copia)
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
            data = json.loads(row.get("json", ""))
        except (TypeError, ValueError):
            raise ValueError("Los ajustes remotos están dañados; no se sobrescribirán.") from None
        if not isinstance(data, dict):
            raise ValueError("Los ajustes remotos no son un objeto; no se sobrescribirán.")
        return data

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
        with self.write_lock:
            with self.lock:
                if not self.dirty:
                    return True
                payload = json.dumps(self.cache)
                self.dirty = False
            try:
                self.collection.replace_one({"_id": self.DOC}, {"_id": self.DOC, "json": payload}, upsert=True)
                return True
            except Exception as e:
                log.warning("No pude guardar los ajustes en la base de datos (se reintenta): %s", type(e).__name__)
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
    """Pasa los ajustes a la base remota (lo hace store.bootstrap al arrancar). `collection`: find_one y replace_one."""
    global _remote
    was_empty = collection.find_one({"_id": _Remote.DOC}) is None
    _remote = _Remote(collection)
    if was_empty and STATE_FILE.exists():
        log.warning(
            "Hay ajustes locales en %s y ninguno en la base de datos: se empieza sin ellos. "
            "Para llevarlos, usa: python -m kitdev.migrate",
            STATE_FILE,
        )
    return _remote


def replace_remote(data, write):
    """Cambia los ajustes por `data` al restaurar una copia. `write()` los guarda en la base (junto con las tablas).

    Se espera a que acabe la escritura en segundo plano que hubiera en curso y se descarta la pendiente: así nada
    viejo pisa lo restaurado, ni ahora ni al cerrar. Si `write()` falla, la copia en memoria no cambia.
    """
    if _remote is None:
        write()
        return
    with _remote.write_lock:
        write()
        with _remote.lock:
            _remote.cache = copy.deepcopy(data)
            _remote.dirty = False


def flush():
    if _remote is not None:
        _remote.flush()


def is_remote():
    return _remote is not None


atexit.register(flush)


def _signature():
    paths = (STATE_FILE.parent, STATE_FILE, _backup(), STATE_FILE.with_name(STATE_FILE.name + ".corrupt"))
    result = [str(STATE_FILE.absolute())]
    for path in paths:
        try:
            st = path.lstat()
            result.append((st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_nlink,
                           st.st_size, st.st_mtime_ns, st.st_ctime_ns))
        except FileNotFoundError:
            result.append(None)
    return tuple(result)


def _local_data():
    global _local_signature, _local_cache
    before = _signature()
    if _local_cache is not None and before == _local_signature:
        return _local_cache
    data = _load_uncached()
    after = _signature()
    _local_signature = after if before == after else None
    _local_cache = data
    return data


def load():
    if _remote is not None:
        return _remote.load()
    with _local_lock:
        return copy.deepcopy(_local_data())


def get_value(namespace, key, default=None):
    """Read a single value without copying all settings; callers cannot mutate the cache."""
    remote = _remote
    if remote is not None:
        with remote.lock:
            return copy.deepcopy(remote.cache.get(namespace, {}).get(key, default))
    with _local_lock:
        return copy.deepcopy(_local_data().get(namespace, {}).get(key, default))


def _load_uncached():
    prepare_parent(STATE_FILE)
    for path in (STATE_FILE, _backup(), STATE_FILE.with_name(STATE_FILE.name + ".corrupt")):
        private_file(path)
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
    with _local_lock:
        _save_local(data)


def _save_local(data):
    global _local_signature, _local_cache
    _local_signature = _local_cache = None
    # Antes de reemplazar, la versión actual (si es válida) pasa a ser la copia de seguridad
    try:
        _write(_backup(), _read(STATE_FILE))
    except (OSError, ValueError):
        pass
    _write(STATE_FILE, data)
