# kitdev/core/client.py

import asyncio
import html
import unicodedata

from pyrogram import Client

from kitdev import __version__
from kitdev.config import API_HASH, API_ID, SESSION_STRING
from kitdev.core import banner
from kitdev.core.emoji import set_premium
from kitdev.core.errors import safe_call, set_notifier
from kitdev.core.logs import log, send_log

# Caracteres que parecen espacios pero no se ven (relleno de Hangul, braille vacío)
INVISIBLE = {"\u3164", "\u115f", "\u1160", "\uffa0", "\u2800"}


def _visible(text):
    chars = (
        c
        for c in (text or "")
        if c not in INVISIBLE and unicodedata.category(c) != "Cf"
    )
    return "".join(chars).strip()


def _describe(me):
    raw = " ".join(filter(None, [me.first_name, me.last_name]))
    name = _visible(raw)
    if not name:
        name = f"nombre invisible {ascii(raw)}" if raw else "sin nombre"
    username = f"@{me.username}" if me.username else "sin username"
    return f"{name} ({username}, id {me.id})"


async def load_data():
    """Abre la base de datos y carga lo que se consulta de memoria (listas pequeñas y el estado AFK)."""
    from kitdev.core import afk, gban, mentions, pmpermit, store, sudo, users

    await store.init()
    for load in (sudo.load, gban.load, afk.load, users.load, mentions.load, pmpermit.load):
        await load()


async def _recover_assistant(client):
    from kitdev.core.inline import start_bot

    for delay in (2, 5, 10, 30, 60):
        await asyncio.sleep(delay)
        if await safe_call("recuperar el bot asistente", start_bot(client), notify=False):
            log.info("Bot asistente recuperado automáticamente")
            return
    log.warning("No se recuperó el bot asistente durante los reintentos de arranque")


class KitClient(Client):
    async def start(self, *args, **kwargs):
        await load_data()  # antes de recibir nada: las listas (sudo, gban...) deben estar cargadas
        banner.startup_step(63, "Conectando con Telegram")
        await super().start(*args, **kwargs)
        me = await self.get_me()
        banner.startup_step(70, "Conexión con Telegram establecida")
        log.info("KitDev v%s iniciado como %s", __version__, _describe(me))
        set_premium(me.is_premium)
        log.info(
            "Emojis premium: %s",
            "activados" if me.is_premium else "desactivados (la cuenta no tiene Premium)",
        )
        set_notifier(lambda text, document=None: send_log(self, text, document, html_text=True))

        from kitdev.core.loader import FAILED, official_status

        _, blocked = official_status()
        # Expected signature rejections have a dedicated final security notice.
        other_failures = {name: reason for name, reason in FAILED.items()
                          if not (name.startswith("addon ") and name[6:] in blocked)}
        if other_failures:
            lines = "\n".join(f"• {name}: {reason}" for name, reason in other_failures.items())
            await send_log(
                self,
                f"⚠️ **Plugins con errores al cargar**\n{html.escape(lines)}",
            )

        from kitdev.core.inline import start_bot

        log.info("Iniciando el bot asistente...")
        banner.startup_step(75, "Iniciando bot asistente")
        assistant_ready = bool(await safe_call("bot asistente", start_bot(self)))
        banner.startup_step(80, "Bot asistente en línea" if assistant_ready else
                            "Asistente temporalmente no disponible · reintentando", warning=not assistant_ready)
        self._assistant_retry_task = None
        if not assistant_ready:
            self._assistant_retry_task = asyncio.create_task(_recover_assistant(self))
        from kitdev.core.addons import start_auto

        start_auto(self)
        from kitdev.core.gban import start_auto as start_gban

        start_gban(self)
        from kitdev.core.autobackup import start_auto as start_backups

        start_backups(self)
        from kitdev.core import sanctions

        sanctions.start_auto(self)
        from kitdev.core import whisper

        self._whisper_task = asyncio.create_task(whisper.purge_loop())
        banner.startup_step(82, "KitDev escuchando · preparando despliegue")
        log.info("KitDev escuchando mensajes; completando despliegue...")
        # Ya escucha: el aviso de despliegue no debe retrasar la recepción de mensajes.
        from kitdev.core.updater import announce, watch_updates

        self._deploy_task = asyncio.create_task(safe_call("mensaje de despliegue", announce(self)))
        self._update_notice_task = asyncio.create_task(watch_updates(self))
        return self

    async def stop(self, *args, **kwargs):
        banner.startup_abort("Arranque interrumpido")
        task = getattr(self, "_deploy_task", None)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        updates = getattr(self, "_update_notice_task", None)
        if updates is not None and not updates.done():
            updates.cancel()
            await asyncio.gather(updates, return_exceptions=True)
        recovery = getattr(self, "_assistant_retry_task", None)
        if recovery is not None and not recovery.done():
            recovery.cancel()
            await asyncio.gather(recovery, return_exceptions=True)
        cleanup = getattr(self, "_whisper_task", None)
        if cleanup is not None:
            cleanup.cancel()
            await asyncio.gather(cleanup, return_exceptions=True)
        from kitdev.core.inline import stop_bot

        from kitdev.core.addons import stop_auto

        stop_auto()
        from kitdev.core.gban import stop_auto as stop_gban

        stop_gban()
        from kitdev.core import autobackup

        autobackup.stop_auto()
        from kitdev.core import sanctions

        sanctions.stop_auto()
        log.info("Deteniendo KitDev...")
        from kitdev.core import contacts, state

        await contacts.stop()
        await safe_call("copia final", autobackup.on_stop(self))
        await asyncio.to_thread(state.flush)  # con una base remota, los últimos ajustes cambiados
        await send_log(self, "🛑 **KitDev detenido**")
        await safe_call("detener el asistente", stop_bot())
        return await super().stop(*args, **kwargs)


app = KitClient(
    "kitdev",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
    in_memory=True,
)
