"""Versioned, authenticated backup envelope. Keys are never stored in data/ or archives."""
import base64
import binascii
from contextlib import contextmanager
import getpass
import hashlib
import sys
import os
from pathlib import Path
import re
import secrets
import stat
import tempfile

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

KEY_NAME = "BACKUP_ENCRYPTION_KEY"
MAGIC = b"KITDEV-BACKUP\x00"
VERSION = b"\x01"
TAR = b"T"
DB = b"D"
NONCE_SIZE = 12
TAG_SIZE = 16
HEADER_SIZE = len(MAGIC) + 2 + NONCE_SIZE
OVERHEAD = HEADER_SIZE + TAG_SIZE
CHUNK = 1024 * 1024


# These belong in .env or the host's secret store, never in backed-up settings.
# The assistant's generated bot_token is intentionally retained *only inside encrypted
# backups* so the existing assistant can be recovered on migration.
_EXCLUDED_SETTINGS = {"session_string", "api_hash", "backup_encryption_key", "database_url",
                      "mongo_uri", "github_token", "gh_token", "kitdev_token", "kitdev_git_token", "dev_key"}

def clean_settings(value):
    if isinstance(value, dict):
        return {k: clean_settings(v) for k, v in value.items() if k.casefold() not in _EXCLUDED_SETTINGS}
    if isinstance(value, list):
        return [clean_settings(v) for v in value]
    return value


def clean_legacy_settings(value):
    """Unauthenticated archives cannot grant new custom-channel or assistant trust."""
    cleaned = clean_settings(value)
    if isinstance(cleaned, dict):
        blocked = {"bot_token", "bot_username", "addon_custom_channels", "addons_custom_sources"}
        return {k: v for k, v in cleaned.items() if k.casefold() not in blocked}
    return cleaned


class CryptoError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def decode_key(value):
    # 32 random bytes, URL-safe unpadded base64 (or its canonical padded form).
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}=?", value):
        raise CryptoError("key_invalid" if value else "key_missing")
    try:
        raw = base64.urlsafe_b64decode(value.rstrip("=") + "=")
    except (ValueError, binascii.Error):
        raise CryptoError("key_invalid") from None
    if len(raw) != 32 or base64.urlsafe_b64encode(raw).decode().rstrip("=") != value.rstrip("="):
        raise CryptoError("key_invalid")
    return raw


def key():
    # config loads .env once, including external environment secrets on hosted services.
    from kitdev import config  # noqa: F401
    return decode_key(os.environ.get(KEY_NAME, "").strip())


def scope_tag():
    """Public, domain-separated identifier for a high-entropy backup key, not the key itself."""
    return "#kitdev2_" + hashlib.sha256(b"KitDev backup scope v1\x00" + key()).hexdigest()[:32]


def status():
    try:
        key()
        return "ready"
    except CryptoError as exc:
        return exc.code


def new_key():
    return secrets.token_urlsafe(32)


def private_temp(*, prefix="kitdev-", suffix="", directory=None):
    # mkstemp uses O_EXCL and 0600, even with an open umask.
    fd, name = tempfile.mkstemp(prefix=prefix, suffix=suffix, dir=directory)
    os.close(fd)
    return Path(name)


def encrypted(path):
    with Path(path).open("rb") as f:
        return f.read(len(MAGIC)) == MAGIC


def encrypt(source, target, kind, *, max_payload):
    k = key()  # no unencrypted uploads if a key is missing or malformed
    if kind not in (TAR, DB):
        raise ValueError("invalid kind")
    if Path(source).stat().st_size > max_payload:
        raise CryptoError("too_big")
    nonce = secrets.token_bytes(NONCE_SIZE)
    header = MAGIC + VERSION + kind + nonce
    enc = Cipher(algorithms.AES(k), modes.GCM(nonce)).encryptor()
    enc.authenticate_additional_data(header)
    total = 0
    try:
        with Path(source).open("rb") as src, Path(target).open("wb") as dst:
            dst.write(header)
            while chunk := src.read(CHUNK):
                total += len(chunk)
                if total > max_payload:
                    raise CryptoError("too_big")
                dst.write(enc.update(chunk))
            dst.write(enc.finalize())
            dst.write(enc.tag)
    except BaseException:
        Path(target).unlink(missing_ok=True)
        raise


