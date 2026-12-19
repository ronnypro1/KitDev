# Solución de problemas

[← Volver al README](../README.md) · [Todas las guías](README.md)

| Problema | Solución |
| --- | --- |
| `No module named kitdev` | Ejecuta el comando desde la carpeta raíz del proyecto (`KitDev/`), no desde dentro de `kitdev/` |
| `externally-managed-environment` al usar pip | Activa primero el entorno virtual (paso 4 de la [instalación](instalacion.md)) |
| Falla la instalación de `tgcrypto` o `uvloop` | En Debian / Ubuntu instala `build-essential python3-dev`. Si sigue fallando, crea el entorno con Python 3.12 o 3.13. En Termux, mira [Termux](instalacion.md#termux-android): se instala lo mínimo sin ellas |
| `Revisa tu archivo .env` al arrancar | Lee la lista que aparece debajo: indica qué variable falta o está mal escrita. Si el nombre está mal, sugiere el correcto |
| Android cierra KitDev al apagar la pantalla | Usa `termux-wake-lock`, ejecútalo dentro de `tmux` y desactiva la optimización de batería para Termux ([Termux](instalacion.md#termux-android)) |
| Pide número de teléfono o `Enter phone number or bot token` | Es una versión antigua de KitDev y falta `SESSION_STRING`. Haz `git pull` y revisa el `.env` |
| `AUTH_KEY_UNREGISTERED` o sesión inválida | La sesión se cerró o se copió mal. Genera una nueva con `gen_session.py` |
| `AUTH_KEY_DUPLICATED` | La misma sesión se usa en dos lugares a la vez. Genera una sesión distinta para cada instalación |
| Los comandos no responden | Revisa el `PREFIX` del `.env` y escribe los comandos desde la cuenta de la sesión |
| `.help` sale como texto, sin foto ni botones | Mira la consola: debe decir `Bot asistente en línea`. Si no, revisa el aviso que aparece. Comprueba también `assets/avatars/` y que Kurigram sea la versión fijada con `pip install -r requirements.txt` |
| `Unknown thumbnail_source` | Kurigram desactualizado: `pip install -r requirements.txt` |
| `ffmpeg está instalado pero no funciona` en la consola (o un comando de stickers dice que falla) | Tu `ffmpeg` del sistema no arranca. Suele ser una actualización a medias de librerías (por ejemplo `libx265.so`). Actualiza el sistema: `sudo pacman -Syu` (Arch/CachyOS), `sudo apt-get install --reinstall ffmpeg` (Ubuntu/Debian) o `sudo dnf upgrade --refresh` (Fedora), y comprueba con `ffmpeg -version`. Mientras tanto KitDev usa el GIF de la consola y todo lo demás sigue igual |
| `No se pudo preparar el bot asistente` | BotFather no respondió, pidió esperar o la cuenta llegó a su límite de bots. Reinicia más tarde, o pon un bot propio en `BOT_TOKEN` |
| El bot no cambia la foto desde `/start` | Envíala como foto normal, no como archivo. La foto la aplica el userbot con BotFather, así que debe estar encendido. Si falla, mira el aviso de la consola |
| `Waiting for N seconds` | Telegram limita temporalmente algunas peticiones. KitDev espera y continúa. Evita reiniciar muchas veces seguidas |
| El grupo de logs no se crea o da `CHANNEL_INVALID` | KitDev crea uno nuevo si el guardado ya no existe. Si persiste, mira el aviso de la consola o usa tu propio grupo en `LOG_CHAT_ID` |
| `Modo dev desactivado` | Pon `DEV_MODE=true` en el `.env` y reinicia con `.restart` |
| `Falta la clave del modo dev` | Define `DEV_KEY` en el `.env` y reinicia |
| `Demasiados intentos` | Espera 5 minutos antes de volver a probar la clave |
| La hora de `.alive` sale en UTC | Elige tu zona en el asistente (`/start` → 🌎 Zona horaria). Si falla en Windows, instala `tzdata` con `pip install -r requirements.txt` |
| `.alive` no muestra la hora | El texto por defecto no lleva `{time}`. Añádelo en Ajustes → Alive → Texto ([Bot asistente](asistente.md#alive)) |
| El asistente sale en el idioma que no quiero | `/start` → 🌐 Idioma. La consola y el grupo de logs siempre están en español |
| `$nombre` no hace nada | El snip no existe: mira `.snips`. Los nombres admiten letras, números, `_` y `-` ([Snips](snips.md)) |
| Un snip con foto o sticker ya no se envía | Los snips guardan referencias de tu cuenta. Si cambiaste de cuenta o de sesión, vuelve a guardarlo |
| `No tienes permiso de admin para eso en este grupo` | Tu cuenta no es admin del grupo o le falta ese permiso. Revísalo en los permisos de admin del grupo |
| El bot no responde a `/ban` en un grupo | Actívalo en `/start` → Ajustes → 🛡 Admin, agrega el bot al grupo y hazlo admin. No funciona en el grupo de logs ni en el chat privado. Si lo usa otra persona, activa 👥 Admins del grupo ([Administración](administracion.md#modo-administrador-del-bot-asistente)) |
| `Me falta el permiso «…» para usar /comando` | Dale ese permiso al bot en los permisos de admin del grupo |
| `.install` dice `Modo dev bloqueado` | Desbloquéalo con `.dev tuclave` ([Modo dev](modo-dev.md)) |
| `.install` muestra una revisión y no instala | El plugin hace algo delicado (🔴 o 🟡). Lee el código; si confías, responde de nuevo al archivo con `.install force` ([Plugins](plugins.md#addons-con-install)) |
| No te llegan los mensajes del PM Bot | Revisa `/start` → Ajustes → PM Bot: debe estar activado, y mira dónde recibes (chat del bot o grupo de logs) ([PM Bot](pm-bot.md)) |
| Aparece `data/state.json estaba dañado` | Se restauró la última copia (`data/state.json.bak`) y el archivo dañado quedó en `data/state.json.corrupt`. Si no había copia válida, los ajustes empiezan vacíos y el asistente puede crearse de nuevo. Haz copias de la carpeta `data/` de vez en cuando |

¿No aparece tu problema? Abre un issue en el repositorio, con el aviso de la consola (sin tu sesión, tu `API_HASH` ni tokens).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
