# Mensaje de despliegue y actualizaciones

[← Volver al README](../README.md) · [Todas las guías](README.md)

Durante el arranque, KitDev comienza a escuchar mensajes antes de que termine el despliegue. El bot asistente envía al grupo de logs **una animación de la consola** (el logo, las versiones y los plugins cargados) con este texto debajo:

> 🚀 **¡KitDev se ha desplegado!**
>
> 👤 **User:** tu nombre
> 🤖 **Asistente:** @tu_bot
> 🗄 **Base de datos:** PostgreSQL 17.5
> 💬 **Soporte:** @kitDev_userbot

La animación es una ilustración reutilizable del estado local, no un seguimiento en directo de cada arranque. En ella solo se mueve la barra de progreso: se llena y, ya llena, le pasa un destello de luz una y otra vez. Lo demás queda quieto. Dura unos 17 segundos y se repite desde el principio, así que cada vuelta la barra vuelve a llenarse.

La línea **Base de datos** dice cuál usas (SQLite, MongoDB o PostgreSQL) y su versión; es la misma que muestra `.alive` y la que aparece en el registro al arrancar. La animación y los datos de despliegue van en un mensaje; si hay actualizaciones, el botón queda debajo. A continuación se envía una tabla rica compacta con bordes: firma del commit instalado, totales de addons oficiales verificados y bloqueados y estado por addon. La tabla de verificación y la de sincronización de addons tienen un control nativo para plegar y desplegar. Hasta seis filas de datos se abren por defecto; si hay más, se muestran plegadas con los recuentos y advertencias en el encabezado. Si Telegram no admite el mensaje rico, se envía un resumen clásico de texto. El soporte es el canal oficial del userbot, el mismo que firma el pie de cada ayuda.

## Calidad de la animación

- **Con `ffmpeg` instalado** se envía un **MP4** (H.264, sin sonido): todos los colores, nítido y de unos 200 KB. Telegram lo muestra como un GIF.
- **Sin `ffmpeg`** se envía un **GIF** hecho con Pillow, también grande y sin tramado, de unos 400 KB.
- Si Telegram rechaza la animación se prueba la siguiente; después la imagen fija; y si tampoco, solo el texto. Si el asistente falla al iniciar, se reintenta de forma limitada en segundo plano. Los fallos temporales al consultar su identidad no se conservan como resultado definitivo. Si Telegram sigue sin permitir el asistente o la tabla rica, se conserva el aviso alternativo con tu cuenta; no se repiten envíos de entrega incierta.
- El dibujo mide unos 1286 × 776 píxeles y muestra el logo, las versiones y los plugins cargados en ese arranque.

## Caché

El MP4, GIF y PNG se guardan en `data/cache/` y se reutilizan si no cambian las versiones de KitDev, Kurigram, Python, el número de plugins o el render. Se conservan hasta cuatro variantes recientes. El asistente guarda además el `file_id` por identidad del bot, formato y SHA-256 del archivo; en el siguiente arranque con el mismo contenido Telegram reutiliza el medio sin una nueva subida. Si rechaza el identificador, se vuelve a subir el archivo y se renueva la caché. Un envío incierto no se reintenta automáticamente para evitar duplicados. `data/cache/` no entra en los [backups](backup.md).

La animación se prepara mientras se sincronizan los addons y se comprueba la firma de la versión instalada. Si falta la etiqueta local, se recupera solo la etiqueta exacta desde origin con una espera limitada; si ya está guardada, no se necesita conexión para verificarla. Si la sincronización cambia la cantidad de plugins se usa la variante correcta. La consola muestra una barra global: preparación y carga de plugins hasta el 60 %, conexión con Telegram y asistente hasta el 80 %, sincronización y verificación hasta el 92 %, envío del aviso hasta el 96 % y **100 % solo tras confirmar ambos mensajes**. Si hay advertencias, el cierre las indica; si un envío no se confirma, no muestra el 100 % y KitDev sigue escuchando. La búsqueda remota de actualizaciones sigue siendo independiente. También se registran los tiempos de envío de ambos mensajes. El primer envío de un medio nuevo puede tardar más; los tiempos reales dependen de Telegram, la red y el equipo.

