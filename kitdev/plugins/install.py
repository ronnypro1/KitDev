# kitdev/plugins/install.py

import html
import re

from kitdev.config import PREFIX
from kitdev.core import loader, scanner
from kitdev.core.decorators import HELP, PLUGINS, cmd
from kitdev.core.devmode import dev_only
from kitdev.core.i18n import t
from kitdev.core.logs import send_log

NAME_RE = re.compile(r"[a-z][a-z0-9_]{0,31}")
ICON = {"high": "🔴", "medium": "🟡"}
MAX_SHOWN = 12


def _name_from(file_name):
    base = file_name[:-3].lower().replace("-", "_").replace(" ", "_")
    return base if NAME_RE.fullmatch(base) else None


def _review(name, findings):
    lines = [t("install.review_title", name=name), ""]
    for level, line, text in findings[:MAX_SHOWN]:
        lines.append(t("install.review_line", icon=ICON[level], line=line, text=html.escape(text)))
    if len(findings) > MAX_SHOWN:
        lines.append(t("more", count=len(findings) - MAX_SHOWN))
    lines += ["", t("install.review_footer", prefix=PREFIX), t("install.review_legend")]
    return "\n".join(lines)


@cmd("install", "Instala un plugin: responde a su archivo .py (dev)")
@dev_only
async def install(client, message):
    force = "force" in (message.text or "").lower().split()[1:]
    reply = message.reply_to_message
    doc = reply.document if reply else None
    if not doc or not (doc.file_name or "").lower().endswith(".py"):
        await message.edit_text(t("install.reply_hint", prefix=PREFIX))
        return
    name = _name_from(doc.file_name)
    if not name:
        await message.edit_text(t("install.bad_name"))
        return
    path = loader.ADDONS_DIR / f"{name}.py"
    if name in loader.plugin_names() or path.exists():
        await message.edit_text(t("install.exists", name=name, prefix=PREFIX))
        return
    if (doc.file_size or 0) > scanner.MAX_SIZE:
        await message.edit_text(t("install.too_big"))
        return

    await message.edit_text(t("install.scanning"))
    buffer = await reply.download(in_memory=True)
    source = buffer.getvalue().decode("utf-8", errors="replace")
    result = scanner.scan(source)
    if result["error"]:
        await message.edit_text(t("install.scan_error", error=html.escape(result["error"])))
        return
    taken = [c for c in result["commands"] if c in HELP]
    if taken:
        used = ", ".join(f"<code>{PREFIX}{c}</code>" for c in taken)
        await message.edit_text(t("install.taken", commands=used))
        return
    findings = result["findings"]
    if findings and not force:
        await message.edit_text(_review(name, findings))
        return

    loader.ADDONS_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    if not loader.load_addon(path):
        reason = loader.FAILED.get(f"addon {name}", t("install.unknown_error"))
        loader.unload_addon(name)
        path.unlink(missing_ok=True)
        await message.edit_text(t("install.load_failed", reason=html.escape(reason)))
        return

    commands = sorted(PLUGINS.get(name, {}).get("commands", {}))
    shown = " ".join(f"<code>{PREFIX}{c}</code>" for c in commands) or t("none")
    note = t("install.forced_note") if findings else ""
    await message.edit_text(t("install.done", name=name, commands=shown, note=note))
    await send_log(client, f"📦 **Addon instalado:** {name}")


@cmd("uninstall", "Quita un addon instalado: .uninstall nombre (dev)")
@dev_only
async def uninstall(client, message):
    parts = (message.text or "").split()
    if len(parts) < 2:
        installed = ", ".join(p.stem for p in loader.addon_files()) or t("none")
        await message.edit_text(t("uninstall.usage", prefix=PREFIX, installed=installed))
        return
    name = parts[1].lower()
    path = loader.ADDONS_DIR / f"{name}.py"
    if not NAME_RE.fullmatch(name) or not path.exists():
        await message.edit_text(t("uninstall.missing", name=html.escape(name)))
        return
    loader.unload_addon(name)
    path.unlink(missing_ok=True)
    await message.edit_text(t("uninstall.done", name=name))
    await send_log(client, f"🗑 **Addon quitado:** {name}")