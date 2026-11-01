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
| Textos | Los tres avisos que recibe quien escribe (ver más abajo) |
| Antispam | Bloquea alfabetos (ver más abajo) |
| Vista previa | Te envía la bienvenida tal como la verá la otra persona |

**Variables** de la bienvenida y de los avisos:

| Variable | Se reemplaza por |
| --- | --- |
| `{me}` | Tu nombre |
| `{mention}` | Una mención de quien escribe |

Para volver al texto por defecto usa **↩ Restablecer**.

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

Las personas que han escrito al bot (para el [broadcast](asistente.md#broadcast) y los bloqueos) se guardan en `data/kitdev.sqlite3`. Los ajustes, en `data/state.json`. Ninguno se sube a Git.

> [!NOTE]
> En el grupo de logs, `/ban` y `/unban` son los de este PM Bot. Por eso el [modo administrador](administracion.md#modo-administrador-del-bot-asistente) no funciona en ese grupo.

Si algo no funciona, mira la [solución de problemas](solucion-de-problemas.md).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
