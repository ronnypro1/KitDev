"""Single-instance lock for Git checkouts and authenticated managed restarts."""
from __future__ import annotations

from contextlib import contextmanager
import errno
import os
from pathlib import Path
import stat
import sys

ROOT = Path(__file__).resolve().parents[2]
LOCK_NAME = ".kitdev-runtime.lock"
BUSY_EXIT = 75
BLOCKED_EXIT = 78


class RuntimeLockError(RuntimeError):
    pass


@contextmanager
def instance_lock(root: Path = ROOT):
    """One process per POSIX checkout. Never unlink the lock's inode.

    The lock is not stored in data/ (restoring a backup can replace that tree).
    Non-Git container deployments and Windows keep their existing startup behavior.
    """
    if os.name != "posix" or not (root / ".git").exists():
        yield
        return
    import fcntl

    fd = None
    try:
        fd = os.open(root / LOCK_NAME, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise RuntimeLockError("Runtime lock is not a regular file")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (OSError, RuntimeLockError) as exc:
        if fd is not None:
            os.close(fd)
        if isinstance(exc, OSError) and exc.errno in (errno.EACCES, errno.EAGAIN):
            raise RuntimeLockError("KitDev ya está activo o el bloqueo no es accesible.") from exc
        raise RuntimeLockError("No se pudo obtener el bloqueo de instancia de KitDev.") from exc
    try:
        yield
    finally:
        os.close(fd)


def restart_image():
    """PM2 restarts must pass through the independent signed-release launcher."""
    launcher = os.environ.get("KITDEV_PM2_LAUNCHER", "")
    if launcher:
        path = Path(launcher)
        if not path.is_absolute() or not path.is_file() or path.resolve().is_relative_to(ROOT):
            print("KitDev: lanzador PM2 inválido; reinicio bloqueado.", file=sys.stderr)
            # PM2 treats 78 as a permanent configuration/security error.
            os._exit(BLOCKED_EXIT)
        return os.execv(str(path), [str(path), "pm2-run", str(ROOT)])
    os.execv(sys.executable, [sys.executable, "-m", "kitdev"])