@contextmanager
def plaintext(path, kind, *, max_payload, recovery_key=None):
    """Only yield authenticated data. Legacy archives are readable, but are never generated anew."""
    path = Path(path)
    size = path.stat().st_size
    if size > max_payload + OVERHEAD:
        raise CryptoError("too_big")
    with path.open("rb") as src:
        magic = src.read(len(MAGIC))
        if magic != MAGIC:
            if size > max_payload:
                raise CryptoError("too_big")
            yield path
            return
        rest = src.read(2 + NONCE_SIZE)
        header = magic + rest
        if len(header) != HEADER_SIZE or rest[:1] != VERSION:
            raise CryptoError("format")
        if rest[1:2] != kind:
            raise CryptoError("wrong_kind")
        length = size - OVERHEAD
        if length < 0 or length > max_payload:
            raise CryptoError("format" if length < 0 else "too_big")
        k = key() if recovery_key is None else decode_key(recovery_key)
        src.seek(-TAG_SIZE, os.SEEK_END)
        tag = src.read(TAG_SIZE)
        src.seek(HEADER_SIZE)
        dec = Cipher(algorithms.AES(k), modes.GCM(rest[2:], tag)).decryptor()
        dec.authenticate_additional_data(header)
        target = private_temp(prefix="kitdev-decrypt-")
        try:
            with target.open("wb") as dst:
                remaining = length
                while remaining:
                    chunk = src.read(min(CHUNK, remaining))
                    if not chunk:
                        raise CryptoError("auth")
                    remaining -= len(chunk)
                    dst.write(dec.update(chunk))
                try:
                    dst.write(dec.finalize())
                except InvalidTag:
                    raise CryptoError("auth") from None
            # No caller can read the decrypted payload until the tag has been checked.
            yield target
        finally:
            target.unlink(missing_ok=True)


def cleanup_download(directory):
    import shutil
    shutil.rmtree(directory, ignore_errors=True)


def save_key(path, value):
    """Atomically insert a key into an existing, owned .env; don't overwrite a live key."""
    decode_key(value)
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise CryptoError("env_unsafe")
    info = path.lstat()
    if os.name == "posix" and (info.st_uid != os.getuid() or info.st_nlink != 1 or not stat.S_ISREG(info.st_mode)):
        raise CryptoError("env_unsafe")
    from dotenv import dotenv_values
    existing = dotenv_values(path).get(KEY_NAME)
    if existing:
        decode_key(existing)
        return False
    return _write_env(path, info, {KEY_NAME: value})


