# kitdev/plugins/backup.py

import asyncio
import tempfile
from pathlib import Path

from kitdev import __version__
from kitdev.core import cmdprefix
from kitdev.core import backup, backup_crypto as crypto, dbexport, inline, portable_backup, store, updater
from kitdev.core.decorators import cmd
from kitdev.core.access import actor_id, chat_id
from kitdev.core.i18n import t
from kitdev.core.logs import log

MAX_DOWNLOAD = backup.MAX_DOWNLOAD


def _prefix(message):
    return getattr(message, "prefix", cmdprefix.current())


def _size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def _saved_owner(client, message):
    owner = getattr(getattr(client, "me", None), "id", None)
    return owner if owner is not None and actor_id(message) == owner and chat_id(message) == owner and not getattr(message, "sudo_level", None) else None


@cmd("backup", "SQLite: copia portátil de datos; backup encrypted para copia completa cifrada")
async def backup_cmd(client, message):
    args = [arg.lower() for arg in message.command[1:]]
    if args not in ([], ["portable"], ["encrypted"]):
        await message.edit_text(t("backup.portable_usage", prefix=_prefix(message)))
        return
    if store.is_remote():
        if args == ["portable"]:
            await message.edit_text(t("backup.portable_sqlite"))
            return
        await _backup_remote(client, message)
        return
    if args != ["encrypted"]:
        await _backup_portable(client, message, explicit=args == ["portable"])
        return
    await message.edit_text(t("backup.working"))
    try:
        path, files, size = await backup.create_async()
    except backup.BackupError as exc:
        await message.edit_text(t(f"backup.err_{exc.code}"))
        return
    except Exception as exc:
        log.warning("No pude crear el backup: %s", type(exc).__name__)
        await message.edit_text(t("backup.err_create"))
        return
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


async def _backup_portable(client, message, *, explicit):
    owner = _saved_owner(client, message)
    if owner is None:
        await message.edit_text(t("backup.portable_saved", prefix=_prefix(message)))
        return

    async def export(update=None):
        try:
            path, rows, size = await portable_backup.create(owner)
            try:
                await client.send_document("me", str(path), caption=t("backup.portable_caption", rows=rows, size=_size(size)))
            finally:
                path.unlink(missing_ok=True)
            return t("backup.portable_done", rows=rows)
        except Exception as exc:
            log.warning("Portable backup failed: %s", type(exc).__name__)
            return t("backup.err_create")

    if explicit:
        await message.edit_text(t("backup.working"))
        await message.edit_text(await export())
        return
    asked = await inline.ask_confirm(
        client, message, t("backup.portable_offer"), export,
        yes_label=t("backup.portable_export_btn"), no_label=t("backup.no_btn"),
        cancelled_text=t("backup.cancelled"), working_text=t("backup.working"),
    )
    if not asked:
        await message.edit_text(t("backup.portable_explicit", prefix=_prefix(message)))


async def _restore_portable(client, message, reply):
    owner = _saved_owner(client, message)
    if owner is None:
        await message.edit_text(t("backup.portable_saved", prefix=_prefix(message)))
        return
    if store.is_remote():
        await message.edit_text(t("backup.portable_sqlite"))
        return
    if reply.document.file_size and reply.document.file_size > portable_backup.MAX_FILE:
        await message.edit_text(t("backup.err_too_big"))
        return
    await message.edit_text(t("backup.downloading"))
    try:
        with tempfile.TemporaryDirectory(prefix="kitdev-portable-") as folder:
            target = Path(folder) / "input.kitdb"
            downloaded = await client.download_media(reply, file_name=str(target))
            if not downloaded or Path(downloaded).absolute() != target.absolute():
                await message.edit_text(t("backup.download_fail"))
                return
            export = await asyncio.to_thread(portable_backup.read, target, owner)
    except (dbexport.ExportError, OSError):
        await message.edit_text(t("backup.portable_invalid"))
        return

    async def restore(update=None):
        try:
            await portable_backup.apply(export)
        except Exception as exc:
            log.warning("Portable restore failed: %s", type(exc).__name__)
            return t("backup.portable_failed")
        task = asyncio.create_task(_restart_soon(client))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        return t("backup.portable_restored", rows=export.rows)

    # Portable files are not authenticated: never allow -y or automatic restore.
    asked = await inline.ask_confirm(
        client, message, t("backup.portable_confirm", rows=export.rows), restore,
        yes_label=t("backup.yes_btn"), no_label=t("backup.no_btn"),
        cancelled_text=t("backup.cancelled"), working_text=t("backup.portable_working"),
    )
    if not asked:
        await message.edit_text(t("backup.legacy_need_confirm", prefix=_prefix(message), cmd=message.command[0]))


