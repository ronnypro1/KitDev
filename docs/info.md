# Info de usuario

[← Volver al README](../README.md) · [Todas las guías](README.md)

`.info` muestra lo que Telegram deja ver a tu cuenta sobre otra cuenta, con su foto de perfil pública si la tiene.

## Uso

| Comando | Qué hace |
| --- | --- |
| `.info` | Tu propia cuenta (o la de quien respondes / la del chat privado donde lo uses) |
| `.info @usuario` | Busca por username |
| `.info 123456` | Busca por ID |
| Responder + `.info` | La persona a la que respondes |
| `.gifts` | Lista los regalos que la persona muestra en su perfil (mismos modos de indicar a la persona que `.info`) |

## Qué muestra

- Nombre (clicable: abre su perfil), **ID**, **username** y los **otros usernames** (coleccionables), marcando los inactivos.
- **DC** (centro de datos): Telegram solo lo da si la cuenta tiene foto pública.
- Estado (en línea / visto recientemente / última vez), idioma.
- Etiquetas: Premium, verificado, scam, falso, bot, eliminada, restringida, soporte, contacto, contacto mutuo, amigo cercano y bloqueado por ti.
- **Historias** (activas, fijadas, ocultas por ti), **regalos** y **rating** de la cuenta.
- **Negocio**: horario semanal (con zona horaria y si está abierto ahora), ubicación y presentación.
- **Emoji de estado** (el emoji en sí, con su título si es un regalo y hasta cuándo). Con Premium se envía el emoji personalizado; sin Premium Telegram no lo permite, así que sale su emoji normal como enlace a su pack, su ID, y se manda su sticker aparte.
- Cumpleaños, canal personal, bio, grupos en común, número de fotos de perfil y, en bots, usuarios mensuales.

Lo que la persona oculte por privacidad no sale. Si el texto es muy largo, va en un mensaje aparte debajo de la foto.

## Cambiar los emojis

Cada sección lleva un emoji (premium si tu cuenta tiene Premium, normal si no). Para cambiarlos: asistente → `/start` → **Ajustes** → **🎨 Emojis**, elige la sección y envíale el emoji nuevo:

- Un **emoji normal** se guarda tal cual.
- Un **emoji premium** se detecta solo (necesitas Premium para poder enviarlo) y se guarda con su ID. Con Premium se verá el premium; sin Premium, su emoji normal.
- **↩ Por defecto** restablece una sección y **♻️ Restablecer todos** las restablece todas.

Los emojis por defecto están en `kitdev/core/emoji.py`.

## Regalos

`.gifts` muestra hasta 40 regalos: los fijados primero (📌), los únicos con su enlace `t.me/nft/…`, número y modelo, y los normales con su emoji, estrellas y quién lo envió (si no lo oculta). Solo se ven los que la persona muestra en su perfil.
