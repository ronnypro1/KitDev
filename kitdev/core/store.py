# kitdev/core/store.py

"""Capa de almacenamiento de KitDev: SQLite (por defecto) o MongoDB.

Sin `DATABASE_URL` en el .env se usa SQLite en data/kitdev.sqlite3, con las mismas tablas de siempre.
Con `DATABASE_URL=mongodb://...` o `mongodb+srv://...` (MongoDB local o Atlas) los datos van a MongoDB.

Los módulos (users, warns, gban, pmpermit...) hablan con una API común, asíncrona y pequeña:

    await store.find(tabla, where, order=[("campo", "desc")], limit=10, offset=0, fields=[...])  -> [dict]
    await store.first(tabla, where)                       -> dict | None
    await store.count(tabla, where)                       -> int
    await store.put(tabla, doc)                           # inserta o reemplaza la fila entera (por su clave)
    await store.insert(tabla, doc, ignore=False)          # autoincremental: devuelve el id; si no, True/False
    await store.upsert(tabla, doc, update=[...])          # inserta; si existe, solo cambia los campos de `update`
    await store.update(tabla, where, set={...}, inc={...})  # devuelve cuántas filas
    await store.delete(tabla, where)                      # devuelve cuántas filas

`where` es un dict de igualdades: {"user_id": 5}. Un valor None significa «es nulo» y un par
(op, valor) con op en "<", "<=", ">", ">=", "!=", "in" hace comparaciones.
"""

import asyncio
import logging
import os
import sqlite3
import time
from pathlib import Path

from kitdev.config import DATABASE_NAME, DATABASE_URL

log = logging.getLogger("kitdev")

DB_FILE = Path("data/kitdev.sqlite3")
OPS = {"<": "$lt", "<=": "$lte", ">": "$gt", ">=": "$gte", "!=": "$ne", "in": "$in"}


class Table:
    """Una tabla (SQLite) o colección (MongoDB).

    ddl: sentencias para crearla en SQLite, tal como las creaban los módulos antes de esta capa.
    columns: sus columnas, en orden. defaults: valor de las que no son nulas por omisión.
    migrate: ajustes de tablas antiguas en SQLite (columnas que se añadieron después).
    """

    def __init__(self, name, pk, columns, ddl, defaults=None, autoinc=False, migrate=None):
        self.name = name
        self.pk = tuple(pk)
        self.columns = tuple(columns)
        self.ddl = ddl
        self.defaults = defaults or {}
        self.autoinc = autoinc
        self.migrate = migrate


def _add_columns(table, *columns):
    def migrate(conn):
        have = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        for column in columns:
            if column.split()[0] not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column}")

    return migrate


