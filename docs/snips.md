# Snips

[← Volver al README](../README.md) · [Todas las guías](README.md)

Un snip es un mensaje guardado con un nombre que puedes enviar al instante en cualquier chat. Sirve para respuestas que repites mucho: un saludo, las reglas del grupo, un sticker, un GIF.

## Guardar un snip

| Qué haces | Resultado |
| --- | --- |
| `.snip nombre` respondiendo a un mensaje | Guarda ese mensaje |
| `.snip nombre texto` | Guarda ese texto |

Se pueden guardar:

- Texto, con su formato (negrita, cursiva, enlaces...)
- Fotos, videos, GIFs y stickers
- Notas de voz, notas de video, audios y archivos (con su pie de foto, si lo tienen)

No se pueden guardar encuestas, ubicaciones ni contactos. KitDev te avisa.

**El nombre:** letras, números, `_` y `-`, hasta 32 caracteres. No distingue mayúsculas. Si guardas otro snip con un nombre que ya existe, lo reemplaza. Si escribes `.snip $nombre`, el `$` se ignora.

> [!NOTE]
> En `.snip nombre texto`, el formato que aplicas con el menú de Telegram se conserva, pero el markdown escrito a mano (`**así**`) se guarda tal cual. Para un texto con formato, escríbelo en un mensaje, aplícale el formato y responde a ese mensaje con `.snip nombre`.

## Enviar un snip

Escribe `$nombre` en cualquier chat. KitDev envía el snip y borra tu mensaje. También sirve `$snip nombre`.

- Si respondes a otro mensaje al escribir `$nombre`, el snip se envía como respuesta a ese mensaje.
- En los grupos con temas, se envía en el mismo tema.
- Si el nombre no existe, no pasa nada: tu mensaje se queda como lo escribiste. Así puedes escribir cosas como `$5` sin problema.

## Ver y borrar

| Comando | Qué hace |
| --- | --- |
| `.snips` | Lista los snips guardados, con su tipo (`$saludo · texto`). Si son muchos, corta la lista y dice cuántos faltan |
| `.delsnip nombre` | Elimina un snip |

## Dónde se guardan

En la base de datos SQLite `data/kitdev.sqlite3`, en una tabla propia. No necesita ningún servicio externo. Está en el `.gitignore`: no se sube a Git. Haz una copia de `data/` si cambias de servidor.

De los archivos multimedia se guarda la referencia de Telegram (`file_id`), no el archivo. Esa referencia es de tu cuenta de userbot: **si cambias de cuenta o de sesión, los snips con multimedia dejan de enviarse** y los de texto siguen funcionando. En ese caso, vuelve a guardarlos.

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
