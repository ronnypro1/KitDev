# kitdev/core/dbpanel.py

"""Ajustes → 🗄 Base de datos: cambiar de base (SQLite, MongoDB o PostgreSQL) con botones, sin consola.

Es lo mismo que el comando `.migrate` (la lógica está en core/dbmigrate.py): el origen es la base que usas ahora, se
copia todo, se comprueba fila por fila y, si coincide, se cambia `DATABASE_URL` en el `.env` y KitDev se reinicia.
Solo el dueño. La URI de destino lleva tu clave: se pide por el chat del asistente, el mensaje se borra al instante y
solo se guarda en memoria hasta que confirmas o pasan 5 minutos.
"""

import logging
import secrets
import time

from pyrogram.types import InlineKeyboardMarkup

from kitdev.core import dbmigrate, inline, store
from kitdev.core.i18n import t
from kitdev.core.sudopanel import BLUE, GREEN, RED, _btn, show

log = logging.getLogger(__name__)

PENDING_SECONDS = 300  # tiempo para confirmar
PREFIXES = {"mongo": ("mongodb://", "mongodb+srv://"), "pg": ("postgresql://", "postgres://")}

_pending = {}  # {"plan": Plan | None, "spec": URI que espera «Mezclar» | None, "at": hora}: lleva la URI, solo en memoria


def _forget():
    _pending.clear()


def _fresh():
    return time.time() - _pending.get("at", 0) <= PENDING_SECONDS


# ---------- pantallas: (HTML rico, texto normal, teclado) ----------


def _screen(text, rows):
    return f"<p>{text}</p>", text, InlineKeyboardMarkup(rows)


def _back():
    return [_btn(t("back"), "set:db")]


def main_screen():
    title = t("dbp.title")
    now = t("dbp.now", db=dbmigrate.current_label())
    intro = t("dbp.intro")
    buttons = []
    if store.is_remote():
        buttons.append(_btn(t("dbp.to_sqlite"), "set:db:to:sqlite", BLUE))
    buttons += [_btn(t("dbp.to_mongo"), "set:db:to:mongo", BLUE), _btn(t("dbp.to_pg"), "set:db:to:pg", BLUE)]
    rows = [buttons[:2], buttons[2:]] if len(buttons) == 3 else [buttons]
    rows.append([_btn(t("back"), "set:home")])
    body = f"<p>{title}</p><p>{now}</p><p>{intro}</p>"
    return body, f"{title}\n\n{now}\n\n{intro}", InlineKeyboardMarkup(rows)


def prompt_screen(kind, error=None):
    text = t(f"dbp.prompt_{kind}")
    if error:
        text = error + "\n\n" + text
    return _screen(text, [[_btn(t("cancel"), "set:db", RED)]])


def checking_screen():
    return _screen(t("migrate.checking"), [])


def confirm_screen(plan, nonce):
    return _screen(
        dbmigrate.confirm_text(plan),
        [[_btn(t("migrate.yes_btn"), f"set:db:go:{nonce}", GREEN), _btn(t("migrate.no_btn"), "set:db", RED)]],
    )


def full_screen(error, nonce):
    return _screen(t("dbp.err_full", found=error.fmt["found"]), [[_btn(t("dbp.merge_btn"), f"set:db:merge:{nonce}", RED), _btn(t("cancel"), "set:db")]])


def error_screen(error):
    key = f"migrate.err_{error.code}"
    return _screen(t(key, **error.fmt), [_back()])


def text_screen(text):
    return _screen(text, [_back()])


# ---------- preparar y mostrar ----------


async def _prepare(spec, force=False):
    """Revisa el destino y devuelve la pantalla que toca: confirmar, «destino con datos» o el error."""
    try:
        plan = await dbmigrate.prepare(spec, force)
    except dbmigrate.MigrateError as e:
        if e.code == "full":
            nonce = secrets.token_hex(8)
            _pending.update(plan=None, spec=spec, at=time.time(), nonce=nonce)
            return full_screen(e, nonce)
        _forget()
        return error_screen(e)
    nonce = secrets.token_hex(8)
    _pending.update(plan=plan, spec=None, at=time.time(), nonce=nonce)
    return confirm_screen(plan, nonce)