TABLES = {
    t.name: t
    for t in (
        Table(
            "users",
            ("user_id",),
            ("user_id", "first_name", "username", "joined_at", "blocked", "banned"),
            [
                "CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, first_name TEXT, username TEXT, "
                "joined_at INTEGER NOT NULL, blocked INTEGER NOT NULL DEFAULT 0)"
            ],
            {"blocked": 0, "banned": 0},
            migrate=_add_columns("users", "banned INTEGER NOT NULL DEFAULT 0"),
        ),
        Table(
            "pm_map",
            ("chat_id", "message_id"),
            ("chat_id", "message_id", "user_id", "created_at"),
            [
                "CREATE TABLE IF NOT EXISTS pm_map (chat_id INTEGER NOT NULL, message_id INTEGER NOT NULL, "
                "user_id INTEGER NOT NULL, created_at INTEGER NOT NULL, PRIMARY KEY (chat_id, message_id))"
            ],
        ),
        Table(
            "warns",
            ("id",),
            ("id", "chat_id", "user_id", "reason", "created_at"),
            [
                "CREATE TABLE IF NOT EXISTS warns (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL, "
                "user_id INTEGER NOT NULL, reason TEXT NOT NULL DEFAULT '', created_at INTEGER NOT NULL)",
                "CREATE INDEX IF NOT EXISTS warns_user ON warns (chat_id, user_id)",
            ],
            {"reason": ""},
            autoinc=True,
        ),
        Table(
            "whispers",
            ("token",),
            ("token", "target", "text", "created_at", "read_at"),
            [
                "CREATE TABLE IF NOT EXISTS whispers (token TEXT PRIMARY KEY, target TEXT NOT NULL, text TEXT NOT NULL, "
                "created_at INTEGER NOT NULL, read_at INTEGER)"
            ],
        ),
        Table(
            "snips",
            ("name",),
            ("name", "kind", "text", "file_id", "created_at", "items"),
            [
                "CREATE TABLE IF NOT EXISTS snips (name TEXT PRIMARY KEY, kind TEXT NOT NULL, "
                "text TEXT NOT NULL DEFAULT '', file_id TEXT, created_at INTEGER NOT NULL)"
            ],
            {"text": ""},
            migrate=_add_columns("snips", "items TEXT"),
        ),
        Table(
            "afk",
            ("id",),
            ("id", "since", "reason", "kind", "file_id", "replies"),
            [
                "CREATE TABLE IF NOT EXISTS afk (id INTEGER PRIMARY KEY CHECK (id = 1), since INTEGER NOT NULL, "
                "reason TEXT NOT NULL DEFAULT '', kind TEXT, file_id TEXT, replies INTEGER NOT NULL DEFAULT 0)"
            ],
            {"reason": "", "replies": 0},
        ),
        Table(
            "gbans",
            ("user_id",),
            ("user_id", "name", "reason", "created_at"),
            [
                "CREATE TABLE IF NOT EXISTS gbans (user_id INTEGER PRIMARY KEY, name TEXT NOT NULL DEFAULT '', "
                "reason TEXT NOT NULL DEFAULT '', created_at INTEGER NOT NULL)"
            ],
            {"name": "", "reason": ""},
        ),
        Table(
            "pmp",
            ("user_id",),
            ("user_id", "status", "warns", "updated_at", "manual", "name", "username", "seen_at"),
            [
                "CREATE TABLE IF NOT EXISTS pmp (user_id INTEGER PRIMARY KEY, status TEXT NOT NULL DEFAULT 'pending', "
                "warns INTEGER NOT NULL DEFAULT 0, updated_at INTEGER NOT NULL)"
            ],
            {"status": "pending", "warns": 0, "manual": 0},
            migrate=_add_columns("pmp", "manual INTEGER NOT NULL DEFAULT 0", "name TEXT", "username TEXT", "seen_at INTEGER"),
        ),
        Table(
            "contacts",
            ("user_id",),
            (
                "user_id first_name last_name username language_code phone_number is_bot is_premium dc_id bio birthday "
                "data first_seen updated_at full_at full_try pm_count pm_first pm_last start_count start_first start_last"
            ).split(),
            [
                "CREATE TABLE IF NOT EXISTS contacts (user_id INTEGER PRIMARY KEY, first_name TEXT, last_name TEXT, "
                "username TEXT, language_code TEXT, phone_number TEXT, is_bot INTEGER NOT NULL DEFAULT 0, "
                "is_premium INTEGER NOT NULL DEFAULT 0, dc_id INTEGER, bio TEXT, birthday TEXT, "
                "data TEXT NOT NULL DEFAULT '{}', first_seen INTEGER NOT NULL, updated_at INTEGER NOT NULL, "
                "full_at INTEGER, full_try INTEGER, pm_count INTEGER NOT NULL DEFAULT 0, pm_first INTEGER, "
                "pm_last INTEGER, start_count INTEGER NOT NULL DEFAULT 0, start_first INTEGER, start_last INTEGER)"
            ],
            {"is_bot": 0, "is_premium": 0, "data": "{}", "pm_count": 0, "start_count": 0},
        ),
        Table(
            "sudo",
            ("user_id",),
            ("user_id", "level", "name", "username", "added_at"),
            [
                "CREATE TABLE IF NOT EXISTS sudo (user_id INTEGER PRIMARY KEY, level TEXT NOT NULL, "
                "name TEXT, username TEXT, added_at INTEGER NOT NULL)"
            ],
        ),
    )
}


def _table(name):
    try:
        return TABLES[name]
    except KeyError:
        raise ValueError(f"tabla desconocida: {name}") from None


def _check(table, *fields):
    for field in fields:
        if field not in table.columns:
            raise ValueError(f"{table.name} no tiene la columna {field}")


# ---------- SQLite ----------


