# Modo AFK

[← Volver al README](../README.md) · [Todas las guías](README.md)

Avisa automáticamente a quien te busque que no estás. Responde **tu propia cuenta** (no hace falta el asistente) y todo se guarda en la base de datos.

| Comando | Qué hace |
| --- | --- |
| `afk` | Activa el modo AFK sin razón |
| `afk razón` | Lo activa con una razón, por ejemplo `.afk comiendo, vuelvo en 20 min` |
| `afk` respondiendo a una foto, video, GIF, sticker o nota de video | Lo activa y esa multimedia se envía con cada respuesta (con o sin razón) |
| `unafk` | Sale del modo AFK |

Al activarlo, el mensaje con tu comando cambia a una sola línea: `💤 Tu nombre ahora está AFK` (con tu nombre como mención). La razón y la multimedia se ven en las respuestas que envía. Si respondes a algo que no es foto, video, GIF, sticker ni nota de video, se ignora y queda sin multimedia.

## Cuándo responde

- Alguien te **menciona** con tu `@usuario` en un grupo.
- Alguien **responde a un mensaje tuyo** en un grupo.
- Alguien te escribe al **privado**.

La respuesta dice desde hace cuánto estás AFK y la razón, por ejemplo:

```
💤 Estoy AFK desde hace 2 h 5 min.
Razón: comiendo
```

Si guardaste una foto, video o GIF, va con ese texto como pie. Los stickers y las notas de video no admiten pie, así que se envían primero y el texto va justo después. La respuesta es a su mensaje y respeta los temas de los grupos.

**Como máximo una vez cada 10 segundos** por persona y chat (por defecto), para no llenar el chat si te escriben varias veces seguidas. Pasado ese tiempo, vuelve a responder, incluso a menciones nuevas. El tiempo se cambia en el asistente (ver abajo). No responde a bots ni a otros userbots con AFK (así no se responden entre sí sin parar).

## Cuándo se desactiva

- Cuando tú escribes un **mensaje en cualquier chat** (grupos, privados o tus Mensajes guardados). **No cuentan:** los comandos (cualquier mensaje que empiece con tu prefijo, como `.ping` o `.snips`), lo que le escribes al **asistente** (por ejemplo, para configurar textos o números en los ajustes) ni las respuestas del propio AFK. Los snips (`$nombre`) sí cuentan, porque son mensajes que se envían al chat.
- **Para escribir sin salir del AFK**, pon **`#afk`** en cualquier parte del mensaje (en el texto o en el pie de una foto): ese mensaje no te saca del modo. Por ejemplo: `Ahora no puedo, luego te escribo #afk`. Sirve en cualquier chat, también con un snip (`$nombre #afk`). El hashtag se queda visible en el mensaje; solo cuenta `#afk` como palabra completa (`#afk2` o `#afkfan` no sirven).
- Con `unafk`.

En los dos casos se avisa **en ese mismo chat** (respondiendo a tu mensaje, o en lugar del comando `unafk`):

```
✅ Tu nombre ya no está AFK.
Estuvo ausente 2 h 5 min.
Razón: comiendo
```

Si habías guardado una foto, video o GIF, va con ese texto como pie; un sticker o un video corto se envían primero y el texto justo después. Sin razón, la línea de razón no aparece.

## Cambiar el tiempo entre respuestas

En el asistente: `/start` → **Ajustes** → **💤 AFK** → **Cambiar tiempo**, y envías los segundos. El mínimo es **10** (también el valor de fábrica) y **no hay máximo**. **Queda bajo tu discreción:** con tiempos muy cortos el AFK puede llenar el chat de mensajes y Telegram podría limitarte; con tiempos largos, quien te escriba varias veces solo recibe una respuesta. **Restablecer** vuelve a 10 s.

## Notas

- El modo AFK se guarda en la base de datos: si reinicias el userbot, sigues AFK.
- Si usas PM Permit, a los privados pueden llegarle los dos avisos (el de PM Permit y el de AFK).
- Para que no responda a los privados (solo menciones y respuestas), pon `AFK_IN_PRIVATE = False` al inicio de `plugins/afk.py`.
- Entra en `.backup` porque vive en la misma base de datos.
