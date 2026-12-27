# kitdev/core/sudo.py

"""Sudo: personas que pueden usar tu userbot y tu asistente.

Hay dos niveles, guardados en la tabla `sudo` de data/kitdev.sqlite3:

- `sudo`: solo los comandos que tú elijas: una lista general (Ajustes → 🔑 Sudo → 🛠 Comandos de sudo; por defecto,
  DEFAULT_ALLOWED: consultas y moderación) y, si quieres, una lista propia por persona (Ajustes → 🔑 Sudo → la persona →
  🛠 Comandos), que manda sobre la general. Nunca los addons.
- `full` (fullsudo): todos los comandos, addons incluidos, y los ajustes del asistente.

Escriben los comandos con su propio prefijo (SUDO_PREFIX, por defecto "!"), distinto del tuyo. Solo tú
puedes añadir o quitar sudos (OWNER_ONLY). Se identifica a la persona por su ID, nunca por
su @usuario, que se puede cambiar. Un comando de sudo se ejecuta con tu cuenta, así que lleva tus
permisos de admin en cada grupo: por eso la lista por defecto es corta.
"""

import html
import logging
import re
import time

from pyrogram import filters

from kitdev.config import SUDO_PREFIX
from kitdev.core import autodelete, cmdfilter, decorators, settings, store
from kitdev.core.i18n import t

log = logging.getLogger("kitdev")

SUDO, FULL = "sudo", "full"

# Comandos que un sudo normal puede usar mientras no elijas otra lista: consultas y moderación de grupos.
DEFAULT_ALLOWED = frozenset(
    {
        "ping", "id", "info", "gifts", "help", "alive", "gbans", "warns",
        "toimg", "getsticker", "stickerinfo", "packinfo",
        "ban", "unban", "kick", "mute", "unmute", "warn", "unwarn", "resetwarns",
        "pin", "unpin", "del", "title",
    }
)  # fmt: skip

# Comandos que ni un fullsudo puede usar: así uno comprometido no crea más sudos ni te quita de en medio.
OWNER_ONLY = frozenset({"addsudo", "delsudo", "fullsudo", "migrate", "install", "uninstall", "addons", "backup", "restore", "diagnostico", "dev", "setdb", "getdb", "deldb", "listdb"})  # migrate cambia tu base y tu .env

# Comandos delicados: ejecutan código, tocan tus datos o reinician el userbot. Darlos a los sudo pide confirmación.
RISKY = frozenset(
    {"restart", "gban", "gbansync", "purgeuser", "alldisapprove", "alldesaprobar", "fullpromote"}
)  # fmt: skip

# Enviar un snip con `$nombre` no es un comando con prefijo, pero se da o se quita como uno más (plugin snips).
# Su identificador solo lleva letras: va dentro del callback_data de los botones y no debe llevar símbolos como `$`.
SNIP_SEND = "sendsnip"
SNIP_SEND_LABEL = "$nombre"  # cómo se ve en el panel
LEGACY = {"$nombre": SNIP_SEND}  # nombre que se usó en una versión anterior

KEY = "sudo_commands"  # ajuste con la lista general elegida (None = DEFAULT_ALLOWED)
KEY_USER = "sudo_user_commands"  # ajuste con las listas propias de cada persona: {"<ID>": [comandos]}

_rows = {}  # user_id -> (user_id, nivel, nombre, @usuario, fecha): la lista, en memoria


async def load():
    """Lee la lista de la base (al arrancar). Después se consulta de memoria, al instante."""
    global _rows
    rows = await store.find("sudo")
    _rows = {r["user_id"]: (r["user_id"], r["level"], r["name"], r["username"], r["added_at"]) for r in rows}


def level(user_id):
    """Nivel de una persona: "sudo", "full" o None."""
    row = _rows.get(user_id)
    return row[1] if row else None


def is_full(user_id):
    return level(user_id) == FULL


# ---------- qué comandos puede usar un sudo (lo eliges tú) ----------


def _clean(names):
    """Lista guardada → conjunto de comandos válidos (sin los de OWNER_ONLY y con los nombres antiguos al día)."""
    return frozenset(LEGACY.get(name, name) for name in names) - OWNER_ONLY


