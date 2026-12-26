# kitdev/plugins/install.py

import hashlib
import html
import secrets
import time

from kitdev.core import cmdprefix
from kitdev.core import addons, loader, scanner
from kitdev.core.addons import NAME_RE, name_from as _name_from, mark_removed, reserved
from kitdev.core.addon_signatures import PREFIX
from kitdev.core.decorators import HELP, PLUGINS, cmd
from kitdev.core.devmode import dev_only
from kitdev.core.i18n import t
from kitdev.core.logs import send_log

ICON = {"high": "🔴", "medium": "🟡"}
MAX_SHOWN = 12
CONFIRM_SECONDS = 300
_pending = None


def _is_owner(message):
    user = getattr(message, "from_user", None)
    return bool(user and user.is_self and message.outgoing and not getattr(message, "sudo_level", None))


def _confirmation(message, name, raw, token=None):
    """Autoriza una sola copia exacta del archivo, en el mismo chat, durante 5 minutos."""
    global _pending
    identity = (message.from_user.id, message.chat.id, name, hashlib.sha256(raw).hexdigest())
    now = time.monotonic()
    if token is not None:
        pending, _pending = _pending, None
        return bool(pending and pending[0] == identity and now < pending[1]
                    and secrets.compare_digest(token.encode(), pending[2].encode()))
    token = secrets.token_hex(16)
    _pending = (identity, now + CONFIRM_SECONDS, token)
    return token


def _review(name, findings):
    lines = [t("install.review_title", name=name), ""]
    for level, line, text in findings[:MAX_SHOWN]:
        lines.append(t("install.review_line", icon=ICON[level], line=line, text=html.escape(text)))
    if len(findings) > MAX_SHOWN:
        lines.append(t("more", count=len(findings) - MAX_SHOWN))
    lines += ["", t("install.review_legend")]
    return "\n".join(lines)


@cmd("install", "Instala un plugin: responde a su archivo .py (dev)")
@dev_only
async def install(client, message):
    if not _is_owner(message):
        return
    args = (message.text or "").split()[1:]
    token = args[1] if len(args) == 2 and args[0].lower() == "confirm" else None
    if args and token is None:
        await message.edit_text(f"Responde al archivo con <code>{cmdprefix.current()}install</code> para revisarlo primero.")
        return
    reply = message.reply_to_message
    doc = reply.document if reply else None
    if not doc or not (doc.file_name or "").lower().endswith(".py"):
        await message.edit_text(t("install.reply_hint", prefix=cmdprefix.current()))
        return
    name = _name_from(doc.file_name)
    if not name:
        await message.edit_text(t("install.bad_name"))
        return
    path = loader.ADDONS_DIR / f"{name}.py"
    try:
        official, _ = await addons._latest(client)
        addons.reserve_official(official)
    except addons.SyncError:
        await message.edit_text("No se pudo comprobar el catálogo oficial. Intenta instalar más tarde.")
        return
    if name in loader.plugin_names() or path.exists() or reserved(name):
        await message.edit_text(t("install.exists", name=name, prefix=cmdprefix.current()))
        return
    if (doc.file_size or 0) > scanner.MAX_SIZE:
        await message.edit_text(t("install.too_big"))
        return

    await message.edit_text(t("install.scanning"))
    buffer = await reply.download(in_memory=True)
    raw = buffer.getvalue()
    if len(raw) > scanner.MAX_SIZE:
        await message.edit_text(t("install.too_big"))
        return
    if raw.startswith(PREFIX):
        await message.edit_text("La firma oficial está reservada al canal oficial. Usa el comando addons.")
        return
    try:
        source = raw.decode("utf-8")
    except UnicodeDecodeError:
        await message.edit_text(t("install.scan_error", error="UTF-8 inválido"))
        return
    result = scanner.scan(source)
    if result["error"]:
        await message.edit_text(t("install.scan_error", error=html.escape(result["error"])))
        return
    taken = [c for c in result["commands"] if c in HELP]
    if taken:
        used = ", ".join(f"<code>{cmdprefix.current()}{c}</code>" for c in taken)
        await message.edit_text(t("install.taken", commands=used))
        return
    findings = result["findings"]
    if token is None:
        token = _confirmation(message, name, raw)
        review = _review(name, findings) if findings else f"<b>Addon externo:</b> {html.escape(name)}\nSin alertas en el análisis estático."
        await message.edit_text(
            review + "\n\n⚠️ El código externo se ejecutará con acceso a tu cuenta. "
            "La revisión no garantiza que sea seguro.\n"
            f"SHA-256: <code>{hashlib.sha256(raw).hexdigest()}</code>\n\n"
            f"Para instalar, responde al mismo archivo en los próximos 5 minutos con:\n"
            f"<code>{cmdprefix.current()}install confirm {token}</code>"
        )
        return
    if not _confirmation(message, name, raw, token):
        await message.edit_text("Confirmación inválida, caducada o archivo modificado. Vuelve a revisarlo.")
        return

    if reserved(name) or any(c in HELP for c in result["commands"]):
        await message.edit_text(t("install.exists", name=name, prefix=cmdprefix.current()))
        return
    loader.ADDONS_DIR.mkdir(parents=True, exist_ok=True)
    # No sobrescribir un archivo creado durante la descarga o revisión.
    try:
        with path.open("xb") as handle:
            handle.write(raw)
    except FileExistsError:
        await message.edit_text(t("install.exists", name=name, prefix=cmdprefix.current()))
        return
    if not loader.load_addon(path):
        reason = loader.FAILED.get(f"addon {name}", t("install.unknown_error"))
        loader.unload_addon(name)
        path.unlink(missing_ok=True)
        await message.edit_text(t("install.load_failed", reason=html.escape(reason)))
        return

    commands = sorted(PLUGINS.get(name, {}).get("commands", {}))
    shown = " ".join(f"<code>{cmdprefix.current()}{c}</code>" for c in commands) or t("none")
    note = t("install.forced_note") if findings else ""
    await message.edit_text(t("install.done", name=name, commands=shown, note=note))
    await send_log(client, f"📦 **Addon instalado:** {name}")


@cmd("uninstall", "Quita un addon instalado: .uninstall nombre (dev)")
@dev_only
async def uninstall(client, message):
    if not _is_owner(message):
        return
    parts = (message.text or "").split()
    if len(parts) < 2:
        installed = ", ".join(p.stem for p in loader.addon_files()) or t("none")
        await message.edit_text(t("uninstall.usage", prefix=cmdprefix.current(), installed=installed))
        return
    name = parts[1].lower()
    path = loader.ADDONS_DIR / f"{name}.py"
    if not NAME_RE.fullmatch(name) or not path.exists():
        await message.edit_text(t("uninstall.missing", name=html.escape(name)))
        return
    loader.unload_addon(name)
    path.unlink(missing_ok=True)
    mark_removed(name)
    await message.edit_text(t("uninstall.done", name=name))
    await send_log(client, f"🗑 **Addon quitado:** {name}")

