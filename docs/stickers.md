# Stickers

[← Volver al README](../README.md) · [Todas las guías](README.md)

El plugin `stickertools` trae tres comandos. En todos respondes al mensaje con el medio.

| Comando | Responde a | Qué hace |
| --- | --- | --- |
| `.destroy` (o `.destruir`) | un sticker animado | Lo desordena: la animación queda "rota" y se envía como sticker nuevo |
| `.tiny` | sticker, foto, GIF o video | Crea un sticker pequeño (el contenido ocupa un tercio del lienzo, centrado) |
| `.kang [emoji] [número]` | sticker, foto, GIF o video | Lo agrega a tu paquete de stickers |

## `.kang`

- Los paquetes los crea KitDev en tu cuenta, sin hablar con @Stickers. Telegram no deja mezclar tipos, así que hay un paquete para cada uno: **estáticos**, **animados** y **de video**. Se llaman `kd<tu id>_<tipo>_<número>` y su título es `Tu nombre · KitDev <tipo> <número>`.
- Si el paquete no existe, se crea con ese sticker. Si está lleno (120 stickers), pasa solo al siguiente número y lo recuerda.
- El emoji es el que indiques; si no, el del sticker, y si no, 🤔. El número elige el paquete: `.kang 2 😎`.
- Una foto o imagen se convierte a WEBP de 512 px; un GIF o video, a WEBM (3 segundos, sin audio, máx. 256 KB). Un sticker que ya es válido se sube tal cual.
- Al terminar, el mensaje se convierte en el enlace al paquete.

## Qué necesita

- **Pillow** para las imágenes (ya está en `requirements.txt`: `pip install -r requirements.txt`).
- **ffmpeg** para GIF y video: `sudo apt install ffmpeg` (Ubuntu/Debian), `sudo pacman -S ffmpeg` (Arch/CachyOS) o `pkg install ffmpeg` (Termux). Sin él, las fotos y los stickers siguen funcionando.

## Límites de Telegram

Estático: WEBP, máx. 512 KB, un lado de 512 px. Animado: TGS, máx. 64 KB. Video: WEBM VP9, máx. 3 segundos y 256 KB. Si el resultado no cabe, el comando lo avisa.
