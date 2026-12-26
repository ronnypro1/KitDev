# kitdev/migrate.py

"""Pasa tus datos entre SQLite, MongoDB y PostgreSQL, en cualquier dirección.

    python -m kitdev.migrate                                   # SQLite (data/) → DATABASE_URL del .env
    python -m kitdev.migrate --to "mongodb+srv://usuario:clave@cluster.mongodb.net/kitdev"
    python -m kitdev.migrate --to "postgresql://usuario:clave@host:5432/postgres"
    python -m kitdev.migrate --from env --to sqlite            # base del .env → SQLite (data/kitdev.sqlite3)
    python -m kitdev.migrate --from "mongodb://..." --to "postgresql://..."    # de una remota a otra
    python -m kitdev.migrate --from copia.sqlite3 --to sqlite  # de un archivo SQLite cualquiera
    python -m kitdev.migrate --dry-run                         # solo cuenta, no escribe nada
    python -m kitdev.migrate --force                           # escribe aunque el destino ya tenga datos

Origen y destino pueden ser una URI de MongoDB o PostgreSQL, un archivo SQLite (`.sqlite3`, `.sqlite` o `.db`), la
palabra `sqlite` (data/kitdev.sqlite3) o, solo en `--from`, la palabra `env` (el DATABASE_URL del .env, para no
escribir la clave en la terminal). Sin `--from` se lee data/kitdev.sqlite3; sin `--to` se escribe en DATABASE_URL.

Los ajustes (state.json) viajan con las tablas: en SQLite están en data/state.json (junto a data/kitdev.sqlite3; con
otro archivo, en <nombre>.state.json a su lado), y en MongoDB y PostgreSQL dentro de la base. El origen no se modifica ni se borra. Si el destino ya tiene datos, se
detiene (así no se pisan datos más nuevos con otros más viejos) salvo que uses --force, que mezcla: escribe encima de
las filas con la misma clave y deja las demás. Se puede repetir sin duplicar nada. Al terminar se vuelve a leer el
destino y se comprueba fila por fila que quedó igual que el origen.

Si migras a SQLite mientras KitDev corre, páralo antes: sus ajustes en memoria pisarían state.json.
"""

import argparse
import json
import os
import sqlite3
import sys
from getpass import getpass, GetPassWarning
import warnings
from pathlib import Path

from kitdev.core import store

DEFAULT_DB = Path("data/kitdev.sqlite3")
DEFAULT_STATE = Path("data/state.json")
SQLITE_WORDS = ("sqlite", "sqlite3")
SQLITE_SUFFIXES = (".sqlite3", ".sqlite", ".db")


def is_sqlite_spec(spec):
    spec = (spec or "").strip().lower()
    return not store.is_remote_url(spec) and (spec in SQLITE_WORDS or spec.endswith(SQLITE_SUFFIXES))


def read_sqlite(path):
    """{tabla: [fila como dict]} de las tablas de KitDev que existan en el archivo (sin modificarlo)."""
    from kitdev.core.private_storage import protect_sqlite
    protect_sqlite(path)
    conn = sqlite3.connect(Path(path).absolute().as_uri() + "?mode=ro", uri=True)
    try:
        have = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        data = {}
        for name in store.TABLES:
            if name not in have:
                continue
            cursor = conn.execute(f"SELECT * FROM {name}")
            names = [c[0] for c in cursor.description]
            data[name] = [dict(zip(names, row)) for row in cursor.fetchall()]
        return data
    finally:
        conn.close()


def read_state(path):
    from kitdev.core.private_storage import private_file
    private_file(path)
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _differences(tables, backend):
    """Tablas cuyas filas de origen no quedaron iguales en el destino (se vuelve a leer el destino)."""
    written = backend.read_tables()
    bad = []
    for name, rows in tables.items():
        table = store.TABLES[name]
        have = {tuple(r.get(k) for k in table.pk): r for r in written.get(name, [])}
        for row in rows:
            other = have.get(tuple(row.get(k) for k in table.pk))
            if other is None or any(other.get(c) != row.get(c) for c in table.columns):
                bad.append(name)
                break
    return bad