def personal(user_id):
    """Lista propia de comandos de esa persona (la que le diste a ella sola) o None si usa la general."""
    saved = (settings.get(KEY_USER) or {}).get(str(user_id))
    return None if saved is None else _clean(saved)


def has_personal(user_id):
    return personal(user_id) is not None


def allowed_commands(user_id=None):
    """Comandos que puede usar esa persona con sudo: su lista propia si la tiene; si no, la general
    (tu lista o, si no has elegido, DEFAULT_ALLOWED). Sin `user_id` es la lista general."""
    if user_id is not None:
        own = personal(user_id)
        if own is not None:
            return own
    saved = settings.get(KEY)
    return _clean(DEFAULT_ALLOWED if saved is None else saved)


def is_custom():
    """¿Has elegido tu propia lista general?"""
    return settings.get(KEY) is not None


def personal_count():
    """Cuántas personas tienen lista propia."""
    return len(settings.get(KEY_USER) or {})


def eligible():
    """[(plugin, [comandos])] que se pueden dar a un sudo: solo los de plugins incluidos y sin OWNER_ONLY."""
    groups = {}
    for name, func in decorators.FUNCS.items():
        module = getattr(func, "__module__", "")
        if name not in OWNER_ONLY and module.startswith("kitdev.plugins."):
            groups.setdefault(module.rsplit(".", 1)[-1], []).append(name)
    groups.setdefault("snips", []).append(SNIP_SEND)
    return sorted((plugin, sorted(names)) for plugin, names in groups.items())


def toggle(name, user_id=None):
    """Da o quita un comando a los sudo (o solo a `user_id`). Devuelve True si queda dado, False si queda quitado y
    None si no se puede darlo. La primera vez que cambias la lista de una persona, parte de la general de ese momento."""
    if not any(name in names for _, names in eligible()):
        return None
    current = set(allowed_commands(user_id))
    now_on = name not in current
    current.symmetric_difference_update({name})
    if user_id is None:
        settings.put(KEY, sorted(current))
    else:
        lists = dict(settings.get(KEY_USER) or {})
        lists[str(user_id)] = sorted(current)
        settings.put(KEY_USER, lists)
    return now_on


def reset_commands(user_id=None):
    """Vuelve a la lista por defecto; con `user_id`, esa persona vuelve a usar la lista general."""
    if user_id is None:
        settings.reset(KEY)
        return
    lists = dict(settings.get(KEY_USER) or {})
    if lists.pop(str(user_id), None) is not None:
        settings.put(KEY_USER, lists)


def allowed(user_level, name, user_id=None):
    """¿Puede alguien de este nivel (y esta persona, si se indica) usar el comando `name`?"""
    if name in OWNER_ONLY or user_level not in (SUDO, FULL):
        return False
    return user_level == FULL or name in allowed_commands(user_id)


def may_execute(user_id, name):
    current = level(user_id)
    func = decorators.FUNCS.get(name)
    return bool(func and allowed(current, name, user_id) and
                (current == FULL or getattr(func, "__module__", "").startswith("kitdev.plugins.")))


async def add(user_id, user_level, name=None, username=None):
    """Guarda o cambia el nivel. Devuelve el nivel anterior (o None si es nueva)."""
    old = _rows.get(user_id)
    previous = old[1] if old else None
    row = (
        user_id,
        user_level,
        name if name is not None else (old[2] if old else None),
        username if username is not None else (old[3] if old else None),
        old[4] if old else int(time.time()),
    )
    await store.put(
        "sudo", {"user_id": row[0], "level": row[1], "name": row[2], "username": row[3], "added_at": row[4]}
    )
    _rows[user_id] = row
    log.info("sudo audit: grant target=%s previous=%s level=%s", user_id, previous, user_level)
    return previous


async def remove(user_id):
    """Quita a alguien. Devuelve True si estaba."""
    removed = await store.delete("sudo", {"user_id": user_id})
    _rows.pop(user_id, None)
    reset_commands(user_id)  # su lista propia se va con él: si vuelve a entrar, parte de la general
    log.info("sudo audit: revoke target=%s removed=%s", user_id, bool(removed))
    return removed > 0


