# kitdev/core/updater.py

"""Mensaje de despliegue y actualizaciones desde git.

Al terminar de arrancar, el asistente envía al grupo de logs el mensaje «KitDev se ha desplegado».
Un monitor independiente revisa las versiones firmadas periódicamente y envía una foto Carbon al
grupo de logs con un botón exclusivo del propietario (firma + fast-forward + reinicio).
Un repositorio privado necesita acceso Git de lectura; uno público no necesita token.
"""

import asyncio
import html
import io
import logging
import os
import platform
import random
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError

import pyrogram
from pyrogram import enums, filters
from pyrogram.handlers import CallbackQueryHandler
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from kitdev import __version__
from kitdev.core import carbon, consolepic, loader, store, release_signatures, state
from kitdev.core.assistant import (add_bot_to_chat, bot_send_photo, bot_send_rich_photo,
                                   bot_edit_rich_notice, get_assistant)
from kitdev.core.errors import safe
from kitdev.core.i18n import current, t
from kitdev.core.logs import get_log_chat, send_log
from kitdev.core.secrets import redact

log = logging.getLogger("kitdev")

REPO_DIR = Path(__file__).resolve().parents[2]
GIT_TIMEOUT = 25  # segundos para buscar cambios
PULL_TIMEOUT = 120
PIP_TIMEOUT = 300
UPDATE_INTERVAL = 600  # segundos entre consultas, más una pequeña dispersión aleatoria
UPDATE_START_DELAY = 15
MAX_COMMITS = 30  # commits que se leen del remoto
FIELD, RECORD = "\x1f", "\x1e"

_ctx = {}
_busy = False
_tasks = set()
_check_lock = asyncio.Lock()
_notice_lock = asyncio.Lock()


# ---------- git ----------


async def _run(*cmd, timeout=GIT_TIMEOUT):
    """Ejecuta un comando en la carpeta del proyecto. Devuelve (código, salida, errores)."""
    env = release_signatures.git_environment(fetch=cmd[:3] == ("git", "--no-replace-objects", "fetch"))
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
    except asyncio.CancelledError:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()
        raise
    return proc.returncode, out.decode(errors="replace"), err.decode(errors="replace")


def _git(*args, timeout=GIT_TIMEOUT):
    return _run("git", "--no-replace-objects", *args, timeout=timeout)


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
    """Serialize fetch/FETCH_HEAD access from the monitor and legacy buttons."""
    async with _check_lock:
        return await _check()


async def _check():
    """Datos de la actualización firmada pendiente, o None si no hay una accesible."""
    if not (REPO_DIR / ".git").exists():
        return None
    code, out, _ = await _git("rev-parse", "--abbrev-ref", "HEAD")
    branch = out.strip()
    if code or branch not in release_signatures.BRANCHES:
        return None
    code, out, _ = await _git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    upstream = out.strip() if code == 0 and out.strip() else f"origin/{branch}"
    remote, _, remote_branch = upstream.partition("/")
    if remote != "origin" or remote_branch != branch:
        log.warning("Actualización bloqueada: upstream distinto de origin/%s", branch)
        return None
    code, _, err = await _git("fetch", "--quiet", "--no-tags", remote, f"refs/heads/{remote_branch}")
    if code:
        # Classify raw stderr locally; never echo it (can contain credentials).
        diagnostic = err.lower()
        if any(hint in diagnostic for hint in (
            "could not read username", "authentication failed", "repository not found",
            "permission denied (publickey)", "terminal prompts disabled", "access denied",
            "http 403", "http 401", "error: 403", "error: 401",
        )):
            log.info("GitHub no autorizó el acceso de lectura a %s. "
                     "Usa kitdev update con tu token de lectura, una credencial Git o KITDEV_GIT_TOKEN opcional.", upstream)
        elif code == 124 or any(hint in diagnostic for hint in (
            "could not resolve", "failed to connect", "timed out", "network is unreachable",
        )):
            log.info("No se pudieron consultar actualizaciones en %s: conexión no disponible.", upstream)
        else:
            log.info("No se buscaron actualizaciones en %s (Git: %s). Revisa el acceso a origin.", upstream, code)
        return None
    code, out, _ = await _git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
    target = out.strip()
    if code or not release_signatures.SHA_PATTERN.fullmatch(target):
        return None
    code, out, _ = await _git("rev-list", "--left-right", "--count", f"HEAD...{target}")
    try:
        ahead, behind = (int(n) for n in out.split())
    except ValueError:
        return None
    if code or not behind:
        return None
    if ahead:
        log.warning("Actualización bloqueada: historial local divergente de %s", upstream)
        return None
    try:
        tag = await asyncio.to_thread(release_signatures.verify_release, REPO_DIR, branch, target, fetch=True)
    except release_signatures.ReleaseError as exc:
        log.warning("Versión oficial bloqueada %s: %s", target[:12], exc)
        return None
    log.info("Versión oficial verificada: %s | Ed25519 | %s", tag, target)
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
        "release_tag": tag,
    }


