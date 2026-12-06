# Snips

[← Volver al README](../README.md) · [Todas las guías](README.md)

Un snip es un mensaje guardado con un nombre que puedes enviar al instante en cualquier chat. Sirve para respuestas que repites mucho: un saludo, las reglas del grupo, un sticker, un GIF.

## Guardar un snip

| Qué haces | Resultado |
| --- | --- |
| `.snip nombre` respondiendo a un mensaje | Guarda ese mensaje |
| `.snip nombre texto` | Guarda ese texto |
| `.snip nombre` respondiendo a un álbum | Guarda **todos los archivos del álbum** en un solo snip |
| `.snipadd nombre` respondiendo a un archivo o álbum | Suma archivos a un snip que ya existe |

Se pueden guardar:

- Texto, con su formato (negrita, cursiva, enlaces...)
- Fotos, videos, GIFs y stickers
- Notas de voz, notas de video, audios y archivos (con su pie de foto, si lo tienen)

No se pueden guardar encuestas, ubicaciones ni contactos. KitDev te avisa.

**El nombre:** letras, números, `_` y `-`, hasta 32 caracteres. No distingue mayúsculas. Si guardas otro snip con un nombre que ya existe, lo reemplaza. Si escribes `.snip $nombre`, el `$` se ignora.

> [!NOTE]
> En `.snip nombre texto`, el formato que aplicas con el menú de Telegram se conserva, pero el markdown escrito a mano (`**así**`) se guarda tal cual. Para un texto con formato, escríbelo en un mensaje, aplícale el formato y responde a ese mensaje con `.snip nombre`.

## Varios archivos en un solo snip (álbum)

Puedes guardar hasta **10 archivos** en un snip y se enviarán juntos, como un álbum:

- **De golpe:** responde a un álbum de Telegram con `.snip nombre` y se guardan todos sus archivos, con su pie de foto.
- **Poco a poco:** guarda el primer archivo con `.snip nombre` y ve sumando los demás con `.snipadd nombre`, respondiendo a cada uno. Si el snip era de texto, ese texto pasa a ser el pie del álbum.

Telegram no deja mezclar cualquier cosa en un álbum: se pueden juntar **fotos y videos**, o **solo archivos**, o **solo audios**. Los stickers, GIFs, notas de voz y notas de video no van en álbumes; KitDev te avisa si intentas combinarlos. El pie de foto se muestra en el primer archivo.

`.snips` los marca como `álbum de 4 archivos`. Para cambiar un álbum, vuelve a guardarlo con `.snip nombre`: reemplaza al anterior.

## Enviar un snip

Escribe `$nombre` en cualquier chat. KitDev envía el snip y borra tu mensaje. También sirve `$snip nombre`.

- Si respondes a otro mensaje al escribir `$nombre`, el snip se envía como respuesta a ese mensaje.
- En los grupos con temas, se envía en el mismo tema.
- Las personas con **sudo** también pueden escribir `$nombre` si les das ese permiso (Ajustes → 🔑 Sudo → 🛠 Comandos, plugin `snips`; viene apagado). El snip sale con tu cuenta y, en los grupos donde puedas borrar mensajes, se borra lo que escribieron. Un fullsudo siempre puede.
- Si el nombre no existe, no pasa nada: tu mensaje se queda como lo escribiste. Así puedes escribir cosas como `$5` sin problema.

## Ver y borrar

| Comando | Qué hace |
| --- | --- |
| `.snips` | Lista los snips guardados, con su tipo (`$saludo · texto`). Si son muchos, corta la lista y dice cuántos faltan |
| `.delsnip nombre` | Elimina un snip |

## Dónde se guardan

En la base de datos SQLite `data/kitdev.sqlite3`, en una tabla propia. No necesita ningún servicio externo. Está en el `.gitignore`: no se sube a Git. Haz una copia de `data/` si cambias de servidor.

De los archivos multimedia se guarda la referencia de Telegram (`file_id`), no el archivo. Esa referencia es de tu cuenta de userbot: **si cambias de cuenta o de sesión, los snips con multimedia dejan de enviarse** y los de texto siguen funcionando. En ese caso, vuelve a guardarlos.

**Referencias caducadas.** Telegram hace caducar con el tiempo la referencia de los archivos (el error `FILE_REFERENCE_X_EXPIRED`). Para que un snip no se rompa, al guardar un archivo KitDev **lo copia a tus Mensajes guardados** y recuerda de qué mensaje salió. Si al enviarlo Telegram dice que la referencia caducó, KitDev vuelve a pedir ese mensaje, guarda las referencias nuevas y lo reenvía solo. Esas copias las borra KitDev cuando borras o sustituyes el snip; lo que tú tengas en Mensajes guardados no se toca. **Si borras a mano esas copias, el snip ya no podrá renovarse.** Los snips guardados con una versión anterior no recuerdan su origen: si caducan, KitDev lo avisa y hay que guardarlos otra vez, respondiendo al archivo. En un chat que no permite reenviar no se puede copiar: ahí el origen es el propio mensaje, y mientras exista también se renueva.

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
