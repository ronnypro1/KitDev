# kitdev/core/addons.py

"""Addons del canal oficial.

Si está activado (`.setdb Addons true` o `ADDONS=true` en el .env), KitDev lee el canal
público de addons, instala los archivos .py nuevos y actualiza los que cambiaron. Cada archivo
pasa por la misma revisión de seguridad que `.install`: los avisos altos lo bloquean y los
medios (uso de red, variables de entorno) se aceptan y se anotan, porque viene del canal oficial.
"""

import asyncio
import logging
import os
import re

from kitdev.config import ADDONS, ADDONS_CHANNEL
from kitdev.core import addon_channels, db, loader, scanner, state
from kitdev.core.decorators import HELP, PLUGINS
from kitdev.core.errors import report
from kitdev.core.logs import send_log

log = logging.getLogger("kitdev")

NAME_RE = re.compile(r"[a-z][a-z0-9_]{0,31}")
DB_KEY = "Addons"
TRACK_KEY = "addons_channel"  # en state.json: nombre -> {"msg": id, "edit": marca de edición}
HISTORY_LIMIT = 200
INTERVAL = 6 * 3600  # cada cuánto se vuelve a mirar el canal (además de al arrancar)
TRUE_VALUES = ("1", "true", "yes", "si", "sí", "on")

_task = None
SYNC_LOCK = asyncio.Lock()
CATALOG_KEY = "addons_official_catalog"


def reserve_official(names):
    data = state.load()
    known = set(data.get(CATALOG_KEY, [])) | set(names) | set(data.get(TRACK_KEY, {}))
    if known != set(data.get(CATALOG_KEY, [])):
        data[CATALOG_KEY] = sorted(known)
        state.save(data)
    return known


def reserved(name):
    data = state.load()
    return name in data.get(CATALOG_KEY, []) or name in data.get(TRACK_KEY, {}) or name in data.get(addon_channels.TRACK_KEY, {})


class SyncError(Exception):
    """No se pudo leer el canal."""


def name_from(file_name):
    """Nombre del addon a partir del archivo (`mi-addon.py` -> `mi_addon`), o None si no sirve."""
    base = file_name[:-3].lower().replace("-", "_").replace(" ", "_")
    return base if NAME_RE.fullmatch(base) else None


def enabled():
    """Sincronización automática: `.setdb Addons true` manda; si no existe, vale el .env."""
    value = db.get_key(DB_KEY)
    if value is None:
        return ADDONS
    return str(value).strip().lower() in TRUE_VALUES


def _tracked():
    return state.load().get(TRACK_KEY, {})


def _stamp(message):
    edit = int(message.edit_date.timestamp()) if getattr(message, "edit_date", None) else 0
    return {"msg": message.id, "edit": edit}


def _track(name, message, signed_meta=None):
    data = state.load()
    data.setdefault(TRACK_KEY, {})[name] = dict(_stamp(message), **(signed_meta or {}))
    state.save(data)


def mark_removed(name):
    """Si quitas con .uninstall un addon que vino del canal, no se vuelve a instalar solo."""
    data = state.load()
    if name in data.get(TRACK_KEY, {}):
        data[TRACK_KEY][name]["removed"] = True
        state.save(data)
    addon_channels.mark_removed(name)


def clear_removed(name):
    """Permite que el addon vuelva a instalarse desde el canal. Devuelve True si estaba quitado."""
    data = state.load()
    if data.get(TRACK_KEY, {}).get(name, {}).get("removed"):
        data[TRACK_KEY][name].pop("removed", None)
        state.save(data)
        return True
    return False


async def _latest(client, channel=ADDONS_CHANNEL):
    """Último mensaje del canal por cada archivo .py (nombre del addon -> mensaje)."""
    latest, invalid = {}, []
    try:
        async for message in client.get_chat_history(channel, limit=HISTORY_LIMIT):
            doc = message.document
            file_name = (doc.file_name or "") if doc else ""
            if not file_name.lower().endswith(".py"):
                continue
            name = name_from(file_name)
            if name is None:
                invalid.append(file_name)
            elif name not in latest:  # el historial va del más nuevo al más viejo
                latest[name] = message
    except Exception as e:
        raise SyncError(f"{type(e).__name__}: {e}"[:200]) from e
    return latest, invalid


