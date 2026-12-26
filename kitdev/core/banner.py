# kitdev/core/banner.py

import asyncio
import logging
import os
import platform
import sys
import time

import pyrogram

from kitdev import __version__

ART = (
    "██╗  ██╗██╗████████╗██████╗ ███████╗██╗   ██╗",
    "██║ ██╔╝██║╚══██╔══╝██╔══██╗██╔════╝██║   ██║",
    "█████╔╝ ██║   ██║   ██║  ██║█████╗  ██║   ██║",
    "██╔═██╗ ██║   ██║   ██║  ██║██╔══╝  ╚██╗ ██╔╝",
    "██║  ██╗██║   ██║   ██████╔╝███████╗ ╚████╔╝ ",
    "╚═╝  ╚═╝╚═╝   ╚═╝   ╚═════╝ ╚══════╝  ╚═══╝  ",
)
COLORS = (51, 45, 39, 33, 27, 21)  # degradado de cian a azul (colores de 256)
RESET = "\033[0m"
DIM = "\033[2m"
BAR_WIDTH = 24
LOADED = 0  # plugins cargados en este arranque (lo escribe __main__)


def animated():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ


def _enable_ansi():
    if os.name == "nt":
        os.system("")  # activa los colores ANSI en la consola de Windows


def show_banner():
    subtitle = (
        f"Userbot de Telegram modular · v{__version__} · "
        f"Kurigram {pyrogram.__version__} · Python {platform.python_version()}"
    )
    if not animated():
        print("\n".join(ART))
        print(subtitle + "\n")
        return
    _enable_ansi()
    sys.stdout.write("\033[?25l")  # oculta el cursor
    try:
        print()
        for line, color in zip(ART, COLORS):
            print(f"\033[38;5;{color}m{line}{RESET}")
            sys.stdout.flush()
            time.sleep(0.07)
        print(f"{DIM}{subtitle}{RESET}\n")
    finally:
        sys.stdout.write("\033[?25h")  # vuelve a mostrar el cursor
        sys.stdout.flush()


class _ProgressLogFilter(logging.Filter):
    """Finish the transient console line before a logging handler writes."""
    def __init__(self, progress):
        super().__init__()
        self.progress = progress

    def filter(self, record):
        self.progress.separate()
        return True


class Progress:
    """Barra de progreso en una sola línea (solo se anima en una terminal)."""

    def __init__(self, total):
        self.total = max(total, 1)
        self.active = animated()
        self.open = False
        self._log_filter = _ProgressLogFilter(self)
        self._handlers = []
        if self.active:
            _enable_ansi()
            sys.stdout.write("\033[?25l")
            # logging.basicConfig sends records to stderr, while the bar uses stdout.
            for handler in logging.getLogger().handlers:
                handler.addFilter(self._log_filter)
                self._handlers.append(handler)

    def update(self, step, text):
        if not self.active:
            return
        filled = BAR_WIDTH * step // self.total
        bar = "█" * filled + "░" * (BAR_WIDTH - filled)
        percent = 100 * step // self.total
        sys.stdout.write(f"\r\033[38;5;39m[{bar}]{RESET} {percent:3d}% {text}\033[K")
        sys.stdout.flush()
        self.open = True
        time.sleep(0.035)

    def separate(self):
        if self.active and self.open:
            sys.stdout.write("\n")
            sys.stdout.flush()
            self.open = False

    def close(self, text=None):
        if not self.active:
            return
        self.active = False
        for handler in self._handlers:
            handler.removeFilter(self._log_filter)
        self._handlers.clear()
        if text:
            bar = "█" * BAR_WIDTH
            sys.stdout.write(f"\r\033[38;5;39m[{bar}]{RESET} 100% {text}\033[K\n")
        elif self.open:
            sys.stdout.write("\n")
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()

SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
PULSE = (22, 28, 34, 40, 46, 40, 34, 28, 34, 40, 46)  # verdes: el punto "late" y queda encendido

_startup = None
_startup_percent = 0
_startup_warnings = False


def startup_begin():
    """One progress bar for the entire startup, not just the plugin loop."""
    global _startup, _startup_percent, _startup_warnings
    startup_abort()
    _startup = Progress(100)
    _startup_percent = 0
    _startup_warnings = False
    startup_step(5, "Preparando configuración y base de datos")


def startup_step(percent, text, *, warning=False):
    global _startup_percent, _startup_warnings
    if _startup is None:
        return
    _startup_warnings |= warning
    _startup_percent = max(_startup_percent, min(99, percent))
    _startup.update(_startup_percent, text)


def startup_plugin(step, total, text):
    # 10–60% is the plugin-loading phase. Completion is reported after loading.
    percent = 10 + 50 * step // max(total, 1)
    startup_step(percent, text)


def startup_finish(delivered, *, warning=False):
    """100% requires confirmation of both deployment and verification messages."""
    global _startup
    if _startup is None:
        return
    if delivered:
        text = "Despliegue completado con avisos" if warning or _startup_warnings else "Despliegue completado"
        if _startup.active:
            _startup.close(text)
        else:
            print(f"100% {text}", flush=True)
        _startup = None
    else:
        startup_abort("Despliegue sin confirmar · KitDev sigue activo")


def startup_abort(text=None):
    """Restore the cursor and remove the filter without displaying a false 100%."""
    global _startup
    if _startup is None:
        return
    if text:
        if _startup.active:
            _startup.update(_startup_percent, text)
        else:
            print(text, flush=True)
    _startup.close()
    _startup = None


async def show_ready():
    """Aviso final de arranque: una animación corta y la línea "KitDev activo"."""
    text = "KitDev activo · escuchando mensajes · Ctrl+C para detener"
    if not animated():
        print(f"● {text}", flush=True)
        return
    _enable_ansi()
    out = sys.stdout
    out.write("\033[?25l")
    try:
        for shade in PULSE:
            out.write(f"\r\033[38;5;{shade}m●{RESET} {text}\033[K")
            out.flush()
            await asyncio.sleep(0.04)
        out.write("\n")
    finally:
        out.write("\033[?25h")
        out.flush()

