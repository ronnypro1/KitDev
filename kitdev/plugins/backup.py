# kitdev/plugins/backup.py

import asyncio
import shutil
import tempfile
import time
from pathlib import Path

from kitdev import __version__
from kitdev.config import PREFIX
from kitdev.core import backup, inline, store, updater
from kitdev.core.decorators import cmd
from kitdev.core.i18n import t
from kitdev.core.logs import log

MAX_DOWNLOAD = backup.MAX_UNPACKED


def _prefix(message):
    return getattr(message, "prefix", PREFIX)


def _size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


@cmd("backup", "Guarda tus datos (ajustes, gban, addons, media) y los envía a Mensajes guardados")
async def backup_cmd(client, message):
    if store.is_remote():
        await message.edit_text(t("backup.remote"))
        return
    await message.edit_text(t("backup.working"))
    path, files, size = await asyncio.to_thread(backup.create_backup)
    try:
        if not files:
            await message.edit_text(t("backup.empty"))
            return
        await client.send_document(
            "me",
            str(path),
            caption=t("backup.caption", version=__version__, files=files, size=_size(size)),
        )
    finally:
        path.unlink(missing_ok=True)
    await message.edit_text(t("backup.done", files=files, size=_size(size)))


@cmd("restore", "Restaura un backup (pide confirmación): responde al archivo con el comando")
async def restore_cmd(client, message):
    if store.is_remote():
        await message.edit_text(t("backup.remote"))
        return
    skip_confirm = "-y" in message.command[1:]  # con -y se restaura sin preguntar
    reply = message.reply_to_message
    document = reply.document if reply else None
    if not document:
        await message.edit_text(t("backup.restore_usage", prefix=_prefix(message)))
        return
    if document.file_size and document.file_size > MAX_DOWNLOAD:
        await message.edit_text(t("backup.err_too_big"))
        return
    await message.edit_text(t("backup.downloading"))
    target = Path(tempfile.gettempdir()) / f"kitdev-restore-{int(time.time())}.tar.gz"
    downloaded = await client.download_media(reply, file_name=str(target))
    if not downloaded:
        await message.edit_text(t("backup.download_fail"))
        return
    try:
        files, _ = await asyncio.to_thread(backup.inspect, downloaded)
    except backup.BackupError as e:
        Path(downloaded).unlink(missing_ok=True)
        await message.edit_text(t(f"backup.err_{e.code}"))
        return

    async def restore(update=None):
        """Deja el backup pendiente y reinicia: al arrancar se aplica (data/ pasa a data.old-fecha)."""
        shutil.move(downloaded, backup.PENDING)
        log.info("Reiniciando para restaurar un backup (%s archivos)", files)
        task = asyncio.create_task(_restart_soon(client))  # tras dejar que se muestre el último aviso
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        return t("backup.restoring", files=files)

    if skip_confirm:
        await message.edit_text(t("backup.restoring", files=files))
        await restore()
        return
    # Si nadie responde, el archivo descargado no se queda en la carpeta temporal
    asyncio.get_running_loop().call_later(inline.CONFIRM_TTL + 5, lambda: Path(downloaded).unlink(missing_ok=True))
    asked = await inline.ask_confirm(
        client,
        message,
        t("backup.confirm", files=files, keep=backup.MAX_OLD),
        restore,
        yes_label=t("backup.yes_btn"),
        no_label=t("backup.no_btn"),
        cancelled_text=t("backup.cancelled"),
        working_text=t("backup.restoring", files=files),
    )
    if not asked:
        Path(downloaded).unlink(missing_ok=True)
        await message.edit_text(t("backup.need_yes", prefix=_prefix(message), cmd=message.command[0]))


_tasks = set()


async def _restart_soon(client):
    await asyncio.sleep(2)
    await updater.restart_process(client, "restaurar un backup")