async def set_info(user_id, name, username):
    """Actualiza el nombre y el @usuario que se muestran en la lista."""
    await store.update("sudo", {"user_id": user_id}, set={"name": name, "username": username})
    old = _rows.get(user_id)
    if old:
        _rows[user_id] = (old[0], old[1], name, username, old[4])


def rows():
    """[(id, nivel, nombre, @usuario, fecha)] por orden de alta."""
    return sorted(_rows.values(), key=lambda row: (row[4], row[0]))


def find_by_username(username):
    """ID de un sudo guardado con ese @usuario (para quitarlo aunque Telegram ya no lo resuelva)."""
    wanted = username.lstrip("@").lower()
    for user_id, _, _, stored, _ in _rows.values():
        if stored and stored.lower() == wanted:
            return user_id
    return None


async def grant(user_id, new_level, name=None, username=None):
    """Da o cambia el nivel. Devuelve (clave del texto de respuesta, nivel anterior)."""
    previous = level(user_id)
    if previous == new_level:
        return ("sudo.already_full" if new_level == FULL else "sudo.already_sudo"), previous
    await add(user_id, new_level, name, username)
    if previous is None:
        return ("sudo.added_full" if new_level == FULL else "sudo.added"), previous
    return ("sudo.changed_full" if new_level == FULL else "sudo.changed_sudo"), previous


# ---------- personas: resolver y mostrar (comandos y panel del asistente) ----------


def full_name(user):
    parts = [getattr(user, "first_name", None), getattr(user, "last_name", None)]
    return " ".join(filter(None, parts)).strip() or None


def mention(user_id, name):
    return f'<a href="tg://user?id={user_id}">{html.escape(name or str(user_id))}</a>'


def who(user_id, name):
    return f"{mention(user_id, name)} (<code>{user_id}</code>)"


def user_info(user):
    """(id, nombre, @usuario, es_bot) de un User de Telegram."""
    return user.id, full_name(user), getattr(user, "username", None), bool(user.is_bot)


async def resolve_ref(client, ref):
    """Persona de un @usuario o un ID: (id, nombre, @usuario, es_bot) o None.

    Con un ID que esta sesión aún no ha visto basta el número.
    """
    ref = str(ref).strip().lstrip("@")
    if not ref:
        return None
    if ref.isdigit():
        try:
            user = await client.get_users(int(ref))
        except Exception:
            return int(ref), None, None, False
    else:
        try:
            user = await client.get_users(ref)
        except Exception:
            return None
    return None if isinstance(user, list) else user_info(user)


async def refresh(client, current):
    """Pone al día nombre y @usuario de quienes figuran en la lista; devuelve las filas guardadas."""
    try:
        users = await client.get_users([row[0] for row in current])
    except Exception:
        return current  # alguno no se resuelve: se muestra lo guardado
    for user in users if isinstance(users, list) else [users]:
        await set_info(user.id, full_name(user), getattr(user, "username", None))
    return rows()


def table_html(rows_):
    """Tabla compacta de personas con sudo: nombre (mención), ID en monoespacio, @usuario y nivel."""
    keys = ("pmp.col_name", "pmp.col_id", "pmp.col_user", "sudo.col_level")
    head = "".join(f'<td align="left" valign="middle"><b>{t(key)}</b></td>' for key in keys)
    body = "".join(
        f'<tr><td align="left" valign="middle">{mention(user_id, name)}</td>'
        f'<td align="left" valign="middle"><code>{user_id}</code></td>'
        f'<td align="left" valign="middle">{"@" + html.escape(username) if username else "—"}</td>'
        f'<td align="left" valign="middle">{t("sudo.level_" + user_level)}</td></tr>'
        for user_id, user_level, name, username, _ in rows_
    )
    return f'<table bordered compact><tr>{head}</tr>{body}</table>'