async def pull(info):
    """Revalidate the reviewed target, then apply its SHA without a second branch pull."""
    target = info["target"]
    branch = info["branch"]
    code, out, _ = await _git("symbolic-ref", "--short", "HEAD")
    if code or out.strip() != branch:
        return False, "Branch changed; review the release again"
    try:
        await asyncio.to_thread(release_signatures.check_clean, REPO_DIR, target)
        await asyncio.to_thread(release_signatures.verify_release, REPO_DIR, branch, target, fetch=True)
        await asyncio.to_thread(release_signatures.check_clean, REPO_DIR, target)
        code, out, _ = await _git("symbolic-ref", "--short", "HEAD")
        if code or out.strip() != branch:
            raise release_signatures.ReleaseError("Branch changed; review the release again")
        # Inspect the authenticated target before moving HEAD. Older signed releases
        # lack the marker; the current runtime still has its own startup guard.
        minimum_code, minimum, _ = await _git("show", f"{target}:PYTHON_MIN_VERSION")
        if minimum_code == 0:
            minimum = minimum.strip()
            if not re.fullmatch(r"3\.[0-9]+", minimum):
                raise release_signatures.ReleaseError("Invalid release Python minimum")
            if sys.version_info[:2] < tuple(map(int, minimum.split("."))):
                raise release_signatures.ReleaseError(f"Python {minimum}+ required: migrate the virtual environment first")
        # A stale/replayed update cannot reset an installed descendant.
        code, _, _ = await _git("merge-base", "--is-ancestor", "HEAD", target)
        if code:
            raise release_signatures.ReleaseError("Update is not a fast-forward")
    except release_signatures.ReleaseError as exc:
        log.warning("Actualización rechazada %s: %s", target[:12], exc)
        return False, str(exc)
    code, _, _ = await _git("-c", "core.hooksPath=/dev/null", "merge", "--ff-only",
                            "--no-overwrite-ignore", target, timeout=PULL_TIMEOUT)
    if code:
        return False, "Git could not apply the verified commit; local files were preserved"
    code, out, _ = await _git("rev-parse", "HEAD")
    if code or out.strip() != target:
        return False, "Installed commit does not match the verified target"
    log.info("Actualización autenticada aplicada: %s", target)
    return True, target


async def install_requirements():
    """pip install -r requirements.txt con el mismo Python del userbot. Devuelve (ok, texto)."""
    helper = REPO_DIR / "tools/install_dependencies.py"
    if helper.is_file():
        cmd = [sys.executable, str(helper)]
        if os.environ.get("TERMUX_VERSION") or "/com.termux/" in sys.base_prefix or sys.platform == "android":
            cmd.append("--termux")
    else:
        cmd = [sys.executable, "-m", "pip", "install", "-r", "requirements.txt", "--disable-pip-version-check", "-q"]
    code, out, err = await _run(*cmd, timeout=PIP_TIMEOUT)
    # pip may report authenticated package URLs. Keep raw output out of Telegram.
    return code == 0, f"pip exit code {code}"


