"""Private, encrypted backups of local data and staged restoration."""
from contextlib import closing
import asyncio
import threading
import json
import logging
import os
import shutil
import sqlite3
import stat
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath

from kitdev.core import backup_crypto as crypto
from kitdev.core.private_storage import private_directory, private_file, protect_sqlite

log = logging.getLogger("kitdev")
DATA = Path("data")
# Keep the historical pending filename so an upgrade can process a legacy pending restore.
PENDING = Path("restore-pending.tar.gz")
MAX_UNPACKED = 2 * 1024**3
MAX_PAYLOAD = MAX_UNPACKED
MAX_DOWNLOAD = MAX_PAYLOAD + crypto.OVERHEAD
MAX_FILES = 100_000
MAX_OLD = 2
SKIP_SUFFIXES = (".tmp", ".bak", ".corrupt", "-wal", "-shm", "-journal")
SKIP_DIRS = ("cache",)
MARKERS = ("data/state.json", "data/kitdev.sqlite3")
PRIVATE_NAMES = {"credentials.json", "secrets.json", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"}
PRIVATE_DIRS = {".ssh", "secrets", "credentials", "private_keys"}
PRIVATE_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".jks")


class BackupError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def allowed(rel, *, wal=False):
    """Ignore temporary, credential and session files at any depth, not just the data root."""
    parts = [p.lower() for p in rel.parts]
    if not parts or parts[0] in SKIP_DIRS or any(p in PRIVATE_DIRS or p == "__pycache__" for p in parts):
        return False
    name = parts[-1]
    if any(p == ".env" or p.startswith(".env.") for p in parts):
        return False
    if any(".session" in p for p in parts) or name in PRIVATE_NAMES or name.endswith(PRIVATE_SUFFIXES):
        return False
    if name == "autobackup.json":
        return False
    return not name.endswith(SKIP_SUFFIXES) or (wal and name.endswith(".sqlite3-wal"))


def file_safe(path):
    try:
        info = path.lstat()
        return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and (os.name != "posix" or info.st_uid == os.getuid())
    except OSError:
        return False


def _snapshot(source, target):
    protect_sqlite(source)
    private_file(target, create=True)
    src = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=10)
    dst = sqlite3.connect(target, timeout=10)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _add(tar, source, arcname):
    # Add an ordinary file only; do not serialize links, ownership, or loose permissions.
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(source, flags), "rb") as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise BackupError("unsafe")
        entry = tarfile.TarInfo(arcname)
        entry.size = info.st_size
        entry.mode = 0o600
        entry.mtime = int(info.st_mtime)
        tar.addfile(entry, f)
        return entry.size


_creation_lock = threading.Lock()


def create_backup():
    """Only the encrypted .kitbak leaves this function. All intermediate files are private."""
    with _creation_lock:
        return _create_backup()


async def create_async():
    # The worker owns cleanup after cancellation even if the event loop shuts down.
    guard = threading.Lock()
    handoff = {"cancelled": False, "result": None}

    def work():
        with guard:
            if handoff["cancelled"]:
                return None
        result = create_backup()
        with guard:
            if handoff["cancelled"]:
                result[0].unlink(missing_ok=True)
            else:
                handoff["result"] = result
        return result

    job = asyncio.get_running_loop().run_in_executor(None, work)
    try:
        return await asyncio.shield(job)
    except asyncio.CancelledError:
        with guard:
            handoff["cancelled"] = True
            result = handoff["result"]
            if result is not None:
                result[0].unlink(missing_ok=True)
                handoff["result"] = None
        # Retrieve possible worker exceptions instead of leaking an unhandled Future.
        job.add_done_callback(lambda future: future.exception() if not future.cancelled() else None)
        raise


