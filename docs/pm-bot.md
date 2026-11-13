# PM Bot

[← Volver al README](../README.md) · [Todas las guías](README.md)

Con el PM Bot, cualquier persona puede escribirle a tu [bot asistente](asistente.md) y tú recibes su mensaje en Telegram, sin que tengas que darle tu cuenta personal. Está apagado por defecto.

Se configura en el asistente: `/start` → **Ajustes** → **PM Bot**.

## Cómo funciona

1. Alguien abre tu bot y pulsa **Iniciar**. Recibe tu **mensaje de bienvenida**.
2. Todo lo que escriba (texto, fotos, audios...) te llega reenviado. Le responde con un aviso de confirmación.
3. Para contestarle, **responde al mensaje reenviado**. Tu respuesta se entrega a esa persona y el bot te dice `✅ Entregado`.
4. Respondiendo `/ban` a un mensaje reenviado bloqueas a esa persona, y `/unban` la desbloquea. También puedes usar `/unban ID`.

A quien está bloqueado no se le responde nada. Los textos que ve la persona salen en el [idioma](asistente.md#idioma) que tengas elegido en el asistente.

## Ajustes del PM Bot

| Botón | Qué hace |
| --- | --- |
| Activar / Desactivar | Enciende o apaga el PM Bot. Apagado, el bot avisa a quien escribe que no recibe mensajes |
| Recibir en | Dónde te llegan los mensajes: **el chat del bot** o **el grupo de logs** |
| Mensaje de bienvenida | El texto que ve quien inicia el bot |
| Media de bienvenida | Una foto, video o GIF que acompaña la bienvenida |
| Botones de inicio | Botones con enlace bajo la bienvenida (ver más abajo) |
| Formato | Texto normal o enriquecido, celdas compactas, botones inline o enriquecidos y emoji premium en la bienvenida (ver más abajo) |
| Textos | Los tres avisos que recibe quien escribe (ver más abajo) |
| Antispam | Bloquea alfabetos (ver más abajo) |
| Vista previa | Te envía la bienvenida tal como la verá la otra persona |

**Variables** de la bienvenida y de los avisos:

| Variable | Se reemplaza por |
| --- | --- |
| `{me}` | Tu nombre |
| `{mention}` | Una mención de quien escribe |

Para volver al texto por defecto usa **↩ Restablecer**.

## Botones de inicio

Con **Botones de inicio** eliges los botones con enlace que aparecen **debajo del mensaje de bienvenida** cuando alguien inicia el asistente. Si no hay ninguno configurado, no sale nada: solo la bienvenida.

- **➕ Añadir botones:** envías un botón por línea con el formato `Texto | enlace`. Puedes mandar varios en un mismo mensaje.
- El enlace puede ser `https://…`, `t.me/…`, `tg://…` o `@usuario`. El texto admite hasta 40 caracteres.
- Para darle **color** a un botón, añade `verde`, `rojo` o `azul` al final de la línea: `Mi canal | https://t.me/micanal | verde`.
- Para ponerle un **emoji premium** delante del texto, de dos maneras:
  - Pega el emoji premium **al inicio de la línea**: `🔥 Mi canal | https://t.me/micanal`. KitDev toma su ID solo.
  - O añade al final su **ID numérico**, tal cual: `Tienda | https://t.me/tutienda | 5368324170671202286`. Si hay color, van los dos en cualquier orden: `Tienda | @usuario | verde | 5368324170671202286`.
  - Si pegas el emoji y además escribes un ID, manda el emoji pegado.
- Máximo **10** botones, uno por fila. Las líneas que no se entienden se omiten y te las muestra.
- Toca un botón de la lista para **quitarlo**, o usa **🧹 Quitar todos**. **👁 Vista previa** te envía la bienvenida como la verá la otra persona.
- Si Telegram rechaza algún enlace al enviarlo, la bienvenida sale sin botones para que nadie se quede sin ella.

Ejemplo:

```
Mi canal | https://t.me/micanal
Soporte | @usuario
```

## Formato de la bienvenida

Con **✨ Formato** decides cómo se ve la bienvenida. Todo es opcional y se cambia con un toque:

| Opción | Qué hace |
| --- | --- |
| **Texto: Normal / Enriquecido** | Normal es el mensaje de siempre. Enriquecido lo envía como mensaje rico: la media va dentro y las líneas `Etiqueta ~ valor` se muestran como tabla |
| **Celdas compactas** | Hace más estrechas las tablas del texto enriquecido |
| **Botones: Inline / Enriquecidos** | Inline son los botones de siempre, debajo del mensaje. Enriquecidos van dentro del mensaje y con color; piden el formato rico, así que al activarlos la bienvenida se envía como mensaje rico |
| **Emoji premium en texto** | Mantiene los emojis premium que pusiste en el texto. Telegram solo los muestra en mensajes del bot si **el dueño del bot tiene Premium** (Bot API 9.4); si no, salen como emojis normales |
| **Emoji premium en botones** | Muestra delante del texto de cada botón el emoji premium que le pusiste (`icon_custom_emoji_id` de la Bot API). Tiene la misma condición: el dueño con Premium. Sin esto, los botones salen sin emoji y no se borra nada |

- Si Telegram rechaza algún formato, la bienvenida se envía con uno más simple: primero los botones sin su emoji premium (siguen ahí), luego el texto sin emojis premium, y si no, como mensaje normal con botones inline. Nadie se queda sin bienvenida.
- La **Vista previa** te muestra cómo la verá la otra persona. La media se sigue cambiando en *Media de bienvenida*.
- Esto solo cambia la bienvenida. Los avisos del PM Bot y el resto de los mensajes del asistente no cambian.

## Textos

En **Textos** puedes cambiar los tres avisos que recibe quien escribe al bot:

| Aviso | Cuándo se envía |
| --- | --- |
| Aviso con PM desactivado | El PM Bot está apagado (como mucho una vez por minuto por persona) |
| Aviso de límite de mensajes | Escribe más de 5 mensajes en un minuto |
| Confirmación de envío | Su mensaje te llegó |

## Límite de mensajes

Cada persona puede enviar hasta 5 mensajes por minuto. Al pasarse, recibe el aviso de límite una sola vez, te llega una alerta con su nombre y ID, y se ignoran sus mensajes hasta que pase el minuto. Para bloquearla, responde `/ban` a uno de sus mensajes.

## Antispam de alfabetos

En **Antispam** eliges qué alfabetos bloquear: **chino**, **árabe** y **ruso**. Si alguien escribe 3 o más caracteres de un alfabeto bloqueado:

1. Se le bloquea al instante.
2. Recibe un mensaje con el motivo. Puedes cambiarlo con **Mensaje de bloqueo**. Admite `{motivo}` (el alfabeto detectado, por ejemplo Ruso), `{mention}` y `{me}`. En inglés, `{reason}` es lo mismo que `{motivo}`.
3. Te llega un aviso al grupo de logs con su nombre, ID, el alfabeto y el mensaje, y cómo desbloquearlo: `/unban ID` al bot.

El antispam solo mira los mensajes de quien escribe al bot, no los grupos. Puedes activarlo y desactivarlo sin perder la lista de alfabetos.

## Dónde se guardan los datos

Las personas que han escrito al bot (para el [broadcast](asistente.md#broadcast) y los bloqueos) se guardan en `data/kitdev.sqlite3`. Quien inicia el bot también queda en los [contactos guardados](contactos.md), con sus datos de perfil. Los ajustes, en `data/state.json`. Ninguno se sube a Git.

> [!NOTE]
> En el grupo de logs, `/ban` y `/unban` son los de este PM Bot. Por eso el [modo administrador](administracion.md#modo-administrador-del-bot-asistente) no funciona en ese grupo.

Si algo no funciona, mira la [solución de problemas](solucion-de-problemas.md).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