def plain_lines(rows_):
    """La misma lista como texto, para cuando no hay mensaje rico."""
    return "\n".join(
        f"• {mention(user_id, name)} · <code>{user_id}</code>"
        + (f" · @{html.escape(username)}" if username else "")
        + f" · {t('sudo.level_' + user_level)}"
        for user_id, user_level, name, username, _ in rows_
    )


# ---------- ejecución de comandos de sudo ----------


class SudoMessage:
    """Envuelve el mensaje de un sudo para reutilizar los comandos de tus plugins.

    Los plugins editan tu propio mensaje; el de otra persona no se puede editar, así que se responde
    (y las siguientes ediciones cambian esa respuesta). `sudo_level` dice quién lo usa.
    """

    def __init__(self, message, user_level):
        self.__dict__.update(_message=message, _reply=None, sudo_level=user_level)

    def __getattr__(self, name):
        return getattr(self.__dict__["_message"], name)

    async def edit_text(self, text, **kwargs):
        reply = self.__dict__["_reply"]
        if reply is None:
            self.__dict__["_reply"] = await self._message.reply_text(text, **kwargs)
        else:
            await reply.edit_text(text, **kwargs)
        return self.__dict__["_reply"]

    async def delete(self):
        """Borra tu respuesta y, solo en grupos y si puedes, el comando de la otra persona."""
        message = self.__dict__["_message"]
        targets = [self.__dict__["_reply"]]
        if message.chat and message.chat.type.value != "private":
            targets.append(message)
        for target in targets:
            if target is None:
                continue
            try:
                await target.delete()
            except Exception:
                pass


async def _is_sudo_command(_, __, message):
    user = message.from_user
    text = message.text or message.caption
    return bool(user and not user.is_bot and not message.outgoing and text and (text.startswith(SUDO_PREFIX) or text.startswith("$")) and level(user.id))


def command_filter():
    return filters.create(_is_sudo_command)


async def _deny(message, name):
    from kitdev.core.i18n import t

    try:
        await message.reply_text(t("sudo.denied", command=f"{SUDO_PREFIX}{name}"))
    except Exception as e:
        log.debug("No pude avisar de un comando no permitido: %s", e)


async def _send_snip(client, message):
    """`$nombre` de un sudo con permiso: envía tu snip con tu cuenta. True si lo atendió; si no hay snip con ese
    nombre o no tiene permiso no hace nada (puede ser un mensaje normal, como «$5»)."""
    text = (message.text or "").strip()
    if not text.startswith("$"):
        return False
    user_level = level(message.from_user.id)
    if not allowed(user_level, SNIP_SEND, message.from_user.id):
        return False
    from kitdev.plugins import snips as snips_plugin  # al usarlo ya está cargado

    return await snips_plugin.send_for_sudo(client, message, SudoMessage(message, user_level))


async def on_message(client, message):
    """Ejecuta el comando de un sudo con tu cuenta. Corre antes que PM Permit, AFK y el resto."""
    if await _send_snip(client, message):
        message.stop_propagation()
        return
    match = re.match(rf"{re.escape(SUDO_PREFIX)}(\w+)", message.text or message.caption or "")
    if not match:
        return
    name = match.group(1).lower()
    func = decorators.FUNCS.get(name)
    if func is None:
        return  # no es un comando tuyo: que siga el flujo normal
    user_level = level(message.from_user.id)
    # Un sudo normal solo ejecuta plugins incluidos: un addon con el nombre de un comando permitido no cuenta
    if not may_execute(message.from_user.id, name):
        log.warning("sudo audit: denied actor=%s command=%s chat=%s", message.from_user.id, name, message.chat.id)
        await _deny(message, name)
        message.stop_propagation()
        return
    if not await cmdfilter.command(name, prefixes=SUDO_PREFIX)(client, message):
        return  # p. ej. ".ban@otrobot": no es para este userbot
    log.info("sudo audit: dispatch actor=%s level=%s command=%s chat=%s", message.from_user.id, user_level, name, message.chat.id)
    await autodelete.entry(func)(client, SudoMessage(message, user_level))  # la función ya trae su propio manejo de errores
    message.stop_propagation()
