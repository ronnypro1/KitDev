# kitdev/core/store.py

"""Capa de almacenamiento de KitDev: SQLite (por defecto), MongoDB o PostgreSQL.

Sin `DATABASE_URL` en el .env se usa SQLite en data/kitdev.sqlite3, con las mismas tablas de siempre.
Con `DATABASE_URL=mongodb://...` o `mongodb+srv://...` (MongoDB local o Atlas) los datos van a MongoDB.
Con `DATABASE_URL=postgresql://...` (o `postgres://...`: PostgreSQL local, Supabase, Neon...) van a PostgreSQL.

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
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
import ipaddress
import logging
import os
import re
import socket
import sqlite3
import ssl
import threading
import time
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from kitdev.config import DATABASE_NAME, DATABASE_URL
from kitdev.core.private_storage import prepare_parent, private_file, protect_sqlite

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
            "mention_map",
            ("chat_id", "message_id"),
            ("chat_id", "message_id", "target_chat", "target_msg", "thread_id", "created_at"),
            [
                "CREATE TABLE IF NOT EXISTS mention_map (chat_id INTEGER NOT NULL, message_id INTEGER NOT NULL, "
                "target_chat INTEGER NOT NULL, target_msg INTEGER NOT NULL, thread_id INTEGER NOT NULL DEFAULT 0, "
                "created_at INTEGER NOT NULL, PRIMARY KEY (chat_id, message_id))"
            ],
            {"thread_id": 0},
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


def sqlite_state_path(path):
    """Archivo de ajustes de una base SQLite: data/state.json junto a data/kitdev.sqlite3 y, para cualquier otro
    archivo (una copia, por ejemplo), `<nombre>.state.json`, para que dos bases en una carpeta no compartan ajustes."""
    path = Path(path)
    return path.with_name("state.json") if path.name == DB_FILE.name else path.with_name(path.stem + ".state.json")


def _sqlite_serial(fn):
    @wraps(fn)
    def run(self, *args, **kwargs):
        with self._lock:
            try:
                return fn(self, *args, **kwargs)
            except Exception:
                if self.conn is not None and self.conn.in_transaction:
                    self.conn.rollback()
                raise
    return run


class SqliteBackend:
    name = "sqlite"
    label = "SQLite"
    remote = False

    def version(self):
        return sqlite3.sqlite_version

    def __init__(self, path=None):
        self.path = Path(path) if path else DB_FILE
        self.conn = None
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="kitdev-sqlite")

    async def _submit(self, fn, *args):
        return await asyncio.get_running_loop().run_in_executor(self._executor, fn, *args)

    @_sqlite_serial
    def init_sync(self):
        if self.conn is not None:
            return
        protect_sqlite(self.path, create=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        for table in TABLES.values():
            for statement in table.ddl:
                self.conn.execute(statement)
            if table.migrate:
                table.migrate(self.conn)
        for table, field in (("users", "blocked"), ("pmp", "status"), ("pm_map", "created_at"),
                             ("mention_map", "created_at"), ("whispers", "created_at")):
            self.conn.execute(f"CREATE INDEX IF NOT EXISTS {table}_{field} ON {table} ({field})")
        self.conn.execute("CREATE INDEX IF NOT EXISTS pmp_status_updated ON pmp (status, seen_at, updated_at)")
        self.conn.commit()
        protect_sqlite(self.path)

    async def init(self):
        await self._submit(self.init_sync)

    # --- para migrate (síncrono): SQLite como destino. Los ajustes viven en state.json, junto al archivo de la base.

    def state_path(self):
        return sqlite_state_path(self.path)

    @_sqlite_serial
    def counts(self):
        counts = {name: self.conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in TABLES}
        counts["_state"] = 1 if self.state_path().exists() else 0
        return counts

    @_sqlite_serial
    def read_tables(self, names=None):
        """{tabla: [filas]} de las tablas seleccionadas (o toda la base)."""
        out = {}
        for name in (TABLES if names is None else names):
            _table(name)
            cursor = self.conn.execute(f"SELECT * FROM {name}")
            names = [c[0] for c in cursor.description]
            out[name] = [dict(zip(names, row)) for row in cursor.fetchall()]
        return out

    @_sqlite_serial
    def read_state(self):
        private_file(self.state_path())
        try:
            return self.state_path().read_text()
        except OSError:
            return None

    @_sqlite_serial
    def import_rows(self, name, rows):
        table = _table(name)
        groups = {}
        for row in rows:
            _check(table, *row)
            groups.setdefault(tuple(row), []).append(row)
        for keys, group in groups.items():
            self.conn.executemany(
                f"INSERT OR REPLACE INTO {name} ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})",
                [[row[k] for k in keys] for row in group],
            )
        self.conn.commit()

    @_sqlite_serial
    def import_state(self, payload):
        path = self.state_path()
        prepare_parent(path)
        private_file(path)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, prefix=path.name + ".", delete=False) as handle:
                tmp = Path(handle.name)
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, path)
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)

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
        return await self._submit(self._find, name, where, order, limit, offset, fields)

    @_sqlite_serial
    def _find(self, name, where=None, order=None, limit=None, offset=0, fields=None):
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
        return await self._submit(self._count, name, where)

    @_sqlite_serial
    def _count(self, name, where=None):
        table = _table(name)
        clause, args = self._where(table, where)
        return self.conn.execute(f"SELECT COUNT(*) FROM {name}{clause}", args).fetchone()[0]

    async def put(self, name, doc):
        return await self._submit(self._put, name, doc)

    @_sqlite_serial
    def _put(self, name, doc):
        table = _table(name)
        _check(table, *doc)
        keys = list(doc)
        self.conn.execute(
            f"INSERT OR REPLACE INTO {name} ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})",
            [doc[k] for k in keys],
        )
        self.conn.commit()

    async def insert(self, name, doc, ignore=False):
        return await self._submit(self._insert, name, doc, ignore)

    @_sqlite_serial
    def _insert(self, name, doc, ignore=False):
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
        return await self._submit(self._upsert, name, doc, update)

    @_sqlite_serial
    def _upsert(self, name, doc, update=None):
        table = _table(name)
        _check(table, *doc)
        keys = list(doc)
        fields = [k for k in (update if update is not None else keys) if k not in table.pk]
        _check(table, *fields)
        action = "DO UPDATE SET " + ", ".join(f"{f} = excluded.{f}" for f in fields) if fields else "DO NOTHING"
        self.conn.execute(
            f"INSERT INTO {name} ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))}) "
            f"ON CONFLICT({', '.join(table.pk)}) {action}",
            [doc[k] for k in keys],
        )
        self.conn.commit()

    async def update(self, name, where, set=None, inc=None):
        return await self._submit(self._update, name, where, set, inc)

    @_sqlite_serial
    def _update(self, name, where, set=None, inc=None):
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
        return await self._submit(self._delete, name, where)

    @_sqlite_serial
    def _delete(self, name, where):
        table = _table(name)
        clause, args = self._where(table, where)
        cursor = self.conn.execute(f"DELETE FROM {name}{clause}", args)
        self.conn.commit()
        return cursor.rowcount

    def close(self):
        self._executor.shutdown(wait=True, cancel_futures=True)
        with self._lock:
            if self.conn is not None:
                self.conn.close()
                self.conn = None


# ---------- Remote async execution ----------


class DatabaseOperationError(RuntimeError):
    """A driver or queue error with no query parameters, row contents or credentials."""


class _RemoteExecutor:
    """Bound worker submissions and waiting callers, without blocking Telegram.

    A cancelled caller does not free its slot until the synchronous operation
    really finishes. Otherwise cancelling requests could flood the worker queue.
    Synchronous bootstrap/migration APIs remain independent of this async queue.
    """

    def __init__(self, workers, name, *, max_waiting=64, queue_timeout=15):
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix=name)
        self._slots = asyncio.Semaphore(workers)
        self._waiting = 0
        self._max_waiting = max_waiting
        self._queue_timeout = queue_timeout
        self._closed = False

    async def submit(self, fn, *args):
        if self._closed:
            raise DatabaseOperationError("Conexión de base de datos cerrada.")
        if self._waiting >= self._max_waiting and self._slots.locked():
            raise DatabaseOperationError("Cola de base de datos ocupada.")
        self._waiting += 1
        try:
            # Explicitly own the acquire task so cancellation/timeout cannot
            # leak a permit, including Python 3.10's wait_for cancellation race.
            if not self._slots.locked():
                await self._slots.acquire()
            else:
                acquire = asyncio.create_task(self._slots.acquire())
                try:
                    done, _ = await asyncio.wait({acquire}, timeout=self._queue_timeout)
                    if not done:
                        raise asyncio.TimeoutError
                    acquire.result()
                except BaseException:
                    acquire.cancel()
                    # Semaphore.acquire restores a reserved permit if cancelled.
                    if acquire.done() and not acquire.cancelled() and acquire.exception() is None:
                        self._slots.release()
                    raise
        except asyncio.TimeoutError:
            raise DatabaseOperationError("Tiempo de espera de la cola de base de datos agotado.") from None
        finally:
            self._waiting -= 1
        try:
            if self._closed:
                raise DatabaseOperationError("Conexión de base de datos cerrada.")
            future = asyncio.get_running_loop().run_in_executor(self._executor, fn, *args)
        except BaseException:
            self._slots.release()
            raise

        def finished(done):
            self._slots.release()
            if not done.cancelled():
                done.exception()  # also consume failures after caller cancellation

        future.add_done_callback(finished)
        return await asyncio.shield(future)

    def close(self):
        self._closed = True
        self._executor.shutdown(wait=True, cancel_futures=True)


# ---------- MongoDB ----------


DNS_FALLBACK = ("1.1.1.1", "8.8.8.8")


def fix_srv_dns(resolv="/etc/resolv.conf", fallback=DNS_FALLBACK):
    """Deja a dnspython resolver nombres cuando el sistema no tiene /etc/resolv.conf (Android, Termux).

    Una URI mongodb+srv:// (la de Atlas) se resuelve con dnspython, que lee ese archivo; sin él, pymongo falla con
    «cannot open /etc/resolv.conf». Si falta, se usa el resolv.conf de Termux ($PREFIX/etc) y, si tampoco está,
    DNS públicos. No cambia nada si el archivo existe. Devuelve cómo quedó: None, «termux» o «publico».
    """
    if os.path.exists(resolv):
        return None
    try:
        import dns.resolver
    except ImportError:
        return None
    prefix = os.environ.get("PREFIX")
    termux = Path(prefix) / "etc" / "resolv.conf" if prefix else None
    resolver, how = None, "publico"
    if termux is not None and termux.exists():
        try:
            resolver, how = dns.resolver.Resolver(filename=str(termux)), "termux"
        except Exception:
            resolver = None
    if resolver is None or not resolver.nameservers:
        resolver, how = dns.resolver.Resolver(configure=False), "publico"
        resolver.nameservers = list(fallback)
    dns.resolver.default_resolver = resolver
    log.info("Sin /etc/resolv.conf: DNS para mongodb+srv:// con %s", "el de Termux" if how == "termux" else "servidores públicos")
    return how


def _probe_port(address, timeout=4):
    """¿Se puede abrir una conexión TCP a (host, puerto)? «ok», «dns» (no resuelve), «timeout» o «closed»."""
    try:
        with socket.create_connection(address, timeout=timeout):
            return "ok"
    except socket.gaierror:
        return "dns"
    except (socket.timeout, TimeoutError):
        return "timeout"
    except OSError:
        return "closed"


def _probe_tls(address, timeout=5):
    """Con el puerto ya abierto: ¿contesta el servidor al saludo TLS? «ok», «timeout» (no contesta) o «reset» (lo corta).

    No verifica el certificado: solo mira si Atlas habla con esta máquina. Atlas deja sin respuesta (o corta) el saludo
    a las IP que no están en su lista de acceso. Esta sonda no transporta credenciales ni datos.
    """
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection(address, timeout=timeout) as raw:
            raw.settimeout(timeout)
            with context.wrap_socket(raw, server_hostname=address[0]):
                return "ok"
    except (socket.timeout, TimeoutError):
        return "timeout"
    except OSError:  # incluye ssl.SSLError (alertas, cortes en mitad del saludo) y conexiones reiniciadas
        return "reset"


def mongo_diagnosis(error, addresses=(), timeout=4):
    """La causa más probable de que MongoDB no conteste, mirando desde esta máquina (o None si no se puede saber).

    Una URI mongodb+srv:// ya resolvió el DNS cuando llegamos aquí: lo que falla es abrir el puerto de los nodos
    (la red lo bloquea) o que Atlas, tras abrirlo, no deje entrar (tu IP no está permitida, el cluster está pausado).
    """
    text = str(error)
    if "Authentication failed" in text or "bad auth" in text:
        return (
            "Usuario o clave incorrectos. Revisa los de la URI; si la clave tiene @ / : # ? escríbelos "
            "codificados (%40 %2F %3A %23 %3F)."
        )
    addresses = [a for a in addresses if isinstance(a, tuple) and len(a) == 2][:3]
    if not addresses:
        return None
    from concurrent.futures import ThreadPoolExecutor

    def probe(address):
        port = _probe_port(address, timeout)
        return port, (_probe_tls(address, timeout + 1) if port == "ok" else None)

    with ThreadPoolExecutor(max_workers=len(addresses)) as pool:
        results = list(pool.map(probe, addresses))
    ports = [r[0] for r in results]
    handshakes = [r[1] for r in results if r[1]]
    if all(r == "dns" for r in ports):
        return "No se pueden resolver los nombres de los servidores: revisa tu internet y tu DNS."
    if "ok" in handshakes:
        return (
            "Esta red sí llega a los servidores de MongoDB y el saludo seguro (TLS) funciona, así que no parece la lista de "
            "IPs. Revisa que el cluster no esté pausado en Atlas (se reanuda con un clic), que la fecha y la hora de este "
            "equipo sean correctas y que el usuario y la clave de la URI sean los de un usuario de la base de datos."
        )
    if handshakes:
        return (
            "El puerto de los servidores abre, pero Atlas no contesta al saludo seguro (TLS), o lo corta: es el síntoma "
            "típico de que tu IP no está permitida en Atlas → Network Access. Añade solo la IP de salida autorizada "
            "y espera a que la entrada pase a Active. Si cambia, usa una salida estable autorizada. Si ya está, mira si el cluster está pausado y "
            "que la fecha y la hora de este equipo sean correctas."
        )
    return (
        "Esta red no llega a los servidores de MongoDB por el puerto 27017. Algunas redes lo bloquean (datos móviles de "
        "ciertos operadores, wifis públicas, universidades, algunos hostings): prueba con otra red, con una VPN o "
        "desde otro servidor."
    )


def _local_host(host):
    if host.lower() == "localhost" or host.startswith("/"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def mongo_tls_options(url):
    """Default to verified TLS off-device. Honor explicit legacy settings with a warning."""
    parts = urlsplit(url)
    options = {key.lower(): value[-1].lower() for key, value in parse_qs(parts.query).items()}
    hosts = []
    for entry in parts.netloc.rsplit("@", 1)[-1].split(","):
        if entry.startswith("["):
            host = entry[1:].split("]", 1)[0]
        else:
            host = unquote(entry.split(":", 1)[0])
        hosts.append(host)
    local = not url.lower().startswith("mongodb+srv://") and bool(hosts) and all(_local_host(host) for host in hosts)
    requested = options.get("tls", options.get("ssl"))
    insecure = any(options.get(key) == "true" for key in
                   ("tlsinsecure", "tlsallowinvalidcertificates", "tlsallowinvalidhostnames"))
    if insecure or (not local and requested == "false"):
        log.warning("MongoDB: la URI permite una conexión sin protección TLS completa. Usa TLS con certificado válido.")
    return {"tls": True} if not local and requested is None else {}


def _make_client(url):
    try:
        from pymongo import MongoClient
    except ImportError:
        raise SystemExit(
            'DATABASE_URL apunta a MongoDB pero falta pymongo. Instálalo con: pip install pymongo'
        ) from None
    if url.lower().startswith("mongodb+srv://"):
        fix_srv_dns()
    return MongoClient(url, **_mongo_client_options(url))


def _mongo_client_options(url):
    # Respect explicit URI tuning, including options written in lowercase.
    explicit = {key.lower() for key in parse_qs(urlsplit(url).query.replace(";", "&"), keep_blank_values=True)}
    defaults = {
        "serverSelectionTimeoutMS": 10000,
        "connectTimeoutMS": 10000,
        "socketTimeoutMS": 60000,
        "waitQueueTimeoutMS": 15000,
        "maxPoolSize": 8,
        "minPoolSize": 0,
        "appname": "KitDev",
    }
    # An explicitly configured minimum may exceed our default maximum.
    if "minpoolsize" in explicit and "maxpoolsize" not in explicit:
        defaults.pop("maxPoolSize")
    return {**{key: value for key, value in defaults.items() if key.lower() not in explicit},
            **mongo_tls_options(url)}


class MongoBackend:
    """MongoDB con pymongo (síncrono) ejecutado en hilos: las consultas no bloquean el bucle de Telegram."""

    name = "mongo"
    remote = True

    def __init__(self, url, database=None, client=None):
        self.url = url
        self.client = client or _make_client(url)
        self.db = self.client[database or self._database_name(url)]
        self._indexed = False
        self._executor = _RemoteExecutor(4, "kitdev-mongo")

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

    def version(self):
        return self.client.server_info().get("version")

    def ensure_indexes(self):
        if self._indexed:
            return
        self.db["warns"].create_index([("chat_id", 1), ("user_id", 1)])
        self.db["users"].create_index([("blocked", 1), ("user_id", 1)])
        self.db["pmp"].create_index([("status", 1)])
        self.db["pmp"].create_index([("status", 1), ("seen_at", 1), ("updated_at", 1)])
        self.db["pm_map"].create_index([("created_at", 1)])
        self.db["mention_map"].create_index([("created_at", 1)])
        self.db["whispers"].create_index([("created_at", 1)])
        # Index the fields actually used by _filter, without changing legacy _id semantics.
        for table in TABLES.values():
            if table.pk:
                self.db[table.name].create_index([(field, 1) for field in table.pk])
        self._indexed = True

    async def init(self):
        await self._executor.submit(self.ping)
        await self._executor.submit(self.ensure_indexes)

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
        projection = {field: 1 for field in fields} if fields else None
        if projection is not None:
            projection["_id"] = 0
        # PyMongo interprets limit(0) as unlimited, unlike SQL.
        query = self._filter(table, where)
        if order:
            _check(table, *(f for f, _ in order))
        if limit == 0:
            return []
        cursor = self.db[name].find(query, projection)
        if order:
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
        _check(table, *fields)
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
        return await self._executor.submit(self._find, name, where, order, limit, offset, fields)

    async def count(self, name, where=None):
        return await self._executor.submit(self._count, name, where)

    async def put(self, name, doc):
        await self._executor.submit(self._put, name, doc)

    async def insert(self, name, doc, ignore=False):
        return await self._executor.submit(self._insert, name, doc, ignore)

    async def upsert(self, name, doc, update=None):
        await self._executor.submit(self._upsert, name, doc, update)

    async def update(self, name, where, set=None, inc=None):
        return await self._executor.submit(self._update, name, where, set, inc)

    async def delete(self, name, where):
        return await self._executor.submit(self._delete, name, where)

    # --- para migrate (síncrono)

    label = "MongoDB"

    def counts(self):
        counts = {name: self.db[name].count_documents({}) for name in TABLES}
        counts["_state"] = self.db["_state"].count_documents({})
        return counts

    def import_rows(self, name, rows):
        table = _table(name)
        for row in rows:
            self._put(name, row)
        if table.autoinc and rows:
            top = max(r[table.pk[0]] for r in rows)
            current = (self.db["_counters"].find_one({"_id": name}) or {}).get("seq", 0)
            self.db["_counters"].update_one({"_id": name}, {"$set": {"seq": max(top, current)}}, upsert=True)

    def import_state(self, payload):
        self.db["_state"].replace_one({"_id": "state"}, {"_id": "state", "json": payload}, upsert=True)

    def read_tables(self):
        """{tabla: [filas]} de toda la base (los datos de la base, no los ajustes)."""
        return {name: self._find(name, None, None, None, 0, None) for name in TABLES}

    def read_state(self):
        doc = self.db["_state"].find_one({"_id": "state"})
        return doc["json"] if doc else None

    def replace_all(self, tables, state=None):
        """Deja la base con exactamente estas tablas (y estos ajustes). MongoDB no garantiza una transacción
        entera: antes de vaciar nada se valida todo, y quien llama guarda una copia previa por si algo falla.
        Las tablas que no vengan en `tables` no se tocan."""
        for name, rows in tables.items():
            table = _table(name)
            for row in rows:
                _check(table, *row)
        for name, rows in tables.items():
            self.db[name].delete_many({})
            self.import_rows(name, rows)
        if state is not None:
            self.import_state(state)

    def state_collection(self):
        return self.db["_state"]

    def close(self):
        self._executor.close()
        self.client.close()


# ---------- PostgreSQL ----------

# Las mismas tablas y columnas que en SQLite, con enteros de 64 bits (los IDs de Telegram no caben en 32).
# Los indicadores (blocked, is_bot...) siguen siendo enteros 0/1, igual que en SQLite.
# Si algún día se añade una columna a TABLES, añade aquí también su ALTER TABLE ... ADD COLUMN IF NOT EXISTS.
PG_DDL = {
    "users": [
        'CREATE TABLE IF NOT EXISTS "users" (user_id BIGINT PRIMARY KEY, first_name TEXT, username TEXT, '
        "joined_at BIGINT NOT NULL, blocked INTEGER NOT NULL DEFAULT 0, banned INTEGER NOT NULL DEFAULT 0)",
        'CREATE INDEX IF NOT EXISTS users_blocked ON "users" (blocked, user_id)',
    ],
    "pm_map": [
        'CREATE TABLE IF NOT EXISTS "pm_map" (chat_id BIGINT NOT NULL, message_id BIGINT NOT NULL, '
        "user_id BIGINT NOT NULL, created_at BIGINT NOT NULL, PRIMARY KEY (chat_id, message_id))",
        'CREATE INDEX IF NOT EXISTS pm_map_created ON "pm_map" (created_at)',
    ],
    "mention_map": [
        'CREATE TABLE IF NOT EXISTS "mention_map" (chat_id BIGINT NOT NULL, message_id BIGINT NOT NULL, '
        "target_chat BIGINT NOT NULL, target_msg BIGINT NOT NULL, thread_id BIGINT NOT NULL DEFAULT 0, "
        "created_at BIGINT NOT NULL, PRIMARY KEY (chat_id, message_id))",
        'CREATE INDEX IF NOT EXISTS mention_map_created ON "mention_map" (created_at)',
    ],
    "warns": [
        'CREATE TABLE IF NOT EXISTS "warns" (id BIGSERIAL PRIMARY KEY, chat_id BIGINT NOT NULL, '
        "user_id BIGINT NOT NULL, reason TEXT NOT NULL DEFAULT '', created_at BIGINT NOT NULL)",
        'CREATE INDEX IF NOT EXISTS warns_user ON "warns" (chat_id, user_id)',
    ],
    "whispers": [
        'CREATE TABLE IF NOT EXISTS "whispers" (token TEXT PRIMARY KEY, target TEXT NOT NULL, "text" TEXT NOT NULL, '
        "created_at BIGINT NOT NULL, read_at BIGINT)",
        'CREATE INDEX IF NOT EXISTS whispers_created ON "whispers" (created_at)',
    ],
    "snips": [
        'CREATE TABLE IF NOT EXISTS "snips" (name TEXT PRIMARY KEY, kind TEXT NOT NULL, "text" TEXT NOT NULL DEFAULT \'\', '
        "file_id TEXT, created_at BIGINT NOT NULL, items TEXT)"
    ],
    "afk": [
        'CREATE TABLE IF NOT EXISTS "afk" (id INTEGER PRIMARY KEY CHECK (id = 1), since BIGINT NOT NULL, '
        "reason TEXT NOT NULL DEFAULT '', kind TEXT, file_id TEXT, replies INTEGER NOT NULL DEFAULT 0)"
    ],
    "gbans": [
        'CREATE TABLE IF NOT EXISTS "gbans" (user_id BIGINT PRIMARY KEY, name TEXT NOT NULL DEFAULT \'\', '
        "reason TEXT NOT NULL DEFAULT '', created_at BIGINT NOT NULL)"
    ],
    "pmp": [
        'CREATE TABLE IF NOT EXISTS "pmp" (user_id BIGINT PRIMARY KEY, status TEXT NOT NULL DEFAULT \'pending\', '
        "warns INTEGER NOT NULL DEFAULT 0, updated_at BIGINT NOT NULL, manual INTEGER NOT NULL DEFAULT 0, "
        "name TEXT, username TEXT, seen_at BIGINT)",
        'CREATE INDEX IF NOT EXISTS pmp_status ON "pmp" (status)',
        'CREATE INDEX IF NOT EXISTS pmp_status_updated ON "pmp" (status, seen_at, updated_at)',
    ],
    "contacts": [
        'CREATE TABLE IF NOT EXISTS "contacts" (user_id BIGINT PRIMARY KEY, first_name TEXT, last_name TEXT, '
        "username TEXT, language_code TEXT, phone_number TEXT, is_bot INTEGER NOT NULL DEFAULT 0, "
        "is_premium INTEGER NOT NULL DEFAULT 0, dc_id INTEGER, bio TEXT, birthday TEXT, "
        "data TEXT NOT NULL DEFAULT '{}', first_seen BIGINT NOT NULL, updated_at BIGINT NOT NULL, "
        "full_at BIGINT, full_try BIGINT, pm_count INTEGER NOT NULL DEFAULT 0, pm_first BIGINT, "
        "pm_last BIGINT, start_count INTEGER NOT NULL DEFAULT 0, start_first BIGINT, start_last BIGINT)"
    ],
    "sudo": [
        'CREATE TABLE IF NOT EXISTS "sudo" (user_id BIGINT PRIMARY KEY, level TEXT NOT NULL, '
        "name TEXT, username TEXT, added_at BIGINT NOT NULL)"
    ],
}
PG_STATE_DDL = 'CREATE TABLE IF NOT EXISTS "_state" (id TEXT PRIMARY KEY, json TEXT NOT NULL)'

assert set(PG_DDL) == set(TABLES), "PG_DDL debe cubrir las mismas tablas que TABLES"


def is_postgres_url(url):
    return bool(url) and url.lower().startswith(("postgresql://", "postgres://"))


def _q(identifier):
    return f'"{identifier}"'


def parse_postgres_url(url):
    """Una URI de PostgreSQL → los parámetros de conexión de pg8000.

    Admite postgresql:// y postgres://, el usuario y la clave con %-codificación, el puerto, ?sslmode=
    (disable, allow, prefer, require, verify-ca, verify-full), ?sslrootcert= y el socket de Unix de libpq
    (?host=/ruta). Otros parámetros de la URI (channel_binding, options...) se ignoran.
    """
    parts = urlsplit(url)
    query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
    try:
        port = parts.port or int(query.get("port") or 5432)
    except ValueError:
        raise ValueError("el puerto de DATABASE_URL no es un número") from None
    user = unquote(parts.username) if parts.username else query.get("user") or "postgres"
    params = {
        "user": user,
        "password": unquote(parts.password) if parts.password else query.get("password") or None,
        "database": unquote(parts.path.lstrip("/")) or query.get("dbname") or user,
    }
    host = parts.hostname or query.get("host") or "localhost"
    if host.startswith("/"):
        params["unix_sock"] = f"{host.rstrip('/')}/.s.PGSQL.{port}"
    else:
        params["host"] = host
        params["port"] = port
    local = _local_host(host)
    mode = (query.get("sslmode") or ("prefer" if local else "verify-full")).lower()
    if not local and mode != "verify-full":
        log.warning("PostgreSQL: sslmode no verifica completamente la identidad del servidor. Se recomienda verify-full.")
    if mode == "disable":
        params["ssl_context"] = False
    elif mode in ("allow", "prefer"):
        params["ssl_context"] = None  # SSL si el servidor lo ofrece; si no, sin cifrar
    elif mode == "require":
        params["ssl_context"] = True  # SSL obligatorio, sin verificar el certificado (como libpq)
    elif mode in ("verify-ca", "verify-full"):
        context = ssl.create_default_context(cafile=query.get("sslrootcert"))
        context.check_hostname = mode == "verify-full"
        params["ssl_context"] = context
    else:
        raise ValueError(f"sslmode desconocido: {mode}")
    return params


def _connect_pg8000(**params):
    try:
        import pg8000.dbapi
    except ImportError:
        raise SystemExit(
            "DATABASE_URL apunta a PostgreSQL pero falta pg8000. Instálalo con: pip install pg8000"
        ) from None
    return pg8000.dbapi.connect(application_name="KitDev", timeout=30, **params)


def _plain(value):
    """Los indicadores True/False se guardan como 0/1 (las columnas son enteros, como en SQLite)."""
    return int(value) if isinstance(value, bool) else value


class _PgStateCollection:
    """Lo mínimo de una colección de MongoDB que usa state._Remote, sobre la tabla _state."""

    def __init__(self, backend):
        self.backend = backend

    def find_one(self, query):
        payload = self.backend.state_get(query["_id"])
        return None if payload is None else {"_id": query["_id"], "json": payload}

    def replace_one(self, query, doc, upsert=False):
        self.backend.state_put(doc["_id"], doc["json"])


class PostgresBackend:
    """PostgreSQL con pg8000 (Python puro, sin compilar nada: funciona también en Termux).

    Una sola conexión protegida por un cerrojo, usada desde hilos (como MongoBackend): las consultas no bloquean
    el bucle de Telegram. Solo usa sentencias sin nombre, así que sirve con los pooler de Supabase y Neon, también
    en modo transacción. Si la conexión cae, se reconecta sin repetir escrituras cuyo resultado es incierto.
    """

    name = "postgres"
    label = "PostgreSQL"
    remote = True
    IDLE_PING = 20  # segundos sin usar la conexión antes de comprobarla

    def __init__(self, url, connect=None):
        self.url = url
        self.params = parse_postgres_url(url)
        self.database = self.params["database"]
        self._connect = connect or _connect_pg8000
        self.conn = None
        self.lock = threading.RLock()
        self.last_used = 0.0
        self._executor = _RemoteExecutor(1, "kitdev-postgres")

    # --- conexión

    def _open(self):
        self.conn = self._connect(**self.params)

    def _drop(self):
        conn, self.conn = self.conn, None
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    @staticmethod
    def _is_connection_error(error):
        if isinstance(error, (OSError, EOFError)):
            return True
        if type(error).__name__ == "InterfaceError":
            return True
        info = error.args[0] if getattr(error, "args", None) else None
        code = str(info.get("C", "")) if isinstance(info, dict) else ""
        return code.startswith("08") or code in ("57P01", "57P02", "57P03")

    def _do(self, work, *, read_only=False):
        """Reconecta una vez antes de ejecutar, o al fallar una lectura.

        Nunca repite una escritura tras empezar work: un fallo de red durante
        commit puede significar que el servidor ya aplicó la transacción.
        """
        with self.lock:
            for attempt in (1, 2):
                started = False
                try:
                    if self.conn is None:
                        self._open()
                    elif time.monotonic() - self.last_used > self.IDLE_PING:
                        probe = self.conn.cursor()
                        try:
                            probe.execute("SELECT 1")
                            probe.fetchall()
                            self.conn.commit()
                        finally:
                            try:
                                probe.close()
                            except Exception:
                                pass
                    cursor = self.conn.cursor()
                    try:
                        started = True
                        result = work(cursor)
                        self.conn.commit()
                    finally:
                        try:
                            cursor.close()
                        except Exception:
                            pass
                    self.last_used = time.monotonic()
                    return result
                except Exception as e:
                    disconnected = self._is_connection_error(e)
                    if disconnected:
                        self._drop()
                    else:
                        try:
                            if self.conn is not None:
                                self.conn.rollback()
                        except Exception:
                            self._drop()
                    if disconnected and attempt == 1 and (not started or read_only):
                        continue
                    raise

    def ping(self):
        self._do(lambda cur: cur.execute("SELECT 1"), read_only=True)

    def version(self):
        def work(cur):
            cur.execute("SHOW server_version")
            return cur.fetchone()[0]

        return str(self._do(work, read_only=True)).split()[0]  # «17.5 (Debian ...)» → «17.5»

    def init_sync(self):
        """Crea las tablas que falten y activa la seguridad por filas en todas (ver rls)."""

        def create(cur):
            for statements in PG_DDL.values():
                for statement in statements:
                    cur.execute(statement)
            cur.execute(PG_STATE_DDL)

        self._do(create)
        self._lock_down()

    def _lock_down(self):
        """Activa RLS (sin políticas) en cada tabla.

        En Supabase las tablas del esquema public se exponen por su API REST con la clave anon; con RLS activo y
        sin políticas esa API no ve nada, y la conexión de KitDev (la dueña de las tablas) sigue leyendo y
        escribiendo con normalidad. En otros servidores no cambia nada. Si falla, solo se avisa.
        """
        names = [*TABLES, "_state"]

        def pending(cur):
            cur.execute(
                "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                f"WHERE n.nspname = current_schema() AND c.relkind = 'r' AND NOT c.relrowsecurity "
                f"AND c.relname IN ({','.join(['%s'] * len(names))})",
                names,
            )
            return [row[0] for row in cur.fetchall()]

        try:
            for name in self._do(pending, read_only=True):
                self._do(lambda cur, n=name: cur.execute(f"ALTER TABLE {_q(n)} ENABLE ROW LEVEL SECURITY"))
            def policies(cur):
                cur.execute(
                    "SELECT COUNT(*) FROM pg_policies WHERE schemaname = current_schema() "
                    f"AND tablename IN ({','.join(['%s'] * len(names))})", names,
                )
                return cur.fetchone()[0]
            if self._do(policies, read_only=True):
                log.warning("PostgreSQL: hay políticas RLS preexistentes en tablas de KitDev; revisa que no concedan acceso público.")
        except Exception as e:
            log.warning("No pude activar la seguridad por filas (RLS) en las tablas de PostgreSQL (%s). Revisa los permisos del rol.", type(e).__name__)

    async def init(self):
        await self._executor.submit(self.ping)

    # --- ajustes (state.json en la base)

    def state_get(self, key):
        def work(cur):
            cur.execute('SELECT json FROM "_state" WHERE id = %s', [key])
            row = cur.fetchone()
            return None if row is None else row[0]

        return self._do(work, read_only=True)

    def state_put(self, key, payload):
        self._do(
            lambda cur: cur.execute(
                'INSERT INTO "_state" (id, json) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET json = EXCLUDED.json',
                [key, payload],
            )
        )

    def state_collection(self):
        return _PgStateCollection(self)

    # --- traducción de filtros

    @staticmethod
    def _where(table, where):
        parts, args = [], []
        for field, cond in (where or {}).items():
            _check(table, field)
            if cond is None:
                parts.append(f"{_q(field)} IS NULL")
            elif isinstance(cond, tuple):
                op, value = cond
                if op == "in":
                    if not value:
                        parts.append("FALSE")
                    else:
                        parts.append(f"{_q(field)} IN ({','.join(['%s'] * len(value))})")
                        args.extend(_plain(v) for v in value)
                elif op in OPS:
                    parts.append(f"{_q(field)} {'<>' if op == '!=' else op} %s")
                    args.append(_plain(value))
                else:
                    raise ValueError(f"operador desconocido: {op}")
            else:
                parts.append(f"{_q(field)} = %s")
                args.append(_plain(cond))
        return (" WHERE " + " AND ".join(parts)) if parts else "", args

    # --- operaciones (síncronas; se llaman con to_thread)

    def _find(self, name, where, order, limit, offset, fields):
        table = _table(name)
        _check(table, *(fields or ()))
        cols = list(fields or table.columns)
        clause, args = self._where(table, where)
        sql = f"SELECT {', '.join(_q(c) for c in cols)} FROM {_q(name)}{clause}"
        if order:
            _check(table, *(f for f, _ in order))
            # Los nulos van los primeros al subir y los últimos al bajar, como en SQLite y MongoDB
            sql += " ORDER BY " + ", ".join(
                f"{_q(f)} DESC NULLS LAST" if d == "desc" else f"{_q(f)} ASC NULLS FIRST" for f, d in order
            )
        if limit is not None:
            sql += " LIMIT %s"
            args.append(limit)
        if offset:
            sql += " OFFSET %s"
            args.append(offset)

        def work(cur):
            cur.execute(sql, args)
            return cur.fetchall()

        return [dict(zip(cols, row)) for row in self._do(work, read_only=True)]

    def _count(self, name, where):
        table = _table(name)
        clause, args = self._where(table, where)

        def work(cur):
            cur.execute(f"SELECT COUNT(*) FROM {_q(name)}{clause}", args)
            return cur.fetchone()[0]

        return self._do(work, read_only=True)

    @staticmethod
    def _put_sql(table, keys, rows=1):
        values = "(" + ", ".join(["%s"] * len(keys)) + ")"
        replace = [c for c in table.columns if c not in table.pk]
        action = "DO UPDATE SET " + ", ".join(f"{_q(c)} = EXCLUDED.{_q(c)}" for c in replace) if replace else "DO NOTHING"
        return (
            f"INSERT INTO {_q(table.name)} ({', '.join(_q(k) for k in keys)}) VALUES {', '.join([values] * rows)} "
            f"ON CONFLICT ({', '.join(_q(k) for k in table.pk)}) {action}"
        )

    def _put(self, name, doc):
        table = _table(name)
        _check(table, *doc)
        keys = list(doc)
        # EXCLUDED trae los valores por omisión de lo que falte en doc: reemplaza la fila entera, como INSERT OR REPLACE
        sql = self._put_sql(table, keys)
        self._do(lambda cur: cur.execute(sql, [_plain(doc[k]) for k in keys]))

    def _insert(self, name, doc, ignore):
        table = _table(name)
        _check(table, *doc)
        keys = list(doc)
        sql = (
            f"INSERT INTO {_q(name)} ({', '.join(_q(k) for k in keys)}) VALUES ({', '.join(['%s'] * len(keys))})"
            + (" ON CONFLICT DO NOTHING" if ignore else "")
            + (f" RETURNING {_q(table.pk[0])}" if table.autoinc else "")
        )

        def work(cur):
            cur.execute(sql, [_plain(doc[k]) for k in keys])
            if table.autoinc:
                row = cur.fetchone()
                return row[0] if row else None
            return cur.rowcount == 1

        return self._do(work)

    def _upsert(self, name, doc, update):
        table = _table(name)
        _check(table, *doc)
        keys = list(doc)
        fields = [k for k in (update if update is not None else keys) if k not in table.pk]
        _check(table, *fields)
        action = "DO UPDATE SET " + ", ".join(f"{_q(f)} = EXCLUDED.{_q(f)}" for f in fields) if fields else "DO NOTHING"
        sql = (
            f"INSERT INTO {_q(name)} ({', '.join(_q(k) for k in keys)}) VALUES ({', '.join(['%s'] * len(keys))}) "
            f"ON CONFLICT ({', '.join(_q(k) for k in table.pk)}) {action}"
        )
        self._do(lambda cur: cur.execute(sql, [_plain(doc[k]) for k in keys]))

    def _update(self, name, where, set, inc):
        table = _table(name)
        sets, args = [], []
        for field, value in (set or {}).items():
            _check(table, field)
            sets.append(f"{_q(field)} = %s")
            args.append(_plain(value))
        for field, value in (inc or {}).items():
            _check(table, field)
            sets.append(f"{_q(field)} = COALESCE({_q(field)}, 0) + %s")
            args.append(value)
        if not sets:
            return 0
        clause, wargs = self._where(table, where)
        sql = f"UPDATE {_q(name)} SET {', '.join(sets)}{clause}"

        def work(cur):
            cur.execute(sql, args + wargs)
            return cur.rowcount

        return self._do(work)

    def _delete(self, name, where):
        table = _table(name)
        clause, args = self._where(table, where)

        def work(cur):
            cur.execute(f"DELETE FROM {_q(name)}{clause}", args)
            return cur.rowcount

        return self._do(work)

    async def find(self, name, where=None, order=None, limit=None, offset=0, fields=None):
        return await self._executor.submit(self._find, name, where, order, limit, offset, fields)

    async def count(self, name, where=None):
        return await self._executor.submit(self._count, name, where)

    async def put(self, name, doc):
        await self._executor.submit(self._put, name, doc)

    async def insert(self, name, doc, ignore=False):
        return await self._executor.submit(self._insert, name, doc, ignore)

    async def upsert(self, name, doc, update=None):
        await self._executor.submit(self._upsert, name, doc, update)

    async def update(self, name, where, set=None, inc=None):
        return await self._executor.submit(self._update, name, where, set, inc)

    async def delete(self, name, where):
        return await self._executor.submit(self._delete, name, where)

    # --- para migrate (síncrono)

    def counts(self):
        def work(cur):
            out = {}
            for name in [*TABLES, "_state"]:
                cur.execute("SELECT to_regclass(%s) IS NULL", [_q(name)])
                if cur.fetchone()[0]:  # la tabla aún no existe (base nueva)
                    out[name] = 0
                    continue
                cur.execute(f"SELECT COUNT(*) FROM {_q(name)}")
                out[name] = cur.fetchone()[0]
            return out

        return self._do(work, read_only=True)

    def _import_cur(self, cur, name, rows):
        """Escribe filas enteras (reemplazando las que ya existan) de varias en varias, que es mucho más rápido."""
        table = _table(name)
        groups = {}
        for row in rows:
            _check(table, *row)
            groups.setdefault(tuple(row), []).append(row)
        for keys, group in groups.items():
            size = max(1, min(200, 30000 // len(keys)))
            for i in range(0, len(group), size):
                chunk = group[i : i + size]
                cur.execute(
                    self._put_sql(table, keys, len(chunk)),
                    [_plain(row[k]) for row in chunk for k in keys],
                )
        if table.autoinc and rows:
            pk = table.pk[0]
            cur.execute(
                f"SELECT setval(pg_get_serial_sequence(%s, %s), (SELECT MAX({_q(pk)}) FROM {_q(name)}))",
                [_q(name), pk],
            )

    def import_rows(self, name, rows):
        self._do(lambda cur: self._import_cur(cur, name, rows))

    def replace_all(self, tables, state=None):
        """Deja la base con exactamente estas tablas (y estos ajustes), todo en una sola transacción:
        si algo falla no cambia nada. Las tablas que no vengan en `tables` no se tocan."""

        def work(cur):
            for name, rows in tables.items():
                _table(name)
                cur.execute(f"DELETE FROM {_q(name)}")
                self._import_cur(cur, name, rows)
            if state is not None:
                cur.execute(
                    'INSERT INTO "_state" (id, json) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET json = EXCLUDED.json',
                    ["state", state],
                )

        self._do(work)

    def import_state(self, payload):
        self.state_put("state", payload)

    def read_tables(self):
        """{tabla: [filas]} de toda la base. No crea nada: una tabla que aún no existe se lee como vacía."""
        have = self.counts()
        return {name: (self._find(name, None, None, None, 0, None) if have[name] else []) for name in TABLES}

    def read_state(self):
        return self.state_get("state") if self.counts()["_state"] else None

    def close(self):
        self._executor.close()
        with self.lock:
            self._drop()


# ---------- API que usan los módulos ----------

_backend = None
_info = None  # «PostgreSQL 17.5»; lo rellena refresh_info() al arrancar


def is_mongo_url(url):
    return bool(url) and url.lower().startswith(("mongodb://", "mongodb+srv://"))


def is_remote_url(url):
    return is_mongo_url(url) or is_postgres_url(url)


def open_remote(url):
    """Abre el backend remoto de una URI (MongoDB o PostgreSQL) y comprueba que responde. Para bootstrap y migrate."""
    if is_mongo_url(url):
        try:
            backend = MongoBackend(url)
        except SystemExit:
            raise
        except Exception as e:  # p. ej. el DNS de mongodb+srv:// no responde
            raise SystemExit(f"No pude conectar con MongoDB ({type(e).__name__}). Revisa la URI, DNS y acceso de red.") from None
    elif is_postgres_url(url):
        try:
            backend = PostgresBackend(url)
        except Exception:
            raise SystemExit("DATABASE_URL de PostgreSQL no es válida. Revisa host, puerto y opciones TLS.") from None
    else:
        raise SystemExit(
            "DATABASE_URL debe empezar por mongodb://, mongodb+srv://, postgresql:// o postgres:// "
            "(o dejarse vacía para usar SQLite)."
        )
    try:
        backend.ping()
    except SystemExit:
        raise
    except Exception as e:
        detail = f"No pude conectar con {backend.label} ({type(e).__name__}). Revisa credenciales, red y TLS."
        if backend.name == "mongo":
            try:
                servers = backend.client.topology_description.server_descriptions()
                hint = mongo_diagnosis(e, list(servers))
            except Exception:  # el diagnóstico es una ayuda: nunca debe tapar el error de verdad
                hint = None
            if hint:
                detail = f"No pude conectar con MongoDB: {hint}"
        try:
            backend.close()
        except Exception:
            pass
        raise SystemExit(detail) from None
    return backend


def bootstrap(url=None):
    """Elige y prepara el backend (síncrono; se llama al arrancar, antes de leer ajustes).

    Con una base remota (MongoDB o PostgreSQL) conecta y carga los ajustes (state.json) para tenerlos listos en memoria.
    """
    global _backend
    url = DATABASE_URL if url is None else url
    if _backend is not None:
        return _backend
    if url:
        backend = open_remote(url)
        try:
            if backend.name == "mongo":
                backend.ensure_indexes()
            else:
                backend.init_sync()
        except Exception as e:
            try:
                backend.close()
            except Exception:
                pass
            raise SystemExit(f"No pude preparar {backend.label} ({type(e).__name__}).") from None
        from kitdev.core import state

        try:
            state.use_remote(backend.state_collection())
        except Exception as e:
            try:
                backend.close()
            except Exception:
                pass
            raise SystemExit(f"No pude cargar los ajustes de {backend.label} ({type(e).__name__}).") from None
        _backend = backend
        log.info("Base de datos: %s", refresh_info())
    else:
        _backend = SqliteBackend()
        _backend.init_sync()
        log.info("Base de datos: %s", refresh_info())
    return _backend


def backend():
    return _backend if _backend is not None else bootstrap()


def is_remote():
    """¿Los datos están en un servidor (MongoDB o PostgreSQL)? No abre ni crea nada: sirve también antes de arrancar."""
    if _backend is not None:
        return _backend.remote
    return is_remote_url(DATABASE_URL)


def set_backend(new):
    """Solo para pruebas y herramientas: cambia el backend activo."""
    global _backend, _info
    _backend = new
    _info = None
    return new


def reset():
    """Solo para pruebas: cierra y olvida el backend."""
    global _backend, _info
    if _backend is not None:
        _backend.close()
    _backend = None
    _info = None


def refresh_info():
    """Pregunta al servidor su versión y la guarda («PostgreSQL 17.5»). Si no puede, queda solo el nombre.

    Es síncrono y puede tardar con una base remota: se llama al arrancar, nunca al contestar un comando.
    """
    global _info
    b = backend()
    try:
        version = b.version()
    except Exception as e:
        log.debug("No pude leer la versión de la base de datos (%s)", type(e).__name__)
        version = None
    if version:
        version = re.sub(r"-patch-[0-9a-f]+$", "", str(version))  # Atlas: «8.0.39-patch-a3d00565977» → «8.0.39»
    _info = f"{b.label} {version}" if version else b.label
    return _info


def db_label():
    """«SQLite 3.46.1», «MongoDB 8.0.12» o «PostgreSQL 17.5» (solo el nombre si no se conoce la versión)."""
    if _info is not None:
        return _info
    return _backend.label if _backend is not None else "SQLite"


async def _operation(method, *args):
    try:
        return await getattr(backend(), method)(*args)
    except Exception as exc:
        if type(exc).__module__.split(".")[0] in {"sqlite3", "pymongo", "pg8000", "bson"}:
            raise DatabaseOperationError(f"Operación de base de datos fallida ({type(exc).__name__}).") from None
        raise


async def init():
    await _operation("init")


async def find(name, where=None, order=None, limit=None, offset=0, fields=None):
    return await _operation("find", name, where, order, limit, offset, fields)


async def first(name, where=None, order=None, fields=None):
    rows = await _operation("find", name, where, order, 1, 0, fields)
    return rows[0] if rows else None


async def count(name, where=None):
    return await _operation("count", name, where)


async def put(name, doc):
    await _operation("put", name, doc)


async def insert(name, doc, ignore=False):
    return await _operation("insert", name, doc, ignore)


async def upsert(name, doc, update=None):
    await _operation("upsert", name, doc, update)


async def update(name, where, set=None, inc=None):
    return await _operation("update", name, where, set, inc)


async def delete(name, where):
    return await _operation("delete", name, where)


def now():
    return int(time.time())

