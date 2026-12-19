# kitdev/core/ffmpeg.py

"""¿Hay ffmpeg y funciona?

Un ffmpeg «instalado» puede estar roto: por ejemplo, tras una actualización a medias de las librerías del
sistema falla con «error while loading shared libraries». Aquí se distingue «no está» de «está pero no
funciona», con una pista de cómo arreglarlo según tu distribución.
"""

import logging
import os
import shutil
import subprocess
import time

log = logging.getLogger("kitdev")

TTL = 60  # segundos que se recuerda el resultado (un ffmpeg que arreglas con KitDev encendido se vuelve a probar)
_state = {"at": 0.0, "ok": False, "reason": None, "warned": False}


def _last_line(raw):
    lines = [ln.strip() for ln in raw.decode(errors="replace").splitlines() if ln.strip()]
    return lines[-1][:300] if lines else ""


def check(force=False):
    """(funciona, motivo). motivo es None si funciona o si no está instalado; si está roto, el error."""
    now = time.monotonic()
    if not force and _state["at"] and now - _state["at"] < TTL:
        return _state["ok"], _state["reason"]
    path = shutil.which("ffmpeg")
    ok, reason = False, None
    if path:
        try:
            run = subprocess.run([path, "-version"], capture_output=True, timeout=10)
            ok = run.returncode == 0
            if not ok:
                reason = _last_line(run.stderr) or f"código {run.returncode}"
        except subprocess.TimeoutExpired:
            reason = "no responde"
        except OSError as e:
            reason = str(e)
    _state.update(at=now, ok=ok, reason=reason)
    return ok, reason


def working():
    return check()[0]


def broken():
    """Está instalado pero no arranca."""
    ok, reason = check()
    return not ok and reason is not None


def error_code():
    """Código de error de los stickers: «no_ffmpeg» (no está) o «ffmpeg_broken» (está pero no funciona)."""
    return "ffmpeg_broken" if broken() else "no_ffmpeg"


def _os_ids():
    try:
        data = open("/etc/os-release", encoding="utf-8").read()
    except OSError:
        return set()
    ids = set()
    for line in data.splitlines():
        if line.startswith(("ID=", "ID_LIKE=")):
            ids |= set(line.split("=", 1)[1].strip().strip('"').lower().split())
    return ids


def hint():
    """Comando que suele arreglar un ffmpeg roto en tu sistema."""
    if "com.termux" in os.environ.get("PREFIX", ""):
        return "pkg upgrade ffmpeg"
    ids = _os_ids()
    if ids & {"arch", "cachyos", "manjaro", "endeavouros", "artix"}:
        return "sudo pacman -Syu"
    if ids & {"debian", "ubuntu", "linuxmint"}:
        return "sudo apt-get update && sudo apt-get install --reinstall ffmpeg"
    if ids & {"fedora", "rhel", "centos"}:
        return "sudo dnf upgrade --refresh"
    if any(i.startswith(("opensuse", "suse", "sles")) for i in ids):
        return "sudo zypper refresh && sudo zypper update"
    return "actualiza o reinstala ffmpeg"


def warn_once(consequence=""):
    """Si ffmpeg está roto, lo dice una vez por arranque con el motivo y cómo arreglarlo."""
    if _state["warned"] or not broken():
        return
    _state["warned"] = True
    log.warning("ffmpeg está instalado pero no funciona (%s).%s Suele arreglarse actualizando el sistema: %s", _state["reason"], consequence, hint())
