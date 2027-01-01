# Backup y mudanza

[← Volver al README](../README.md) · [Todas las guías](README.md)

Para mudarte a otro VPS o a Termux sin perder tus datos, usa estos dos comandos.

| Comando | Qué hace |
| --- | --- |
| `backup` | En SQLite, ofrece una copia portátil de datos (.kitdb) sin clave; en bases remotas, exporta cifrado |
| `backup portable` | Solicita explícitamente la copia portátil sin cifrado (solo SQLite, en Mensajes guardados) |
| `backup encrypted` | Crea una copia completa cifrada (.kitbak), incluidas las preferencias y addons permitidos |
| `restore [-y]` | Respondiendo a ese archivo, lo restaura y reinicia el userbot. Antes pide confirmación con botones; con `-y` la omite solo para archivos cifrados |

## Mudanza directa sin clave (SQLite)

1. En Mensajes guardados del userbot anterior, ejecuta `.backup` y confirma la creación de la copia portátil. También puedes usar `.backup portable`.
2. Conserva el archivo `.kitdb` en Mensajes guardados. Detén la instalación anterior; instala KitDev de cero en el destino, elige SQLite e instalación nueva.
3. Inicia KitDev, responde a tu archivo `.kitdb` con `.restore` en Mensajes guardados y confirma con el botón. No solicita la clave anterior.
4. KitDev guarda una copia local de la base anterior en `data.old-*/kitdev.sqlite3`, reemplaza las tablas portátiles en una transacción y se reinicia. Verifica los datos antes de eliminar el origen.

Incluye usuarios, advertencias, gban, snips, PM Permit y AFK. No incluye ajustes, media local, credenciales, sesiones, addons, sudo, susurros, contactos privados ni mapas de mensajes; conserva esos datos del destino sin cambios. Para una copia completa usa `.backup encrypted`.

**Importante:** el archivo portátil no tiene cifrado ni autenticación criptográfica y puede contener información personal o texto privado. Consérvalo solo en Mensajes guardados o en almacenamiento privado. Solo el dueño puede exportar y restaurar en Mensajes guardados de la misma cuenta; confirma siempre el origen del archivo. `-y` no omite la confirmación y no se restaura automáticamente al arrancar. Los archivos antiguos cifrados requieren su clave original; no se convierten sin ella.

## Clave de cifrado (copias completas y automáticas)

Las copias completas manuales, automáticas y previas a una restauración remota usan un archivo `.kitbak` cifrado y autenticado con **AES-256-GCM**. El instalador permite crear la clave de 32 bytes o importar una existente. En instalaciones anteriores, después de actualizar, ejecuta:

```bash
kitdev backup-key
```

En Termux: `bash install-termux.sh backup-key`. También puedes ejecutar `./venv/bin/python -m kitdev.core.backup_crypto` desde la instalación ya verificada.

Guarda `BACKUP_ENCRYPTION_KEY` del `.env` en un gestor de contraseñas o almacén de secretos **fuera de Telegram**, con una copia independiente del VPS. En servicios con disco efímero configura la misma variable como secreto persistente del proveedor. Sin la clave original no se puede descifrar una copia. No generes otra al migrar: importa la misma. No se envían copias cifradas sin clave válida; el panel informa del estado.

Las copias antiguas `.tar.gz` y `.json.gz` requieren restauración manual y confirmación con botones, incluso con `-y`; se excluyen addons, credenciales del asistente y autorizaciones de canales personalizados. Se pueden recuperar los demás datos previa validación, pero **no están cifradas retroactivamente**. Prueba primero una nueva copia cifrada y su recuperación; después elimina manualmente las antiguas que ya no necesites (sin olvidar otras descargas o copias).

## Qué incluye la copia cifrada

Los datos permitidos de la carpeta `data/`: ajustes e idioma, base de datos (usuarios del bot, advertencias, lista de **gban**, personas con [sudo](sudo.md)), addons instalados y media (fotos, GIFs y videos del menú, bienvenida y PM Permit).

**No incluye el `.env`**: ahí está tu sesión y es mejor no enviarla por Telegram. Tampoco incluye sesiones, archivos de claves, temporales ni `data/cache/` (la animación del mensaje de despliegue), que se regenera sola.