def _create_backup():
    plain = output = None
    count = total = 0
    marker = False
    try:
        crypto.key()
        if DATA.exists() or DATA.is_symlink():
            private_directory(DATA)
        plain = crypto.private_temp(prefix="kitdev-tar-", suffix=".tar.gz")
        output = crypto.private_temp(prefix="kitdev-backup-" + time.strftime("%Y%m%d-%H%M") + "-", suffix=".kitbak")
        with tarfile.open(plain, "w:gz") as tar, tempfile.TemporaryDirectory(prefix="kitdev-snapshot-") as tmp:
            for item in sorted(DATA.rglob("*")) if DATA.is_dir() else []:
                rel = item.relative_to(DATA)
                if not allowed(rel) or not file_safe(item):
                    continue
                source = item
                if item.suffix.lower() == ".sqlite3":
                    source = crypto.private_temp(directory=tmp, suffix=".sqlite3")
                    _snapshot(item.absolute(), source)
                elif rel.as_posix() == "state.json":
                    source = crypto.private_temp(directory=tmp, suffix=".json")
                    data = json.loads(item.read_text(encoding="utf-8"))
                    if not isinstance(data, dict):
                        raise BackupError("bad_data")
                    source.write_text(json.dumps(crypto.clean_settings(data), ensure_ascii=False), encoding="utf-8")
                marker |= rel.as_posix() in ("kitdev.sqlite3", "state.json")
                count += 1
                size = source.stat().st_size
                if count > MAX_FILES or total + size > MAX_UNPACKED:
                    raise BackupError("too_big")
                total += _add(tar, source, "data/" + rel.as_posix())
        if count and not marker:
            raise BackupError("not_kitdev")
        crypto.encrypt(plain, output, crypto.TAR, max_payload=MAX_PAYLOAD)
        return output, count, output.stat().st_size
    except BaseException as exc:
        if output:
            output.unlink(missing_ok=True)
        if isinstance(exc, crypto.CryptoError):
            raise BackupError(exc.code) from None
        raise
    finally:
        if plain:
            plain.unlink(missing_ok=True)


def _safe_member(member):
    raw = member.name
    # PurePosixPath normalises dots and '//' so reject ambiguous raw syntax first.
    parts = raw.rstrip("/").split("/")
    if (not parts or parts[0] != "data" or any(p in ("", ".", "..") for p in parts)
            or "\\" in raw or "\x00" in raw or len(raw) > 2048
            or not (member.isfile() or member.isdir()) or member.size < 0
            or (member.isdir() and member.size != 0)
            or (len(parts) == 1 and member.isfile())):
        raise BackupError("unsafe")
    return tuple(parts)


