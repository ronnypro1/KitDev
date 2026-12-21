# Avisos de sanciones

[← Volver al README](../README.md) · [Todas las guías](README.md)

Cuando te **banean, te expulsan, te silencian** o te cambian las **restricciones o los permisos de administrador** en un grupo, KitDev te lo avisa en tu **grupo de logs**: qué pasó, **en qué grupo** y **quién fue**.

## Qué avisa

| Aviso | Cuándo |
| --- | --- |
| 🚫 Te banearon | Te sacan del grupo y no puedes volver. Dice si es «para siempre» o hasta qué fecha. |
| 👢 Te expulsaron | Te sacan del grupo, pero puedes volver a entrar. Telegram lo entrega como un ban que se quita enseguida; KitDev lo junta en un solo aviso. |
| 🚪 Perdiste el acceso a un grupo | Dejas de poder entrar y Telegram no dice por qué: te sacaron, te banearon o el grupo dejó de estar disponible. Aquí no puede decir quién fue. Si es un ban temporal, dice hasta cuándo. |
| 🔓 Te quitaron el ban | Quien te baneó levanta el ban. |
| 🔇 Te silenciaron | No puedes enviar mensajes. Dice hasta cuándo. |
| 🔒 Te quitaron permisos | Se restringen algunos permisos, como enviar fotos o videos. Muestra lo que no puedes hacer en una tabla compacta. |
| 🔧 Te cambiaron las restricciones / ✅ Te devolvieron permisos | Distingue los permisos quitados, los que siguen restringidos y los recuperados, sin duplicarlos. |
| ✅ Te quitaron las restricciones | Vuelves a ser un miembro normal. |
| ⭐ Te hicieron administrador | Con los permisos que te dieron y tu título. |
| ⬇️ Te quitaron el cargo de administrador | Ya no eres admin. |
| 🔧 Te cambiaron los permisos de administrador | Lista los permisos nuevos y los quitados. |

Cada aviso incluye el **grupo** (con enlace si es público, y su ID), **quién** lo hizo (nombre, `@usuario` e ID; lleva 🤖 si es un bot), la duración cuando la hay y la **hora** en tu zona horaria. Los permisos aparecen en una tabla con bordes; los enlaces siguen siendo pulsables, pero sin vista previa. Ejemplo:

```
🔒 Te quitaron permisos
👥 Grupo: Mi Grupo (-1001234567890)
👮 Quién: Ana (@ana_q · 77)
⏳ Duración: para siempre
┌────────────────────────────┐
│ NO PUEDES                  │
│ Mensajes                   │
│ Multimedia y archivos      │
│ Encuestas, Stickers y GIFs │
│ Vista previa de enlaces    │
│ Reacciones, Cambiar info   │
│ Invitar usuarios           │
│ Fijar mensajes             │
│ Gestionar temas            │
└────────────────────────────┘
🕒 20/12/2026 16:34
```

## Activarlos o desactivarlos

Vienen **activados**. Para cambiarlo: abre tu [bot asistente](asistente.md), pulsa `/start` → **Ajustes** → **🔔 Sanciones** y elige **Activar** o **Desactivar**.

## Lo que no hace

- Solo avisa de cambios sobre **tu cuenta**, nunca de otras personas.
- **No avisa si lo haces tú**, por ejemplo al salir de un grupo.
- Depende de que **Telegram informe del cambio a tu cuenta**. KitDev lo mira de dos formas: con el evento que Telegram manda a tu cuenta y, además, revisando tus restricciones y derechos cada vez que llega una novedad de un supergrupo (así detecta un mute o un cambio de permisos aunque el evento no llegue, y consulta quién fue). Si el cambio no llega a tu cuenta de ninguna forma, no puede avisar; cuando no se sabe quién fue, el aviso pone «Telegram no lo indica».
- No cubre los permisos del grupo para todos los miembros (los permisos por defecto): Telegram no dice quién los cambió.
- Si te sacan del propio grupo de logs, ese aviso no puede llegar.
- KitDev **no guarda nada** de esto: el aviso solo se envía a tu grupo de logs. Como menciona grupos y personas, mantenlo privado ([Privacidad y datos](privacidad.md)).

## Si no te llega un aviso

1. Comprueba que está **activado** en `/start` → **Ajustes** → **🔔 Sanciones**.
2. Añade `KITDEV_SANC_DEBUG=1` a tu `.env` y reinicia KitDev. Cuando te silencien o te quiten un permiso en un grupo de prueba, la consola cuenta qué ve, con líneas que empiezan por `[sanciones]`.
3. Si sigue sin llegar nada, abre un [issue en GitHub](https://github.com/ronnypro1/KitDev/issues) con esas líneas, **sin tu sesión ni tu `.env`**.

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