async def _install_one(client, name, message):
    """Instala o actualiza un addon. Devuelve (tipo, dato): new, updated, skip o ok (sin cambios)."""
    path = loader.ADDONS_DIR / f"{name}.py"
    stamp = _stamp(message)
    previous = _tracked().get(name)
    if previous and previous.get("removed"):
        return "ok", None  # lo quitaste tú: no vuelve solo
    if name in addon_channels.tracked():
        return "skip", ("channel", None)
    if name in loader.plugin_names():
        return "skip", ("builtin", None)
    if path.exists() and previous is None:
        return "skip", ("manual", None)
    if previous and all(previous.get(k) == v for k, v in stamp.items()) and path.exists() and not os.environ.get("KITDEV_ADDON_PUBLIC_KEY"):
        return "ok", None
    if (message.document.file_size or 0) > scanner.MAX_SIZE:
        return "skip", ("big", None)

    buffer = await client.download_media(message, in_memory=True)
    raw = buffer.getvalue()
    if len(raw) > scanner.MAX_SIZE:
        return "skip", ("big", None)
    # A manual install or uninstall may have occurred during the download.
    previous = _tracked().get(name)
    if (previous and previous.get("removed")):
        return "ok", None
    if name in addon_channels.tracked() or (path.exists() and previous is None):
        return "skip", ("manual", None)
    signed_meta = None
    public_key = os.environ.get("KITDEV_ADDON_PUBLIC_KEY", "").strip()
    if public_key:
        try:
            from kitdev.core.addon_signatures import verify
            signed_meta, _ = verify(raw, name, bytes.fromhex(public_key))
            if previous and previous.get("version"):
                old = tuple(map(int, previous["version"].split(".")))
                new = tuple(map(int, signed_meta["version"].split(".")))
                if new < old or (new == old and previous.get("sha256") != signed_meta["sha256"]):
                    return "skip", ("signature", "versión antigua o reutilizada")
            if previous and previous.get("sha256") == signed_meta["sha256"] and previous.get("version") == signed_meta["version"] and path.exists() and path.read_bytes() == raw:
                return "ok", None
        except Exception:
            return "skip", ("signature", "firma inválida o clave incorrecta")
    elif previous and previous.get("version"):
        return "skip", ("signature", "falta la clave pública configurada")
    source = raw.decode("utf-8")
    result = scanner.scan(source)
    if result["error"]:
        return "skip", ("scan", result["error"])
    own = set(PLUGINS.get(name, {}).get("commands", {}))
    taken = [c for c in result["commands"] if c in HELP and c not in own]
    if taken:
        return "skip", ("taken", ", ".join(taken))
    high = [f for f in result["findings"] if f[0] == "high"]
    if high:
        return "skip", ("review", None)
    medium = result["findings"]
    if medium:  # red, variables de entorno…: se aceptan porque el addon viene del canal oficial
        log.info("Addons: %s tiene %d aviso(s) medio(s) de la revisión (aceptados por venir del canal oficial)", name, len(medium))

    updating = path.exists()
    error = replace_addon(path, raw)
    if error is not None:
        return "skip", ("load", error)
    _track(name, message, signed_meta)
    commands = " ".join(f".{c}" for c in sorted(PLUGINS.get(name, {}).get("commands", {})))
    return ("updated" if updating else "new"), commands


def replace_addon(path, raw):
    """Load exact reviewed bytes; restore original bytes on failure."""
    name = path.stem
    old = path.read_bytes() if path.exists() else None
    loader.ADDONS_DIR.mkdir(parents=True, exist_ok=True)
    # Replace atomically before unloading; a write failure leaves the old module intact.
    import tempfile
    def write(data):
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temp = handle.name
            try:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
                handle.close()
                os.replace(temp, path)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
    write(raw)
    if old is not None:
        loader.unload_addon(name)
    if loader.load_addon(path):
        return None
    reason = loader.FAILED.get(f"addon {name}", "?")
    loader.unload_addon(name)
    if old is not None:
        write(old)
        if not loader.load_addon(path):
            reason += "; también falló la restauración"
    else:
        path.unlink(missing_ok=True)
    return reason


async def sync(client):
    """Mira el canal oficial y deja los addons al día. Devuelve [(nombre, tipo, dato)]."""
    async with SYNC_LOCK:
        return await _sync(client)


async def _sync(client):
    latest, invalid = await _latest(client)
    reserve_official(latest)
    results = [(file_name, "skip", ("name", None)) for file_name in invalid]
    for name in sorted(latest):
        try:
            kind, data = await _install_one(client, name, latest[name])
        except Exception as e:
            report(e, f"instalar el addon {name}", notify=False)
            kind, data = "skip", ("load", f"{type(e).__name__}: {e}"[:120])
        if kind != "ok":
            results.append((name, kind, data))
    return results


def summary(results):
    """Texto en español para la consola y el grupo de logs."""
    reasons = {
        "builtin": "es el nombre de un plugin incluido",
        "manual": "ya está instalado a mano",
        "big": "pesa demasiado",
        "name": "nombre de archivo no válido",
        "review": "la revisión de seguridad encontró avisos",
        "signature": "verificación criptográfica rechazada",
        "official": "nombre reservado al canal oficial",
        "channel": "nombre reservado a otro canal",
        "disabled": "canal desactivado",
        "older": "publicación anterior a la instalada",
    }
    lines = []
    for name, kind, data in results:
        if kind == "new":
            lines.append(f"➕ {name} instalado ({data})")
        elif kind == "updated":
            lines.append(f"🔄 {name} actualizado")
        else:
            why, extra = data
            text = reasons.get(why) or {"scan": f"no se pudo revisar: {extra}", "taken": f"comandos repetidos: {extra}", "load": f"falló al cargar: {extra}"}[why]
            lines.append(f"⏭ {name} omitido: {text}")
    return lines


async def run(client, quiet=True):
    """Sincroniza y lo anota en la consola y en el grupo de logs. Devuelve los resultados."""
    results = await sync(client)
    lines = summary(results)
    for line in lines:
        log.info("Addons: %s", line)
    if any(kind in ("new", "updated") for _, kind, _ in results):
        await send_log(client, "📦 **Addons sincronizados**\n" + "\n".join(f"• {x}" for x in lines))
    return results


async def auto(client):
    """Tarea de fondo: sincroniza poco después de arrancar y luego cada cierto tiempo."""
    await asyncio.sleep(5)
    while True:
        if enabled():
            try:
                await run(client)
            except SyncError as e:
                log.warning("Addons: no pude leer @%s (%s)", ADDONS_CHANNEL, e)
            except Exception as e:
                report(e, "sincronizar addons", notify=False)
        from kitdev.core import custom_addons
        await custom_addons.auto(client)
        await asyncio.sleep(INTERVAL)


def start_auto(client):
    global _task
    if _task is None or _task.done():
        _task = asyncio.create_task(auto(client))
    return _task


def stop_auto():
    if _task is not None and not _task.done():
        _task.cancel()