def _unpack(archive, target, *, legacy=False):
    """Extract manually into a new private directory, never honoring archive permissions or links."""
    names, files, total, members = set(), 0, 0, 0
    markers = set()
    (target / "data").mkdir(mode=0o700)
    try:
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar:
                parts = _safe_member(member)
                members += 1
                total += member.size
                if members > MAX_FILES or total > MAX_UNPACKED:
                    raise BackupError("too_big")
                if parts in names:
                    raise BackupError("unsafe")
                names.add(parts)
                # Legacy copies may contain old session or secret files: don't restore them.
                if len(parts) > 1 and not allowed(PurePosixPath(*parts[1:])):
                    continue
                if legacy and len(parts) > 1 and (
                    parts[1].lower() == "addons" or parts[-1].lower().endswith((".py", ".pyc", ".pyo", ".so"))
                ):
                    continue
                dest = target.joinpath(*parts)
                if member.isdir():
                    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
                    continue
                dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                src = tar.extractfile(member)
                if src is None:
                    raise BackupError("not_tar")
                fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
                with src, os.fdopen(fd, "wb") as out:
                    remaining = member.size
                    while remaining:
                        data = src.read(min(crypto.CHUNK, remaining))
                        if not data:
                            raise BackupError("not_tar")
                        out.write(data)
                        remaining -= len(data)
                files += 1
                if "/".join(parts) in MARKERS:
                    markers.add("/".join(parts))
    except BackupError:
        raise
    except (FileExistsError, NotADirectoryError, IsADirectoryError):
        raise BackupError("unsafe") from None
    except (tarfile.TarError, OSError, EOFError, ValueError):
        raise BackupError("not_tar") from None
    if not markers:
        raise BackupError("not_kitdev")
    try:
        state = target / "data/state.json"
        if state.exists():
            data = json.loads(state.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError
            clean = crypto.clean_legacy_settings if legacy else crypto.clean_settings
            state.write_text(json.dumps(clean(data), ensure_ascii=False), encoding="utf-8")
        db = target / "data/kitdev.sqlite3"
        if db.exists():
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
                conn.execute("PRAGMA trusted_schema=OFF")
                if conn.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    raise ValueError
    except (ValueError, OSError, sqlite3.Error):
        raise BackupError("bad_data") from None
    return files, total


def _unpack_checked(path, target):
    try:
        with crypto.plaintext(path, crypto.TAR, max_payload=MAX_PAYLOAD) as plain:
            return _unpack(plain, target, legacy=not crypto.encrypted(path))
    except crypto.CryptoError as exc:
        raise BackupError(exc.code) from None
    except OSError:
        raise BackupError("not_tar") from None


def inspect(path):
    """Authenticate, validate structure, and verify core state/SQLite before showing confirmation."""
    with tempfile.TemporaryDirectory(prefix="kitdev-inspect-") as tmp:
        return _unpack_checked(path, Path(tmp).absolute())


def stage_pending(path):
    """Privately copy to the local filesystem and publish atomically, without replacing a pending restore."""
    tmp = crypto.private_temp(prefix=".kitdev-pending-", directory=PENDING.parent)
    try:
        if Path(path).stat().st_size > MAX_DOWNLOAD:
            raise BackupError("too_big")
        shutil.copyfile(path, tmp)
        # link is an atomic no-overwrite operation on the same filesystem.
        try:
            os.link(tmp, PENDING)
        except FileExistsError:
            raise BackupError("pending") from None
    finally:
        tmp.unlink(missing_ok=True)


def _prune_old():
    old = sorted((p for p in DATA.parent.glob("data.old-*") if p.is_dir() and not p.is_symlink()), key=lambda p: p.name)
    for folder in old[:-MAX_OLD]:
        shutil.rmtree(folder, ignore_errors=True)


def apply_pending():
    """Validate again at boot, stage on the same filesystem, and keep the old data on failure."""
    if not PENDING.exists() and not PENDING.is_symlink():
        return False
    old = None
    success = False
    try:
        private_file(PENDING)
        if DATA.exists() or DATA.is_symlink():
            private_directory(DATA)
        with tempfile.TemporaryDirectory(prefix=".kitdev-restore-", dir=DATA.parent) as tmp:
            root = Path(tmp).absolute()
            _unpack_checked(PENDING, root)
            if DATA.exists():
                old = DATA.with_name("data.old-" + time.strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(4).hex())
                DATA.rename(old)
            try:
                (root / "data").rename(DATA)
            except BaseException:
                if old and not DATA.exists():
                    old.rename(DATA)
                raise
            success = True
        log.info("Backup restaurado. Tus datos anteriores quedaron en %s", old or "(no había)")
        try:
            _prune_old()
        except OSError:
            log.warning("No se pudieron limpiar los datos anteriores")
    except Exception as exc:
        log.error("No se pudo restaurar el backup: %s", exc.code if isinstance(exc, BackupError) else type(exc).__name__)
        # Keep the failed archive for recovery; do not remove an unrelated existing file.
        failed = PENDING.with_name("restore-pending.failed-" + time.strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(4).hex())
        try:
            PENDING.rename(failed)
        except OSError:
            pass
    finally:
        if success:
            PENDING.unlink(missing_ok=True)
    return success
