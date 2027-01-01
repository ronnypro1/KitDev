"""Explicit, unencrypted, data-only SQLite migration format.

Never restore foreign SQLite schemas, settings, sessions, credentials, private
whispers, or delegated authority. Only known application rows are imported.
"""
import gzip
import json
import logging
import shutil
import sqlite3
import tempfile
import time
import zlib
from contextlib import closing
from pathlib import Path

from kitdev.core import backup, backup_crypto as crypto, dbexport, store
from kitdev.core.private_storage import private_file

log = logging.getLogger("kitdev")
SUFFIX = ".kitdb"
FORMAT = 1
# Deliberately exclude sudo, whispers (secret tokens), contacts (private profile
# data), and old PM/mention routing maps. Never export state.json or addon code.
TABLES = ("users", "warns", "gbans", "snips", "pmp", "afk")
MAX_FILE = dbexport.MAX_PAYLOAD
MAX_UNPACKED = dbexport.MAX_UNPACKED


def _validate(data, owner):
    if (not isinstance(data, dict) or set(data) != {"kitdev_portable", "owner", "tables"}
            or type(data["kitdev_portable"]) is not int or data["kitdev_portable"] != FORMAT
            or type(data["owner"]) is not int or data["owner"] != owner
            or not isinstance(data["tables"], dict) or set(data["tables"]) != set(TABLES)):
        raise dbexport.ExportError("not_kitdev")
    # Logical rows only. Use trusted DDL and parameterised validation, never SQL
    # or a database schema from the supplied file.
    export = dbexport.validate({"kitdev_export": dbexport.FORMAT, "tables": data["tables"]})
    with closing(sqlite3.connect(":memory:")) as conn:
        try:
            for name, rows in export.tables.items():
                table = store.TABLES[name]
                for ddl in table.ddl:
                    conn.execute(ddl)
                if table.migrate:
                    table.migrate(conn)
                _insert(conn, name, rows)
        except sqlite3.Error:
            raise dbexport.ExportError("bad_rows") from None
    return export


def _insert(conn, name, rows):
    if name not in TABLES:
        raise dbexport.ExportError("bad_rows")
    table = store.TABLES[name]
    for row in rows:
        store._check(table, *row)
        keys = tuple(row)
        conn.execute(f"INSERT INTO {name} ({', '.join(keys)}) VALUES ({', '.join('?' for _ in keys)})",
                     tuple(row[k] for k in keys))


def write(tables, owner):
    data = {"kitdev_portable": FORMAT, "owner": owner, "tables": tables}
    export = _validate(data, owner)
    path = crypto.private_temp(prefix="kitdev-portable-" + time.strftime("%Y%m%d-%H%M") + "-", suffix=SUFFIX)
    try:
        encoder = json.JSONEncoder(ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        total = 0
        with gzip.open(path, "wb") as f:
            for chunk in encoder.iterencode(data):
                block = chunk.encode("utf-8")
                total += len(block)
                if total > MAX_UNPACKED:
                    raise dbexport.ExportError("too_big")
                f.write(block)
        if path.stat().st_size > MAX_FILE:
            raise dbexport.ExportError("too_big")
        return path, export.rows, path.stat().st_size
    except BaseException:
        path.unlink(missing_ok=True)
        raise


async def create(owner):
    backend = store.backend()
    if not isinstance(backend, store.SqliteBackend):
        raise dbexport.ExportError("not_kitdev")
    tables = await backend._submit(backend.read_tables, TABLES)
    # Run file generation in the same worker; cleanup is handled even if the
    # command task is cancelled before it receives the result.
    import asyncio
    job = asyncio.create_task(asyncio.to_thread(write, tables, owner))
    try:
        return await asyncio.shield(job)
    except asyncio.CancelledError:
        def cleanup(done):
            if not done.cancelled() and done.exception() is None:
                done.result()[0].unlink(missing_ok=True)
        job.add_done_callback(cleanup)
        raise


def read(path, owner):
    path = Path(path)
    if not backup.file_safe(path) or path.stat().st_size > MAX_FILE:
        raise dbexport.ExportError("too_big")
    try:
        with gzip.open(path, "rb") as f:
            raw = f.read(MAX_UNPACKED + 1)
        if len(raw) > MAX_UNPACKED:
            raise dbexport.ExportError("too_big")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=dbexport._no_duplicates,
                          parse_constant=dbexport._bad_constant)
        return _validate(data, owner)
    except dbexport.ExportError:
        raise
    except (OSError, EOFError, ValueError, RecursionError, OverflowError, sqlite3.Error, zlib.error):
        raise dbexport.ExportError("bad_rows") from None


@store._sqlite_serial
def _replace(backend, export):
    """Preserve the local DB, then replace only allowed tables in one transaction."""
    if not isinstance(backend, store.SqliteBackend) or set(export.tables) != set(TABLES):
        raise dbexport.ExportError("bad_rows")
    root = backend.path.absolute().parent.parent
    folder = Path(tempfile.mkdtemp(prefix="data.old-" + time.strftime("%Y%m%d-%H%M%S") + "-portable-", dir=root))
    previous = folder / "kitdev.sqlite3"
    try:
        private_file(previous, create=True)
        with closing(sqlite3.connect(previous)) as dest:
            backend.conn.backup(dest)
            if dest.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise dbexport.ExportError("bad_rows")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    # No other KitDev database operation can interleave while the backend lock
    # is held. Any constraint failure rolls back every table.
    with backend.conn:
        backend.conn.execute("BEGIN IMMEDIATE")
        for name, rows in export.tables.items():
            if name not in TABLES:
                raise dbexport.ExportError("bad_rows")
            backend.conn.execute(f"DELETE FROM {name}")
            _insert(backend.conn, name, rows)
    try:
        older = sorted((p for p in root.glob("data.old-*-portable-*")
                        if p != folder and p.is_dir() and not p.is_symlink()), reverse=True)
        for item in older[1:]:
            shutil.rmtree(item, ignore_errors=True)
    except OSError:
        log.warning("Could not prune old portable database snapshots")
    log.info("Portable SQLite data restored; previous database kept in %s", folder.name)
    return folder


async def apply(export):
    backend = store.backend()
    if not isinstance(backend, store.SqliteBackend):
        raise dbexport.ExportError("not_kitdev")
    return await backend._submit(_replace, backend, export)
