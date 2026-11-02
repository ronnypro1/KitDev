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
- **Media**: foto, video o GIF que acompaña al mensaje.
- **Avisos** (➖ / ➕): de 1 a 10.
- **Vista previa**: el mensaje con sus botones (en la vista previa no hacen nada).

## Comandos

| Comando | Qué hace |
| --- | --- |
| `.approve` / `.aprobar` | Acepta a la persona |
| `.disapprove` / `.desaprobar` | Le quita la aceptación y los avisos vuelven a empezar |

Indica a la persona respondiendo a su mensaje, con su ID o `@usuario` (`.aprobar 123456`), o usando el comando en su chat privado.

Si **tú** escribes primero a alguien, se le acepta solo. Se ignoran bots, mensajes guardados y la cuenta oficial de Telegram.

## Notas

- Varios mensajes seguidos (por ejemplo un álbum) cuentan como un solo aviso.
- Necesita el modo inline del bot asistente (se activa solo). Si falla, se envía el mismo texto sin botones.
- Los avisos y las personas aceptadas se guardan en `data/kitdev.sqlite3`.