async def restart_process(client, reason="actualizar"):
    """Detiene el userbot y vuelve a lanzar el proceso completo (como .restart)."""
    log.info("Reiniciando tras %s", reason)
    await client.stop(block=False)
    from kitdev.core.runtime_lock import restart_image

    restart_image()


async def _restart_soon(client):
    await asyncio.sleep(1.5)  # deja que termine de enviarse el último aviso
    await restart_process(client)


# ---------- mensaje de despliegue ----------


def _count_text(n):
    return t("upd.count_one") if n == 1 else t("upd.count_many", count=n)


async def _local_release_commit():
    """Report only the exact local release after signature and clean-tree checks."""
    try:
        code, branch, _ = await _git("symbolic-ref", "--short", "HEAD")
        if code:
            raise release_signatures.ReleaseError("Detached HEAD")
        code, commit, _ = await _git("rev-parse", "HEAD")
        if code:
            raise release_signatures.ReleaseError("No Git checkout")
        branch, commit = branch.strip(), commit.strip()
        await asyncio.to_thread(release_signatures.check_clean, REPO_DIR, commit)
        await asyncio.to_thread(
            release_signatures.verify_release, REPO_DIR, branch, commit, recover_missing=True
        )
        await asyncio.to_thread(release_signatures.check_clean, REPO_DIR, commit)
        code, head, _ = await _git("rev-parse", "HEAD")
        branch_code, current_branch, _ = await _git("symbolic-ref", "--short", "HEAD")
        if code or head.strip() != commit or branch_code or current_branch.strip() != branch:
            raise release_signatures.ReleaseError("Installed commit or branch changed during verification")
        log.info("Firma de la versión instalada verificada: %s / %s", branch, commit)
        return commit
    except release_signatures.ReleaseError as exc:
        # ReleaseError contains sanitized diagnostics, never raw Git/credential output.
        log.warning("Firma de la versión instalada no comprobada: %s", exc)
        return None


async def _prepare_deployment_media(args):
    try:
        return await asyncio.to_thread(consolepic.get_deployment_media, *args)
    except Exception as exc:
        log.warning("No se pudo preparar la consola de despliegue: %s", type(exc).__name__)
        return [], None


async def _check_background():
    try:
        return await check()
    except Exception as exc:
        log.warning("No se pudo consultar la actualización oficial: %s", type(exc).__name__)
        return None


