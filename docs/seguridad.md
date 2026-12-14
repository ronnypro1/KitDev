# Seguridad

[← Volver al README](../README.md) · [Todas las guías](README.md)

KitDev controla tu cuenta de Telegram, así que protégelo como protegerías tu contraseña. Esta guía reúne lo que conviene cuidar y cómo avisar si encuentras un fallo.

*Última actualización: 14 de diciembre de 2026.*

## Lo más importante

1. **La `SESSION_STRING` es tu cuenta.** Quien la tenga entra a tu cuenta sin código de verificación. No la compartas, no la subas a GitHub, no la pegues en capturas, mensajes ni logs.
2. **Protege el `.env` y la carpeta `data/`.** El `.env` ya está en el `.gitignore`; comprueba que siga así y que solo tu usuario pueda leerlo (mira el bloque de abajo). La carpeta `data/` y los backups contienen datos de terceros: mira [Privacidad y datos](privacidad.md).
3. **Activa la verificación en dos pasos** de Telegram. No invalida una sesión ya robada, pero evita que te quiten la cuenta por otras vías.
4. **Si se filtra la sesión:** en Telegram, *Ajustes → Privacidad y seguridad → Dispositivos*, cierra la sesión de KitDev y genera una nueva (mira [Generar tu sesión](instalacion.md#6-generar-tu-sesión-session_string)).
5. **Si se filtra el token del asistente:** pide uno nuevo en @BotFather con `/revoke` y actualiza el `BOT_TOKEN`.
6. **Da [sudo y fullsudo](sudo.md) con cuidado.** Un `fullsudo` ejecuta todos los comandos con tu cuenta, incluidos `.install` (código en tu cuenta), `.backup`, `.restore` y `.restart`: solo para quien te merezca tanta confianza como tú mismo.
7. **El [modo dev](modo-dev.md)** está apagado por defecto. Si lo activas, usa una clave larga y única.
8. **Mantén privado el grupo de logs.** Ahí llegan errores, copias automáticas y, si los activas, los reenvíos de privados y menciones.

```bash
chmod 600 .env
git check-ignore -v .env   # debe indicar que .env está ignorado
```

## Plugins y addons: código que corre en tu equipo

Un plugin o un addon se ejecuta con acceso a tu cuenta y a tu equipo, igual que el resto de KitDev.

- `.install` y la sincronización de addons pasan cada archivo por una **revisión estática** que busca patrones peligrosos (`eval`, `exec`, `os.system`, leer la sesión...). Los avisos altos bloquean la instalación. Con `.install` a mano, cualquier aviso pide `.install force`; los addons del canal oficial aceptan los avisos medios y los anotan en la consola.
- La revisión es una ayuda, **no una garantía**: el código ofuscado puede esquivarla. Lee el código antes de instalarlo.
- Instala solo desde fuentes que conozcas. Si cambias `ADDONS_CHANNEL`, el canal que pongas podrá publicar código que se ejecutará en tu equipo: no uses canales de desconocidos.
- Quien administra el canal oficial puede publicar addons: esa cuenta debe tener verificación en dos pasos.

## Tu servidor

- Entra por SSH con llave, mantén el sistema actualizado y abre solo los puertos necesarios.
- En un servidor compartido, ejecuta KitDev con un usuario sin privilegios, nunca como administrador. La imagen de [Docker](docker.md) ya corre con un usuario sin privilegios.
- En [Heroku](heroku.md), pega la sesión solo en las variables de tu app, nunca en un archivo del repositorio.
- Con una base remota ([MongoDB o PostgreSQL](base-de-datos.md)): contraseña fuerte, `sslmode=require` o superior en PostgreSQL, y restringe las IP permitidas cuando el proveedor lo permita (en Atlas, la lista de IP).
- Mantén KitDev al día con el botón de [actualizaciones](actualizaciones.md) o con `git pull`.

## Uso responsable

Telegram puede limitar o banear una cuenta que haga spam o abuse de la API. Usa tu propio `API_ID` y `API_HASH`, respeta los términos de Telegram y mira el [aviso legal](../README.md#aviso-legal).

## Cómo avisar de una vulnerabilidad

Si encuentras un fallo de seguridad en KitDev:

- **No abras un issue público** con datos sensibles ni con una sesión real.
- Escribe a [contacto@darkangelbots.dev](mailto:contacto@darkangelbots.dev) o a [@darkangeldev](https://t.me/darkangeldev) con una descripción, los pasos para reproducirlo y la versión que usas.
- Si el repositorio lo tiene activado, también puedes usar el aviso privado de GitHub (*Security → Report a vulnerability*).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
