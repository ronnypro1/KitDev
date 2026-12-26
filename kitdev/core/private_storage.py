"""Private local data and SQLite companion files (POSIX)."""
import os
import stat
from pathlib import Path


class StoragePrivacyError(RuntimeError):
    """An unsafe local data path must not be opened or followed."""


def private_directory(path):
    path = Path(path)
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name != "posix":
        return
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        info = os.fstat(fd)
        if info.st_uid != os.getuid():
            raise StoragePrivacyError("La carpeta de datos debe pertenecer al usuario de KitDev.")
        if stat.S_IMODE(info.st_mode) != 0o700:
            os.fchmod(fd, 0o700)
    except OSError:
        raise StoragePrivacyError("No pude proteger la carpeta de datos de KitDev.") from None
    finally:
        if fd is not None:
            os.close(fd)


def prepare_parent(path):
    parent = Path(path).parent
    # Only tighten KitDev's own data directory, never an arbitrary migration
    # destination's parent (e.g. the user's home or a shared mount).
    if parent.absolute() == Path("data").absolute():
        private_directory(parent)
    else:
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)


def private_file(path, *, create=False):
    """Tighten an owned regular file before use; never follow a final symlink."""
    path = Path(path)
    if os.name != "posix":
        return
    fd = None
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        if create:
            flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CREAT
        fd = os.open(path, flags, 0o600)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise StoragePrivacyError("El archivo de datos no es un archivo privado del usuario de KitDev.")
        if stat.S_IMODE(info.st_mode) != 0o600:
            os.fchmod(fd, 0o600)
    except FileNotFoundError:
        if create:
            raise StoragePrivacyError("No pude crear el archivo privado de KitDev.") from None
    except OSError:
        raise StoragePrivacyError("No pude proteger un archivo privado de KitDev.") from None
    finally:
        if fd is not None:
            os.close(fd)


def protect_sqlite(path, *, create=False):
    path = Path(path)
    prepare_parent(path)
    # Check existing sidecars before SQLite can follow/open them.
    for suffix in ("-wal", "-shm", "-journal"):
        private_file(str(path) + suffix)
    private_file(path, create=create)