async def announce(client):
    """Prepare media and trust checks concurrently; never wait for remote Git to send logs."""
    from kitdev.core.client import _visible
    from kitdev.core import addon_notices, addons, banner

    started = time.monotonic()
    log.info("Preparando despliegue: sincronización de addons, firma local y animación...")
    tasks = []

    def spawn(coro):
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task

    def media_args():
        return (__version__, pyrogram.__version__, platform.python_version(), loader.loaded_count())

    try:
        banner.startup_step(85, "Sincronizando addons y verificando versión")
        initial_args = media_args()
        media_task = spawn(_prepare_deployment_media(initial_args))
        sync_task = spawn(addons.wait_initial_sync())
        release_task = spawn(_local_release_commit())
        me, (token, bot_username) = await asyncio.gather(client.get_me(), get_assistant(client))
        bot_username = (bot_username or "").lstrip("@")
        sync_status, release_commit, (animations, photo) = await asyncio.gather(sync_task, release_task, media_task)
        # An initial sync can install a previously missing addon. Never send a
        # cached illustration with a plugin count from before that sync.
        final_args = media_args()
        if final_args != initial_args:
            animations, photo = await _prepare_deployment_media(final_args)
        if not (token and bot_username):
            # The first getMe may have failed while the network was coming up.
            # The assistant lookup has its own retry/cooldown and never
            # repeats uncertain BotFather creation.
            token, bot_username = await get_assistant(client)
            bot_username = (bot_username or "").lstrip("@")
        name = _visible(" ".join(filter(None, [me.first_name, me.last_name]))) or "?"
        lines = [t("deploy.user", mention=f'<a href="tg://user?id={me.id}">{html.escape(name)}</a>')]
        if bot_username:
            lines.append(t("deploy.assistant", bot=bot_username))
        lines.append(t("deploy.db", db=html.escape(store.db_label())))
        lines.append(t("deploy.support", channel=loader.CREDIT_URL.rstrip("/").rsplit("/", 1)[-1]))
        caption = f"{t('deploy.title')}\n\n<blockquote>{chr(10).join(lines)}</blockquote>"

        verified, blocked = loader.official_status()
        verification_text, verification_rich = addon_notices.deployment_notice(
            verified, blocked, addons.enabled(), release_commit, english=current() == "en", sync_status=sync_status
        )
        banner.startup_step(92, "Resultados de verificación listos · enviando despliegue",
                            warning=not release_commit or bool(blocked) or sync_status not in ("complete", "disabled"))
        log.info("Aviso preparado: %s plugins · addons %s · enviando a Telegram...", final_args[-1], sync_status)
        # Release notices are independent of this deployment report.
        delivery = await send_log(client, caption, html_text=True, reply_markup=None,
                                  photo=photo, animation=animations, reuse_media=True)
        if delivery:
            log.info("Aviso de despliegue enviado (%.1f s)", time.monotonic() - started)
        else:
            log.warning("No se confirmó el envío del aviso de despliegue")
        banner.startup_step(96 if delivery else 94,
                            "Aviso enviado · enviando tabla" if delivery else "Aviso sin confirmar · enviando tabla",
                            warning=not bool(delivery))
        report_delivery = await send_log(client, verification_text, html_text=True,
                                         rich_html=verification_rich,
                                         chat_id=delivery.chat_id if delivery else None)
        if report_delivery:
            log.info("Tabla de verificación enviada (%.1f s)", time.monotonic() - started)
        else:
            log.warning("No se confirmó el envío de la tabla de verificación")
        banner.startup_finish(bool(delivery and report_delivery))
        await banner.show_ready()

    finally:
        banner.startup_abort("Despliegue interrumpido")
        for task in tasks:
            if not task.done():
                task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


# ---------- botones ----------


# Stable, user-facing categories from conventional commit metadata, not raw subjects.
_SUMMARY_SCOPES = {
    "updater": "updates", "update": "updates", "release": "updates",
    "backup": "backup", "restore": "backup",
    "db": "database", "database": "database", "storage": "database",
    "security": "security", "auth": "security",
    "moderation": "moderation", "sanctions": "moderation",
    "diagnostics": "diagnostics", "ui": "interface", "buttons": "interface",
    "addons": "addons", "addon": "addons", "assistant": "assistant",
    "ci": "tests", "tests": "tests",
}
_SUMMARY_TYPES = {
    "docs": "documentation", "feat": "features", "fix": "fixes",
    "perf": "performance", "test": "tests", "ci": "tests",
    "refactor": "maintenance", "chore": "maintenance", "build": "maintenance",
}
_GUIDE_URL = "https://darkangelbots.dev/kitdev/docs/index.html"
_REPO_URL = "https://github.com/ronnypro1/KitDev"
_GITHUB_ICON = "5933540612694347912"
_GUIDE_ICON = "5310035610424057860"
_KITDEV_ICON = "5285197050047135180"
_SHIELD_ICON = "5197288647275071607"
_RICH_PHOTO = '<img src="tg://photo?id=carbon"/>'