async def _answer(message, screen):
    """Mensaje nuevo en el chat del asistente (sin responder a nada: el del dueño puede estar ya borrado)."""
    body, plain, markup = screen
    if inline.rich_available():
        try:
            rich, below = inline.rich_html(body, markup)
            return await message.answer_rich(rich, reply_markup=below)
        except Exception as e:
            log.warning("El panel de base de datos no pudo ser un mensaje rico, se usa texto normal: %s", e)
    return await message.answer(plain, reply_markup=markup)


async def _edit_message(message, screen):
    body, plain, markup = screen
    if inline.rich_available():
        try:
            rich, below = inline.rich_html(body, markup)
            await message.edit_text(rich_message=rich, reply_markup=below)
            return
        except Exception as e:
            if getattr(e, "ID", "") == "MESSAGE_NOT_MODIFIED":
                return
            log.warning("El panel de base de datos no pudo ser un mensaje rico, se usa texto normal: %s", e)
    await message.edit_text(plain, reply_markup=markup)


# ---------- acciones ----------


async def handle(callback_query, args, *, edit, wait_for, userbot):
    """Botones `set:db[:acción[:dato]]`. Devuelve el aviso corto (o None)."""
    action = args[0] if args else None
    arg = args[1] if len(args) > 1 else None
    if action is None:
        _forget()
        await show(callback_query, main_screen(), edit)
        return None
    if action == "to" and arg == "sqlite":
        await show(callback_query, checking_screen(), edit)
        await show(callback_query, await _prepare("sqlite"), edit)
        return None
    if action == "to" and arg in PREFIXES:
        _forget()
        wait_for(f"db_uri:{arg}")
        await show(callback_query, prompt_screen(arg), edit)
        return None
    if action == "merge":
        spec = _pending.get("spec")
        if not spec or not _fresh() or arg != _pending.get("nonce"):
            _forget()
            await show(callback_query, main_screen(), edit)
            return t("dbp.expired")
        await show(callback_query, checking_screen(), edit)
        await show(callback_query, await _prepare(spec, force=True), edit)
        return None
    if action == "go":
        plan = _pending.get("plan")
        if plan is None or not _fresh() or arg != _pending.get("nonce"):
            _forget()
            await show(callback_query, main_screen(), edit)
            return t("dbp.expired")
        _forget()  # una confirmación vale una vez
        await show(callback_query, text_screen(t("migrate.working", rows=plan.rows, dest=plan.dest)), edit)
        try:
            how, rows = await dbmigrate.execute(plan)
        except dbmigrate.MigrateError as e:
            log.error("No pude migrar la base de datos: %s", e.code)
            await show(callback_query, error_screen(e), edit)
            return None
        except Exception as e:
            log.error("No pude migrar la base de datos: %s", e)
            await show(callback_query, text_screen(t("migrate.err_write", error=type(e).__name__)), edit)
            return None
        log.info("Datos migrados a %s (%s filas)", plan.dest, rows)
        await show(callback_query, text_screen(dbmigrate.done_text(how, plan, rows)), edit)
        if how == "env":
            dbmigrate.restart_soon(userbot)
        return None
    await show(callback_query, main_screen(), edit)
    return None


async def save_uri(message, kind, *, reset_wait):
    """La URI que el dueño manda por el chat del asistente. Se borra su mensaje, se revisa el destino y se pide confirmar."""
    uri = (message.text or "").strip()
    try:
        await message.delete()  # lleva tu clave
    except Exception as e:
        log.debug("No pude borrar el mensaje con la URI: %s", e)
    if not uri.lower().startswith(PREFIXES[kind]):
        await _answer(message, prompt_screen(kind, error=t(f"dbp.bad_uri_{kind}")))
        return  # sigue esperando una URI válida
    reset_wait()
    note = await _answer(message, checking_screen())
    screen = await _prepare(uri)
    if note is not None:
        await _edit_message(note, screen)
    else:
        await _answer(message, screen)
