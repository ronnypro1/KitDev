# kitdev/core/backup.py

"""Copia de seguridad y restauración de los datos de KitDev (carpeta data/).

El backup es un .tar.gz con data/ (la base SQLite se copia con la API de respaldo de SQLite, así
queda consistente aunque el userbot esté corriendo). No incluye el .env: ahí está tu sesión.

Restaurar no se hace con el userbot corriendo (la base está abierta): el archivo se deja en
`restore-pending.tar.gz` y se aplica al arrancar, antes de cargar nada. Tus datos anteriores se
guardan en `data.old-<fecha>`.
"""

import logging
import shutil
import sqlite3
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath

log = logging.getLogger("kitdev")

DATA = Path("data")
PENDING = Path("restore-pending.tar.gz")
TMP = Path("restore-tmp")
MAX_UNPACKED = 2 * 1024**3  # tope de tamaño descomprimido (protege de archivos bomba)
MAX_OLD = 2  # cuántas carpetas data.old-* se conservan
SKIP_SUFFIXES = (".tmp", ".bak", ".corrupt", "-wal", "-shm")
SKIP_DIRS = ("cache",)  # data/cache se regenera sola: no hace falta guardarla
MARKERS = ("data/state.json", "data/kitdev.sqlite3")  # uno de estos debe estar para ser un backup de KitDev


class BackupError(Exception):
    """El archivo no sirve. `code` es: not_tar, unsafe, too_big o not_kitdev."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _snapshot(source, target):
    src, dst = sqlite3.connect(source), sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def create_backup():
    """Crea el .tar.gz en la carpeta temporal. Devuelve (ruta, nº de archivos, tamaño en bytes)."""
    path = Path(tempfile.gettempdir()) / f"kitdev-backup-{time.strftime('%Y%m%d-%H%M')}.tar.gz"
    count = 0
    with tarfile.open(path, "w:gz") as tar, tempfile.TemporaryDirectory() as tmp:
        for item in sorted(DATA.rglob("*")) if DATA.is_dir() else []:
            if not item.is_file() or item.name.endswith(SKIP_SUFFIXES) or item.relative_to(DATA).parts[0] in SKIP_DIRS:
                continue
            arcname = "data/" + item.relative_to(DATA).as_posix()
            source = item
            if item.suffix == ".sqlite3":
                source = Path(tmp) / item.name
                _snapshot(item, source)
            tar.add(source, arcname=arcname, recursive=False)
            count += 1
    return path, count, path.stat().st_size


def inspect(path):
    """Revisa que el archivo sea un backup seguro de KitDev. Devuelve (archivos, bytes descomprimidos)."""
    names, total, files = set(), 0, 0
    try:
        with tarfile.open(path, "r:gz") as tar:
            for member in tar:
                parts = PurePosixPath(member.name).parts
                if member.name.startswith("/") or ".." in parts or not parts or parts[0] != "data":
                    raise BackupError("unsafe")
                if not (member.isfile() or member.isdir()):
                    raise BackupError("unsafe")  # enlaces, dispositivos...
                total += member.size
                if total > MAX_UNPACKED:
                    raise BackupError("too_big")
                files += member.isfile()
                names.add(member.name.rstrip("/"))
    except (tarfile.TarError, OSError, EOFError):
        raise BackupError("not_tar")
    if not any(marker in names for marker in MARKERS):
        raise BackupError("not_kitdev")
    return files, total


def _extract(path, target):
    with tarfile.open(path, "r:gz") as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(target, filter="data")
        else:
            tar.extractall(target)


def _prune_old():
    old = sorted(DATA.parent.glob("data.old-*"), key=lambda p: p.name)
    for folder in old[:-MAX_OLD]:
        shutil.rmtree(folder, ignore_errors=True)


def apply_pending():
    """Si hay un backup pendiente, lo aplica. Se llama al arrancar, antes de cargar plugins."""
    if not PENDING.exists():
        return
    old = None
    try:
        inspect(PENDING)
        shutil.rmtree(TMP, ignore_errors=True)
        TMP.mkdir()
        _extract(PENDING, TMP)
        if DATA.exists():
            old = DATA.with_name(f"data.old-{time.strftime('%Y%m%d-%H%M%S')}")
            DATA.rename(old)
        (TMP / "data").rename(DATA)
        log.info("Backup restaurado. Tus datos anteriores quedaron en %s", old or "(no había)")
        _prune_old()
    except Exception as e:
        log.error("No se pudo restaurar el backup: %s", e)
        if old and not DATA.exists():
            old.rename(DATA)  # se devuelven los datos que había
        try:
            PENDING.replace(PENDING.with_name("restore-pending.failed"))
        except OSError:
            pass
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
        PENDING.unlink(missing_ok=True)
