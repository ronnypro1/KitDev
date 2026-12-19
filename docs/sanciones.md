# Avisos de sanciones

[← Volver al README](../README.md) · [Todas las guías](README.md)

Cuando te **banean, te expulsan, te silencian** o te cambian las **restricciones o los permisos de administrador** en un grupo, KitDev te lo avisa en tu **grupo de logs**: qué pasó, **en qué grupo** y **quién fue**.

## Qué avisa

| Aviso | Cuándo |
| --- | --- |
| 🚫 Te banearon | Te sacan del grupo y no puedes volver. Dice si es «para siempre» o hasta qué fecha. |
| 👢 Te expulsaron | Te sacan del grupo, pero puedes volver a entrar. Telegram lo entrega como un ban que se quita enseguida; KitDev lo junta en un solo aviso. |
| 🔓 Te quitaron el ban | Quien te baneó levanta el ban. |
| 🔇 Te silenciaron | No puedes enviar mensajes. Dice hasta cuándo. |
| ⛔ Te pusieron restricciones | Puedes escribir, pero no, por ejemplo, enviar fotos o videos. Lista lo que no puedes hacer. |
| 🔧 Te cambiaron las restricciones | Dice lo que ahora no puedes y lo que ahora sí. |
| ✅ Te quitaron las restricciones | Vuelves a ser un miembro normal. |
| ⭐ Te hicieron administrador | Con los permisos que te dieron y tu título. |
| ⬇️ Te quitaron el cargo de administrador | Ya no eres admin. |
| 🔧 Te cambiaron los permisos de administrador | Lista los permisos nuevos y los quitados. |

Cada aviso incluye el **grupo** (con enlace si es público, y su ID), **quién** lo hizo (nombre, `@usuario` e ID; lleva 🤖 si es un bot), la duración cuando la hay y la **hora** en tu zona horaria. Así se ve:

```
🚫 Te banearon
👥 Grupo: Mi Grupo (-1001234567890)
👮 Quién: Ana (@ana_q · 77)
⏳ Duración: para siempre
🕒 17/12/2026 10:25
```

## Activarlos o desactivarlos

Vienen **activados**. Para cambiarlo: abre tu [bot asistente](asistente.md), pulsa `/start` → **Ajustes** → **🔔 Sanciones** y elige **Activar** o **Desactivar**.

## Lo que no hace

- Solo avisa de cambios sobre **tu cuenta**, nunca de otras personas.
- **No avisa si lo haces tú**, por ejemplo al salir de un grupo.
- Depende de que **Telegram informe del cambio a tu cuenta**. En algunos grupos o situaciones puede no avisar o no decir quién fue; cuando no lo dice, el aviso pone «Telegram no lo indica».
- No cubre los permisos del grupo para todos los miembros (los permisos por defecto): Telegram no dice quién los cambió.
- Si te sacan del propio grupo de logs, ese aviso no puede llegar.
- KitDev **no guarda nada** de esto: el aviso solo se envía a tu grupo de logs. Como menciona grupos y personas, mantenlo privado ([Privacidad y datos](privacidad.md)).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