class SqliteBackend:
    name = "sqlite"
    remote = False

    def __init__(self, path=None):
        self.path = Path(path) if path else DB_FILE
        self.conn = None

    def init_sync(self):
        if self.conn is not None:
            return
        self.path.parent.mkdir(exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        for table in TABLES.values():
            for statement in table.ddl:
                self.conn.execute(statement)
            if table.migrate:
                table.migrate(self.conn)
        self.conn.commit()
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    async def init(self):
        self.init_sync()

    @staticmethod
    def _where(table, where):
        parts, args = [], []
        for field, cond in (where or {}).items():
            _check(table, field)
            if cond is None:
                parts.append(f"{field} IS NULL")
            elif isinstance(cond, tuple):
                op, value = cond
                if op == "in":
                    if not value:
                        parts.append("0")
                    else:
                        parts.append(f"{field} IN ({','.join('?' * len(value))})")
                        args.extend(value)
                elif op in OPS:
                    parts.append(f"{field} {op} ?")
                    args.append(value)
                else:
                    raise ValueError(f"operador desconocido: {op}")
            else:
                parts.append(f"{field} = ?")
                args.append(cond)
        return (" WHERE " + " AND ".join(parts)) if parts else "", args

    async def find(self, name, where=None, order=None, limit=None, offset=0, fields=None):
        table = _table(name)
        _check(table, *(fields or ()))
        clause, args = self._where(table, where)
        sql = f"SELECT {', '.join(fields) if fields else '*'} FROM {name}{clause}"
        if order:
            _check(table, *(f for f, _ in order))
            sql += " ORDER BY " + ", ".join(f"{f} {'DESC' if d == 'desc' else 'ASC'}" for f, d in order)
        if limit is not None or offset:
            sql += " LIMIT ? OFFSET ?"
            args += [-1 if limit is None else limit, offset]
        cursor = self.conn.execute(sql, args)
        names = [c[0] for c in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]

    async def count(self, name, where=None):
        table = _table(name)
        clause, args = self._where(table, where)
        return self.conn.execute(f"SELECT COUNT(*) FROM {name}{clause}", args).fetchone()[0]

    async def put(self, name, doc):
        table = _table(name)
        _check(table, *doc)
        keys = list(doc)
        self.conn.execute(
            f"INSERT OR REPLACE INTO {name} ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})",
            [doc[k] for k in keys],
        )
        self.conn.commit()

    async def insert(self, name, doc, ignore=False):
        table = _table(name)
        _check(table, *doc)
        keys = list(doc)
        cursor = self.conn.execute(
            f"INSERT {'OR IGNORE ' if ignore else ''}INTO {name} ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})",
            [doc[k] for k in keys],
        )
        self.conn.commit()
        if table.autoinc:
            return cursor.lastrowid if cursor.rowcount == 1 else None
        return cursor.rowcount == 1

    async def upsert(self, name, doc, update=None):
        table = _table(name)
        _check(table, *doc)
        keys = list(doc)
        fields = [k for k in (update if update is not None else keys) if k not in table.pk]
        action = "DO UPDATE SET " + ", ".join(f"{f} = excluded.{f}" for f in fields) if fields else "DO NOTHING"
        self.conn.execute(
            f"INSERT INTO {name} ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))}) "
            f"ON CONFLICT({', '.join(table.pk)}) {action}",
            [doc[k] for k in keys],
        )
        self.conn.commit()

    async def update(self, name, where, set=None, inc=None):
        table = _table(name)
        sets, args = [], []
        for field, value in (set or {}).items():
            _check(table, field)
            sets.append(f"{field} = ?")
            args.append(value)
        for field, value in (inc or {}).items():
            _check(table, field)
            sets.append(f"{field} = COALESCE({field}, 0) + ?")
            args.append(value)
        if not sets:
            return 0
        clause, wargs = self._where(table, where)
        cursor = self.conn.execute(f"UPDATE {name} SET {', '.join(sets)}{clause}", args + wargs)
        self.conn.commit()
        return cursor.rowcount

    async def delete(self, name, where):
        table = _table(name)
        clause, args = self._where(table, where)
        cursor = self.conn.execute(f"DELETE FROM {name}{clause}", args)
        self.conn.commit()
        return cursor.rowcount

    def close(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None


# ---------- MongoDB ----------


def _make_client(url):
    try:
        from pymongo import MongoClient
    except ImportError:
        raise SystemExit(
            'DATABASE_URL apunta a MongoDB pero falta pymongo. Instálalo con: pip install pymongo'
        ) from None
    return MongoClient(url, serverSelectionTimeoutMS=10000, appname="KitDev")


class MongoBackend:
    """MongoDB con pymongo (síncrono) ejecutado en hilos: las consultas no bloquean el bucle de Telegram."""

    name = "mongo"
    remote = True

    def __init__(self, url, database=None, client=None):
        self.url = url
        self.client = client or _make_client(url)
        self.db = self.client[database or self._database_name(url)]
        self._indexed = False

    @staticmethod
    def _database_name(url):
        if DATABASE_NAME:
            return DATABASE_NAME
        try:
            from pymongo.uri_parser import parse_uri

            return parse_uri(url).get("database") or "kitdev"
        except Exception:
            return "kitdev"

    def ping(self):
        self.client.admin.command("ping")

    def ensure_indexes(self):
        if self._indexed:
            return
        self.db["warns"].create_index([("chat_id", 1), ("user_id", 1)])
        self.db["users"].create_index([("blocked", 1), ("user_id", 1)])
        self.db["pmp"].create_index([("status", 1)])
        self.db["pm_map"].create_index([("created_at", 1)])
        self.db["whispers"].create_index([("created_at", 1)])
        self._indexed = True

    async def init(self):
        await asyncio.to_thread(self.ping)
        await asyncio.to_thread(self.ensure_indexes)

    # --- traducción de filas y filtros

    @staticmethod
    def _key(table, doc):
        values = [doc[f] for f in table.pk]
        return values[0] if len(values) == 1 else ":".join(str(v) for v in values)

    def _filter(self, table, where):
        out = {}
        for field, cond in (where or {}).items():
            _check(table, field)
            if isinstance(cond, tuple):
                op, value = cond
                if op not in OPS:
                    raise ValueError(f"operador desconocido: {op}")
                out[field] = {OPS[op]: list(value) if op == "in" else value}
            else:
                out[field] = cond
        return out

    @staticmethod
    def _row(table, doc, fields=None):
        return {c: doc.get(c, table.defaults.get(c)) for c in (fields or table.columns)}

    def _full(self, table, doc):
        """El documento completo para guardar: sus campos, los valores por omisión y la clave."""
        merged = dict(table.defaults)
        merged.update(doc)
        merged["_id"] = self._key(table, merged)
        return merged

    def _next_id(self, name):
        from pymongo import ReturnDocument

        row = self.db["_counters"].find_one_and_update(
            {"_id": name}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER
        )
        return row["seq"]

    # --- operaciones (síncronas; se llaman con to_thread)

    def _find(self, name, where, order, limit, offset, fields):
        table = _table(name)
        _check(table, *(fields or ()))
        cursor = self.db[name].find(self._filter(table, where))
        if order:
            _check(table, *(f for f, _ in order))
            cursor = cursor.sort([(f, -1 if d == "desc" else 1) for f, d in order])
        if offset:
            cursor = cursor.skip(offset)
        if limit is not None:
            cursor = cursor.limit(limit)
        return [self._row(table, doc, fields) for doc in cursor]

    def _count(self, name, where):
        table = _table(name)
        return self.db[name].count_documents(self._filter(table, where))

    def _put(self, name, doc):
        table = _table(name)
        _check(table, *doc)
        full = self._full(table, doc)
        self.db[name].replace_one({"_id": full["_id"]}, full, upsert=True)

    def _insert(self, name, doc, ignore):
        from pymongo.errors import DuplicateKeyError

        table = _table(name)
        _check(table, *doc)
        doc = dict(doc)
        if table.autoinc:
            doc[table.pk[0]] = self._next_id(name)
        full = self._full(table, doc)
        try:
            self.db[name].insert_one(full)
        except DuplicateKeyError:
            if ignore:
                return None if table.autoinc else False
            raise
        return doc[table.pk[0]] if table.autoinc else True

    def _upsert(self, name, doc, update):
        table = _table(name)
        _check(table, *doc)
        fields = [k for k in (update if update is not None else doc) if k not in table.pk]
        full = self._full(table, doc)
        key = full.pop("_id")
        on_insert = {k: v for k, v in full.items() if k not in fields}
        ops = {}
        if fields:
            ops["$set"] = {k: doc[k] for k in fields}
        if on_insert:
            ops["$setOnInsert"] = on_insert
        self.db[name].update_one({"_id": key}, ops, upsert=True)

    def _update(self, name, where, set, inc):
        table = _table(name)
        ops = {}
        if set:
            _check(table, *set)
            ops["$set"] = dict(set)
        if inc:
            _check(table, *inc)
            ops["$inc"] = dict(inc)
        if not ops:
            return 0
        return self.db[name].update_many(self._filter(table, where), ops).matched_count

    def _delete(self, name, where):
        table = _table(name)
        return self.db[name].delete_many(self._filter(table, where)).deleted_count

    async def find(self, name, where=None, order=None, limit=None, offset=0, fields=None):
        return await asyncio.to_thread(self._find, name, where, order, limit, offset, fields)

    async def count(self, name, where=None):
        return await asyncio.to_thread(self._count, name, where)

    async def put(self, name, doc):
        await asyncio.to_thread(self._put, name, doc)

    async def insert(self, name, doc, ignore=False):
        return await asyncio.to_thread(self._insert, name, doc, ignore)

    async def upsert(self, name, doc, update=None):
        await asyncio.to_thread(self._upsert, name, doc, update)

    async def update(self, name, where, set=None, inc=None):
        return await asyncio.to_thread(self._update, name, where, set, inc)

    async def delete(self, name, where):
        return await asyncio.to_thread(self._delete, name, where)

    def close(self):
        self.client.close()


# ---------- API que usan los módulos ----------

_backend = None


def is_mongo_url(url):
    return bool(url) and url.lower().startswith(("mongodb://", "mongodb+srv://"))


def bootstrap(url=None):
    """Elige y prepara el backend (síncrono; se llama al arrancar, antes de leer ajustes).

    Con MongoDB conecta y carga los ajustes (state.json) para tenerlos listos en memoria.
    """
    global _backend
    url = DATABASE_URL if url is None else url
    if _backend is not None:
        return _backend
    if url and not is_mongo_url(url):
        raise SystemExit("DATABASE_URL debe empezar por mongodb:// o mongodb+srv:// (o dejarse vacía para usar SQLite).")
    if is_mongo_url(url):
        backend = MongoBackend(url)
        try:
            backend.ping()
        except Exception as e:
            raise SystemExit(f"No pude conectar con MongoDB: {e}") from None
        backend.ensure_indexes()
        _backend = backend
        from kitdev.core import state

        state.use_remote(backend.db["_state"])
        log.info("Base de datos: MongoDB (%s)", backend.db.name)
    else:
        _backend = SqliteBackend()
        _backend.init_sync()
    return _backend


def backend():
    return _backend if _backend is not None else bootstrap()


def is_remote():
    """¿Los datos están en un servidor (MongoDB)? No abre ni crea nada: sirve también antes de arrancar."""
    if _backend is not None:
        return _backend.remote
    return is_mongo_url(DATABASE_URL)


def set_backend(new):
    """Solo para pruebas y herramientas: cambia el backend activo."""
    global _backend
    _backend = new
    return new


def reset():
    """Solo para pruebas: cierra y olvida el backend."""
    global _backend
    if _backend is not None:
        _backend.close()
    _backend = None


async def init():
    await backend().init()


async def find(name, where=None, order=None, limit=None, offset=0, fields=None):
    return await backend().find(name, where, order, limit, offset, fields)


async def first(name, where=None, order=None, fields=None):
    rows = await backend().find(name, where, order, 1, 0, fields)
    return rows[0] if rows else None


async def count(name, where=None):
    return await backend().count(name, where)


async def put(name, doc):
    await backend().put(name, doc)


async def insert(name, doc, ignore=False):
    return await backend().insert(name, doc, ignore)


async def upsert(name, doc, update=None):
    await backend().upsert(name, doc, update)


async def update(name, where, set=None, inc=None):
    return await backend().update(name, where, set, inc)


async def delete(name, where):
    return await backend().delete(name, where)


def now():
    return int(time.time())