@cmd("restore", "Restaura un backup (pide confirmación): responde al archivo con el comando")
async def restore_cmd(client, message):
    reply = message.reply_to_message
    document = reply.document if reply else None
    if document and (document.file_name or "").lower().endswith(portable_backup.SUFFIX):
        await _restore_portable(client, message, reply)
        return
    if store.is_remote():
        await _restore_remote(client, message)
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
    # A private per-download directory prevents predictable names, symlink races
    # and accidentally overwriting another restore's file.
    directory = tempfile.mkdtemp(prefix="kitdev-restore-")
    target = Path(directory) / "download.kitbak"
    try:
        downloaded = await client.download_media(reply, file_name=str(target))
        if not downloaded or Path(downloaded).absolute() != target.absolute():
            crypto.cleanup_download(directory)
            await message.edit_text(t("backup.download_fail"))
            return
        legacy = not crypto.encrypted(target)
        if legacy and (document.file_name or "").lower().endswith(".kitbak"):
            raise backup.BackupError("format")
        files, _ = await asyncio.to_thread(backup.inspect, target)
    except backup.BackupError as e:
        recovery_saved = False
        try:
            owner = getattr(getattr(client, "me", None), "id", None)
            if (e.code == "auth" and owner is not None and actor_id(message) == owner
                    and chat_id(message) == owner and not getattr(message, "sudo_level", None)):
                from kitdev.core.backup_recovery import remember
                await asyncio.to_thread(remember, target)
                recovery_saved = True
        except (OSError, backup.BackupError, crypto.CryptoError):
            log.warning("No se pudo guardar la copia cifrada para recuperación local")
        finally:
            crypto.cleanup_download(directory)
        await message.edit_text(t("backup.recovery_saved" if recovery_saved else f"backup.err_{e.code}"))
        return
    except BaseException:
        crypto.cleanup_download(directory)
        raise

    async def restore(update=None):
        """Leave a private pending file and restart only if staging succeeded."""
        try:
            await asyncio.to_thread(backup.stage_pending, target)
        except backup.BackupError as e:
            return t(f"backup.err_{e.code}")
        except Exception as exc:
            log.warning("No pude preparar la restauración: %s", type(exc).__name__)
            return t("backup.err_create")
        finally:
            crypto.cleanup_download(directory)
        log.info("Reiniciando para restaurar un backup (%s archivos)", files)
        task = asyncio.create_task(_restart_soon(client))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        return t("backup.restoring", files=files)

    if skip_confirm and not legacy:
        await message.edit_text(await restore())
        return
    # Si nadie responde, el archivo descargado no se queda en la carpeta temporal
    asyncio.get_running_loop().call_later(inline.CONFIRM_TTL + 5, crypto.cleanup_download, directory)
    asked = await inline.ask_confirm(
        client,
        message,
        t("backup.confirm", files=files, keep=backup.MAX_OLD) + ("\n\n" + t("backup.legacy_notice") if legacy else ""),
        restore,
        yes_label=t("backup.yes_btn"),
        no_label=t("backup.no_btn"),
        cancelled_text=t("backup.cancelled"),
        working_text=t("backup.restoring", files=files),
    )
    if not asked:
        crypto.cleanup_download(directory)
        await message.edit_text(t("backup.legacy_need_confirm" if legacy else "backup.need_yes", prefix=_prefix(message), cmd=message.command[0]))


