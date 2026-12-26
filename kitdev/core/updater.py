# kitdev/core/updater.py

"""Mensaje de despliegue y actualizaciones desde git.

Al terminar de arrancar, el asistente envía al grupo de logs el mensaje «KitDev se ha desplegado».
Si el repositorio remoto tiene commits nuevos, el mensaje lleva el botón «Actualización disponible»:
muestra una imagen estilo Carbon con los commits y un botón para actualizar (git pull + reinicio).
Si no hay git, no hay conexión o el repositorio es privado, simplemente no aparece el botón.
"""

import asyncio
import html
import io
import logging
import os
import platform
import sys
import time
from pathlib import Path

import pyrogram
from pyrogram import enums, filters
from pyrogram.handlers import CallbackQueryHandler
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from kitdev import __version__
from kitdev.core import carbon, consolepic, loader, store, sudo
from kitdev.core.assistant import get_assistant
from kitdev.core.errors import safe
from kitdev.core.i18n import current, t
from kitdev.core.logs import send_log

log = logging.getLogger("kitdev")

REPO_DIR = Path(__file__).resolve().parents[2]
GIT_TIMEOUT = 25  # segundos para buscar cambios
PULL_TIMEOUT = 120
PIP_TIMEOUT = 300
MAX_COMMITS = 30  # commits que se leen del remoto
FIELD, RECORD = "\x1f", "\x1e"

_ctx = {}
_busy = False
_tasks = set()


# ---------- git ----------