def migrate(backend, tables, state, dry_run=False, force=False, out=print):
    """Copia las tablas y los ajustes a `backend` (SQLite, MongoDB o PostgreSQL). Devuelve 0 si todo salió bien."""
    existing = {k: v for k, v in backend.counts().items() if v}
    if existing and not force and not dry_run:
        out(f"{backend.label} ya tiene datos (" + ", ".join(f"{k}: {v}" for k, v in existing.items()) + ").")
        out("No escribo nada para no pisarlos. Si de verdad quieres mezclar, repite con --force.")
        return 2
    total = 0
    for name, rows in tables.items():
        if not dry_run:
            backend.import_rows(name, rows)
        total += len(rows)
        out(f"  {name:<9} {len(rows):>6} filas" + ("  (sin escribir)" if dry_run else ""))
    if state is not None:
        if not dry_run:
            backend.import_state(json.dumps(state))
        out(f"  ajustes   {len(state):>6} claves" + ("  (sin escribir)" if dry_run else ""))
    if dry_run:
        out(f"Simulación: se pasarían {total} filas. No se escribió nada.")
        return 0
    counts = backend.counts()
    bad = [n for n, rows in tables.items() if counts[n] < len(rows)]
    if not bad:
        bad = _differences(tables, backend)
    if state is not None:
        try:
            if json.loads(backend.read_state() or "null") != state:
                bad.append("_state")
        except (ValueError, TypeError):
            bad.append("_state")
    if bad:
        out("Aviso: las filas de " + ", ".join(bad) + " no quedaron iguales en el destino al volver a leerlas.")
        return 1
    out(f"Listo: {total} filas pasadas y verificadas una por una.")
    return 0


# ---------- origen y destino ----------


class _NoBase:
    """Destino SQLite en simulación: únicamente inspecciona, sin crear tablas."""

    label = "SQLite"
    name = "sqlite"

    def __init__(self, path):
        self.path = Path(path)

    def counts(self):
        counts = {name: len(rows) for name, rows in read_sqlite(self.path).items()} if self.path.exists() else {}
        counts["_state"] = int(store.sqlite_state_path(self.path).exists())
        return counts


def _env_url():
    from kitdev.config import DATABASE_URL

    return DATABASE_URL


def _sqlite_path(spec, default):
    return Path(default if (spec is None or spec.strip().lower() in SQLITE_WORDS) else spec)


def _same(a, b):
    if is_sqlite_spec(a) and is_sqlite_spec(b):
        return _sqlite_path(a, DEFAULT_DB).resolve() == _sqlite_path(b, DEFAULT_DB).resolve()
    return not is_sqlite_spec(a) and not is_sqlite_spec(b) and a.strip() == b.strip()


def _where(backend):
    return getattr(getattr(backend, "db", None), "name", None) or getattr(backend, "database", None)


def load_source(spec, db, state_file):
    """(texto del origen, {tabla: filas}, ajustes o None). Lanza ValueError con un mensaje si no se puede leer."""
    if spec is None or is_sqlite_spec(spec):
        path = _sqlite_path(spec, db)
        state_path = Path(state_file) if spec is None else store.sqlite_state_path(path)
        if not path.exists() and not state_path.exists():
            raise ValueError(f"No encuentro {path} ni {state_path}: no hay nada que pasar.")
        tables = read_sqlite(path) if path.exists() else {}
        state = read_state(state_path) if state_path.exists() else None
        return f"{path}, {state_path}", tables, state
    if not store.is_remote_url(spec):
        raise ValueError(
            "El origen debe ser un archivo SQLite (.sqlite3, .sqlite o .db), «sqlite», «env» o una URI que "
            "empiece por mongodb://, mongodb+srv://, postgresql:// o postgres://."
        )
    try:
        source = store.open_remote(spec)
    except SystemExit as e:
        raise ValueError(str(e)) from None
    try:
        tables = source.read_tables()
        payload = source.read_state()
        state = json.loads(payload) if payload else None
    except Exception as e:
        raise ValueError(f"No pude leer {source.label} ({type(e).__name__}).") from None
    finally:
        try:
            source.close()
        except Exception:
            pass
    if not isinstance(state, dict):
        state = None
    return f"{source.label}, base «{_where(source)}»", tables, state


