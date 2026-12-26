# kitdev/core/dbmigrate.py

"""Pasa tus datos a otra base (SQLite, MongoDB o PostgreSQL) desde Telegram, con `.migrate`.

El origen es siempre la base que usas ahora; el destino es `sqlite` (data/kitdev.sqlite3) o una URI. La copia, la
comprobación fila por fila y las protecciones son las de `kitdev/migrate.py` (la herramienta de consola). Cuando todo
queda bien se cambia `DATABASE_URL` en el `.env` (si hay uno que se pueda editar) y quien llama reinicia KitDev.
"""

import asyncio
import copy
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from dotenv import find_dotenv

from kitdev import config, migrate
from kitdev.core import state, store, updater
from kitdev.core.i18n import t

SQLITE_WORD = "sqlite"
_tasks = set()


class MigrateError(Exception):
    """`code` elige el texto (migrate.err_<code>) y `fmt` rellena sus huecos."""

    def __init__(self, code, **fmt):
        super().__init__(code)
        self.code = code
        self.fmt = fmt


class Plan:
    def __init__(self, spec, force, dest, tables, settings, found, env_editable):
        self.spec = spec  # «sqlite» o la URI (lleva la clave: no se muestra nunca)
        self.force = force
        self.dest = dest  # texto del destino sin la clave: «PostgreSQL 17.5, db.xxx.supabase.co»
        self.tables = tables
        self.settings = settings  # dict de ajustes o None
        self.found = found  # {tabla: filas} que ya hay en el destino
        self.env_editable = env_editable

    @property
    def rows(self):
        return sum(len(rows) for rows in self.tables.values())

    @property
    def n_settings(self):
        return len(self.settings or {})


def is_sqlite(spec):
    return spec.strip().lower() == SQLITE_WORD


def env_file():
    """Ruta del .env si existe y se puede editar; si no, None (Heroku, Docker y similares usan variables)."""
    path = find_dotenv()
    return path if path and os.path.isfile(path) and os.access(path, os.W_OK) else None


def where(spec):
    """Dónde está una URI, sin usuario ni clave: «host/base»."""
    try:
        parts = urlsplit(spec)
        host = parts.hostname or "localhost"
        db = unquote(parts.path.lstrip("/").split("/")[0]) if parts.path else ""
        return f"{host}/{db}" if db else host
    except ValueError:
        return "?"


def scrub(text, spec):
    """Quita de un mensaje de error la URI y su clave, por si el servidor las repite."""
    # Driver messages may contain row contents, credentials from query parameters,
    # or encoded credentials. Don't relay any raw diagnostics to Telegram.
    return "No se pudo completar la operación. Revisa la conexión, los permisos y el destino."


def current_label():
    return store.db_label()


def _same_as_current(spec):
    if is_sqlite(spec):
        return not store.is_remote()
    return store.is_remote() and spec.strip() == (config.DATABASE_URL or "").strip()


def _read_source_sync(backend):
    return backend.read_tables()


async def read_source():
    """(tablas, ajustes) de la base que usas ahora."""
    backend = store.backend()
    try:
        if backend.name == "sqlite":
            tables = backend.read_tables()  # la conexión de SQLite solo se usa desde el hilo principal
        else:
            tables = await asyncio.to_thread(_read_source_sync, backend)
    except Exception as e:
        raise MigrateError("read", error=type(e).__name__) from None
    return tables, copy.deepcopy(state.load())


def _open_dest_sync(spec, writing):
    """Abre el destino (en el hilo que lo use). Devuelve el backend ya preparado."""
    if is_sqlite(spec):
        backend = store.SqliteBackend(migrate.DEFAULT_DB)
        backend.init_sync()
        return backend
    backend = store.open_remote(spec)
    if writing:
        if backend.name == "postgres":
            backend.init_sync()  # crea las tablas si es la primera vez
        else:
            backend.ensure_indexes()
    return backend


def _describe_sync(spec):
    """(texto del destino, filas que ya tiene) sin escribir nada en él."""
    backend = None
    try:
        if is_sqlite(spec):
            counts = migrate._NoBase(migrate.DEFAULT_DB).counts()
            return "SQLite (data/kitdev.sqlite3)", {k: v for k, v in counts.items() if v}
        backend = _open_dest_sync(spec, writing=False)
        counts = backend.counts()
        try:
            label = f"{backend.label} {backend.version()}".strip()
        except Exception:
            label = backend.label
        if backend.name == "sqlite":
            label += " (data/kitdev.sqlite3)"
        else:
            label += f", {where(spec)}"
        return label, {k: v for k, v in counts.items() if v}
    finally:
        if backend is not None:
            try:
                backend.close()
            except Exception:
                pass


