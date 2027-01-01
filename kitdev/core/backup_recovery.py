"""Offline recovery of a SQLite backup encrypted with another installation's key."""
import getpass
import os
from pathlib import Path
import shutil
import sys

from kitdev.core import backup, backup_crypto as crypto
from kitdev.core.runtime_lock import RuntimeLockError, instance_lock
from kitdev.core.private_storage import StoragePrivacyError
from datetime import datetime

RECOVERY = Path(".kitdev-recovery.kitbak")


def remember(source):
    """Keep at most one encrypted candidate, never a key or plaintext."""
    if not backup.file_safe(Path(source)) or not crypto.encrypted(source):
        raise backup.BackupError("format")
    if Path(source).stat().st_size > backup.MAX_DOWNLOAD:
        raise backup.BackupError("too_big")
    tmp = crypto.private_temp(prefix=".kitdev-recovery-", suffix=".kitbak", directory=RECOVERY.parent)
    try:
        shutil.copyfile(source, tmp)
        os.replace(tmp, RECOVERY)
    finally:
        tmp.unlink(missing_ok=True)


def stage(source, original_key, confirm):
    """Authenticate with the original key, validate and stage using the destination key.

    The destination key and all existing encrypted backups remain unchanged.
    Only the normal startup restore path is allowed to replace data.
    """
    source = Path(source)
    crypto.key()
    if not backup.file_safe(source) or not crypto.encrypted(source):
        raise backup.BackupError("format")
    if backup.PENDING.exists() or backup.PENDING.is_symlink():
        raise backup.BackupError("pending")
    tmp = crypto.private_temp(prefix="kitdev-recovery-", suffix=".kitbak")
    try:
        with crypto.plaintext(source, crypto.TAR, max_payload=backup.MAX_PAYLOAD,
                              recovery_key=original_key) as plain:
            crypto.encrypt(plain, tmp, crypto.TAR, max_payload=backup.MAX_PAYLOAD)
        files, size = backup.inspect(tmp)
        if not confirm(files, size):
            return False
        backup.stage_pending(tmp)
        return True
    finally:
        tmp.unlink(missing_ok=True)


MESSAGES = {
    "es": {
        "show": "La clave de recuperación permite leer tus copias. ¿Mostrarla en esta terminal privada? [s/N]: ",
        "save": "Guárdala en un gestor de contraseñas fuera del VPS. No la envíes por Telegram ni compartas capturas.",
        "recover": "Clave ORIGINAL del respaldo (entrada oculta): ",
        "confirm": "Copia autenticada y validada: {files} archivos. Se reemplazará data/ al arrancar. Se conservarán los datos anteriores. ¿Continuar? [s/N]: ",
        "done": "Restauración preparada. Inicia KitDev normalmente. La clave actual del VPS no cambió.",
        "missing": "No hay copia preparada. Responde al .kitbak con .restore en Mensajes guardados o indica su ruta absoluta.",
        "remote": "Esta recuperación local solo admite SQLite. Para una base remota usa la clave original durante la instalación.",
        "error": "No se preparó la restauración ({code}). No se cambiaron los datos ni la clave actual.",
        "auth": "Clave original incorrecta o archivo alterado. Comprueba la clave; no se puede recuperar sin ella.",
        "terminal": "Usa una terminal privada con KitDev detenido.",
    },
    "en": {
        "show": "The recovery key unlocks your backups. Display it in this private terminal? [y/N]: ",
        "save": "Save it in a password manager outside the VPS. Never send it through Telegram or share screenshots.",
        "recover": "ORIGINAL backup key (hidden input): ",
        "confirm": "Authenticated and validated: {files} files. data/ will be replaced at startup and previous data retained. Continue? [y/N]: ",
        "done": "Restore staged. Start KitDev normally. The current VPS key was not changed.",
        "missing": "No prepared backup. Reply to the .kitbak with .restore in Saved Messages or supply its absolute path.",
        "remote": "This local recovery only supports SQLite. For remote databases import the original key during installation.",
        "error": "Restore not staged ({code}). Current data and key remain unchanged.",
        "auth": "Wrong original key or altered file. Check the key; recovery is impossible without it.",
        "terminal": "Use a private terminal with KitDev stopped.",
    },
    "pt": {
        "show": "A chave de recuperação desbloqueia seus backups. Mostrar neste terminal privado? [s/N]: ",
        "save": "Guarde-a em um gerenciador de senhas fora do VPS. Nunca envie pelo Telegram nem compartilhe capturas.",
        "recover": "Chave ORIGINAL do backup (entrada oculta): ",
        "confirm": "Backup autenticado e validado: {files} arquivos. data/ será substituído ao iniciar; os dados anteriores serão preservados. Continuar? [s/N]: ",
        "done": "Restauração preparada. Inicie o KitDev normalmente. A chave atual do VPS não mudou.",
        "missing": "Nenhum backup preparado. Responda ao .kitbak com .restore em Mensagens salvas ou informe o caminho absoluto.",
        "remote": "Esta recuperação local só aceita SQLite. Para bancos remotos importe a chave original durante a instalação.",
        "error": "Restauração não preparada ({code}). Dados e chave atuais não foram alterados.",
        "auth": "Chave original incorreta ou arquivo alterado. Verifique a chave; sem ela não há recuperação.",
        "terminal": "Use um terminal privado com o KitDev parado.",
    },
}


def main(args):
    msg = MESSAGES.get(os.getenv("KITDEV_LANG", "es"), MESSAGES["en"])
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print(msg["terminal"])
        return 1
    yes = lambda prompt: input(prompt).strip().lower() in {"s", "si", "sí", "sim", "y", "yes"}
    try:
        with instance_lock():
            if args == ["--show-key"]:
                current = crypto.key()
                if not yes(msg["show"]):
                    return 1
                import base64
                print(base64.urlsafe_b64encode(current).decode().rstrip("="))
                print(msg["save"])
                return 0
            if not args or args[0] != "--recover" or len(args) > 2:
                return 1
            from kitdev import config
            if config.DATABASE_URL:
                print(msg["remote"])
                return 1
            supplied = args[1] if len(args) == 2 else ""
            if supplied and not Path(supplied).is_absolute():
                print(msg["missing"])
                return 1
            source = Path(supplied) if supplied else RECOVERY
            if not source.is_file():
                print(msg["missing"])
                return 1
            print(f"{source.name} · {datetime.fromtimestamp(source.stat().st_mtime).isoformat(timespec='seconds')}")
            original = getpass.getpass(msg["recover"]).strip()
            if not stage(source, original, lambda files, size: yes(msg["confirm"].format(files=files))):
                return 1
            # Keep the staged archive; remove only the automatically cached source.
            if not supplied:
                try:
                    RECOVERY.unlink(missing_ok=True)
                except OSError:
                    pass
            print(msg["done"])
            return 0
    except (backup.BackupError, crypto.CryptoError) as exc:
        print(msg["auth"] if exc.code == "auth" else msg["error"].format(code=exc.code))
    except (RuntimeLockError, StoragePrivacyError, OSError, EOFError, KeyboardInterrupt):
        print(msg["terminal"])
    return 1