def _summary_lines(info):
    categories = []
    for commit in info.get("commits", []):
        subject = commit.get("subject", "").strip()
        if subject.lower().startswith("merge "):
            continue
        match = re.match(r"^([a-z]+)(?:\(([^)]+)\))?!?:", subject.lower())
        if match:
            kind, scope = match.groups()
            # Documentation changes must not claim to change runtime behavior.
            category = ("documentation" if kind == "docs" else
                        _SUMMARY_SCOPES.get(scope) or _SUMMARY_TYPES.get(kind, "general"))
        else:
            category = "general"
        if category not in categories:
            categories.append(category)
    if not categories:
        categories.append("general")
    return [t("upd.summary_" + category) for category in categories[:6]]


def _caption(info):
    changes = "\n".join("• " + html.escape(line) for line in _summary_lines(info))
    branch = t("upd.branch_dev" if info["branch"] == "dev" else "upd.branch_main")
    text = (t("upd.notice_title") + "\n\n"
            + "<blockquote expandable><b>" + t("upd.summary_title") + "</b>\n"
            + changes + "</blockquote>\n\n"
            + t("upd.official_author") + "\n"
            + t("upd.official_signature") + "\n"
            + t("upd.short_version", commit=html.escape(info["target"][:7])) + "\n"
            + t("upd.branch_label", branch=html.escape(branch)))
    if info["requirements"]:
        text += "\n\n" + t("upd.warn_requirements")
    return text



def _rich_icon(emoji_id, alt, premium):
    return f'<tg-emoji emoji-id="{emoji_id}">{alt}</tg-emoji>' if premium else alt


def _announcement_url(target, branch):
    # The Worker resolves only confirmed public posts for signed stable releases.
    if branch == "main" and release_signatures.SHA_PATTERN.fullmatch(target):
        return "https://darkangelbots.dev/api/kitdev/announcement/" + target
    return None


def _rich_buttons(target, premium=True, *, branch=None):
    def icon(emoji_id, alt):
        return _rich_icon(emoji_id, alt, premium)

    announcement = _announcement_url(target, branch)
    announcement_row = (
        f'<tg-button-row><tg-button type="url" style="danger" url="{announcement}">'
        f'📢 {html.escape(t("upd.announcement_btn"))}</tg-button></tg-button-row>'
    ) if announcement else ""
    return (
        '<tg-button-row><tg-button type="callback_data" style="success" '
        f'data="upd:rich:{target}">{icon(_KITDEV_ICON, "🐱")} {html.escape(t("upd.run_btn"))}'
        '</tg-button></tg-button-row>'
        + announcement_row +
        f'<tg-button-row><tg-button type="url" style="primary" url="{_REPO_URL}/commit/{target}">'
        f'{icon(_GITHUB_ICON, "📱")} {html.escape(t("upd.changes_btn"))}</tg-button>'
        f'<tg-button type="url" style="primary" url="{_GUIDE_URL}">'
        f'{icon(_GUIDE_ICON, "📖")} {html.escape(t("upd.guide_btn"))}</tg-button></tg-button-row>'
    )


def _rich_caption(info, premium=True):
    title = t("upd.notice_title")
    title = title.replace("🚀", _rich_icon(_KITDEV_ICON, "🐱", premium) + " 🚀", 1)
    changes = "<br>".join("• " + html.escape(line) for line in _summary_lines(info))
    branch = t("upd.branch_dev" if info["branch"] == "dev" else "upd.branch_main")
    rows = (
        (t("upd.meta_author"), '<a href="https://t.me/ronnypro1">@ronnypro1</a>'),
        (t("upd.meta_signature"), _rich_icon(_SHIELD_ICON, "✅", premium) + " " + t("upd.meta_valid")),
        (t("upd.meta_version"), f'<code>{html.escape(info["target"][:7])}</code>'),
        (t("upd.meta_branch"), html.escape(branch)),
    )
    table = '<table bordered compact>' + "".join(
        f'<tr><td><b>{html.escape(label)}</b></td><td>{value}</td></tr>' for label, value in rows
    ) + '</table>'
    text = (_RICH_PHOTO + f'<p>{title}</p>'
            + f'<blockquote expandable><b>{t("upd.summary_title")}</b><br>{changes}</blockquote>'
            + table)
    if info["requirements"]:
        text += f'<p>{html.escape(t("upd.warn_requirements"))}</p>'
    return text + _rich_buttons(info["target"], premium, branch=info["branch"])


