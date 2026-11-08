# kitdev/plugins/backup.py

import asyncio
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from kitdev import __version__
from kitdev.config import PREFIX
from kitdev.core import backup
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


@cmd("restore", "Restaura un backup: responde al archivo con el comando")
async def restore_cmd(client, message):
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
    shutil.move(downloaded, backup.PENDING)
    await message.edit_text(t("backup.restoring", files=files))
    log.info("Reiniciando para restaurar un backup (%s archivos)", files)
    await client.stop(block=False)
    os.execv(sys.executable, [sys.executable, "-m", "kitdev"])