> [!NOTE]
> Si usas [MongoDB o PostgreSQL](base-de-datos.md) en vez de SQLite, tus datos no están en `data/`: `.backup` y `.restore` trabajan con otro archivo (mira [Con MongoDB o PostgreSQL](#con-mongodb-o-postgresql)) y las copias automáticas no se usan.

## Mudarte con copia completa cifrada

1. En el userbot viejo: `.backup encrypted`. Te llega el archivo a Mensajes guardados. Detén KitDev y ejecuta `kitdev backup-show-key` en una terminal privada; guarda la clave en tu gestor de contraseñas. No elimines el servidor anterior hasta comprobar la recuperación.
2. En el lugar nuevo: clona KitDev, crea el `.env`, importa la misma clave de backup desde un lugar seguro e inicia el userbot.
3. Desde Mensajes guardados, responde al archivo del backup con `.restore`.
4. El asistente te avisa con botones de que **se reemplazará toda tu carpeta `data/`** (base de datos, ajustes, token del bot y addons). Toca **Sí, restaurar** y KitDev se reinicia y aplica el backup. Ya tienes todo como estaba.

> No corras el userbot viejo y el nuevo a la vez con la misma `SESSION_STRING`: Telegram cierra la sesión. Detén el viejo antes de usar el nuevo.

## Ya instalé SQLite con otra clave

No hace falta modificar `.env` ni reinstalar. Con una copia cifrada que usa otra clave:

1. Desde Mensajes guardados, responde al archivo `.kitbak` con `.restore`. Si falla la autenticación, KitDev conserva únicamente la última copia cifrada para recuperación local.
2. Detén KitDev con `kitdev stop` (si usas PM2, detén su proceso) y ejecuta en una terminal privada:

   ```bash
   kitdev backup-recover
   ```

3. Introduce la **clave original de esa copia** (no se muestra al escribir) y confirma cuando KitDev indique que el archivo se autenticó y validó.
4. Inicia KitDev con tu método habitual. Se aplica la restauración al arrancar y se conserva la carpeta anterior en `data.old-<fecha>`.

Si ya tienes el archivo descargado en el servidor, puedes omitir el paso de Telegram: `kitdev backup-recover /ruta/absoluta/copia.kitbak`. En Termux también puedes usar `bash install-termux.sh backup-recover` y en Linux `bash install-linux.sh backup-recover` (desde el instalador oficial actualizado). Para ver la clave actual, usa `kitdev backup-show-key` con KitDev detenido, solo en una terminal privada.

La recuperación portátil es para SQLite, no para MongoDB/PostgreSQL. No cambia la clave del VPS nuevo: las copias nuevas seguirán usando esa clave. Guarda ambas claves por separado; si la original se perdió y no queda una instalación o copia accesible, no se puede descifrar el archivo. No envíes ninguna clave por Telegram. Si falla la autenticación, la validación o cancelas, no se reemplaza la base.

## Con MongoDB o PostgreSQL

Si usas [MongoDB o PostgreSQL](base-de-datos.md), `backup` y `restore` también funcionan, pero con la base de datos en vez de la carpeta `data/`:

- `backup` exporta todas las tablas de KitDev y tus ajustes a un archivo cifrado `.kitbak` y te lo envía a **Mensajes guardados**. No incluye la carpeta `data/` (addons y media, que siguen siendo locales) ni el `.env`. Lleva tus ajustes, incluido el token del bot asistente: no lo compartas.
- `restore [-y]`, respondiendo a ese archivo, **reemplaza esas tablas y tus ajustes** en la base y reinicia el userbot. Antes pide confirmación con botones (con `-y` la omite solo para archivos cifrados) y te envía a **Mensajes guardados** una copia de lo que había; si no puede guardarla, no restaura nada.
- Las tablas que el archivo no traiga no se tocan. El archivo puede pesar hasta 256 MB descomprimido.
- Con PostgreSQL la restauración es todo o nada: si falla, no cambia nada. MongoDB no garantiza una transacción global: si falla se intenta revertir de inmediato. Si también falla la reversión, detén KitDev y utiliza la copia cifrada previa.
- Sirve también para cambiar de motor: una copia hecha con PostgreSQL se restaura en MongoDB y al revés (probado con un MongoDB simulado).
- Las [copias automáticas](#copias-automáticas) no hacen falta: la base remota conserva tus datos aunque se reinicie el servidor. También puedes usar las copias de tu proveedor (Atlas, Supabase, Neon...), `mongodump` o `pg_dump`.

## Copias automáticas

Además de `.backup`, KitDev puede enviar solo una copia de `data/` al **grupo de logs** cada vez que tus datos cambian. Vienen activadas.

- **Cuándo se envía:** cada 5 minutos KitDev mira si algo cambió (por el tamaño y la fecha de los archivos, sin leerlos). Si cambió y pasó el tiempo mínimo que elijas, manda una copia cifrada si tiene una clave válida. **Otra se envía al cerrarse**, aunque no haya pasado ese tiempo.
- **Cuántas se guardan:** las últimas 5 de la misma clave de cifrado. Las copias anteriores sin identificador y las de otras claves se conservan; su limpieza es manual.
- **El panel:** `/start` → **⚙️ Ajustes** → **💾 Copias**. Ahí las activas o desactivas, eliges cada cuánto (30 min, 1 h, 6 h o 24 h; por defecto 1 h), ves cuándo fue la última y puedes tocar **📤 Enviar ahora**.
- **Cómo reconocerlas:** las envía tu cuenta con la marca `#kitdev_backup` en el texto. Para restaurar una a mano, responde al archivo con `.restore`, igual que con un `.backup`.

### Restaurar solas al arrancar

Si al arrancar **no hay datos** (un disco nuevo o borrado, como pasa en cada reinicio de [Heroku](heroku.md)) y tienes `LOG_CHAT_ID` en el `.env`, KitDev busca en ese grupo la última copia automática válida y la restaura **antes de cargar nada**. Si no hay ninguna, empieza de cero. Solo se aceptan copias `.kitbak` autenticadas automáticamente; si solo hay copias antiguas, se detiene el arranque y debes restaurar manualmente. Si encuentra copias pero no puede validarlas o descifrarlas, o no puede consultar el grupo, detiene el arranque para evitar una base vacía accidental.

- **Instalación nueva:** elige esa opción durante el instalador o ejecuta `kitdev backup-mode` con KitDev detenido. Requiere que no haya datos locales, restauración pendiente ni base remota; genera una clave independiente y establece `AUTO_RESTORE=false`. No elimina respaldos anteriores. Si había una clave, se conserva en un archivo privado `.env.backup-key-*`; guárdala de forma segura. Las copias automáticas siguen activas según el panel.
- **Restaurar:** elige la opción de restauración e introduce la clave original (o conserva la existente). Con datos existentes no permite cambiar de clave; sí permite reactivar la restauración automática con la misma clave. Se buscan primero las copias de esa clave y después las antiguas sin identificador; ninguna se aplica sin autenticación.
- Con `AUTO_RESTORE=false` en el `.env` nunca lo hace. Para volver a activarla usa `kitdev backup-mode` → Restaurar.
- No actúa si ya hay datos, ni si hay una restauración pendiente.
- Si desactivas las copias en el panel, las que ya estén en el grupo siguen ahí y se podrían restaurar. Si no quieres eso, pon también `AUTO_RESTORE=false`.
- Lo que cambió después de la última copia se pierde: como mucho, el tiempo mínimo que elegiste.

## Seguridad

- `restore` acepta copias portátiles `.kitdb` (solo SQLite), copias cifradas `.kitbak` y copias antiguas `.tar.gz` con rutas dentro de `data/` y los revisa antes de aplicarlos (sin rutas fuera de `data/`, enlaces ni archivos de tamaño desmedido).
- La confirmación usa el [bot asistente](asistente.md). Si no está disponible, `.restore` te lo dice y puedes usar `.restore -y` únicamente con copias cifradas. Para una antigua debes recuperar el asistente primero. Si cancelas, o no respondes en 5 minutos, no se restaura nada y se borra el archivo descargado.
- Tus datos anteriores no se borran: quedan en `data.old-<fecha>` (se conservan los dos últimos).
- El backup completo de SQLite se aplica al reiniciar; el portátil reemplaza las tablas de forma transaccional y reinicia después de confirmar.
- Con una base remota, `restore` acepta copias cifradas `.kitbak` y antiguas `.json.gz` con el formato de KitDev y revisa las tablas, las columnas y los valores antes de tocar la base; nada del archivo se ejecuta como SQL.
- El contenido de las copias cifradas se autentica antes de restaurar y los temporales son privados. Las copias automáticas llevan tus ajustes (incluido el token del bot) y los datos de tus contactos. El grupo de logs tiene que ser solo tuyo y de tu bot asistente: no añadas a nadie más.