def _rich_photo_id(message):
    for block in (message.get("rich_message") or {}).get("blocks", []):
        if block.get("type") == "photo":
            photos = block.get("photo") or []
            if photos:
                return photos[-1].get("file_id")
    return None



def _rich_emoji_count(message):
    expected = {_GITHUB_ICON, _GUIDE_ICON, _KITDEV_ICON, _SHIELD_ICON}
    found = set()
    stack = [message.get("rich_message") or {}]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if node.get("type") == "custom_emoji":
                found.add(str(node.get("custom_emoji_id")))
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return len(expected & found), len(expected)


def _notice_markup(target, level=2, *, branch=None):
    # Optional custom emoji; keep enriched colors on the first fallback.
    update = {"text": "⬆️ " + t("upd.run_btn"), "callback_data": "upd:run:" + target}
    changes = {"text": ("" if level == 2 else "📱 ") + t("upd.changes_btn"),
               "url": _REPO_URL + "/commit/" + target}
    guide = {"text": "📖 " + t("upd.guide_btn"), "url": _GUIDE_URL}
    if level >= 1:
        update["style"], changes["style"], guide["style"] = "success", "primary", "primary"
    if level == 2:
        changes["icon_custom_emoji_id"] = _GITHUB_ICON
    rows = [[update]]
    announcement = _announcement_url(target, branch)
    if announcement:
        button = {"text": "📢 " + t("upd.announcement_btn"), "url": announcement}
        if level >= 1:
            button["style"] = "danger"
        rows.append([button])
    rows.append([changes, guide])
    return {"inline_keyboard": rows}


def _run_keyboard(target, *, branch=None):
    # MTProto retry and legacy callback paths: ordinary emoji with enriched styles.
    rows = _notice_markup(target, level=1, branch=branch)["inline_keyboard"]
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(button["text"], callback_data=button.get("callback_data"),
                              url=button.get("url"),
                              style={"success": enums.ButtonStyle.SUCCESS, "danger": enums.ButtonStyle.DANGER,
                                     "primary": enums.ButtonStyle.PRIMARY}[button["style"]]) for button in row]
        for row in rows
    ])


async def _render_update(info):
    branch = t("upd.branch_dev" if info["branch"] == "dev" else "upd.branch_main")
    return await asyncio.to_thread(
        carbon.render_summary, _summary_lines(info),
        t("upd.image_heading"), t("upd.image_verified"),
        branch, info["target"][:7],
    )


def _notice_record(branch, record):
    """Update only the notice metadata; the two supported branches bound its size."""
    data = state.load()
    notices = data.get("release_notices")
    if not isinstance(notices, dict):
        notices = {}
    if record is None:
        notices.pop(branch, None)
    else:
        notices[branch] = record
    data["release_notices"] = {key: value for key, value in notices.items()
                               if key in release_signatures.BRANCHES}
    state.save(data)


