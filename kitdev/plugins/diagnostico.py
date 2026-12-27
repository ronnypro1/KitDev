"""Owner-only runtime diagnostics."""
import asyncio
import html
import secrets
import time

from pyrogram import raw, enums

from kitdev.core import diagnostics, i18n
from kitdev.core.decorators import cmd
from kitdev.plugins.alive import START, fmt

_running = asyncio.Lock()
_last = 0.0


@cmd("diagnostico", "Mide el rendimiento de KitDev (solo propietario)", keep=True)
async def diagnostico(client, message):
    global _last
    en = i18n.current() == "en"
    if _running.locked() or (_last and time.monotonic() - _last < 5):
        await message.edit_text("Try again in a few seconds." if en else "Inténtalo en unos segundos.")
        return
    async with _running:
        try:
            d = await diagnostics.collect(
                lambda: client.invoke(raw.functions.Ping(ping_id=secrets.randbits(63)))
            )
            def ms(value):
                return "N/D" if value is None else f"{value:.1f} ms"

            title = "KitDev · Diagnostics" if en else "KitDev · Diagnóstico"
            rows = [
                ("Uptime" if en else "Tiempo activo", fmt(time.time() - START)),
                ("CPU (1 core)" if en else "CPU (1 núcleo)", f'{d["cpu"]:.1f}%'),
                ("RAM (RSS)", "N/D" if d["rss"] is None else f'{d["rss"]:.1f} MiB'),
                ("Event loop lag" if en else "Retraso del bucle", ms(d["lag"])),
                ("Telegram RPC", ms(d["tg_ms"])),
                ("Database" if en else "Base de datos", f'{d["db"]} · {ms(d["db_ms"])}'),
                ("Async tasks" if en else "Tareas async", str(d["tasks"])),
                ("Python threads" if en else "Hilos Python", str(d["threads"])),
                ("Auto messages" if en else "Mensajes automáticos", str(d["automatic"])),
                ("Active windows" if en else "Ventanas activas", str(d["windows"])),
                ("PM Permit cache" if en else "Caché PM Permit", str(d["pmp"])),
                ("Pending profiles" if en else "Perfiles pendientes", str(d["contacts"])),
            ]
            # Keep the report in Saved Messages, without routing it through an inline bot.
            body = "\n".join(f"<b>{html.escape(k)}:</b> {html.escape(v)}" for k, v in rows)
            await message.edit_text(f"<b>{title}</b>\n\n{body}", parse_mode=enums.ParseMode.HTML)
        finally:
            _last = time.monotonic()
