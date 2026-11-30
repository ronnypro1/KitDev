# Bot asistente

[← Volver al README](../README.md) · [Todas las guías](README.md)

Una cuenta de usuario no puede enviar botones en Telegram, solo un bot puede. Por eso KitDev crea un **bot asistente** y lo ejecuta dentro del mismo proceso mientras el userbot está encendido.

## Qué hace

- **Se crea solo:** el userbot habla con [@BotFather](https://t.me/BotFather) desde tu cuenta, con el nombre `KitDev Assistant` y un username aleatorio como `kitdev_a1b2c3_bot`.
- **Foto:** al crearlo se le pone una imagen al azar de `assets/avatars/`. Puedes cambiarla cuando quieras con `.botfoto`, o eligiendo tú la foto desde su chat privado (ver más abajo).
- **Logs:** el bot publica en el grupo **KitDev Logs** los avisos de inicio y de parada.
- **Menú `.help`:** el userbot le pide el menú al bot mediante el modo inline, que se activa solo con BotFather. El menú aparece como "vía @tu_bot", con una foto y botones para cambiar de página. El botón **⚙️ Ajustes** abre el chat privado con el bot directamente en los ajustes (enlace `t.me/tu_bot?start=settings`). **Si activas los mensajes efímeros** (Ajustes → **Help** → **Efímero**; viene desactivado), en grupos donde el bot asistente es administrador el menú lo ves solo tú (Bot API 10.3) y el botón **Cerrar** lo hace desaparecer. Si el bot no es admin del grupo (o estás en un chat privado), se envía el menú normal. Su foto, video o GIF se cambia en Ajustes → **Help** (si no eliges, se usa una imagen al azar de `assets/avatars`). Con `.help nombre` (por ejemplo `.help info`) se ven en texto los comandos de un plugin y sus descripciones; también vale el nombre de un comando.
- **Menú `/start`:** en su chat privado tienes un menú con tus ajustes (ver la siguiente sección). Solo tú lo ves.
- **PM Bot:** si otra persona le escribe, el bot puede reenviarte sus mensajes. Mira la guía de [PM Bot](pm-bot.md).
- **Moderación de grupos:** puede usar los mismos comandos de [administración](administracion.md) en los grupos donde sea admin.
- **Solo para ti:** si otra persona pulsa un botón de `.help` o del menú `/start`, ve un aviso y no pasa nada.

## El menú /start

Abre el chat privado del bot y pulsa **Iniciar** (`/start`):

| Botón | Qué hace |
| --- | --- |
| 🌐 Idioma | Español o inglés ([más abajo](#idioma)) |
| ⚙️ Ajustes | [PM Bot](pm-bot.md), [PM Permit](pm-permit.md), Help, [Emojis de `.info`](info.md#cambiar-los-emojis), Alive, Admin ([modo administrador](administracion.md#modo-administrador-del-bot-asistente)), Sudo ([panel de sudo](sudo.md#panel-de-sudo)), [Autoborrado](#autoborrado-de-las-respuestas), [Prefijo](#prefijo-de-los-comandos) y Copias ([copias automáticas](backup.md#copias-automáticas)) |
| ✨ Stats | Muestra tu cuenta y los datos de KitDev ([más abajo](#stats)) |
| 📻 Broadcast | Envía un mensaje a todos los usuarios del bot ([más abajo](#broadcast)) |
| 🌎 Zona horaria | Elige tu zona ([más abajo](#zona-horaria)) |
| 🖼 Cambiar foto del bot | Pone una foto nueva al bot ([más abajo](#cambiar-su-foto-desde-telegram)) |

Todos los menús son mensajes ricos con los botones dentro y de color: **verde** para activar, añadir o confirmar, **rojo** para desactivar, borrar, restablecer o cancelar, **azul** para entrar a una sección o cambiar un valor, y **sin color** para volver.

## Idioma

El asistente funciona en **español** (por defecto) y en **inglés**. Elige el idioma en **🌐 Idioma**, con efecto inmediato y sin reiniciar. Se guarda en `data/state.json`.

El idioma afecta a:

- El menú `/start`, los ajustes y los avisos del asistente
- El menú `.help`, las descripciones de los comandos y su explicación
- Las respuestas de los plugins en tus chats, incluidos los errores que ves
- Los textos que ve quien escribe al bot (bienvenida, avisos y antispam)

La consola y el grupo de logs se quedan en español.

## Zona horaria

Se usa en la variable `{time}` de [`.alive`](#alive). Por defecto es UTC.

- **Rápidas:** Guayaquil, Bogotá, Lima, Ciudad de México, Buenos Aires, Madrid, Nueva York y UTC.
- **✏️ Otra zona:** escribe el nombre de tu ciudad, por ejemplo `Guayaquil` o `São Paulo`. No importan las mayúsculas ni las tildes. Si hay varias coincidencias (hasta 10), el bot te muestra botones para elegir; si son demasiadas, te pide algo más específico. También sirve el nombre completo, como `America/Guayaquil`.
- Si no encuentra la ciudad, prueba con una grande cercana. La lista completa está en [Wikipedia](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones).

La hora sale con el formato `31/10/2026 14:05`. En Windows hace falta el paquete `tzdata`, que viene en `requirements.txt`.

## Autoborrado de las respuestas

En **Ajustes → 🧹 Autoborrado** (solo el dueño) eliges que la respuesta de tus comandos se borre sola a los **2 o 5 segundos**, o lo apagas (es lo normal).

- Se borra el mensaje del comando cuando **termina bien**: en tu cuenta es el mismo que editas con el resultado (por ejemplo, `.ban` → «Baneado»). Si el comando falla, no se borra, para que alcances a leer el error.
- Con [sudo](sudo.md), se borra la respuesta de tu userbot y, en grupos (si puedes borrar mensajes), también el comando de quien tiene sudo.
- **No se borran** los comandos que muestran información o contenido que quieres conservar: `alive`, `help`, `info`, `id`, `gifts`, `dev`, `getdb`, `listdb`, `snip`, `snips`, `gbans`, `warns`, `approved` (`aprobados`), `listsudo`, `addons`, `install`, `mypacks`, `packinfo`, `stickerinfo`, `getsticker`, `kang`, `tiny`, `tosticker` y `toimg`. Tampoco los de los addons, salvo que su autor lo pida (mira [Plugins](plugins.md#crear-un-plugin)).
- Lo que escribe el bot asistente (`/ban` y demás) no se borra.

## Prefijo de los comandos

En **Ajustes → ⌨️ Prefijo** (solo el dueño) cambias el prefijo con el que escribes tus comandos, sin tocar el `.env` ni reiniciar:

- **✏️ Cambiar**: el bot te pide el nuevo prefijo. Puede ser un símbolo o un emoji (`!`, `🔥`, `𑂅`...), de 1 a 3 caracteres y sin espacios. Vale al instante: el anterior deja de funcionar.
- **↩️ Usar el del .env**: vuelve al `PREFIX` del `.env` (por defecto `.`). Si eliges el mismo que el del `.env`, no se guarda nada aparte.
- Lo que elijas aquí manda sobre el `.env`. Si te equivocas, el bot asistente no usa prefijo: entra a **Ajustes → ⌨️ Prefijo** y cámbialo.
- El prefijo de quien tiene sudo (`SUDO_PREFIX`) no cambia: sigue en el `.env`.

## AFK

En **Ajustes → 💤 AFK** eliges cuántos segundos como mínimo pasan entre una respuesta del [modo AFK](afk.md) y la siguiente a la misma persona en el mismo chat. El mínimo es 10 s (valor de fábrica), sin máximo, y queda bajo tu discreción.

## Alive

En **⚙️ Ajustes → 🟢 Alive** personalizas lo que muestra `.alive`:

| Botón | Qué hace |
| --- | --- |
| 📝 Texto | Cambia el texto. Admite el formato de Telegram y las variables de abajo. **↩ Restablecer** vuelve al texto por defecto |
| 🎞 Media | Añade una foto, video o GIF (normal, no como archivo, máximo 20 MB) |
| 🗑 Borrar media | Quita la media |

**Variables del texto:**

| Variable | Se reemplaza por |
| --- | --- |
| `{uptime}` | Tiempo encendido |
| `{python}` | Versión de Python |
| `{kurigram}` | Versión de Kurigram |
| `{db}` | Base de datos que usas y su versión, por ejemplo `PostgreSQL 17.5` |
| `{version}` | Versión de KitDev |
| `{name}`, `{username}` | Tu nombre y tu usuario |
| `{time}` | La fecha y hora en tu [zona horaria](#zona-horaria) |
| `{e:alive}`, `{e:uptime}`, `{e:python}`, `{e:kurigram}` | Emojis. Son premium si tu cuenta tiene Telegram Premium; si no, el emoji normal. Mira [Emojis premium](emojis-premium.md) |

El texto por defecto no lleva `{time}`: añádelo tú si quieres ver la hora. Si ya habías cambiado el texto antes de que existiera `{db}`, añádelo también para ver la base de datos.

## Stats

Muestra una ventana con tu nombre, usuario, ID, teléfono, si tienes Premium, el tiempo encendido, cuántos usuarios han escrito al bot, cuántos comandos hay y la versión de KitDev.

## Broadcast

Envía un mensaje a todas las personas que han iniciado el bot o le han escrito.

1. Pulsa **📻 Broadcast**. El bot te dice a cuántas personas llegaría.
2. Envíale el mensaje que quieres difundir (texto, foto, etc.). Tienes 5 minutos.
3. Confirma con **✅ Enviar**, o cancela con **✖ Cancelar**.
4. Mientras se envía ves el avance y un botón **⛔ Detener**. Al terminar, el resumen indica cuántos se enviaron, cuántos bloquearon al bot y cuántos fallaron.

Solo hay un broadcast a la vez.

## Cambiar su foto desde Telegram

1. En el menú `/start`, pulsa **🖼 Cambiar foto del bot**.
2. Envíale la foto que quieras, como **foto normal** (no como archivo). Tienes 5 minutos. El botón **✖ Cancelar** vuelve al menú.
3. El bot responde `⏳ Procesando la foto...` y después `✅ Foto actualizada.` La foto la aplica el userbot con BotFather, así que KitDev debe estar encendido.

## Fotos para la elección al azar

Copia archivos `.png`, `.jpg` o `.jpeg` a `assets/avatars/`. Mejor cuadradas, de 512×512 o más y de menos de 1 MB. KitDev elige una al azar cada vez, tanto para el bot nuevo como para `.botfoto` y el menú `.help`.

## Usar un bot propio

Pon su token en `BOT_TOKEN` (ver las variables en la [instalación](instalacion.md)). Para que `.help` pueda usar botones, el bot debe pertenecer a tu misma cuenta en BotFather (KitDev activa su modo inline automáticamente). Si no es así, el menú se muestra como texto simple.

## Límites

BotFather limita cuántos bots puede crear una cuenta y puede pedir esperar si se crean muchos seguidos, o si cambias la foto muchas veces seguidas. Si algo falla, KitDev lo indica en la consola, sigue funcionando sin el asistente y `.help` se muestra como texto.

El token del bot se guarda en `data/state.json`, que no se sube a Git. Si tienes dudas con el asistente, mira la [solución de problemas](solucion-de-problemas.md).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
