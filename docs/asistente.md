# Bot asistente

[← Volver al README](../README.md) · [Todas las guías](README.md)

Una cuenta de usuario no puede enviar botones en Telegram, solo un bot puede. Por eso KitDev crea un **bot asistente** y lo ejecuta dentro del mismo proceso mientras el userbot está encendido.

## Qué hace

- **Se crea solo:** el userbot habla con [@BotFather](https://t.me/BotFather) desde tu cuenta, con el nombre `KitDev Assistant` y un username aleatorio como `kitdev_a1b2c3_bot`.
- **Foto:** al crearlo se le pone una imagen al azar de `assets/avatars/`. Puedes cambiarla cuando quieras con `.botfoto`, o eligiendo tú la foto desde su chat privado (ver más abajo).
- **Logs:** el bot publica en el grupo **KitDev Logs** los avisos de inicio y de parada.
- **Menú `.help`:** el userbot le pide el menú al bot mediante el modo inline, que se activa solo con BotFather. El menú aparece como "vía @tu_bot", con una foto y botones para cambiar de página.
- **Solo para ti:** si otra persona pulsa un botón de `.help`, ve un aviso y no pasa nada.

## Cambiar su foto desde Telegram

1. Abre el chat privado del bot y pulsa **Iniciar** (`/start`). Solo tú, el dueño, ves la bienvenida con el botón **🖼 Cambiar foto del bot**. Cualquier otra persona solo ve "Este bot es de uso privado".
2. Pulsa el botón y envíale la foto que quieras, como **foto normal** (no como archivo). Tienes 5 minutos. El botón **✖ Cancelar** vuelve a la bienvenida.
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
