# Addons

[← Volver al README](../README.md) · [Todas las guías](README.md)

Un addon es un plugin extra que se instala sin tocar el código. Los addons oficiales viven en `kitdev/addons/` (el dev los sube al canal desde ahí; esa carpeta no se carga sola). Se guardan en `data/addons/` (no se suben a Git) y aparecen en `.help` → 🧩 Addons.

## Desarrollar y distribuir tus propios addons

No necesitas modificar el repositorio oficial. Puedes mantener tu addon en tu propio repositorio o fork y probarlo en una instalación independiente. Los addons externos no se convierten en oficiales por publicarlos ni por enviar un PR. El uso del canal y las claves de firma oficiales está reservado al mantenedor.

Los usuarios pueden revisar e instalar el archivo con `.install` y la confirmación del propietario descrita abajo. Si propones integrar una mejora al núcleo, sigue [CONTRIBUTING.md](../CONTRIBUTING.md). Respeta la licencia aplicable al código utilizado y no presentes tus addons externos como oficiales. El código se ejecuta con los permisos de la cuenta; el análisis estático no lo aísla.

## Formas de instalarlos

**1. Respondiendo a su archivo con `.install`**

Responde a un archivo `.py` con `.install` para revisarlo. Después responde al mismo archivo con el comando de confirmación mostrado (válido cinco minutos y vinculado a su SHA-256). Tras confirmar, se carga sin reiniciar. Necesita el [modo dev](modo-dev.md) activo. Más detalles en [Plugins](plugins.md#addons-con-install).

**2. Desde el canal oficial: [@addons_kitdevs](https://t.me/addons_kitdevs)**

Ahí se publican los addons oficiales como archivos `.py`. Para que tu userbot los instale y actualice solo, actívalo de una de estas formas:

```text
.setdb Addons true        (necesita el modo dev; manda sobre el .env)
```

o en el `.env`:

```env
ADDONS=true
```

- Se sincroniza poco después de arrancar y luego cada 6 horas. `.addons sync` lo hace ahora mismo.
- Toda instalación y actualización oficial requiere una firma Ed25519 válida que autentica nombre, versión y SHA-256 del código. También se verifica el archivo local antes de cargarlo al arrancar; si falta la clave, la firma no es válida o la versión retrocede, el addon no se ejecuta. No se borra el archivo bloqueado.
- Al arrancar, la consola indica cada firma oficial comprobada (versión y SHA-256) y el aviso de despliegue espera el primer intento de sincronización (hasta 30 segundos) y muestra los addons verificados o bloqueados; si falla o sigue pendiente, lo indica. Las instalaciones, actualizaciones y nuevos rechazos de sincronización se informan en el grupo de logs con una tabla compacta y alternativa de texto. Los rechazos idénticos no se notifican repetidamente en las sincronizaciones automáticas del mismo proceso.
- Cada archivo pasa por la misma **revisión de seguridad** que `.install`. Los avisos **altos** (`eval`, `os.system`, leer la sesión…) bloquean la instalación y te dicen por qué; los **medios** (usar internet, leer variables de entorno) se aceptan y se anotan en la consola, porque el archivo viene del canal oficial. Con `.install` a mano se requiere confirmación del propietario incluso si no hay avisos. La revisión estática no garantiza seguridad.
- Se omiten los que usan el nombre de un plugin incluido, repiten comandos que ya existen, pesan demasiado o fallan al cargar. Si falla una actualización, se conserva la versión que ya funcionaba.
- Un addon que instalaste **a mano** con `.install` no se toca.
- Si quitas con `.uninstall` uno que vino del canal, **no vuelve solo**. Para traerlo de nuevo: `.addons install nombre`.
- Para actualizar un addon, el desarrollador firma la versión nueva y la publica con el mismo nombre. No se acepta una versión inferior ni una versión ya utilizada con contenido diferente.
- Para apagarlo: `.setdb Addons false`. El canal se puede cambiar con `ADDONS_CHANNEL` en el `.env`.

> Lo que publica el canal corre con acceso a tu cuenta, igual que cualquier plugin. Confía solo en el canal oficial y mantén protegida la cuenta que lo administra (verificación en dos pasos).

## Migración a firmas oficiales

**Los cuatro addons oficiales v1.0.0 ya están firmados y probados en Termux y CachyOS.** Los archivos oficiales existentes sin firma no se ejecutarán con la nueva política. No necesitas borrar los que ya estaban registrados: al sincronizar los archivos firmados, se sustituyen conservando el historial. Si un archivo antiguo no tiene registro de procedencia, se conserva y se debe revisar antes de retirarlo manualmente.

La clave pública oficial está fijada en `kitdev/core/addon_policy.py` (`OFFICIAL_PUBLIC_KEY_HEX`). No se puede sustituir mediante el entorno ni mediante ajustes. Sin clave válida, la carga oficial queda bloqueada; no existe modo de aceptar archivos oficiales sin firma.

Solo para crear un par de claves nuevo durante una rotación coordinada, en el equipo privado del mantenedor, desde la raíz de KitDev (con las dependencias instaladas). **No generes otra clave para firmar actualizaciones rutinarias**; usa la clave existente que corresponde a la pública fijada en el código:

```bash
mkdir -p -m 700 ~/.config/kitdev-signing
python -m tools.sign_addon keygen ~/.config/kitdev-signing/official.pem
```

El comando genera una clave privada cifrada con contraseña y muestra una clave pública hexadecimal (64 caracteres). **Solo se comparte la pública.** Mantén una copia de seguridad cifrada de la privada fuera del repositorio; no subas el PEM ni la contraseña a GitHub o Telegram.

Para cambiar la contraseña del PEM conservando la misma clave y todas las firmas anteriores, usa el comando local (no generes otra clave):

```bash
python -m tools.sign_addon passwd ~/.config/kitdev-signing/official.pem
```

Introduce la contraseña actual y dos veces la nueva. El programa comprueba que la clave pública se mantiene idéntica antes de reemplazar el PEM cifrado. Actualiza tu gestor de contraseñas y las copias cifradas de seguridad. Si alguien obtuvo tanto una copia del PEM antiguo como su contraseña, cambiar la contraseña de tu copia no revoca la clave comprometida; en ese caso se debe rotar el par de claves.

Firma cada archivo fuente corregido desde la carpeta que lo contiene, usando el mismo nombre de archivo para la salida (ejemplo desde la raíz del repositorio):

```bash
mkdir -p signed
python -m tools.sign_addon sign kitdev/addons/paste.py --key ~/.config/kitdev-signing/official.pem --version 1.0.0 --output signed/paste.py
python -m tools.sign_addon verify signed/paste.py --public-key TU_CLAVE_PUBLICA_HEX
```

Repite con `quote.py`, `typewriter.py` y `fakeaction.py` utilizando las últimas fuentes corregidas, y aumenta la versión cuando cambie el contenido. Publica únicamente los archivos firmados como documentos en el canal oficial. El archivo `.py` contiene la envoltura de firma en su primera línea; no se necesitan archivos de firma separados. No lo edites después de firmar.

La protección contra versiones anteriores depende de conservar el estado local/remoto de KitDev; restaurar una copia antigua del estado puede perder ese historial. La firma autentica lo publicado por el mantenedor: no implica aislamiento contra código malicioso ejecutado en el mismo proceso.

## 3. Canales externos personalizados

Solo el propietario, con modo dev activo, puede registrar y administrar canales.
Puedes usar un @usuario público o el ID numérico de un canal al que tu cuenta ya tiene acceso (también privado).
Se conserva el ID, no el @usuario, para evitar cambios de identidad.

| Comando | Acción |
| --- | --- |
| `.addons channel add @canal` | Registra un canal; no instala nada |
| `.addons channel list` | Muestra los ID y estado automático |
| `.addons channel sync ID confirm` | Autoriza instalar y actualizar los addons del canal |
| `.addons channel install ID nombre confirm` | Instala o restaura un addon concreto |
| `.addons channel auto ID on confirm` | Autoriza instalar y actualizar automáticamente, cada 6 h y al arrancar |
| `.addons channel auto ID off` | Revoca la sincronización automática |
| `.addons channel remove ID` | Desvincula el canal sin borrar los addons instalados |

La sincronización automática externa es independiente del ajuste del canal oficial. Se rechazan nombres del catálogo oficial conocido, módulos nativos, archivos manuales existentes y nombres ya asignados a otro canal. Si no puede consultarse el canal oficial, la instalación externa se aplaza. Los avisos altos bloquean la sincronización; los medios se registran. Se conserva el origen y el hash de cada instalación. Al desinstalar un addon de un canal, no vuelve automáticamente.

**Riesgo:** autorizar un canal externo permite ejecutar Python con los permisos de tu cuenta, incluidos cambios posteriores si activas auto. SHA-256 identifica contenido, pero no autentica al autor externo. El análisis estático no es un entorno aislado. Revocar o desvincular un canal no desinstala lo que ya ejecutaste; usa `.uninstall nombre` para quitarlo.

## Comandos

| Comando | Qué hace |
| --- | --- |
| `.addons` | Muestra el canal, si la sincronización está activa y los addons instalados (🌐 = oficial; ⚠️ = canal externo) |
| `.addons sync` | Busca addons nuevos o actualizados en el canal (modo dev) |
| `.addons install nombre` | Vuelve a instalar un addon del canal que quitaste (modo dev) |
| `.install` / `.uninstall nombre` | Instala (respondiendo a un `.py`) o quita un addon (modo dev) |

## Addons oficiales

### `typewriter`: `.type`

Escribe un texto como una máquina de escribir: edita tu mensaje y va añadiendo una letra cada 3 segundos, con un cursor `▒` que desaparece al terminar.

```text
.type hola
```

- Máximo 200 caracteres.
- La velocidad se cambia con `.setdb type_delay 0.5` (entre 0.5 y 10 segundos por letra; por debajo de 0.5 Telegram limita las ediciones).
- Si borras el mensaje mientras escribe, se detiene.

Su código está en [`kitdev/addons/typewriter.py`](../kitdev/addons/typewriter.py).

### `fakeaction`: acciones falsas en el chat

Muestra arriba del chat «escribiendo…», «enviando una foto…», «grabando un audio…», etc., mientras no haces nada de eso. El comando se borra solo.

```text
.ftyping 30      escribiendo… durante 30 segundos (también 30s o 2m; por defecto 10, máx. 10 min)
.fstop           detiene la acción de ese chat
```

| Comando | Acción que se ve |
| --- | --- |
| `.ftyping` | Escribiendo… |
| `.fphoto` | Enviando una foto… |
| `.fvideo` | Enviando un video… |
| `.frecvideo` | Grabando un video… |
| `.frecaudio` | Grabando un audio… |
| `.fsendaudio` | Enviando un audio… |
| `.fdocument` | Enviando un archivo… |
| `.fround` | Grabando un video redondo… |
| `.fgame` | Jugando… |
| `.fsticker` | Eligiendo un sticker… |
| `.flocation` | Eligiendo una ubicación… |
| `.fcontact` | Eligiendo un contacto… |

Todos aceptan la duración (`.fphoto 45`, `.fgame 2m`). Solo hay una acción por chat: usar otra reemplaza a la anterior, y cada chat tiene la suya. Funciona en grupos y en privados. Telegram solo muestra la acción unos 5 segundos, así que KitDev la repite cada 4 hasta que se acaba el tiempo.

### `quote`: `.q`

Cita mensajes como un sticker, con la API de [LyoSU/quote-api](https://github.com/LyoSU/quote-api).

```text
.q            responde a un mensaje y lo cita
.q 3          cita 3 mensajes seguidos, desde el que respondes (máx. 10)
.q #1b1429    cambia el fondo (también #111/#333, random o un color como blue)
.q r          incluye el mensaje al que respondía el citado
.q api        comprueba qué API usa y si responde
```

`.quote` hace lo mismo. Respeta nombres, estilos (negrita, cursiva, enlaces…), emojis premium y el emoji de estado. Un mensaje sin texto sale con una etiqueta (📷 Foto, 🎬 Video…); en esta versión **no** se dibujan las fotos ni los stickers dentro de la cita. El avatar se toma de la foto pública de quien tenga username; si no, la API dibuja su inicial.

**API.** El addon usa, por orden: la que pongas con `.setdb QuoteApi <url>`, la variable de entorno `QUOTE_API` y, si no hay ninguna, la instancia pública de LyoSU, `https://quote.yuri.ly/quote/generate` (no garantiza estabilidad y limita a 20 peticiones por 55 segundos por IP).

**Tu propia API.** Para no depender de nadie, instala quote-api en tu equipo con un solo comando, en Linux (Debian, Ubuntu…) o en Termux:

```bash
wget -O install-quote-api https://darkangelbots.dev/kitdev/install-quote-api.sh && bash install-quote-api
```

El instalador necesita Node 22 o superior y las librerías de imagen, descarga una revisión fija de quote-api, la configura, la deja arrancando sola (servicio de systemd en Linux, sesión de tmux en Termux), comprueba que responde y, si encuentra tu KitDev, pone `QUOTE_API` en su `.env`. Reinicia KitDev (`.restart`) y listo; volver a ejecutarlo instala la revisión fijada en tu versión de KitDev. **En Termux no hace falta descargar nada más:** abre el menú con `bash ~/KitDev/install-termux.sh` y elige la **opción 8** (si tu instalador es antiguo y no la muestra, actualiza KitDev desde el menú o vuelve a descargarlo una vez con el `wget` de [Instalación](instalacion.md)). **En Linux** el `wget` de arriba solo hace falta la primera vez; después basta `bash install-quote-api` desde esa carpeta, que reinstala la revisión fijada y la reinicia. Con `QUOTE_DIR` y `QUOTE_PORT` (3000 por defecto) cambias la carpeta y el puerto. En Termux compilar `canvas` y `sharp` no siempre funciona: si falla, KitDev sigue con la pública. A mano, sirve cualquier quote-api que ya tengas:

```text
.setdb QuoteApi http://localhost:3000/generate
.setdb QuoteFallback off
.q api
```

La primera línea cambia la URL (`.deldb QuoteApi` vuelve a la pública), la segunda evita usar la pública cuando la tuya no responde y la tercera comprueba qué API usa y si responde.

**Si tu API se cae.** Mientras `QuoteFallback` no esté en `off`, el addon pasa solo a la pública y lo avisa un momento en el mensaje, así que `.q` sigue funcionando. Si no quieres que el texto de tus mensajes llegue nunca a un servicio de terceros, desactiva el respaldo. La API no tiene contraseña: no abras su puerto a internet. Para dibujar emojis premium, usa un bot independiente creado en BotFather (opcional) mediante `QUOTE_BOT_TOKEN`; nunca uses el token del asistente KitDev. Si antes lo reutilizaste, revócalo en BotFather, actualiza el token del asistente y reinicia ambos servicios. El instalador elimina el token compartido si lo identifica. Usa solo un repositorio de confianza: se comprueba el origen Git y el SHA fijado; el código sigue siendo externo, no firmado por KitDev. Se audita el lock npm antes de ejecutar scripts de dependencias: si hay avisos altos o críticos, se intenta reparar solo el lock, sin scripts ni actualizaciones forzadas. Si persisten o no se puede comprobar la auditoría, se detiene la instalación. Se fija canvas 3.2.5 para eliminar la dependencia antigua de tar usada por canvas 2. Las variantes nativas de canvas/sharp pueden requerir una resolución npm adicional; no se garantiza que sean idénticas en cada plataforma. En Debian/Ubuntu, si el repositorio del sistema no proporciona Node >= 22, instálalo desde una fuente de confianza antes de continuar (el instalador ya no ejecuta un script remoto como root). Para repositorios alternativos, indica QUOTE_COMMIT con el SHA completo revisado.

**Si sale «method not found»:** la API toma el método del final de la URL y solo reconoce `generate`. El addon prueba solo las dos formas habituales (`…/generate` y `…/quote/generate`) y recuerda la que funciona; si ninguna sirve, el mensaje muestra las URL que probó. Mira la tuya con `.getdb QuoteApi` y, si ya no necesitas una propia, `.deldb QuoteApi`.

### `paste`: `.paste`, `.open` y `.tofile`

Pega y abre código sin llenar el chat.

```text
.paste                           (respondiendo a un texto o a un archivo)
.paste print("hola")             (o con el texto después del comando)
.open                            (respondiendo a un archivo)
.open https://spaceb.in/AbCd1234
.tofile app.py                   (respondiendo a un texto)
```

**`.paste`** sube el texto o el archivo a [SpaceBin](https://spaceb.in) y manda un mensaje «Pegado en SpaceBin 🪐» con dos botones: **SpaceBin** (la página con el código) y **Raw** (el texto plano). Lo envía tu bot asistente, así que sale «vía @tu_bot» (los userbots no pueden enviar botones). Sin asistente, manda el mismo texto con los enlaces.

**`.open`** pega el contenido del archivo como código, con su nombre y el lenguaje según la extensión. Si no cabe en un mensaje, lo parte en varios y los numera (`1/3`, `2/3`…): corta entre líneas, mejor en una línea en blanco, y no deja un `def` o un decorador solo al final de un mensaje. Si saldrían más de 10 mensajes, lo sube a SpaceBin y te da los botones. También abre un enlace de SpaceBin, escrito después del comando o en el mensaje al que respondes.

**`.tofile`** convierte en archivo el texto al que respondes. El nombre es opcional (por defecto `texto.txt`; si no tiene extensión se añade `.txt`).

- El máximo es 400 KB por texto o archivo; los archivos binarios se rechazan.
- Necesita internet para hablar con SpaceBin (la revisión de seguridad lo marca como aviso medio, que se acepta desde el canal).
- Los botones usan `inline.send_link_buttons`, del núcleo de KitDev. En una versión que aún no lo tenga, el addon funciona igual pero con enlaces en el texto.

Su código está en [`kitdev/addons/paste.py`](../kitdev/addons/paste.py).

## Publicar un addon (para el dev)

1. Escribe el addon como un plugin normal (`@cmd(...)`, ver [Plugins](plugins.md)), con la ruta en la primera línea (`# kitdev/addons/nombre.py`).
2. El nombre del archivo es el del addon: minúsculas, números y `_` (máximo 32). Un addon por archivo.
3. Firma la fuente con `tools.sign_addon` y sube el archivo firmado al canal como documento. Evita lo que la revisión marca (`eval`, `subprocess`, `os.system`…) o el addon se omitirá en los userbots.
4. Para que `.help nombre` explique el addon, define `ADDON_HELP`: un texto o un dict por idioma (`{"es": "...", "en": "..."}`), con `{prefix}` donde va el prefijo y HTML simple (`<code>`). Se muestra bajo el título, antes de la lista de comandos, y debe caber en unos 700 caracteres.
5. Los addons oficiales llevan el crédito visual `ADDON_CREDIT = "© @kitDev_userbot"` (canal oficial: [@kitDev_userbot](https://t.me/kitDev_userbot)). Si defines `ADDON_CREDIT`, `.help nombre` la muestra al pie de la ayuda del addon. Los plugins incluidos muestran la misma firma del proyecto al pie de su ayuda.
6. Los textos van dentro del addon (no puede añadir claves a los JSON). El idioma actual se lee con `settings.get("lang")`.
7. Para mandar un mensaje con botones de enlace desde un addon, usa `await inline.send_link_buttons(client, message, texto_html, [[("Texto", "https://…"), ("Otro", "https://…")]])` (con `from kitdev.core import inline`). Lo envía el asistente, borra tu comando y devuelve `False` si no se pudo (por ejemplo, sin asistente): entonces responde tú con el texto y los enlaces. Ejemplo: el addon `paste`.