async def _notify_update(client, info):
    """Send at most one automatic Carbon notice per target/branch/log chat.

    Record before starting the upload: cancellation or an uncertain transport
    result must not cause a duplicate. A definite HTTP rejection permits retry.
    The owner can still use the CLI if delivery was uncertain.
    """
    if not info or _busy:
        return False
    branch, target = info["branch"], info["target"]
    if branch not in release_signatures.BRANCHES or not release_signatures.SHA_PATTERN.fullmatch(target):
        return False
    # This function is reached only via check(), which verifies the exact tag.
    if info.get("release_tag") != release_signatures.tag_name(branch, target):
        return False
    async with _notice_lock:
        token, username = await get_assistant(client)
        if not token or not username:
            return False
        chat_id = await get_log_chat(client)
        record = {"target": target, "chat": str(chat_id)}
        notices = state.load().get("release_notices")
        previous = notices.get(branch) if isinstance(notices, dict) else None
        if (isinstance(previous, dict) and all(previous.get(k) == v for k, v in record.items())) or _busy:
            return False
        png = await _render_update(info)
        if _busy:
            return False
        caption = _caption(info)
        _notice_record(branch, record)
        added = False
        # Rich message with embedded native buttons and table first. Degrade
        # only on a definite rejection; never repeat an uncertain delivery.
        mode = 0
        for _ in range(6):
            try:
                if mode < 2:
                    result = await bot_send_rich_photo(token, chat_id, png,
                                                       _rich_caption(info, premium=mode == 0))
                else:
                    result = await bot_send_photo(token, chat_id, "kitdev-update.png", png, caption,
                                                  reply_markup=_notice_markup(target, level=4-mode, branch=branch))
                message = result.get("result", {})
                if result.get("ok") and message.get("message_id"):
                    if mode < 2:
                        _notice_record(branch, {**record, "rich_id": message["message_id"],
                                                "photo_id": _rich_photo_id(message)})
                    if mode == 0:
                        verified, expected = _rich_emoji_count(message)
                        log.info("Emojis Premium del aviso aceptados: %s/%s", verified, expected)
                    log.info("Aviso de nueva versión enviado: %s / %s (%s)", branch, target[:12],
                             "rico premium" if mode == 0 else "rico" if mode == 1 else "foto")
                    return True
                log.warning("No se confirmó el aviso de nueva versión")
                return False
            except HTTPError as exc:
                if exc.code == 403 and not added:
                    added = True
                    await add_bot_to_chat(client, chat_id, username)
                    continue
                if exc.code in (400, 404) and mode < 4:
                    mode = 2 if exc.code == 404 and mode < 2 else mode + 1
                    continue
                if 400 <= exc.code < 500:
                    _notice_record(branch, previous)
                log.warning("Aviso de versión rechazado (HTTP %s)", exc.code)
                return False
            except Exception as exc:
                log.warning("No se confirmó el aviso de versión (%s)", type(exc).__name__)
                return False
        _notice_record(branch, previous)
        return False


async def watch_updates(client):
    """One cancellable background task; never install without an owner click."""
    # Finish the initial log-group setup before sending the separate notice.
    deployment = getattr(client, "_deploy_task", None)
    if deployment is not None:
        await asyncio.shield(deployment)
    await asyncio.sleep(UPDATE_START_DELAY)
    while True:
        try:
            if not _busy:
                info = await _check_background()
                if info:
                    await _notify_update(client, info)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("No se pudo enviar el aviso de nueva versión (%s)", type(exc).__name__)
        await asyncio.sleep(UPDATE_INTERVAL + random.uniform(0, 60))


async def _show(client, callback_query):
    # Keep existing deployment buttons functional for older installations.
    await callback_query.answer(t("upd.checking"))
    info = await check()
    if not info:
        await callback_query.message.reply_text(t("upd.none"))
        return
    photo = io.BytesIO(await _render_update(info))
    photo.name = "kitdev-update.png"
    await callback_query.message.reply_photo(photo, caption=_caption(info),
                                             reply_markup=_run_keyboard(info["target"], branch=info["branch"]))


