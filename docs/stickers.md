# Stickers

[← Volver al README](../README.md) · [Todas las guías](README.md)

El plugin `stickertools` reúne todo lo de stickers. En casi todos los comandos respondes al mensaje con el medio.

## Crear y convertir

| Comando | Responde a | Qué hace |
| --- | --- | --- |
| `.kang [emoji] [número]` | sticker, foto, GIF o video | Lo agrega a tu paquete |
| `.kang` | un mensaje con **emojis premium** | Roba esos emojis a tus paquetes de emojis |
| `.kang emoji` | foto o sticker estático | Convierte la imagen en un emoji (100×100) y lo agrega a tu paquete de emojis |
| `.tiny` | sticker, foto, GIF o video | Crea un sticker pequeño (un tercio del lienzo, centrado) |
| `.tosticker` | foto, GIF o video | Lo convierte en sticker y lo envía, sin guardarlo en ningún paquete |
| `.destroy` (o `.destruir`) | sticker animado | Lo desordena: la animación queda "rota" |
| `.toimg` (o `.getsticker`) | sticker | Sticker estático → PNG (como archivo, con transparencia); de video o animado → GIF |

## Paquetes e información

| Comando | Qué hace |
| --- | --- |
| `.mypacks` | Tus paquetes con **botones por sección**: Estáticos, Animados, Video y Emojis premium. Al pulsar una sección ves sus paquetes, y al pulsar un paquete, su información con un botón para abrirlo |
| `.packinfo` | Información de un paquete: respondiendo a un sticker, o con `.packinfo nombre` o con el enlace del paquete |
| `.stickerinfo` | Datos de un sticker: tipo, emoji, paquete, ID, ID único, tamaño y formato (y el ID del emoji si es premium) |
| `.delsticker` | Quita de tu paquete el sticker al que respondes |
| `.stickername Nuevo título` | Renombra el paquete del sticker al que respondes (máx. 64 caracteres) |

`.mypacks` y `.packinfo` usan el bot asistente para mostrar los botones (solo tú puedes usarlos). Si el asistente no está disponible, se muestra el mismo contenido en texto con los enlaces. `.delsticker` y `.stickername` solo funcionan con paquetes que creaste tú.

## Cómo se guardan los stickers (`.kang`)

- Los paquetes los crea KitDev en tu cuenta, sin hablar con @Stickers. Telegram no deja mezclar tipos, así que hay un paquete para cada uno: **estáticos**, **animados**, **de video**, y lo mismo para **emojis** (`emojis estáticos`, `animados` y `de video`). Se llaman `kd<tu id>_<tipo>_<número>`.
- Si el paquete no existe se crea con ese sticker; si está lleno (120 stickers, 200 en emojis) pasa solo al siguiente número y lo recuerda. `.kang 2 😎` elige el paquete 2 y el emoji 😎.
- El emoji del sticker es el que indiques; si no, el del sticker, y si no, 🤔.
- Una foto se convierte a WEBP de 512 px; un GIF o video, a WEBM (3 segundos, sin audio, máx. 256 KB). Un sticker que ya es válido se sube tal cual.

### Robar emojis premium

Responde con `.kang` a un mensaje que tenga emojis premium (o a un emoji suelto): KitDev toma todos los que lleve, hasta 50, y los agrega a tus paquetes de emojis. Puedes hacerlo aunque no tengas Premium; para **usarlos** al escribir sí necesitas Premium en tu cuenta.

## Qué necesita

- **Pillow** para las imágenes (está en `requirements.txt`).
- **ffmpeg** para GIF y video: `sudo pacman -S ffmpeg` (Arch/CachyOS), `sudo apt install ffmpeg` (Ubuntu/Debian) o `pkg install ffmpeg` (Termux).
- **lottie** y **cairosvg** solo para pasar stickers **animados a GIF** con `.toimg`: `pip install lottie cairosvg` (cairosvg necesita la librería Cairo del sistema). Sin ellos, todo lo demás funciona y el comando te dice qué instalar.

Cada comando funciona sin lo que no necesita: por ejemplo, las fotos y los stickers estáticos no piden ffmpeg.

## Límites de Telegram

Estático: WEBP, máx. 512 KB, un lado de 512 px. Animado: TGS, máx. 64 KB. Video: WEBM VP9, máx. 3 segundos y 256 KB. Emoji estático: 100×100 px. Si el resultado no cabe, el comando lo avisa.
