# kitdev/core/snips.py

import json
import re
import time

from kitdev.core import store

NAME = re.compile(r"^[\w-]{1,32}$")

MAX_ALBUM = 10  # Telegram admite hasta 10 archivos por álbum
# Telegram no deja mezclar grupos en un álbum: fotos+videos juntos, documentos solos y audios solos
ALBUM_GROUPS = {"photo": "visual", "video": "visual", "document": "document", "audio": "audio"}


def clean_name(raw):
    """Nombre en minúsculas y sin el $ inicial; None si no es válido."""
    name = (raw or "").lstrip("$").lower()
    return name if NAME.match(name) else None


async def save(name, kind, text="", file_id=None, items=None):
    """Guarda o reemplaza un snip. Devuelve True si es nuevo, False si lo actualizó.

    Un álbum es kind="album" con `items`: [{"kind": "photo", "file_id": "..."}, ...].
    """
    existed = await store.count("snips", {"name": name}) > 0
    await store.put(
        "snips",
        {
            "name": name,
            "kind": kind,
            "text": text,
            "file_id": file_id,
            "items": json.dumps(items) if items else None,
            "created_at": int(time.time()),
        },
    )
    return not existed


async def get(name):
    row = await store.first("snips", {"name": name}, fields=["kind", "text", "file_id", "items"])
    if not row:
        return None
    return {
        "kind": row["kind"],
        "text": row["text"],
        "file_id": row["file_id"],
        "items": json.loads(row["items"]) if row["items"] else [],
    }


def compatible(items):
    """¿Pueden ir estos archivos juntos en un álbum de Telegram?"""
    groups = {ALBUM_GROUPS.get(item["kind"]) for item in items}
    return None not in groups and len(groups) <= 1


async def add_items(name, new_items, caption=""):
    """Agrega archivos a un snip existente. Devuelve (estado, total de archivos).

    Estados: ok, missing (no existe), incompatible (tipos que no se pueden juntar) o too_many.
    Un snip de texto pasa a ser el pie de foto del álbum.
    """
    snip = await get(name)
    if not snip:
        return "missing", 0
    if snip["kind"] == "album":
        current = snip["items"]
    elif snip["kind"] in ALBUM_GROUPS:
        current = [{"kind": snip["kind"], "file_id": snip["file_id"]}]
    elif snip["kind"] == "text":
        current = []
    else:
        return "incompatible", 0  # sticker, GIF, nota de voz...: no van en álbumes
    combined = current + list(new_items)
    if len(combined) > MAX_ALBUM:
        return "too_many", len(combined)
    if not compatible(combined):
        return "incompatible", len(combined)
    text = snip["text"] or caption or ""
    if len(combined) == 1:
        await save(name, combined[0]["kind"], text, combined[0]["file_id"])
    else:
        await save(name, "album", text, None, combined)
    return "ok", len(combined)


async def delete(name):
    return await store.delete("snips", {"name": name}) > 0


async def all_snips():
    """Lista de (nombre, tipo, nº de archivos) ordenada por nombre."""
    rows = await store.find("snips", order=[("name", "asc")], fields=["name", "kind", "items"])
    return [(r["name"], r["kind"], len(json.loads(r["items"])) if r["items"] else 1) for r in rows]
