# kitdev/plugins/install.py

import html
import re

from kitdev.config import PREFIX
from kitdev.core import loader, scanner
from kitdev.core.decorators import HELP, PLUGINS, cmd
from kitdev.core.devmode import dev_only
from kitdev.core.logs import send_log

NAME_RE = re.compile(r"[a-z][a-z0-9_]{0,31}")
ICON = {"high": "🔴", "medium": "🟡"}
MAX_SHOWN = 12


def _name_from(file_name):
    base = file_name[:-3].lower().replace("-", "_").replace(" ", "_")
    return base if NAME_RE.fullmatch(base) else None


def _review(name, findings):
    lines = [f"⚠️ <b>Revisión de «{name}»</b>", ""]
    for level, line, text in findings[:MAX_SHOWN]:
        lines.append(f"{ICON[level]} línea {line}: {html.escape(text)}")
    if len(findings) > MAX_SHOWN:
        lines.append(f"… y {len(findings) - MAX_SHOWN} más")
    lines += [
        "",
        "No se instaló. Si confías en quien lo escribió, responde de nuevo al archivo con "
        f"<code>{PREFIX}install force</code>.",
        "🔴 alto · 🟡 medio. Esta revisión es una ayuda, no una garantía.",
    ]
    return "\n".join(lines)


@cmd("install", "Instala un plugin: responde a su archivo .py (dev)")
@dev_only
async def install(client, message):
    force = "force" in (message.text or "").lower().split()[1:]
    reply = message.reply_to_message
    doc = reply.document if reply else None
    if not doc or not (doc.file_name or "").lower().endswith(".py"):
        await message.edit_text(
            f"Responde a un archivo <code>.py</code> con <code>{PREFIX}install</code>."
        )
        return
    name = _name_from(doc.file_name)
    if not name:
        await message.edit_text(
            "El nombre del archivo no es válido. Usa minúsculas, números y _ (máx. 32)."
        )
        return
    path = loader.ADDONS_DIR / f"{name}.py"
    if name in loader.plugin_names() or path.exists():
        await message.edit_text(
            f"Ya existe un plugin llamado <code>{name}</code>. "
            f"Si es un addon, quítalo antes con <code>{PREFIX}uninstall {name}</code>."
        )
        return
    if (doc.file_size or 0) > scanner.MAX_SIZE:
        await message.edit_text("❌ El archivo pesa más de 200 KB. No se instaló.")
        return

    await message.edit_text("⏳ Analizando el plugin...")
    buffer = await reply.download(in_memory=True)
    source = buffer.getvalue().decode("utf-8", errors="replace")
    result = scanner.scan(source)
    if result["error"]:
        await message.edit_text(f"❌ No se instaló: {html.escape(result['error'])}.")
        return
    taken = [c for c in result["commands"] if c in HELP]
    if taken:
        used = ", ".join(f"<code>{PREFIX}{c}</code>" for c in taken)
        await message.edit_text(f"❌ No se instaló: ya existen los comandos {used}.")
        return
    findings = result["findings"]
    if findings and not force:
        await message.edit_text(_review(name, findings))
        return

    loader.ADDONS_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    if not loader.load_addon(path):
        reason = loader.FAILED.get(f"addon {name}", "error desconocido")
        loader.unload_addon(name)
        path.unlink(missing_ok=True)
        await message.edit_text(
            f"❌ El plugin falló al cargar y no se instaló:\n<code>{html.escape(reason)}</code>"
        )
        return

    commands = sorted(PLUGINS.get(name, {}).get("commands", {}))
    shown = " ".join(f"<code>{PREFIX}{c}</code>" for c in commands) or "ninguno"
    note = "\n⚠️ Instalado con tu confirmación pese a las advertencias." if findings else ""
    await message.edit_text(
        f"✅ <b>Addon instalado:</b> <code>{name}</code>\nComandos: {shown}{note}"
    )
    await send_log(client, f"📦 **Addon instalado:** {name}")


@cmd("uninstall", "Quita un addon instalado: .uninstall nombre (dev)")
@dev_only
async def uninstall(client, message):
    parts = (message.text or "").split()
    if len(parts) < 2:
        installed = ", ".join(p.stem for p in loader.addon_files()) or "ninguno"
        await message.edit_text(
            f"Uso: <code>{PREFIX}uninstall nombre</code>\nAddons instalados: {installed}"
        )
        return
    name = parts[1].lower()
    path = loader.ADDONS_DIR / f"{name}.py"
    if not NAME_RE.fullmatch(name) or not path.exists():
        await message.edit_text(f"No hay un addon llamado <code>{html.escape(name)}</code>.")
        return
    loader.unload_addon(name)
    path.unlink(missing_ok=True)
    await message.edit_text(f"🗑 <b>Addon quitado:</b> <code>{name}</code>")
    await send_log(client, f"🗑 **Addon quitado:** {name}")