async def _edit_update(message, text, *, rich_target=None, **kwargs):
    """A Telegram edit failure must not prevent restarting an installed release."""
    try:
        if rich_target:
            token, _ = await get_assistant(_ctx["userbot"])
            if not token:
                raise RuntimeError("Assistant unavailable")
            photo_id = None
            branch = None
            notices = state.load().get("release_notices") or {}
            for record_branch, record in notices.items():
                if (isinstance(record, dict) and record.get("target") == rich_target
                        and record.get("chat") == str(message.chat.id)
                        and record.get("rich_id") == message.id):
                    photo_id = record.get("photo_id")
                    branch = record_branch
                    break
            body = (_RICH_PHOTO if photo_id else "") + text
            if kwargs.get("reply_markup"):
                body += _rich_buttons(rich_target, premium=False, branch=branch)
            try:
                await bot_edit_rich_notice(token, message.chat.id, message.id, body, photo_id)
            except HTTPError as exc:
                if exc.code != 400 or not photo_id:
                    raise
                # A definite rejection of the embedded photo must not prevent
                # status feedback. Retry without media, not as a new message.
                await bot_edit_rich_notice(token, message.chat.id, message.id,
                                           body.removeprefix(_RICH_PHOTO))
        else:
            await message.edit_caption(text, **kwargs)
    except Exception as exc:
        log.warning("No se pudo editar el aviso de actualización (%s)", type(exc).__name__)


async def _update(client, callback_query, reviewed_target, *, rich=False):
    global _busy
    if _busy:
        await callback_query.answer(t("upd.busy"), show_alert=True)
        return
    _busy = True
    try:
        await callback_query.answer(t("upd.working"))
        message = callback_query.message
        if message is None:
            return

        async def edit(text, **kwargs):
            if rich:
                kwargs["rich_target"] = reviewed_target
            await _edit_update(message, text, **kwargs)

        await edit(t("upd.working"), reply_markup=None)
        info = await check()
        if not info:
            await edit(t("upd.retry_check"), reply_markup=_run_keyboard(reviewed_target))
            return
        if info["target"] != reviewed_target:
            await edit(t("upd.review_again"), reply_markup=None)
            return
        await edit(t("upd.downloading"), reply_markup=None)
        ok, text = await pull(info)
        if not ok:
            hint = ("\n\n" + t("upd.warn_diverged")) if info["ahead"] else ""
            await edit(t("upd.failed", error=html.escape(redact(text)[-600:])) + hint,
                               reply_markup=_run_keyboard(reviewed_target))
            await send_log(_ctx["userbot"], t("upd.rejected_log", commit=html.escape(reviewed_target)), html_text=True)
            return
        if info["requirements"]:
            await edit(t("upd.installing"), reply_markup=None)
            ok, text = await install_requirements()
            if not ok:
                await edit(t("upd.pip_failed", error=html.escape(redact(text)[-600:])), reply_markup=None)
                return
        _, out, _ = await _git("rev-parse", "--short", "HEAD")
        await edit(t("upd.done", commit=out.strip() or info["target"][:7]), reply_markup=None)
        try:
            await asyncio.wait_for(send_log(_ctx["userbot"], t("upd.applied_log", commit=html.escape(info["target"])),
                                            html_text=True), timeout=10)
        except Exception as exc:
            log.warning("No se pudo confirmar el aviso final (%s)", type(exc).__name__)
        finally:
            task = asyncio.create_task(_restart_soon(_ctx["userbot"]))
            _tasks.add(task)
            task.add_done_callback(_tasks.discard)
    finally:
        _busy = False


@safe("actualización", reply="alert")
async def _on_update(client, callback_query):
    if callback_query.from_user.id != _ctx["owner_id"]:
        await callback_query.answer(t("help.not_yours"), show_alert=True)
        return
    action = callback_query.data.split(":", 1)[1]
    if action == "show":
        await _show(client, callback_query)
    elif action.startswith("run:") and release_signatures.SHA_PATTERN.fullmatch(action[4:]):
        await _update(client, callback_query, action[4:])
    elif action.startswith("rich:") and release_signatures.SHA_PATTERN.fullmatch(action[5:]):
        await _update(client, callback_query, action[5:], rich=True)
    else:
        await callback_query.answer(t("upd.review_again"), show_alert=True)


def register(bot, userbot, owner_id):
    _ctx.update(userbot=userbot, owner_id=owner_id)
    bot.add_handler(CallbackQueryHandler(_on_update, filters.regex(r"^upd:")))

