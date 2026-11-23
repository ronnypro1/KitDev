# kitdev/migrate.py

"""Pasa tus datos de SQLite (data/) a MongoDB.

    python -m kitdev.migrate                       # usa DATABASE_URL del .env
    python -m kitdev.migrate --to "mongodb+srv://usuario:clave@cluster.mongodb.net/kitdev"
    python -m kitdev.migrate --dry-run             # solo cuenta, no escribe nada
    python -m kitdev.migrate --force               # escribe aunque MongoDB ya tenga datos

Lee data/kitdev.sqlite3 y data/state.json (tus ajustes) y no los modifica ni los borra: después de migrar
se puede volver a SQLite quitando DATABASE_URL del .env. Si MongoDB ya tiene datos, se detiene (así no se pisan
datos más nuevos con otros más viejos) salvo que uses --force. Se puede repetir sin duplicar nada.
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from kitdev.core import store
from kitdev.core.state import _Remote

DEFAULT_DB = Path("data/kitdev.sqlite3")
DEFAULT_STATE = Path("data/state.json")


def read_sqlite(path):
    """{tabla: [fila como dict]} de las tablas de KitDev que existan en el archivo."""
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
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
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def mongo_counts(backend):
    counts = {name: backend.db[name].count_documents({}) for name in store.TABLES}
    counts["_state"] = backend.db["_state"].count_documents({})
    return counts


def migrate(backend, tables, state, dry_run=False, force=False, out=print):
    """Copia las tablas y los ajustes a `backend` (un MongoBackend). Devuelve 0 si todo salió bien."""
    existing = {k: v for k, v in mongo_counts(backend).items() if v}
    if existing and not force and not dry_run:
        out("MongoDB ya tiene datos (" + ", ".join(f"{k}: {v}" for k, v in existing.items()) + ").")
        out("No escribo nada para no pisarlos. Si de verdad quieres mezclar, repite con --force.")
        return 2
    total = 0
    for name, rows in tables.items():
        table = store.TABLES[name]
        if not dry_run:
            for row in rows:
                backend._put(name, row)
            if table.autoinc and rows:
                top = max(r[table.pk[0]] for r in rows)
                current = (backend.db["_counters"].find_one({"_id": name}) or {}).get("seq", 0)
                backend.db["_counters"].update_one({"_id": name}, {"$set": {"seq": max(top, current)}}, upsert=True)
        total += len(rows)
        out(f"  {name:<9} {len(rows):>6} filas" + ("  (sin escribir)" if dry_run else ""))
    if state is not None:
        if not dry_run:
            backend.db["_state"].replace_one(
                {"_id": _Remote.DOC}, {"_id": _Remote.DOC, "json": json.dumps(state)}, upsert=True
            )
        out(f"  ajustes   {len(state):>6} claves" + ("  (sin escribir)" if dry_run else ""))
    if dry_run:
        out(f"Simulación: se pasarían {total} filas. No se escribió nada.")
        return 0
    bad = [n for n, rows in tables.items() if backend.db[n].count_documents({}) < len(rows)]
    if bad:
        out("Aviso: faltan filas en " + ", ".join(bad) + " al contarlas de nuevo.")
        return 1
    out(f"Listo: {total} filas pasadas y verificadas. Pon DATABASE_URL en el .env y reinicia KitDev.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m kitdev.migrate", description="Pasa tus datos de SQLite a MongoDB.")
    parser.add_argument("--to", help="URI de MongoDB (por defecto, DATABASE_URL del .env)")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="archivo SQLite de origen")
    parser.add_argument("--state", default=str(DEFAULT_STATE), help="archivo de ajustes de origen")
    parser.add_argument("--dry-run", action="store_true", help="solo cuenta lo que se pasaría")
    parser.add_argument("--force", action="store_true", help="escribe aunque MongoDB ya tenga datos")
    args = parser.parse_args(argv)

    from kitdev.config import DATABASE_URL

    url = args.to or DATABASE_URL
    if not store.is_mongo_url(url):
        print("Indica la URI de MongoDB con --to o con DATABASE_URL en el .env (debe empezar por mongodb:// o mongodb+srv://).")
        return 2
    if not Path(args.db).exists() and not Path(args.state).exists():
        print(f"No encuentro {args.db} ni {args.state}: no hay nada que pasar.")
        return 2
    tables = read_sqlite(args.db) if Path(args.db).exists() else {}
    state = read_state(args.state) if Path(args.state).exists() else None
    try:
        backend = store.MongoBackend(url)
        backend.ping()
    except SystemExit as e:
        print(e)
        return 2
    except Exception as e:
        print(f"No pude conectar con MongoDB: {e}")
        return 2
    print(f"Origen: {args.db}, {args.state}\nDestino: MongoDB, base «{backend.db.name}»")
    return migrate(backend, tables, state, dry_run=args.dry_run, force=args.force)


if __name__ == "__main__":
    sys.exit(main())
