# kitdev/plugins/addons.py

import html

from kitdev.config import ADDONS_CHANNEL
from kitdev.core import cmdprefix
from kitdev.core import addons, loader
from kitdev.core.decorators import cmd
from kitdev.core.devmode import dev_only
from kitdev.core.i18n import t


def _line(name, kind, data):
    if kind == "new":
        return t("addons.line_new", name=name, commands=html.escape(data or "-"))
    if kind == "updated":
        return t("addons.line_updated", name=name)
    why, extra = data
    reason = t(f"addons.r_{why}", extra=html.escape(str(extra or "")), prefix=cmdprefix.current())
    return t("addons.line_skip", name=html.escape(name), reason=reason)


@dev_only
async def _sync(client, message):
    if not addons.enabled():
        await message.edit_text(t("addons.sync_off", prefix=cmdprefix.current()))
        return
    await message.edit_text(t("addons.syncing", channel=ADDONS_CHANNEL))
    try:
        results = await addons.run(client)
    except addons.SyncError as e:
        await message.edit_text(t("addons.sync_error", channel=ADDONS_CHANNEL, error=html.escape(str(e))))
        return
    if not results:
        await message.edit_text(t("addons.sync_none"))
        return
    lines = "\n".join(_line(*item) for item in results)
    await message.edit_text(t("addons.sync_done", lines=lines))


@dev_only
async def _install(client, message):
    name = message.command[2].lower()
    if not addons.NAME_RE.fullmatch(name):
        await message.edit_text(t("addons.bad_name"))
        return
    if not addons.clear_removed(name) and (loader.ADDONS_DIR / f"{name}.py").exists():
        await message.edit_text(t("addons.already", name=name))
        return
    await _sync(client, message)


@cmd("addons", "Muestra los addons instalados y busca nuevos en el canal oficial")
async def addons_cmd(client, message):
    args = [a.lower() for a in message.command[1:]]
    if args[:1] == ["sync"]:
        await _sync(client, message)
        return
    if args[:1] == ["install"]:
        if len(args) < 2:
            await message.edit_text(t("addons.install_usage", prefix=cmdprefix.current()))
            return
        await _install(client, message)
        return
    tracked = addons._tracked()
    names = [path.stem for path in loader.addon_files()]
    shown = ", ".join(f"<code>{n}</code>" + (" 🌐" if n in tracked else "") for n in names) or t("none")
    on = addons.enabled()
    hint = "" if on else "\n\n" + t("addons.off_hint", prefix=cmdprefix.current())
    await message.edit_text(
        t(
            "addons.status",
            channel=ADDONS_CHANNEL,
            state=t("state.on") if on else t("state.off"),
            count=len(names),
            list=shown,
            prefix=cmdprefix.current(),
            hint=hint,
        )
    )