## Botón «Actualización disponible»

Al arrancar, KitDev consulta Git en segundo plano sin retrasar el envío del despliegue ni de la tabla. Si existe una versión nueva con firma oficial Ed25519 válida, el mensaje lleva debajo el botón **Actualización disponible**; si la consulta tarda, se añade después al mensaje ya enviado. Si no hay cambios, no sale ningún botón. La firma del mantenedor se comprueba automáticamente; el propietario de la instalación solo decide si quiere actualizar. Nunca se le solicita firmar ni confirmar el SHA en el instalador.

1. Toca el botón: el asistente envía una **imagen estilo Carbon** con los commits nuevos (hash, mensaje, autor y hace cuánto) y el botón **Actualizar ahora**.
2. Toca **Actualizar ahora**: se verifica de nuevo la firma del commit exacto que viste, se aplica por fast-forward y el userbot se **reinicia por completo**. Si cambió el destino desde la revisión, vuelve a abrir el aviso. Al volver a arrancar, envía de nuevo el mensaje de despliegue. En Linux con PM2 gestionado por el instalador, el reinicio vuelve a pasar por el lanzador verificado.

Solo el propietario puede usar los botones, ni siquiera un fullsudo. El despliegue indica si se pudo comprobar la firma de la versión local. La imagen muestra hasta 12 commits; si hay más, lo resume en una línea.

## Cuándo no aparece el botón

No se muestra nada, sin errores, en estos casos:

- El repositorio es **privado** y el proceso no dispone de credenciales Git: el registro explica que GitHub no autorizó el acceso. El bot sigue funcionando. La consulta de Git no pide credenciales interactivas.
- No hay conexión, o la carpeta no es un clon de git, o estás en un HEAD suelto.
- Ya tienes la última versión.
- La punta de la rama no tiene una etiqueta de versión oficial válida, o el historial diverge. No se instala nada.

Solo se consulta `origin/main` o `origin/dev` según la rama activa. Si la rama de seguimiento es distinta, se bloquea la actualización.

## Actualizaciones de un repositorio privado

El token que se introduce durante la instalación o `kitdev update` no queda guardado automáticamente. Puedes seguir actualizando manualmente con ese comando. Si deseas también recibir el botón de actualización desde Telegram, configura una credencial Git de solo lectura disponible al usuario del proceso (por ejemplo una clave SSH de despliegue de lectura en un repositorio autorizado) o añade voluntariamente en el `.env`:

```dotenv
KITDEV_GIT_TOKEN=tu_token_de_solo_lectura
```

Usa un token de acceso detallado limitado a **KitDev**, permiso Contents: Read-only, con caducidad. No lo pegues en Telegram ni en la URL de origin. Con el token configurado, la aplicación lo pasa solo durante Git fetch, como cabecera HTTP limitada a `https://github.com/ronnypro1/KitDev.git`, sin seguir redirecciones. Sigue verificando las firmas oficiales. Si no quieres guardar ese secreto, deja esta opción vacía y actualiza manualmente. Edita el archivo privado `.env` desde el menú del instalador y reinicia KitDev; no guardes el token en Git.

## Al actualizar

- **`requirements.txt` cambió:** antes de reiniciar se ejecuta el instalador de dependencias fijadas (`tools/install_dependencies.py`) con el mismo Python del userbot. Si falla, el código ya está actualizado pero **no se reinicia**, y se muestra el error.
- **Historial divergente o cambios locales:** se bloquea la actualización; conserva tus archivos y revisa el historial antes de continuar. No uses `reset --hard` como solución automática.
- `data/`, `.env` y `venv/` se protegen: no se acepta una versión que los versione.
- Véase [Firmas de versiones](firmas-versiones.md) para los requisitos y límites de la verificación.

---

[← Volver al README](../README.md) · [Todas las guías](README.md)

**Python 3.11 mínimo:** antes de actualizar desde Python 3.10, migra el entorno virtual siguiendo [Instalación](instalacion.md#migrar-desde-python-310). Una versión anterior del actualizador no conoce este requisito; no uses la actualización inline hasta migrar.
