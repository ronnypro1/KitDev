# kitdev/core/dbexport.py

"""Copia de seguridad de la base de datos cuando es remota (MongoDB o PostgreSQL): exporta e importa en JSON.

La copia es un `.kitbak` cifrado con todas las tablas de KitDev y los ajustes (state.json). No incluye la carpeta data/
(addons y media), que sigue siendo local, ni el .env (ahí está tu sesión). Importarla reemplaza las tablas que
trae; las que no traiga no se tocan.
"""

import asyncio
import gzip
import json
import logging
import math
import sqlite3
import time
from pathlib import Path

from kitdev import __version__
from kitdev.core import backup_crypto as crypto, state, store

log = logging.getLogger("kitdev")

FORMAT = 1
MAX_UNPACKED = 256 * 1024**2  # tope de JSON descomprimido: se carga entero en memoria
MAX_PAYLOAD = 128 * 1024**2  # tope comprimido
MAX_FILE = MAX_PAYLOAD + crypto.OVERHEAD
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
    """Write a private, authenticated .kitbak; never return a plaintext export."""
    plain = path = None
    try:
        crypto.key()
        plain = crypto.private_temp(prefix="kitdev-db-plain-", suffix=".json.gz")
        path = crypto.private_temp(prefix="kitdev-db-" + time.strftime("%Y%m%d-%H%M") + "-", suffix=".kitbak")
        # Bound the uncompressed JSON while writing; avoid producing an archive
        # which could not be restored later.
        encoder = json.JSONEncoder(ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        data = {**data, "settings": crypto.clean_settings(data.get("settings"))}
        total = 0
        with gzip.open(plain, "wb", compresslevel=6) as f:
            for chunk in encoder.iterencode(data):
                block = chunk.encode("utf-8")
                total += len(block)
                if total > MAX_UNPACKED:
                    raise ExportError("too_big")
                f.write(block)
        crypto.encrypt(plain, path, crypto.DB, max_payload=MAX_PAYLOAD)
        rows = sum(len(r) for r in data["tables"].values())
        return path, rows, path.stat().st_size
    except BaseException as exc:
        if path:
            path.unlink(missing_ok=True)
        if isinstance(exc, crypto.CryptoError):
            raise ExportError(exc.code) from None
        raise
    finally:
        if plain:
            plain.unlink(missing_ok=True)


async def create():
    """Exporta la base ahora. Devuelve (ruta, filas, bytes, nº de ajustes)."""
    try:
        crypto.key()
    except crypto.CryptoError as exc:
        raise ExportError(exc.code) from None
    data = await snapshot()
    path, rows, size = await asyncio.to_thread(write, data)
    return path, rows, size, len(data["settings"])


def _no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _bad_constant(value):
    raise ValueError("nonfinite JSON number")


def _load(path):
    try:
        with crypto.plaintext(path, crypto.DB, max_payload=MAX_PAYLOAD) as plain:
            with Path(plain).open("rb") as f:
                magic = f.read(2)
            opener = gzip.open if magic == b"\x1f\x8b" else open
            with opener(plain, "rb") as f:
                raw = f.read(MAX_UNPACKED + 1)
            if len(raw) > MAX_UNPACKED:
                raise ExportError("too_big")
            return json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates, parse_constant=_bad_constant)
    except crypto.CryptoError as exc:
        raise ExportError(exc.code) from None
    except ExportError:
        raise
    except (OSError, EOFError, ValueError, RecursionError):
        raise ExportError("not_json") from None


def validate(data):
    """Validate tables and values before touching either backend."""
    if not isinstance(data, dict) or data.get("kitdev_export") != FORMAT or not isinstance(data.get("tables"), dict):
        raise ExportError("not_kitdev")
    tables = {}
    # Reuse the trusted KitDev DDL for column types and required fields; do not
    # execute SQL taken from the archive.
    schema = sqlite3.connect(":memory:")
    try:
        for name, rows in data["tables"].items():
            if name not in store.TABLES or not isinstance(rows, list):
                raise ExportError("bad_rows")
            table = store.TABLES[name]
            for statement in table.ddl:
                schema.execute(statement)
            if table.migrate:
                table.migrate(schema)
            fields = {r[1]: r for r in schema.execute(f"PRAGMA table_info({name})")}
            seen = set()
            for row in rows:
                if not isinstance(row, dict) or any(not isinstance(v, SCALARS) for v in row.values()):
                    raise ExportError("bad_rows")
                if any(row.get(k) is None for k in table.pk):
                    raise ExportError("bad_rows")
                try:
                    store._check(table, *row)
                except ValueError:
                    raise ExportError("bad_rows") from None
                for field, info in fields.items():
                    value = row.get(field)
                    if value is None:
                        if info[3] and (field in row or info[4] is None):
                            raise ExportError("bad_rows")
                        continue
                    typ = info[2].upper()
                    if "INT" in typ and (not isinstance(value, int) or not -(2**63) <= value < 2**63):
                        raise ExportError("bad_rows")
                    if "TEXT" in typ and not isinstance(value, str):
                        raise ExportError("bad_rows")
                    if isinstance(value, float) and not math.isfinite(value):
                        raise ExportError("bad_rows")
                pk = tuple(row[k] for k in table.pk)
                if pk in seen:
                    raise ExportError("bad_rows")
                seen.add(pk)
            tables[name] = rows
    finally:
        schema.close()
    settings = data.get("settings")
    if settings is not None and not isinstance(settings, dict):
        raise ExportError("bad_rows")
    return Export(tables, crypto.clean_settings(settings))


def read(path):
    """Authenticate and validate the export. Never touches the live database."""
    result = validate(_load(path))
    if not crypto.encrypted(path):
        result.settings = crypto.clean_legacy_settings(result.settings)
    return result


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


async def apply_with_rollback(export, previous):
    """PostgreSQL rolls back transactionally. MongoDB recovery is best effort."""
    try:
        await apply(export)
        return "restored"
    except Exception as exc:
        log.error("No pude aplicar la restauración: %s", type(exc).__name__)
        if store.backend().name != "mongo":
            return "unchanged"
        try:
            # Restore only the tables and state affected by the failed import.
            rollback = Export({name: previous.tables[name] for name in export.tables}, previous.settings if export.settings is not None else None)
            await apply(rollback)
            return "rolled_back"
        except Exception as rollback_error:
            log.error("No pude revertir la restauración MongoDB: %s", type(rollback_error).__name__)
            return "rollback_failed"
