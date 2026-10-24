# Solución de problemas

[← Volver al README](../README.md) · [Todas las guías](README.md)

| Problema | Solución |
| --- | --- |
| `No module named kitdev` | Ejecuta el comando desde la carpeta raíz del proyecto (`KitDev/`), no desde dentro de `kitdev/` |
| `externally-managed-environment` al usar pip | Activa primero el entorno virtual (paso 4 de la [instalación](instalacion.md)) |
| Falla la instalación de `tgcrypto` o `uvloop` | En Debian / Ubuntu instala `build-essential python3-dev`. Si sigue fallando, crea el entorno con Python 3.12 o 3.13 |
| `Revisa tu archivo .env` al arrancar | Lee la lista que aparece debajo: indica qué variable falta o está mal escrita. Si el nombre está mal, sugiere el correcto |
| Pide número de teléfono o `Enter phone number or bot token` | Es una versión antigua de KitDev y falta `SESSION_STRING`. Haz `git pull` y revisa el `.env` |
| `AUTH_KEY_UNREGISTERED` o sesión inválida | La sesión se cerró o se copió mal. Genera una nueva con `gen_session.py` |
| `AUTH_KEY_DUPLICATED` | La misma sesión se usa en dos lugares a la vez. Genera una sesión distinta para cada instalación |
| Los comandos no responden | Revisa el `PREFIX` del `.env` y escribe los comandos desde la cuenta de la sesión |
| `.help` sale como texto, sin foto ni botones | Mira la consola: debe decir `Bot asistente en línea`. Si no, revisa el aviso que aparece. Comprueba también `assets/avatars/` y que Kurigram sea la versión fijada con `pip install -r requirements.txt` |
| `Unknown thumbnail_source` | Kurigram desactualizado: `pip install -r requirements.txt` |
| `No se pudo preparar el bot asistente` | BotFather no respondió, pidió esperar o la cuenta llegó a su límite de bots. Reinicia más tarde, o pon un bot propio en `BOT_TOKEN` |
| El bot no cambia la foto desde `/start` | Envíala como foto normal, no como archivo. La foto la aplica el userbot con BotFather, así que debe estar encendido. Si falla, mira el aviso de la consola |
| `Waiting for N seconds` | Telegram limita temporalmente algunas peticiones. KitDev espera y continúa. Evita reiniciar muchas veces seguidas |
| El grupo de logs no se crea o da `CHANNEL_INVALID` | KitDev crea uno nuevo si el guardado ya no existe. Si persiste, mira el aviso de la consola o usa tu propio grupo en `LOG_CHAT_ID` |
| `Modo dev desactivado` | Pon `DEV_MODE=true` en el `.env` y reinicia con `.restart` |
| `Falta la clave del modo dev` | Define `DEV_KEY` en el `.env` y reinicia |
| `Demasiados intentos` | Espera 5 minutos antes de volver a probar la clave |

¿No aparece tu problema? Abre un issue en el repositorio, con el aviso de la consola (sin tu sesión, tu `API_HASH` ni tokens).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
