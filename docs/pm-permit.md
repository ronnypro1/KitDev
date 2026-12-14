# PM Permit

[← Volver al README](../README.md) · [Todas las guías](README.md)

Filtra quién te escribe al **privado de tu cuenta**. Si alguien que no has aceptado te escribe, el [bot asistente](asistente.md) le responde (en modo inline, desde tu cuenta) con un mensaje tuyo y tres botones: **Aceptar**, **Rechazar** y **Bloquear**. Está apagado por defecto.

Se configura en el asistente: `/start` → **Ajustes** → **PM Permit** (al lado de PM Bot).

## Cómo funciona

1. Alguien te escribe al privado y no está aceptado: sale el mensaje de PM Permit con una **advertencia** (`1/3`).
2. Cada mensaje suyo mientras no lo aceptes repite el aviso.
3. Con el límite de advertencias enviado (por defecto 3), el **siguiente** mensaje reemplaza el último aviso por "Has sido bloqueado" y lo **bloquea en Telegram**.
4. Los botones solo los puede usar el dueño; si otra persona los pulsa, ve un aviso.

| Botón | Qué hace |
| --- | --- |
| ✅ Aceptar | Queda aceptado: sus mensajes ya no generan avisos |
| ❌ Rechazar | El mensaje cambia a "rechazada" y se ignoran sus mensajes en silencio |
| 🚫 Bloquear | Lo bloquea en Telegram y lo anota en el grupo de logs |

## Ajustes

- **Activar / Desactivar**
- **Mensaje**: texto propio, con formato de Telegram. Variables: `{mention}`, `{me}`, `{warns}`, `{limit}`, `{left}`.
  **Emojis premium:** solo se ven si el aviso lo envía tu cuenta (opción **Envío**, abajo). Por inline salen como emoji normal.
- **Media**: foto, video o GIF que acompaña al mensaje.
- **Avisos** (➖ / ➕): de 1 a 10.
- **Envío:** cómo se manda el aviso (ver «Cómo se envía el aviso»).
- **Caducidad:** días que una persona aceptada puede pasar sin escribirte antes de perder la aceptación (ver abajo).
- **Vista previa**: el mensaje con sus botones (en la vista previa no hacen nada).

## Comandos

| Comando | Qué hace |
| --- | --- |
| `.approve` / `.aprobar` | Acepta a la persona |
| `.disapprove` / `.desaprobar` | Le quita la aceptación y los avisos vuelven a empezar |
| `.approved` / `.aprobados` | Lista a las personas aceptadas |
| `.alldisapprove` / `.alldesaprobar` | Quita la aceptación a **todas** (pide confirmación con botones; con `-y` no pregunta) |

Indica a la persona respondiendo a su mensaje, con su **ID o `@usuario` desde cualquier chat** (no hace falta estar en su privado: `.aprobar 123456`, `.desaprobar @usuario`), o usando el comando en su chat privado. Con un ID no hace falta conocer a la persona: se guarda igual. Al terminar, el mensaje dice a quién aceptaste o desaprobaste (nombre, ID y @usuario).

### Lista de aceptados

`.aprobados` muestra una **tabla** con el **nombre**, el **ID** (en monoespaciado, para copiarlo) y el **@usuario** si tiene. La tabla es un mensaje rico enviado por el asistente. Si son más de **30** personas, en vez de la tabla se envía un archivo **`aprobados.txt`** con la lista (`nombre | ID | username`). Sin asistente, se muestra como lista de texto.

Es información de tus contactos: mejor úsala en tus Mensajes guardados o en un privado, no en un grupo.

### Quitar la aceptación a todas

`.alldesaprobar` pregunta antes con botones **Sí, quitar a todas** (verde) y **Cancelar** (rojo). Si confirmas, todas pasan a no aceptadas, vuelven a recibir los avisos y, aunque les escribas, no se aceptan solas: hay que usar `.aprobar` (igual que con `.desaprobar`). Sin el asistente no hay botones: agrega `-y` (`.alldesaprobar -y`).

Si **tú** escribes primero a alguien, se le acepta solo. Se ignoran bots, mensajes guardados y la cuenta oficial de Telegram.

## Cómo se envía el aviso

En **Ajustes → PM Permit → 📤 Envío** eliges entre dos formas; el botón alterna entre ellas:

| | **Inline** (por defecto) | **Tu cuenta** |
| --- | --- | --- |
| Quién lo envía | El asistente, "vía @bot" | Tu propia cuenta |
| Botones Aceptar / Rechazar / Bloquear | Sí | **No** (un userbot no puede enviar botones) |
| Emojis premium del texto | **No**: salen como el emoji normal | **Sí**, si tu cuenta tiene Telegram Premium |
| Foto, video o GIF del aviso | Sí | Sí |

Por qué: según la documentación de Telegram, los emojis premium no se admiten en mensajes inline, y solo el asistente puede enviar botones. Con **Tu cuenta**, las personas se aceptan o rechazan con los comandos `.aprobar` y `.desaprobar` (el aviso, la cuenta de avisos y el bloqueo al llegar al límite funcionan igual). La vista previa del asistente se muestra tal como la verá la persona: con botones en inline y sin ellos en Tu cuenta.

Si tu cuenta no tiene Premium, el modo **Tu cuenta** también envía emojis normales (el menú te lo avisa). Los avisos que KitDev envía solos no cuentan como algo que escribiste tú: no aceptan a la persona automáticamente ni te sacan del [modo AFK](afk.md).

## Caducidad de la aceptación

Una persona aceptada **pierde la aceptación si pasa 7 días sin escribirte** (por defecto). Cuenta cada mensaje que ella te envía al privado; que tú le escribas no reinicia el tiempo. Pasado el plazo, la próxima vez que escriba vuelve a recibir los avisos de PM Permit, y al desaparecer de la lista `.aprobados`. Si luego tú le escribes primero, se le acepta sola otra vez.

Se configura en el asistente: `/start` → **Ajustes** → **PM Permit** → **⏳ Caducidad**. Envías los días como número entero: **0** la desactiva (las aceptaciones no caducan) y no hay máximo. **Restablecer** vuelve a 7 días. El tiempo se mide aunque PM Permit esté apagado. Quienes ya estaban aceptados al actualizar empiezan con el plazo completo desde ese momento.

## Reenviar tus privados

En el mismo menú (`/start` → **Ajustes** → **PM Permit**) hay tres botones más:

- **Reenviar privados: activado/desactivado:** cada mensaje que te escriban al privado se reenvía a un grupo. Lo hace tu cuenta, así se conservan fotos, videos y el nombre de quien escribe. Si un mensaje no se puede reenviar (por ejemplo, contenido protegido), el asistente manda un resumen con el texto.
- **Destino:** por defecto es el grupo de logs. Con este botón envías el ID de otro grupo (por ejemplo `-1001234567890`) o su `@usuario`, y KitDev comprueba que funcione antes de guardarlo. Con **Usar el grupo de logs** vuelves al grupo por defecto.
- **Menciones en grupos: activado/desactivado:** cuando alguien te mencione o responda a un mensaje tuyo en **cualquier grupo**, el asistente manda al destino un solo aviso con el mensaje (texto, foto, video, audio, sticker o archivo) y botones: el **grupo** (abre ese mensaje), la **persona**, **Respondió a** (abre tu mensaje, si te respondió) y **💬 Responder**. El asistente **no tiene que estar en esos grupos**: tu cuenta detecta la mención y el asistente solo escribe en el destino. Para contestar, **responde a ese aviso** (o pulsa **Responder** y escribe): tu cuenta envía tu respuesta al grupo, como respuesta al mensaje original y dentro del mismo tema si es un foro, sin que abras el grupo. Puedes responder con texto, foto, video, audio, nota de voz, sticker o archivo. Los avisos se pueden responder durante 30 días. Un archivo de más de 20 MB no se copia: el aviso lo dice y los botones abren el original. Si una persona no tiene @usuario, aparece mencionada en el texto y no tiene botón propio. No avisa de bots ni de tus propios mensajes ni de lo que pase en el propio destino.

Al elegir un grupo, KitDev revisa que tu cuenta esté dentro, que el asistente esté agregado como **administrador** y que pueda escribir (manda un mensaje de prueba). Si falta algo, te dice qué: "agrega el bot al grupo", "hazlo administrador", etc. Si más adelante falla un reenvío (por ejemplo, sacaron al bot), el asistente te avisa en tu chat con él, como máximo una vez por hora.

El reenvío funciona aunque PM Permit esté desactivado.

## Notas

- Varios mensajes seguidos (por ejemplo un álbum) cuentan como un solo aviso.
- Necesita el modo inline del bot asistente (se activa solo). Si falla, se envía el mismo texto sin botones.
- Los avisos y las personas aceptadas se guardan en `data/kitdev.sqlite3`.
