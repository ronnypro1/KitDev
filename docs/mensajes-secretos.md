# Mensajes secretos

[← Volver al README](../README.md) · [Todas las guías](README.md)

Envía un mensaje que **solo puede leer la persona a la que va dirigido**, con el modo inline del bot asistente. El texto no aparece en el chat: sale un botón y, al pulsarlo, el texto se muestra en una ventana emergente solo para quien pulsó.

## Cómo se usa

En cualquier chat escribe el usuario del asistente, el destinatario y el mensaje:

```
@tu_asistente_bot @usuario Te paso la clave mañana
```

También puedes usar el ID numérico en vez del @usuario. Aparece un resultado "🔒 Mensaje secreto para @usuario": tócalo para enviarlo.

En el chat se ve un mensaje con dos botones:

- **👁 Ver mensaje** (azul): lo pulsa el destinatario y le sale el texto en una ventana emergente. Si lo pulsa otra persona, solo ve un aviso de que no es para ella. Tú también puedes verlo.
- **🗑 Borrar** (rojo): solo tú. Elimina el mensaje secreto y el botón deja de funcionar.

Cuando el destinatario lo lee por primera vez, el mensaje del chat cambia a "🔓 @usuario ya lo leyó". Puede volver a leerlo cuantas veces quiera.

## Límites

- Máximo **190 caracteres** (el tope de las ventanas emergentes de Telegram). Si te pasas, el resultado te avisa cuántos llevas.
- Los mensajes se guardan en la base de datos y se borran solos a los **7 días**. Se conservan como máximo los últimos 500.
- Con `@usuario`, la comparación se hace con el @usuario que tenga la persona al pulsar el botón; si lo cambia después, ya no podrá leerlo. Con el ID numérico no hay ese problema.
- Solo tú puedes crear mensajes secretos con tu asistente: las consultas inline de otras cuentas se ignoran.
- Se incluyen en el backup (`.backup`), porque viven en la misma base de datos.
