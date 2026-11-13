# Backup y mudanza

[← Volver al README](../README.md) · [Todas las guías](README.md)

Para mudarte a otro VPS o a Termux sin perder tus datos, usa estos dos comandos.

| Comando | Qué hace |
| --- | --- |
| `backup` | Crea un archivo con tus datos y te lo envía a **Mensajes guardados** |
| `restore [-y]` | Respondiendo a ese archivo, lo restaura y reinicia el userbot. Antes pide confirmación con botones; con `-y` la omite |

## Qué incluye

Todo lo que hay en la carpeta `data/`: ajustes e idioma, base de datos (usuarios del bot, advertencias, lista de **gban**, personas con [sudo](sudo.md)), addons instalados y media (fotos, GIFs y videos del menú, bienvenida y PM Permit).

**No incluye el `.env`**: ahí está tu sesión y es mejor no enviarla por Telegram. Tampoco incluye `data/cache/` (la animación del mensaje de despliegue), que se regenera sola.

## Mudarte paso a paso

1. En el userbot viejo: `.backup`. Te llega el archivo a Mensajes guardados.
2. En el lugar nuevo: clona KitDev, crea el `.env` (puedes copiarlo a mano) e inicia el userbot.
3. Desde Mensajes guardados, responde al archivo del backup con `.restore`.
4. El asistente te avisa con botones de que **se reemplazará toda tu carpeta `data/`** (base de datos, ajustes, token del bot y addons). Toca **Sí, restaurar** y KitDev se reinicia y aplica el backup. Ya tienes todo como estaba.

> No corras el userbot viejo y el nuevo a la vez con la misma `SESSION_STRING`: Telegram cierra la sesión. Detén el viejo antes de usar el nuevo.

## Seguridad

- `restore` solo acepta archivos `.tar.gz` con rutas dentro de `data/` y los revisa antes de aplicarlos (sin rutas fuera de `data/`, enlaces ni archivos de tamaño desmedido).
- La confirmación usa el [bot asistente](asistente.md). Si no está disponible, `.restore` te lo dice y puedes usar `.restore -y`. Si cancelas, o no respondes en 5 minutos, no se restaura nada y se borra el archivo descargado.
- Tus datos anteriores no se borran: quedan en `data.old-<fecha>` (se conservan los dos últimos).
- El backup se aplica al reiniciar, no con el userbot corriendo, para no tocar la base mientras está abierta.