async def _backup_remote(client, message):
    """Con MongoDB o PostgreSQL: exporta las tablas y los ajustes a un .kitbak cifrado en Mensajes guardados."""
    await message.edit_text(t("backup.r_working"))
    try:
        path, rows, size, settings = await dbexport.create()
    except dbexport.ExportError as exc:
        await message.edit_text(t(f"backup.r_err_{exc.code}"))
        return
    except Exception as exc:
        log.warning("No pude crear la copia remota: %s", type(exc).__name__)
        await message.edit_text(t("backup.err_create"))
        return
    try:
        if not rows and not settings:
            await message.edit_text(t("backup.r_empty"))
            return
        await client.send_document(
            "me", str(path), caption=t("backup.r_caption", version=__version__, rows=rows, size=_size(size))
        )
    finally:
        path.unlink(missing_ok=True)
    await message.edit_text(t("backup.r_done", rows=rows, size=_size(size)))


async def _restore_remote(client, message):
    skip_confirm = "-y" in message.command[1:]
    reply = message.reply_to_message
    document = reply.document if reply else None
    if not document:
        await message.edit_text(t("backup.restore_usage", prefix=_prefix(message)))
        return
    if document.file_size and document.file_size > dbexport.MAX_FILE:
        await message.edit_text(t("backup.r_err_too_big"))
        return
    await message.edit_text(t("backup.downloading"))
    directory = tempfile.mkdtemp(prefix="kitdev-db-restore-")
    target = Path(directory) / "download.kitbak"
    try:
        downloaded = await client.download_media(reply, file_name=str(target))
        if not downloaded or Path(downloaded).absolute() != target.absolute():
            await message.edit_text(t("backup.download_fail"))
            return
        legacy = not crypto.encrypted(target)
        if legacy and (document.file_name or "").lower().endswith(".kitbak"):
            raise dbexport.ExportError("format")
        export = await asyncio.to_thread(dbexport.read, target)
    except dbexport.ExportError as e:
        await message.edit_text(t(f"backup.r_err_{e.code}"))
        return
    finally:
        crypto.cleanup_download(directory)

    async def restore(update=None):
        """Guarda una copia de lo actual, reemplaza las tablas y reinicia (la memoria ya no coincide con la base)."""
        if update:
            await update(t("backup.r_saving"))
        try:
            # Keep the same pre-restore snapshot in memory and in the encrypted
            # recovery file. MongoDB can use it immediately if a write fails.
            data = await dbexport.snapshot()
            previous = dbexport.Export(data["tables"], data["settings"])
            path, rows, _ = await asyncio.to_thread(dbexport.write, data)
            try:
                await client.send_document("me", str(path), caption=t("backup.r_safety_caption", rows=rows))
            finally:
                path.unlink(missing_ok=True)
        except Exception as e:
            log.error("No pude guardar la copia previa a restaurar: %s", type(e).__name__)
            return t("backup.r_safety_fail")
        if update:
            await update(t("backup.r_restoring", rows=export.rows))
        result = await dbexport.apply_with_rollback(export, previous)
        if result != "restored":
            return t(f"backup.r_{result}")
        task = asyncio.create_task(_restart_soon(client))  # tras dejar que se muestre el último aviso
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
        return t("backup.r_done_restart", rows=export.rows)

    if skip_confirm and not legacy:
        await message.edit_text(t("backup.r_restoring", rows=export.rows))
        await message.edit_text(await restore())
        return
    asked = await inline.ask_confirm(
        client,
        message,
        t("backup.r_confirm", rows=export.rows, tables=len(export.tables)) + ("\n\n" + t("backup.legacy_notice") if legacy else ""),
        restore,
        yes_label=t("backup.yes_btn"),
        no_label=t("backup.no_btn"),
        cancelled_text=t("backup.cancelled"),
        working_text=t("backup.r_restoring", rows=export.rows),
    )
    if not asked:
        await message.edit_text(t("backup.legacy_need_confirm" if legacy else "backup.need_yes", prefix=_prefix(message), cmd=message.command[0]))


_tasks = set()


async def _restart_soon(client):
    await asyncio.sleep(2)
    await updater.restart_process(client, "restaurar un backup")

