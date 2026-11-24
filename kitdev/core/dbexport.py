# kitdev/core/dbexport.py

"""Copia de seguridad de la base de datos cuando es remota (MongoDB o PostgreSQL): exporta e importa en JSON.

La copia es un `.json.gz` con todas las tablas de KitDev y los ajustes (state.json). No incluye la carpeta data/
(addons y media), que sigue siendo local, ni el .env (ahí está tu sesión). Importarla reemplaza las tablas que
trae; las que no traiga no se tocan.
"""

import asyncio
import gzip
import json
import logging
import tempfile
import time
from pathlib import Path

from kitdev import __version__
from kitdev.core import state, store

log = logging.getLogger("kitdev")

FORMAT = 1
MAX_UNPACKED = 256 * 1024**2  # tope de JSON descomprimido: se carga entero en memoria
MAX_FILE = 128 * 1024**2  # tope del archivo que se descarga
SCALARS = (int, float, str, type(None))


class ExportError(Exception):
    """El archivo no sirve. `code` es: not_json, too_big, not_kitdev o bad_rows."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class Export:
    def __init__(self, tables, settings):
        self.tables = tables
        self.settings = settings  # dict de ajustes, o None si el archivo no los trae

    @property
    def rows(self):
        return sum(len(rows) for rows in self.tables.values())


async def snapshot():
    """Todo lo que hay ahora en la base, en un diccionario listo para guardar."""
    tables = {}
    for name in store.TABLES:
        tables[name] = await store.find(name)
    return {
        "kitdev_export": FORMAT,
        "version": __version__,
        "created": int(time.time()),
        "backend": store.backend().name,
        "tables": tables,
        "settings": state.load(),
    }


def write(data):
    """Guarda el diccionario como .json.gz en la carpeta temporal. Devuelve (ruta, filas, bytes)."""
    path = Path(tempfile.gettempdir()) / f"kitdev-db-{time.strftime('%Y%m%d-%H%M%S')}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    rows = sum(len(r) for r in data["tables"].values())
    return path, rows, path.stat().st_size


async def create():
    """Exporta la base ahora. Devuelve (ruta, filas, bytes, nº de ajustes)."""
    data = await snapshot()
    path, rows, size = await asyncio.to_thread(write, data)
    return path, rows, size, len(data["settings"])


def _load(path):
    raw = Path(path).read_bytes()
    try:
        if raw[:2] == b"\x1f\x8b":
            with gzip.open(path, "rb") as f:
                raw = f.read(MAX_UNPACKED + 1)
        if len(raw) > MAX_UNPACKED:
            raise ExportError("too_big")
        return json.loads(raw.decode("utf-8"))
    except ExportError:
        raise
    except (OSError, EOFError, ValueError):  # gzip dañado, no es JSON, no es UTF-8
        raise ExportError("not_json") from None


def read(path):
    """Revisa que el archivo sea una copia válida de KitDev y la devuelve como `Export`. No toca la base."""
    data = _load(path)
    if not isinstance(data, dict) or data.get("kitdev_export") != FORMAT or not isinstance(data.get("tables"), dict):
        raise ExportError("not_kitdev")
    tables = {}
    for name, rows in data["tables"].items():
        if name not in store.TABLES or not isinstance(rows, list):
            raise ExportError("bad_rows")
        table = store.TABLES[name]
        for row in rows:
            if not isinstance(row, dict) or any(not isinstance(v, SCALARS) for v in row.values()):
                raise ExportError("bad_rows")
            if any(row.get(k) is None for k in table.pk):
                raise ExportError("bad_rows")
            try:
                store._check(table, *row)
            except ValueError:
                raise ExportError("bad_rows") from None
        tables[name] = rows
    settings = data.get("settings")
    if settings is not None and not isinstance(settings, dict):
        raise ExportError("bad_rows")
    return Export(tables, settings)


async def apply(export):
    """Reemplaza en la base las tablas (y los ajustes) del archivo. Con PostgreSQL es todo o nada."""
    backend = store.backend()
    if export.settings is None:
        await asyncio.to_thread(backend.replace_all, export.tables, None)
    else:
        payload = json.dumps(export.settings)
        await asyncio.to_thread(
            state.replace_remote, export.settings, lambda: backend.replace_all(export.tables, payload)
        )
    log.info("Base de datos restaurada desde una copia (%s filas)", export.rows)
