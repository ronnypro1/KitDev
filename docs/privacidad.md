# Privacidad y datos

[← Volver al README](../README.md) · [Todas las guías](README.md)

KitDev se instala en **tu** equipo: tus datos viven en tu servidor, en tu móvil (Termux) o en la base remota que tú elijas. Los autores **no reciben nada**: el código no tiene telemetría, analíticas ni informes automáticos de errores. Esta guía explica qué guarda, qué sale de tu equipo y cómo borrarlo.


## Qué guarda KitDev

| Dato | Dónde | Cuánto tiempo |
| --- | --- | --- |
| Personas que te escriben al privado o inician el asistente, con identidad básica y contadores por defecto ([Contactos guardados](contactos.md)) | tabla `contacts` | Hasta que la borres |
| Usuarios del [bot asistente](asistente.md): ID, nombre, usuario, si están bloqueados o baneados | tabla `users` | Hasta que la borres |
| Qué mensaje del [PM Bot](pm-bot.md) es de quién, para poder responder | tabla `pm_map` | 30 días |
| De qué grupo y mensaje viene un aviso de mención, para poder responder desde el log | tabla `mention_map` | 30 días |
| Texto de los [mensajes secretos](mensajes-secretos.md) | tabla `whispers` | 7 días (máximo 500) |
| [Snips](snips.md), [AFK](afk.md), [advertencias](administracion.md), lista de gban, [PM Permit](pm-permit.md) y [sudo](sudo.md) | tablas `snips`, `afk`, `warns`, `gbans`, `pmp` y `sudo` | Hasta que los quites |
| Ajustes, idioma, addons instalados y multimedia del menú | carpeta `data/` | Hasta que los quites |
| Tu sesión (`SESSION_STRING`) y, si lo usas, el `BOT_TOKEN` | archivo `.env` | Hasta que lo borres |

- `CONTACTS_PROFILE=basic` evita capturar nuevos teléfonos, biografías y cumpleaños. `full` es opcional; `off` desactiva la captura. Los registros anteriores no se borran automáticamente.
- En Linux y Termux la carpeta `data/` se protege con permisos 0700; SQLite, sus archivos auxiliares y el estado con 0600. Esto limita el acceso de otros usuarios locales, no cifra los archivos ni protege de root.
- Las conexiones nuevas a servidores remotos solicitan TLS verificado por defecto; consulta [Base de datos](base-de-datos.md).
- **No** se guarda el contenido de tus chats ni de los mensajes privados que recibes, solo los datos del perfil de quien escribe. Los mensajes quedan en Telegram.
- Con [MongoDB o PostgreSQL](base-de-datos.md) las mismas tablas están en ese servicio en vez de en `data/`.

## Qué sale de tu equipo

- **Telegram.** Todo lo que haces con tu cuenta pasa por Telegram, y el asistente usa la API de bots (`api.telegram.org`). El asistente lee lo que la gente le escribe y lo que se envía al grupo de destino.
- **El grupo de logs y el destino del reenvío.** Los avisos de errores y de sanciones y, si los activas, el reenvío de privados y de menciones copian mensajes ahí, con texto y archivos. Lo puede leer cualquiera que esté en ese grupo: mantenlo privado y solo con quien deba verlo.
- **`.backup` y copias automáticas.** Se envían como archivo a *Mensajes guardados* y al grupo de logs. Telegram guarda los archivos en la nube (no es un chat secreto). Las nuevas copias `.kitbak` se cifran localmente con AES-256-GCM antes del envío, incluyen datos de terceros y pueden contener el token del asistente dentro del cifrado; no incluyen el `.env` ni sesiones. Guarda la clave de cifrado fuera de Telegram. Las copias antiguas no se cifran retroactivamente. No compartas los archivos ni el grupo de logs. De las automáticas se conservan las últimas 5.
- **Addons.** Sincronizar addons lee el canal público configurado en `ADDONS_CHANNEL` (por defecto, el oficial) y `.install` descarga el archivo que le indiques. Ese código corre con acceso a tu cuenta: mira [Seguridad](seguridad.md).
- **`.q` (quote).** Para dibujar la cita, el addon envía a una API de quote el texto, los nombres y los estilos de los mensajes citados. Si no configuras nada, usa la instancia pública de LyoSU, que es de un tercero. Para que no salgan de tu equipo, instala tu propia API, indícala con `.setdb QuoteApi <url>` y pon `.setdb QuoteFallback off` (mira [Addons](addons.md)).
- **`.paste`.** Sube el texto o el archivo a SpaceBin; quien tenga el enlace lo puede ver.
- **Actualizaciones.** El botón de actualizar consulta Git y aplica únicamente versiones firmadas verificadas, por fast-forward. Solo descarga código. Para repositorios privados puedes configurar credenciales Git de lectura, o el token de lectura opcional descrito en [Actualizaciones](actualizaciones.md).
- **Base de datos remota.** Con Atlas, Supabase, Neon u otro proveedor, todos tus datos, incluidos los de terceros, están en sus servidores. Elige la región y revisa su política.

## Datos de otras personas

Guardar datos de terceros (contactos, advertencias, lista de gban...) te convierte en quien decide para qué se usan y cuánto tiempo se conservan. Según tu país puede aplicarte una norma de protección de datos (como el RGPD en la UE; el uso puramente personal queda fuera en muchos casos, pero no en todos). No soy abogado ni esto es asesoría legal: si usas KitDev para algo más que tu cuenta personal, consúltalo con quien lo sea.

Algunas buenas prácticas:

- Guarda solo lo necesario y borra lo que ya no uses.
- Protege `data/` y los backups con los mismos cuidados que el `.env`.
- No compartas el grupo de logs ni los backups.
- Si alguien te pide que borres sus datos, hazlo en todas las tablas donde aparezca.

## Borrar los datos de una persona

Con SQLite, desde la carpeta del proyecto (cambia el ID):

```bash
sqlite3 data/kitdev.sqlite3 "DELETE FROM contacts WHERE user_id = 123456789;"
sqlite3 data/kitdev.sqlite3 "DELETE FROM users WHERE user_id = 123456789;"
sqlite3 data/kitdev.sqlite3 "DELETE FROM pmp WHERE user_id = 123456789;"
sqlite3 data/kitdev.sqlite3 "DELETE FROM warns WHERE user_id = 123456789;"
```

Con MongoDB o PostgreSQL, usa tu cliente con los mismos nombres (colecciones o tablas) y la misma columna `user_id`. Borrar de la base no borra de los backups ya enviados a Telegram ni de tus copias: elimínalos también si hace falta.

## Esta página web

No usa cookies ni analíticas. Tu navegador guarda solo tu idioma (`kitdev-lang`) y tus búsquedas recientes (`kitdev-recent`), y nunca se envían a ningún sitio: el buscador funciona en tu navegador. Las fuentes (Figtree y JetBrains Mono) y las imágenes se sirven desde este mismo sitio: no se carga ningún recurso de terceros, así que ni Google ni ningún otro sitio recibe tu IP por visitar la web. Los enlaces a otras webs, como GitHub, solo los abre tu navegador si pulsas en ellos. El servidor que aloja la web puede guardar los registros de acceso habituales.

## Contacto

Para dudas de privacidad o peticiones de borrado: [contacto@darkangelbots.dev](mailto:contacto@darkangelbots.dev) o [@darkangeldev](https://t.me/darkangeldev).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