async def _run(*cmd, timeout=GIT_TIMEOUT):
    """Ejecuta un comando en la carpeta del proyecto. Devuelve (código, salida, errores)."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")  # nunca pide usuario ni contraseña
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=REPO_DIR,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError:
        return 127, "", f"{cmd[0]} no está instalado"
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return 124, "", "tiempo de espera agotado"
    return proc.returncode, out.decode(errors="replace"), err.decode(errors="replace")


def _git(*args, timeout=GIT_TIMEOUT):
    return _run("git", *args, timeout=timeout)


def _ago(timestamp):
    seconds = max(0, int(time.time() - timestamp))
    if seconds < 60:
        return t("upd.ago_now")
    if seconds < 3600:
        return t("upd.ago_min", n=seconds // 60)
    if seconds < 86400:
        return t("upd.ago_hour", n=seconds // 3600)
    return t("upd.ago_day", n=seconds // 86400)


async def check():
    """Datos de la actualización pendiente, o None (al día, sin git, sin conexión o repositorio privado)."""
    if not (REPO_DIR / ".git").exists():
        return None
    code, out, _ = await _git("rev-parse", "--abbrev-ref", "HEAD")
    branch = out.strip()
    if code or not branch or branch == "HEAD":
        return None
    code, out, _ = await _git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    upstream = out.strip() if code == 0 and out.strip() else f"origin/{branch}"
    remote, _, remote_branch = upstream.partition("/")
    code, _, err = await _git("fetch", "--quiet", remote, remote_branch)
    if code:
        log.info("No se buscaron actualizaciones en %s: %s", upstream, err.strip()[:200])
        return None
    code, out, _ = await _git("rev-parse", "FETCH_HEAD")
    target = out.strip()
    if code or not target:
        return None
    code, out, _ = await _git("rev-list", "--left-right", "--count", f"HEAD...{target}")
    try:
        ahead, behind = (int(n) for n in out.split())
    except ValueError:
        return None
    if code or not behind:
        return None
    pretty = f"--pretty=format:%h{FIELD}%an{FIELD}%at{FIELD}%s{RECORD}"
    code, out, _ = await _git("log", f"HEAD..{target}", f"-n{MAX_COMMITS}", pretty)
    commits = []
    for record in out.split(RECORD):
        parts = record.strip("\n").split(FIELD)
        if len(parts) == 4:
            commits.append({"hash": parts[0], "author": parts[1], "ago": _ago(int(parts[2])), "subject": parts[3]})
    _, out, _ = await _git("diff", "--name-only", f"HEAD...{target}")
    return {
        "branch": branch,
        "upstream": upstream,
        "remote": remote,
        "remote_branch": remote_branch,
        "target": target,
        "ahead": ahead,
        "behind": behind,
        "commits": commits,
        "requirements": "requirements.txt" in out.split(),
    }


async def pull(info):
    """git pull --ff-only. Devuelve (ok, texto)."""
    code, out, err = await _git("pull", "--ff-only", info["remote"], info["remote_branch"], timeout=PULL_TIMEOUT)
    return code == 0, (err.strip() or out.strip() or f"git terminó con el código {code}")


async def install_requirements():
    """pip install -r requirements.txt con el mismo Python del userbot. Devuelve (ok, texto)."""
    code, out, err = await _run(
        sys.executable, "-m", "pip", "install", "-r", "requirements.txt", "--disable-pip-version-check", "-q",
        timeout=PIP_TIMEOUT,
    )
    return code == 0, (err.strip() or out.strip() or f"pip terminó con el código {code}")


async def restart_process(client, reason="actualizar"):
    """Detiene el userbot y vuelve a lanzar el proceso completo (como .restart)."""
    log.info("Reiniciando tras %s", reason)
    await client.stop(block=False)
    os.execv(sys.executable, [sys.executable, "-m", "kitdev"])


async def _restart_soon(client):
    await asyncio.sleep(1.5)  # deja que termine de enviarse el último aviso
    await restart_process(client)


# ---------- mensaje de despliegue ----------


def _count_text(n):
    return t("upd.count_one") if n == 1 else t("upd.count_many", count=n)


def _update_markup():
    return {"inline_keyboard": [[{"text": t("upd.btn"), "callback_data": "upd:show"}]]}


async def announce(client):
    """Mensaje de «KitDev se ha desplegado»: animación de la consola con los datos debajo y, si hay cambios, el botón de actualizar."""
    from kitdev.core.client import _visible  # import tardío: client carga este módulo al arrancar
    from kitdev.core import addon_notices, addons

    sync_status = await addons.wait_initial_sync()
    verified, blocked = loader.official_status()
    addon_lines = addon_notices.deployment_lines(
        verified, blocked, addons.enabled(), english=current() == "en", sync_status=sync_status
    )
    me = await client.get_me()
    name = _visible(" ".join(filter(None, [me.first_name, me.last_name]))) or "?"
    token, bot_username = await get_assistant(client)
    bot_username = (bot_username or "").lstrip("@")
    lines = [t("deploy.user", mention=f'<a href="tg://user?id={me.id}">{html.escape(name)}</a>')]
    if bot_username:
        lines.append(t("deploy.assistant", bot=bot_username))
    lines.append(t("deploy.db", db=html.escape(store.db_label())))
    lines.append(t("deploy.support", channel=loader.CREDIT_URL.rstrip("/").rsplit("/", 1)[-1]))
    caption = f"{t('deploy.title')}\n\n<blockquote>{chr(10).join(lines)}</blockquote>\n\n" + "\n".join(addon_lines)
    plugins = loader.loaded_count()
    args = (__version__, pyrogram.__version__, platform.python_version(), plugins)
    animations, photo = [], None
    try:  # MP4 (si hay ffmpeg) y GIF con la barra que se llena y brilla; salen de la caché si nada cambió
        animations = await asyncio.to_thread(consolepic.get_animations, *args)
    except Exception as e:
        log.warning("No se pudo preparar la animación de la consola: %s", e)
    try:  # si Telegram rechaza las animaciones, la imagen fija
        photo = ("kitdev-consola.png", await asyncio.to_thread(consolepic.render_console, *args))
    except Exception as e:
        log.warning("No se pudo dibujar la imagen de la consola: %s", e)
    markup = _update_markup() if token and bot_username and await check() else None
    await send_log(client, caption, html_text=True, reply_markup=markup, photo=photo, animation=animations)


# ---------- botones ----------


def _caption(info):
    text = t("upd.caption", count=_count_text(info["behind"]), branch=html.escape(info["upstream"]))
    if info["requirements"]:
        text += "\n\n" + t("upd.warn_requirements")
    if info["ahead"]:
        text += "\n\n" + t("upd.warn_diverged")
    return text


async def _show(client, callback_query):
    await callback_query.answer(t("upd.checking"))
    info = await check()
    if not info:
        await callback_query.message.reply_text(t("upd.none"))
        return
    shown = min(len(info["commits"]), carbon.MAX_SHOWN)
    png = await asyncio.to_thread(
        carbon.render_commits,
        info["commits"],
        t("upd.image_title", count=_count_text(info["behind"]), branch=info["upstream"]),
        t("upd.more", n=info["behind"] - shown),
        info["behind"],
    )
    photo = io.BytesIO(png)
    photo.name = "kitdev-update.png"
    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton(t("upd.run_btn"), callback_data="upd:run", style=enums.ButtonStyle.SUCCESS)]]
    )
    await callback_query.message.reply_photo(photo, caption=_caption(info), reply_markup=keyboard)


async def _update(client, callback_query):
    global _busy
    if _busy:
        await callback_query.answer(t("upd.busy"), show_alert=True)
        return
    _busy = True
    try:
        await callback_query.answer(t("upd.working"))
        message = callback_query.message
        await message.edit_caption(t("upd.working"))  # sin reply_markup: quita el botón mientras trabaja
        info = await check()
        if not info:
            await message.edit_caption(t("upd.none"))
            return
        ok, text = await pull(info)
        if not ok:
            hint = ("\n\n" + t("upd.warn_diverged")) if info["ahead"] else ""
            await message.edit_caption(t("upd.failed", error=html.escape(text[-800:])) + hint)
            return
        if info["requirements"]:
            await message.edit_caption(t("upd.installing"))
            ok, text = await install_requirements()
            if not ok:
                await message.edit_caption(t("upd.pip_failed", error=html.escape(text[-800:])))
                return
        _, out, _ = await _git("rev-parse", "--short", "HEAD")
        await message.edit_caption(t("upd.done", commit=out.strip() or info["target"][:7]))
        task = asyncio.create_task(_restart_soon(_ctx["userbot"]))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)
    finally:
        _busy = False


@safe("actualización", reply="alert")
async def _on_update(client, callback_query):
    if callback_query.from_user.id != _ctx["owner_id"] and not sudo.is_full(callback_query.from_user.id):
        await callback_query.answer(t("help.not_yours"), show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "show":
        await _show(client, callback_query)
    elif action == "run":
        await _update(client, callback_query)


def register(bot, userbot, owner_id):
    _ctx.update(userbot=userbot, owner_id=owner_id)
    bot.add_handler(CallbackQueryHandler(_on_update, filters.regex(r"^upd:")))

