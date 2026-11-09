# Modo AFK

[← Volver al README](../README.md) · [Todas las guías](README.md)

Avisa automáticamente a quien te busque que no estás. Responde **tu propia cuenta** (no hace falta el asistente) y todo se guarda en la base de datos.

| Comando | Qué hace |
| --- | --- |
| `afk` | Activa el modo AFK sin razón |
| `afk razón` | Lo activa con una razón, por ejemplo `.afk comiendo, vuelvo en 20 min` |
| `afk` respondiendo a una foto, video, GIF, sticker o nota de video | Lo activa y esa multimedia se envía con cada respuesta (con o sin razón) |
| `unafk` | Sale del modo AFK |

Al activarlo, KitDev te dice exactamente qué guardó: la razón (o "sin razón") y la multimedia (o "ninguna"). Si respondes a algo que no es una foto, video, GIF ni sticker, te avisa que no lo usó.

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

**Una vez cada 10 minutos** por persona y chat, para no llenar el chat si te escriben varias veces. No responde a bots ni a otros userbots con AFK (así no se responden entre sí sin parar).

## Cuándo se desactiva

- Con `unafk`.
- **Solo** cuando tú escribes un mensaje normal en cualquier chat. Los comandos (los que empiezan con tu prefijo) y tus Mensajes guardados no cuentan, ni tampoco las respuestas del propio AFK. Al salir así, te llega un aviso a Mensajes guardados con cuánto tiempo estuviste ausente y cuántas veces respondió.

## Notas

- El modo AFK se guarda en la base de datos: si reinicias el userbot, sigues AFK.
- Si usas PM Permit, a los privados pueden llegarle los dos avisos (el de PM Permit y el de AFK).
- Para que no responda a los privados (solo menciones y respuestas), pon `AFK_IN_PRIVATE = False` al inicio de `plugins/afk.py`.
- Entra en `.backup` porque vive en la misma base de datos.