async def prepare(spec, force=False):
    """Revisa el destino y lee tus datos. No escribe nada. Lanza MigrateError si no se puede seguir."""
    spec = spec.strip()
    if any(ord(char) < 32 for char in spec) or not is_sqlite(spec) and not store.is_remote_url(spec):
        raise MigrateError("bad")
    if _same_as_current(spec):
        raise MigrateError("same")
    try:
        dest, found = await asyncio.to_thread(_describe_sync, spec)
    except SystemExit as e:
        raise MigrateError("connect", detail=scrub(e, spec)) from None
    except Exception as e:
        raise MigrateError("connect", detail=scrub(f"{type(e).__name__}: {e}", spec)) from None
    if found and not force:
        raise MigrateError("full", found=", ".join(f"{k}: {v}" for k, v in found.items()))
    tables, settings = await read_source()
    return Plan(spec, force, dest, tables, settings, found, env_file() is not None)


def _copy_sync(plan):
    """Escribe y verifica en un solo hilo (la conexión de SQLite no cambia de hilo). Devuelve (código, líneas)."""
    lines = []
    backend = _open_dest_sync(plan.spec, writing=True)
    try:
        code = migrate.migrate(backend, plan.tables, plan.settings, force=plan.force, out=lines.append)
    finally:
        try:
            backend.close()
        except Exception:
            pass
    return code, lines


def set_database_url(url):
    """Pone DATABASE_URL en el .env (vacío = SQLite) y vacía MONGO_URI, que también cuenta. True si lo pudo editar."""
    path = env_file()
    if not path:
        return False
    source = Path(path)
    from kitdev.core.private_storage import private_file
    private_file(source)
    if any(ord(char) < 32 for char in url):
        raise ValueError("DATABASE_URL contiene caracteres de control.")
    original = source.read_text(encoding="utf-8")
    # python-dotenv recognizes escaped quotes and backslashes in single quotes.
    value = "'" + url.replace("\\", "\\\\").replace("'", "\\'") + "'" if url else ""
    out, written = [], False
    for line in original.splitlines():
        m = re.match(r"\s*(?:export\s+)?(DATABASE_URL|MONGO_URI)\s*=", line)
        if not m:
            out.append(line)
        elif m.group(1) == "MONGO_URI":
            out.append("MONGO_URI=")
        elif not written:
            out.append(f"DATABASE_URL={value}")
            written = True
    if not written:
        out.append(f"DATABASE_URL={value}")
    text = "\n".join(out) + "\n"
    tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=source.parent, prefix=".env.", suffix=".tmp", delete=False)
    try:
        with tmp:
            tmp.write(text)
        try:
            os.chmod(tmp.name, 0o600)
        except OSError:
            pass
        os.replace(tmp.name, source)
    except Exception:
        Path(tmp.name).unlink(missing_ok=True)
        raise
    return True


async def execute(plan):
    """Copia, verifica y, si todo quedó igual, cambia el .env. Devuelve ("env" | "manual", filas) o lanza MigrateError."""
    try:
        code, lines = await asyncio.to_thread(_copy_sync, plan)
    except SystemExit as e:
        raise MigrateError("connect", detail=scrub(e, plan.spec)) from None
    except Exception as e:
        raise MigrateError("write", error=scrub(f"{type(e).__name__}: {e}", plan.spec)) from None
    if code == 1:
        raise MigrateError("verify")
    if code != 0:
        raise MigrateError("write", error=scrub(" ".join(lines[-2:]), plan.spec))
    changed = await asyncio.to_thread(set_database_url, "" if is_sqlite(plan.spec) else plan.spec)
    return ("env" if changed else "manual"), plan.rows


# ---------- textos y reinicio que comparten el comando y el panel ----------


def confirm_text(plan):
    """«¿Pasar tus datos a …?» con lo que se va a hacer (sin la clave)."""
    return t(
        "migrate.confirm",
        dest=plan.dest,
        src=current_label(),
        rows=plan.rows,
        tables=sum(1 for rows in plan.tables.values() if rows),
        settings=plan.n_settings,
        merge=t("migrate.merge") if plan.found else "",
        after=t("migrate.after_env" if plan.env_editable else "migrate.after_manual"),
    )


def done_text(how, plan, rows):
    """Resultado de una migración bien hecha: cambió el .env y reinicia, o falta un paso manual."""
    if how == "env":
        return t("migrate.done_env", rows=rows, settings=plan.n_settings, dest=plan.dest)
    key = "migrate.done_manual_sqlite" if is_sqlite(plan.spec) else "migrate.done_manual"
    return t(key, rows=rows, settings=plan.n_settings, dest=plan.dest)


async def _restart_after(client):
    await asyncio.sleep(2)  # deja que se muestre el último aviso
    await updater.restart_process(client, "migrar la base de datos")


def restart_soon(client):
    task = asyncio.create_task(_restart_after(client))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