def open_destination(spec, db, dry_run):
    """Abre el destino y lo prepara (crea las tablas si es la primera vez). Lanza ValueError si no se puede."""
    if is_sqlite_spec(spec):
        path = _sqlite_path(spec, db)
        if dry_run:
            return _NoBase(path), str(path)
        backend = store.SqliteBackend(path)
        backend.init_sync()
        return backend, str(path)
    if not store.is_remote_url(spec):
        raise ValueError(
            "Indica el destino con --to o con DATABASE_URL en el .env: una URI que empiece por mongodb://, "
            "mongodb+srv://, postgresql:// o postgres://, o un archivo SQLite (o la palabra sqlite)."
        )
    try:
        backend = store.open_remote(spec)
        if backend.name == "postgres" and not dry_run:
            backend.init_sync()  # crea las tablas si es la primera vez
        elif backend.name == "mongo" and not dry_run:
            backend.ensure_indexes()
    except SystemExit as e:
        raise ValueError(str(e)) from None
    except Exception as e:
        raise ValueError(f"No pude preparar la base ({type(e).__name__}).") from None
    return backend, f"base «{_where(backend)}»"


def main(argv=None):
    if os.name == "posix":
        os.umask(0o077)
    parser = argparse.ArgumentParser(
        prog="python -m kitdev.migrate",
        description="Pasa tus datos entre SQLite, MongoDB y PostgreSQL, en cualquier dirección.",
    )
    parser.add_argument(
        "--from",
        dest="src",
        help="origen: URI de MongoDB o PostgreSQL, «prompt» (entrada oculta), archivo SQLite, «sqlite» o «env» (DATABASE_URL del .env); "
        "por defecto, data/kitdev.sqlite3",
    )
    parser.add_argument(
        "--to", help="destino: URI de MongoDB o PostgreSQL, «prompt» (entrada oculta), archivo SQLite o «sqlite» (por defecto, DATABASE_URL del .env)"
    )
    parser.add_argument("--db", default=str(DEFAULT_DB), help="archivo SQLite que significa «sqlite»")
    parser.add_argument("--state", default=str(DEFAULT_STATE), help="ajustes del origen cuando es el SQLite por defecto")
    parser.add_argument("--dry-run", action="store_true", help="solo cuenta lo que se pasaría")
    parser.add_argument("--force", action="store_true", help="escribe aunque el destino ya tenga datos (mezcla)")
    args = parser.parse_args(argv)

    src = args.src
    dst = args.to
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            if src == "prompt":
                src = getpass("URI del origen (no se muestra): ").strip()
                if not src:
                    return 2
            if dst == "prompt":
                dst = getpass("URI del destino (no se muestra): ").strip()
                if not dst:
                    return 2
    except (GetPassWarning, EOFError):
        print("No hay un terminal seguro para introducir la URI.")
        return 2
    if src is not None and src.strip().lower() == "env":
        src = _env_url()
        if not src:
            print("DATABASE_URL está vacío en el .env: no hay una base remota que leer.")
            return 2
    dst = dst or _env_url()
    if not dst:
        print(
            "Indica el destino con --to o con DATABASE_URL en el .env (una URI de MongoDB o PostgreSQL, "
            "o un archivo SQLite)."
        )
        return 2
    if _same(src if src is not None else "sqlite", dst):
        print("El origen y el destino son la misma base: no hay nada que pasar.")
        return 2
    try:
        origin, tables, state = load_source(src, args.db, args.state)
        backend, where = open_destination(dst, args.db, args.dry_run)
    except ValueError as e:
        print(e)
        return 2
    print(f"Origen: {origin}\nDestino: {backend.label}, {where}")
    try:
        code = migrate(backend, tables, state, dry_run=args.dry_run, force=args.force)
    except Exception as e:
        print(f"No pude completar la migración ({type(e).__name__}). El origen no fue eliminado.")
        return 2
    finally:
        if hasattr(backend, "close"):
            backend.close()
    if code == 0 and not args.dry_run:
        if backend.name == "sqlite":
            print("Quita DATABASE_URL del .env (o déjalo vacío) y reinicia KitDev: usará este SQLite.")
        else:
            print("Pon DATABASE_URL en el .env con la URI del destino y reinicia KitDev.")
    return code


if __name__ == "__main__":
    sys.exit(main())
