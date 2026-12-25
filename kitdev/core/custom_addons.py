"""Owner-authorized third-party channel synchronization (not a sandbox)."""
import hashlib
import logging

from kitdev.config import ADDONS_CHANNEL
from kitdev.core import addon_channels as registry, addons, loader, scanner
from kitdev.core.addon_signatures import PREFIX
from kitdev.core.decorators import HELP, PLUGINS
from kitdev.core.errors import report
from kitdev.core.logs import send_log

log = logging.getLogger("kitdev")


async def resolve_channel(client, ref):
    # Private channels must already be accessible to this Telegram account.
    ref = int(ref) if str(ref).lstrip("-").isdigit() else ref
    chat = await client.get_chat(ref)
    if getattr(chat.type, "value", chat.type) != "channel":
        raise ValueError("Se requiere un canal de Telegram, no un grupo.")
    return chat


async def register(client, ref):
    official = await resolve_channel(client, ADDONS_CHANNEL)
    channel = await resolve_channel(client, ref)
    registry.register(channel.id, channel.title or str(channel.id), official.id)
    return channel.id


def _authorized(chat_id, automatic):
    entry = registry.channels().get(str(chat_id))
    return entry is not None and (not automatic or entry.get("auto") is True)


def _conflict(name, chat_id, official_names):
    if name in loader.plugin_names():
        return "builtin"
    if name in official_names or name in addons._tracked():
        return "official"
    previous = registry.tracked().get(name)
    if previous is not None and previous.get("channel_id") != str(chat_id):
        return "channel"
    if (loader.ADDONS_DIR / f"{name}.py").exists() and previous is None:
        return "manual"
    return None


async def _install_one(client, chat_id, name, message, official_names, automatic, restore=False):
    if not _authorized(chat_id, automatic):
        return "skip", ("disabled", None)
    conflict = _conflict(name, chat_id, official_names)
    if conflict:
        return "skip", (conflict, None)
    previous = registry.tracked().get(name, {})
    if previous.get("removed") and not restore:
        return "ok", None
    stamp = addons._stamp(message)
    if (message.document.file_size or 0) > scanner.MAX_SIZE:
        return "skip", ("big", None)
    buffer = await client.download_media(message, in_memory=True)
    raw = buffer.getvalue()
    if len(raw) > scanner.MAX_SIZE:
        return "skip", ("big", None)
    if raw.startswith(PREFIX):
        return "skip", ("official", None)
    # Permissions and collisions may have changed while downloading.
    if not _authorized(chat_id, automatic):
        return "skip", ("disabled", None)
    conflict = _conflict(name, chat_id, official_names)
    if conflict:
        return "skip", (conflict, None)
    previous = registry.tracked().get(name, {})
    if previous.get("removed") and not restore:
        return "ok", None
    if (stamp["msg"], stamp["edit"]) < (previous.get("msg", 0), previous.get("edit", 0)):
        return "skip", ("older", None)
    path = loader.ADDONS_DIR / f"{name}.py"
    digest = hashlib.sha256(raw).hexdigest()
    if not previous.get("removed") and previous.get("sha256") == digest and path.exists() and path.read_bytes() == raw:
        registry.record(name, chat_id, stamp, digest)
        return "ok", None
    try:
        source = raw.decode("utf-8")
    except UnicodeDecodeError:
        return "skip", ("scan", "UTF-8 inválido")
    result = scanner.scan(source)
    if result["error"]:
        return "skip", ("scan", result["error"])
    own = set(PLUGINS.get(name, {}).get("commands", {}))
    taken = [c for c in result["commands"] if c in HELP and c not in own]
    if taken:
        return "skip", ("taken", ", ".join(taken))
    if any(f[0] == "high" for f in result["findings"]):
        return "skip", ("review", None)
    if result["findings"]:
        log.warning("Addon externo %s (%s): %d aviso(s) medio(s)", name, chat_id, len(result["findings"]))
    updating = path.exists()
    error = addons.replace_addon(path, raw)
    if error is not None:
        return "skip", ("load", error)
    registry.record(name, chat_id, stamp, digest)
    commands = " ".join(f".{c}" for c in sorted(PLUGINS.get(name, {}).get("commands", {})))
    return ("updated" if updating else "new"), commands


async def sync(client, chat_id, *, automatic=False, name=None):
    """A manual sync requires explicit owner consent; automatic sync requires opt-in."""
    async with addons.SYNC_LOCK:
        if not _authorized(chat_id, automatic):
            raise ValueError("Canal no registrado o actualización automática desactivada.")
        official = await resolve_channel(client, ADDONS_CHANNEL)
        if official.id == chat_id:
            raise ValueError("El canal oficial no puede usarse como externo.")
        # Fail closed if the official catalogue cannot be read.
        official_latest, _ = await addons._latest(client, official.id)
        official_names = addons.reserve_official(official_latest)
        latest, invalid = await addons._latest(client, chat_id)
        if name is not None and name not in latest:
            raise ValueError("El addon no está en el historial reciente de ese canal.")
        results = [(file_name, "skip", ("name", None)) for file_name in invalid] if name is None else []
        for current in sorted(latest if name is None else [name]):
            try:
                kind, data = await _install_one(client, chat_id, current, latest[current], official_names, automatic, restore=name is not None)
            except Exception as e:
                report(e, f"instalar addon externo {current}", notify=False)
                kind, data = "skip", ("load", type(e).__name__)
            if kind != "ok":
                results.append((current, kind, data))
    lines = addons.summary(results)
    for line in lines:
        log.info("Addons externos %s: %s", chat_id, line)
    if any(kind in ("new", "updated") for _, kind, _ in results):
        await send_log(client, f"📦 **Addons externos ({chat_id})**\n" + "\n".join(f"• {line}" for line in lines))
    return results


async def auto(client):
    for key, entry in registry.channels().items():
        if entry.get("auto") is True:
            try:
                await sync(client, int(key), automatic=True)
            except Exception as e:
                report(e, f"sincronizar canal externo {key}", notify=False)

