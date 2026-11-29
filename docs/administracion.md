# Administración de grupos

[← Volver al README](../README.md) · [Todas las guías](README.md)

Los mismos comandos de moderación funcionan de dos maneras:

- **Con tu cuenta** (el userbot): se escriben con `.` (o tu `PREFIX`), por ejemplo `.ban`. Tu cuenta debe ser admin del grupo.
- **Con el bot asistente**: se escriben con `/`, por ejemplo `/ban`. El bot debe ser admin del grupo. Se activa en los ajustes ([más abajo](#modo-administrador-del-bot-asistente)).

Solo funcionan en grupos. Las advertencias se comparten: si adviertes con uno, el conteo sigue con el otro.

## Cómo indicar a la persona

- **Respondiendo a su mensaje:** `.ban spam` (lo que sigue es el motivo).
- **Con su `@usuario` o ID:** `.ban @usuario spam`.

**Tiempo.** En `ban` y `mute` puedes poner un tiempo después de la persona: `30m`, `2h`, `1d` o `1w` (segundos `s`, minutos `m`, horas `h`, días `d`, semanas `w`). Sin tiempo, es para siempre. Ejemplos: `.mute @usuario 30m ruido`, o respondiendo: `.mute 2h`.

**Protecciones y jerarquía.** No actúan sobre ti ni sobre el propietario del grupo. Con los admins manda la jerarquía de Telegram: si tu cuenta es la **propietaria** del grupo, puede banear, expulsar, silenciar y advertir a cualquier admin; si solo es admin, puede hacerlo con los admins que ella ascendió (directa o indirectamente) y no con los demás. Quien tiene sudo normal no puede actuar sobre admins; un fullsudo sí, con la jerarquía de tu cuenta. Si Telegram rechaza una acción, el comando lo explica en lugar de fallar.

## Comandos

| Comando | Qué hace |
| --- | --- |
| `ban [@usuario] [tiempo] [motivo]` | Banea. Se puede banear a quien ya salió |
| `unban @usuario` | Desbanea |
| `kick [@usuario] [motivo]` | Expulsa (puede volver a entrar) |
| `mute [@usuario] [tiempo] [motivo]` | Silencia: no puede escribir |
| `unmute [@usuario]` | Quita el silencio y devuelve los permisos del grupo |
| `pin [silent]` | Fija el mensaje al que respondes. Con `silent`, sin avisar |
| `unpin [all]` | Desfija el mensaje al que respondes, o todos con `all` |
| `purge` | Borra los mensajes desde el que respondes hasta tu comando (máximo 1000) |
| `purgeuser [@usuario] [-y]` | Borra **todos** los mensajes de esa persona en el grupo, como «Eliminar todo de este usuario». Pide confirmación con botones; con `-y` la omite. Solo con tu cuenta (`.`) y en supergrupos. Escribir `.purgeuser all` también vale: `all` es opcional |
| `del` | Borra solo el mensaje al que respondes (y tu comando) |

Los corchetes `[ ]` son opcionales.

## Advertencias

| Comando | Qué hace |
| --- | --- |
| `warn [@usuario] [motivo]` | Pone una advertencia |
| `unwarn [@usuario]` | Quita la última |
| `warns [@usuario]` | Muestra las advertencias y sus motivos |
| `resetwarns [@usuario]` | Las borra todas |
| `warnlimit 3` | Límite de advertencias, de 1 a 10 (por defecto 3) |
| `warnmode ban` | Qué pasa al llegar al límite: `ban`, `kick` o `mute` (por defecto `ban`) |

Al llegar al límite se aplica la sanción y las advertencias de esa persona se reinician. Si la sanción falla (por ejemplo, por falta de permisos), no se pierde el conteo.

El límite y la sanción son **globales**: valen para todos los grupos. Las advertencias se guardan en `data/kitdev.sqlite3`.

## Ascender y quitar admins

Solo en supergrupos (la mayoría de los grupos actuales).

| Comando | Qué hace |
| --- | --- |
| `promote [@usuario] [título]` | Hace admin con los permisos que Telegram da por defecto |
| `fullpromote [@usuario] [título]` | Hace admin con todos los permisos, incluido añadir administradores |
| `demote [@usuario]` | Le quita el admin |
| `title [@usuario] título` | Cambia el título de un admin |

**Permisos.** `promote` da: cambiar la información del grupo, eliminar mensajes, bloquear usuarios, invitar usuarios con enlace, fijar mensajes y gestionar chats de voz (y gestionar temas en los grupos con temas). `fullpromote` agrega **añadir administradores**. Ninguno de los dos da el permiso de permanecer anónimo.

**Título.** Es opcional y puede tener varias palabras: `.promote @usuario Moderador`. Telegram admite hasta 16 caracteres y no admite emojis. Si el título falla, la persona queda igualmente como admin y el mensaje lo indica.

**Reglas de Telegram:**

- `promote` no toca a quien ya es admin (podría quitarle permisos sin querer). Para darle todo usa `fullpromote`, y para quitarle el cargo, `demote`.
- Solo se puede quitar el admin (o cambiar el título) a quien ascendiste tú.
- No se puede cambiar al propietario del grupo.
- Nadie puede dar permisos que no tiene. Con el bot asistente, los que no se pueden dar se omiten y el mensaje dice cuáles quedaron fuera.

## Modo administrador del bot asistente

El bot asistente puede usar estos comandos con `/` en los grupos donde lo agregues.

1. En el asistente: `/start` → **⚙️ Ajustes** → **🛡 Admin** → **Activar**.
2. Agrega el bot al grupo y hazlo **admin** con los permisos que vayas a necesitar (tabla de abajo).
3. Escribe el comando, por ejemplo `/ban @usuario spam`.

Desactivado, el bot ignora todos los comandos en los grupos. Se activa y desactiva al instante.

### Quién puede usarlos

Por defecto, **solo tú**. A los demás el bot no les responde nada. El botón **👥 Admins del grupo** permite que también los usen los admins del grupo, cada uno con el permiso que pida el comando; si le falta, el bot se lo dice. `warnlimit` y `warnmode` son siempre solo tuyos, porque cambian ajustes globales.

Cuando un admin usa el bot para ascender a alguien, solo puede dar los permisos que él mismo tiene.

Las personas con [sudo](sudo.md) usan con el bot los comandos de moderación de su lista sin necesidad de ser admins, con los permisos del bot; con **fullsudo**, todos los comandos del bot.

### Permisos que necesita el bot

Si al bot le falta un permiso, responde cuál es. Por ejemplo: «Me falta el permiso «Eliminar mensajes» para usar /purge». Si no es admin, dice que necesita serlo y con qué permiso.

| Permiso del bot en el grupo | Comandos |
| --- | --- |
| Bloquear usuarios | `ban`, `unban`, `kick`, `mute`, `unmute`, `warn` |
| Fijar mensajes | `pin`, `unpin` |
| Eliminar mensajes | `purge`, `del` |
| Añadir administradores | `promote`, `fullpromote`, `demote`, `title` |
| Ninguno | `warns`, `unwarn`, `resetwarns`, `warnlimit`, `warnmode` |

Si el bot no tiene alguno de los permisos que `promote` quiere dar (por ejemplo, fijar mensajes), da los que sí puede y avisa cuáles quedaron fuera.

### Dónde no funciona

- En el **chat privado** con el bot.
- En el **grupo de logs** de KitDev: ahí `/ban` y `/unban` son los de [PM Bot](pm-bot.md).

### Límites de Telegram con bots

- Un bot no puede buscar por ID a alguien que no ha visto. Con `@usuario` o respondiendo a su mensaje funciona siempre.
- Telegram limita a los bots el borrado de mensajes antiguos (unas 48 horas), así que `/purge` puede borrar menos de lo esperado.
- El bot responde con un mensaje nuevo (no puede editar el tuyo). En `purge` borra su respuesta y tu comando a los pocos segundos, si tiene permiso.

Si algo no funciona, mira la [solución de problemas](solucion-de-problemas.md).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)


## Baneo global (gban)

Banea a alguien en **todos los grupos donde eres admin con permiso para banear**, de una sola vez, y lo mantiene baneado.

| Comando | Qué hace |
| --- | --- |
| `gban [@usuario] [motivo]` | Pregunta con botones **Sí / Cancelar** y, si confirmas, banea a la persona en todos tus grupos y la agrega a la lista vigilada |
| `ungban [@usuario]` | La quita de la lista y la desbanea en tus grupos |
| `gbans` | Muestra la lista de baneos globales |
| `gbansync` | Revisa ahora todos tus grupos y vuelve a banear a quien lo haya perdido |

**Confirmación.** `gban` no banea de inmediato: muestra una pregunta con botones (Sí en verde, Cancelar en rojo). Si el bot asistente es admin del grupo donde escribes el comando, la pregunta es efímera y solo la ves tú; si no, es un mensaje normal del bot y solo tú puedes pulsar los botones. Tu mensaje con el comando se borra, y el resultado final también queda en el grupo de logs. La pregunta vence a los 5 minutos. Sin el asistente no hay botones: agrega `-y` al comando (`.gban @usuario motivo -y`) para banear sin preguntar.

**Cómo se mantiene el ban.** Hay dos mecanismos a la vez:

- **Al aparecer:** si alguien de la lista entra o escribe en un grupo donde puedes banear, se banea al instante (y se borra su mensaje si se puede). Cada vez que pasa, llega un aviso al grupo de logs con quién fue, dónde, si entró o escribió, el motivo del gban y si se borró su mensaje.
- **Cada 30 minutos:** KitDev revisa la lista de baneados de cada grupo y vuelve a banear a quien ya no esté ahí, por ejemplo si otro admin le quitó el ban a mano. También corre una vez poco después de arrancar. Si reaplica algún ban, te avisa en el grupo de logs.

**Límites.** No puede banear a admins del grupo (se cuentan como "es admin ahí") ni donde no tengas el permiso de banear. La lista queda guardada en `data/kitdev.sqlite3`. Si reinicias KitDev, Telegram puede no conocer todavía a alguien que no has visto en esa sesión: en ese caso el ban se reintenta en la siguiente revisión o cuando aparezca.