def _write_env(path, info, values):
    """Rewrite only named entries and refuse duplicates; atomic private replacement."""
    content = path.read_text(encoding="utf-8")
    for name, value in values.items():
        lines = content.splitlines(keepends=True)
        pattern = r"^\s*(?:export\s+)?" + name + r"\s*="
        if sum(bool(re.match(pattern, line)) for line in lines) > 1:
            raise CryptoError("env_unsafe")
        content = "".join(line for line in lines if not re.match(
            r"^\s*(?:#\s*)?(?:export\s+)?" + name + r"\s*=", line))
        if content and not content.endswith("\n"):
            content += "\n"
        content += name + "=" + value + "\n"
    tmp = private_temp(prefix=".kitdev-env-", directory=path.parent)
    try:
        with tmp.open("w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        changed = path.lstat()
        if (changed.st_dev, changed.st_ino, changed.st_mtime_ns, changed.st_size) != (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size):
            raise CryptoError("env_unsafe")
        os.replace(tmp, path)
        return True
    finally:
        tmp.unlink(missing_ok=True)


def setup():
    """Local terminal only: reuse a saved key on migration or create a new one."""
    from dotenv import dotenv_values
    language = os.environ.get("KITDEV_LANG", "es")
    messages = {
        "es": ("Clave de backups ya configurada; no se cambió.", "Clave existente para migrar (Enter = generar una nueva): ",
               "Clave guardada en .env. Conserva BACKUP_ENCRYPTION_KEY en un gestor seguro; nunca por Telegram.",
               "No se pudo configurar la clave. Revisa el .env privado y no borres una clave existente."),
        "en": ("Backup key already configured; unchanged.", "Existing migration key (Enter = generate a new one): ",
               "Key saved in .env. Keep BACKUP_ENCRYPTION_KEY in a secure manager; never in Telegram.",
               "Could not configure the key. Check the private .env and don't delete an existing key."),
        "pt": ("Chave de backup já configurada; mantida.", "Chave existente para migração (Enter = gerar uma nova): ",
               "Chave salva no .env. Guarde BACKUP_ENCRYPTION_KEY num gestor seguro; nunca no Telegram.",
               "Não foi possível configurar a chave. Verifique o .env privado e não apague uma chave existente."),
    }
    msg = messages.get(language, messages["en"])
    path = Path(".env")
    try:
        if path.is_symlink() or not path.is_file():
            raise CryptoError("env_unsafe")
        existing = dotenv_values(path).get(KEY_NAME) or os.environ.get(KEY_NAME)
        if existing:
            decode_key(existing)
            print(msg[0])
            return 0
        import sys
        if not sys.stdin.isatty():
            raise CryptoError("env_unsafe")
        supplied = getpass.getpass(msg[1]).strip()
        save_key(path, supplied or new_key())
        print(msg[2])
        return 0
    except (CryptoError, OSError, EOFError, KeyboardInterrupt):
        print(msg[3])
        return 1


def _local_data_present(root):
    data = root / "data"
    return (data.is_symlink() or (data.exists() and not data.is_dir())
            or any(p.is_file() or p.is_symlink() for p in data.rglob("*"))
            or any(root.glob("restore-pending*")) or any(root.glob("data.old-*")))


def set_mode(path, mode, supplied=None):
    """Explicit fresh/restore choice. Never replace a key over an existing database."""
    from dotenv import dotenv_values
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
        raise CryptoError("env_unsafe")
    config = dotenv_values(path)
    existing = config.get(KEY_NAME) or os.environ.get(KEY_NAME)
    populated = (_local_data_present(path.parent) or
                 bool(config.get("DATABASE_URL") or config.get("MONGO_URI")
                      or os.environ.get("DATABASE_URL") or os.environ.get("MONGO_URI")))
    if mode not in {"new", "restore"}:
        raise CryptoError("mode_invalid")
    if mode == "new" and populated:
        raise CryptoError("data_exists")
    value = new_key() if mode == "new" else (supplied or existing)
    decode_key(value)
    if populated and (not existing or decode_key(existing) != decode_key(value)):
        raise CryptoError("data_exists")
    # Retain a replaced key locally, not in data/ or a Telegram backup.
    if existing and existing.rstrip("=") != value.rstrip("="):
        decode_key(existing)
        old = private_temp(prefix=".env.backup-key-", directory=path.parent)
        with old.open("w", encoding="utf-8") as f:
            f.write(KEY_NAME + "=" + existing + "\n")
            f.flush()
            os.fsync(f.fileno())
    _write_env(path, info, {KEY_NAME: value, "AUTO_RESTORE": "false" if mode == "new" else "true"})


def setup_mode(*, installing=False):
    from dotenv import dotenv_values
    path = Path(".env")
    lang = os.environ.get("KITDEV_LANG", "es")
    messages = {
        "es": ("Configuración de datos", "Restaurar instalación anterior", "Crear instalación nueva (sin restaurar)", "Cancelar",
               "Elige 1, 2 o 3: ", "Confirma comenzar de cero sin borrar copias anteriores [s/N]: ",
               "Clave original (Enter = conservar la configurada): ", "Configuración guardada en .env. Antes de perder acceso al VPS, detén KitDev y usa kitdev backup-show-key para guardar tu clave en un gestor seguro fuera de Telegram.",
               "No se cambió la configuración: datos existentes, clave inválida o archivo no seguro."),
        "en": ("Data setup", "Restore previous installation", "Create new installation (no restore)", "Cancel",
               "Choose 1, 2 or 3: ", "Confirm starting fresh without deleting previous backups [y/N]: ",
               "Original key (Enter = keep configured key): ", "Configuration saved in .env. Before losing VPS access, stop KitDev and use kitdev backup-show-key to save your key in a secure password manager outside Telegram.",
               "Configuration unchanged: existing data, invalid key or unsafe file."),
        "pt": ("Configuração de dados", "Restaurar instalação anterior", "Criar instalação nova (sem restaurar)", "Cancelar",
               "Escolha 1, 2 ou 3: ", "Confirma começar do zero sem apagar backups anteriores [s/N]: ",
               "Chave original (Enter = manter a configurada): ", "Configuração salva no .env. Guarde a chave fora do Telegram.",
               "Configuração inalterada: dados existentes, chave inválida ou arquivo inseguro."),
    }
    msg = messages.get(lang, messages["en"])
    try:
        if not sys.stdin.isatty() or path.is_symlink() or not path.is_file():
            raise CryptoError("env_unsafe")
        config = dotenv_values(path)
        if installing and (_local_data_present(path.parent) or config.get("DATABASE_URL") or config.get("MONGO_URI")):
            return setup()
        print(f"\n{msg[0]}\n  1) {msg[1]}\n  2) {msg[2]}\n  3) {msg[3]}")
        choice = input(msg[4]).strip()
        if choice == "1":
            set_mode(path, "restore", getpass.getpass(msg[6]).strip())
        elif choice == "2":
            if input(msg[5]).strip().lower() not in {"s", "si", "sí", "sim", "y", "yes"}:
                return 1
            set_mode(path, "new")
        else:
            return 1
        print(msg[7])
        return 0
    except (CryptoError, OSError, EOFError, KeyboardInterrupt):
        print(msg[8])
        return 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("--recover", "--show-key"):
        # Import under the canonical module name so backup and this CLI share the same
        # CryptoError class and configuration.
        from kitdev.core import backup_recovery
        return backup_recovery.main(sys.argv[1:])
    return (setup_mode(installing="--install-mode" in sys.argv)
            if "--mode" in sys.argv or "--install-mode" in sys.argv else setup())


if __name__ == "__main__":
    raise SystemExit(main())

