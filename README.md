<p align="center">
  <img src="assets/banner.png" alt="KitDev" width="500">
</p>

<h1 align="center">KitDev</h1>

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=18&pause=1200&color=58A6FF&center=true&vCenter=true&width=520&lines=Userbot+de+Telegram+modular;Hecho+con+Kurigram;Bot+asistente+incluido;Sin+cosas+innecesarias" alt="KitDev">
</p>

<p align="center">
  Userbot de Telegram modular y minimalista, hecho con
  <a href="https://github.com/kurigram-org/kurigram">Kurigram</a>.
</p>

<p align="center">
  Sin Redis: un núcleo pequeño, un cargador automático de plugins, addons que se
  revisan antes de instalarse, un bot asistente que se crea solo y comandos útiles
  en español e inglés.
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://github.com/kurigram-org/kurigram"><img src="https://img.shields.io/badge/Kurigram-2.2.26-0088cc" alt="Kurigram"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="Licencia AGPL v3"></a>
  <img src="https://img.shields.io/badge/Linux%20%7C%20Windows-lightgrey" alt="Plataformas">
  <a href="https://t.me/darkangeldev"><img src="https://img.shields.io/badge/Telegram-%40darkangeldev-26A5E4?logo=telegram&logoColor=white" alt="Telegram"></a>
  <img src="https://img.shields.io/github/stars/ronnypro1/KitDev?logo=github" alt="Estrellas">
  <img src="https://img.shields.io/github/last-commit/ronnypro1/KitDev" alt="Último commit">
</p>

<p align="center">
  <a href="#inicio-rápido">Inicio rápido</a> ·
  <a href="#obtener-la-session_string">Sesión</a> ·
  <a href="#guías">Guías</a> ·
  <a href="#comandos">Comandos</a> ·
  <a href="#bot-asistente">Bot asistente</a> ·
  <a href="#licencia">Licencia</a>
</p>

> [!WARNING]
> Un userbot controla tu cuenta personal de Telegram. Telegram puede limitar o banear cuentas que hagan spam o abusen de la API. Úsalo bajo tu propia responsabilidad.

## Características

- Bot asistente que se crea solo con BotFather: menú `/start` con idioma, ajustes, estadísticas, broadcast, zona horaria y cambio de foto
- Español e inglés: el idioma se cambia desde el asistente y afecta al menú, a `.help` y a las respuestas de los plugins
- Menú `.help` con foto y botones, con la lista de plugins y addons y sus comandos
- Carga automática de plugins desde `kitdev/plugins/`
- Addons instalables con `.install`, con revisión de seguridad antes de cargarlos
- Snips: guarda texto, fotos, videos, GIFs y stickers con un nombre y envíalos con `$nombre`
- Administración de grupos con tu cuenta (`.ban`, `.mute`, `.warn`...) o con el bot asistente (`/ban`, `/mute`, `/warn`...)
- PM Bot: quien escriba al asistente puede hablar contigo, con bienvenida, antispam de alfabetos y textos configurables
- `.alive` personalizable (texto, media, emojis premium y hora en tu zona horaria)
- Modo dev con clave y una pequeña base de datos (`.setdb`, `.getdb`)
- Emojis premium opcionales, con el emoji normal de respaldo
- Los comandos son solo tuyos: el userbot solo responde a tu cuenta
- Logo al arrancar, logs en un grupo privado, errores explicados con claridad y revisión del `.env`
- Kurigram fijado en una versión probada (`2.2.26`)

## Demo

Próximamente: capturas y un GIF de KitDev funcionando.

<!--
Cuando tengas las imágenes, borra la línea "Próximamente" de arriba y quita los
marcadores de comentario de este bloque. Guarda los archivos en assets/ con
estos nombres (o cambia los nombres aquí).

<p align="center">
  <img src="assets/demo-consola.png" alt="KitDev en la consola" width="640">
</p>

<p align="center">
  <img src="assets/demo.gif" alt="KitDev en Telegram" width="420">
</p>
-->

## Inicio rápido

Necesitas Python 3.10 o superior, Git y tu `API_ID` y `API_HASH` de [my.telegram.org](https://my.telegram.org).

```bash
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 gen_session.py
cp .env.example .env
nano .env
python3 -m kitdev
```

`gen_session.py` envía tu `SESSION_STRING` a tus **Mensajes guardados**. Cópiala en el `.env`, junto con `API_ID` y `API_HASH`, y arranca. ¿Prefieres generarla en otro dispositivo, por ejemplo desde el celular? Mira [Obtener la SESSION_STRING](#obtener-la-session_string).

> [!CAUTION]
> La `SESSION_STRING` da acceso total a tu cuenta. No la compartas con nadie, no la subas a GitHub y no la pegues en capturas de pantalla.

Para Windows, fish, instalar Git y Python, el detalle de cada variable y lo que pasa en el primer arranque, sigue la **[guía de instalación](docs/instalacion.md)**.

## Obtener la SESSION_STRING

Si solo necesitas la sesión, por ejemplo para usarla en un servidor, no hace falta clonar el repositorio. Descarga `gen_session.py` y ejecútalo en tu propio dispositivo con el comando de tu sistema. Te pedirá `API_ID`, `API_HASH`, tu número de teléfono y el código que te llega a Telegram (y tu contraseña, si tienes verificación en dos pasos).

**Linux / macOS**

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install kurigram==2.2.26
curl -fsSL -o gen_session.py https://raw.githubusercontent.com/ronnypro1/KitDev/main/gen_session.py
python3 gen_session.py
```

**Windows (PowerShell)**

```powershell
pip install kurigram==2.2.26
Invoke-WebRequest https://raw.githubusercontent.com/ronnypro1/KitDev/main/gen_session.py -OutFile gen_session.py
python gen_session.py
```

**Termux (Android)**

```bash
pkg install python curl -y
pip install kurigram==2.2.26
curl -fsSL -o gen_session.py https://raw.githubusercontent.com/ronnypro1/KitDev/main/gen_session.py
python gen_session.py
```

**Si ya clonaste el repositorio** (con el entorno virtual activado)

```bash
python3 gen_session.py
```

La sesión llega a tus **Mensajes guardados**. Cópiala al `.env` y borra ese mensaje.

> [!CAUTION]
> Genera la sesión solo en tu propio dispositivo. No uses páginas web, bots ni servicios de terceros para hacerlo: verían tu código de inicio de sesión y tendrían acceso a tu cuenta.

## Guías

| Guía | Qué encontrarás |
| --- | --- |
| [Instalación](docs/instalacion.md) | Requisitos, `API_ID` y `API_HASH`, sesión, `.env`, primer arranque y cómo actualizar |
| [Segundo plano](docs/segundo-plano.md) | Mantenerlo corriendo con screen, tmux o pm2 |
| [Bot asistente](docs/asistente.md) | Cómo se crea, `/start` privado y cambio de foto |
| [Emojis premium](docs/emojis-premium.md) | Emojis personalizados con respaldo normal |
| [Modo dev](docs/modo-dev.md) | Clave, base de datos y comandos de administración |
| [Plugins y estructura](docs/plugins.md) | Crear plugins y cómo está organizado el proyecto |
| [Solución de problemas](docs/solucion-de-problemas.md) | Errores comunes y cómo arreglarlos |

## Comandos

| Comando | Descripción |
| --- | --- |
| `.help` | Muestra el menú de ayuda con foto y botones |
| `.ping` | Muestra la latencia |
| `.alive` | Muestra el estado, el uptime y las versiones (texto y media configurables) |
| `.id` | Muestra el ID del chat y del usuario (responde a un mensaje para ver el ID de otra persona) |
| `.botfoto` | Cambia la foto del bot asistente por una al azar de `assets/avatars/` |
| `.restart` | Reinicia el userbot |
| `.dev` | Activa o desactiva el [modo dev](docs/modo-dev.md) con tu clave |
| `.setdb`, `.getdb`, `.deldb`, `.listdb` | Base de datos de claves y valores (solo con el modo dev activo) |
| `.install`, `.uninstall` | Instala o quita un addon respondiendo a su archivo `.py` (modo dev); antes se revisa y avisa si algo es sospechoso |
| `.snip`, `.snips`, `.delsnip` | Guarda, lista y borra [snips](#snips) |
| `.title` | Cambia el título de un admin (ver [administración](#administración-de-grupos)) |

Los comandos se escriben en cualquier chat con tu cuenta. El mensaje se edita con la respuesta. Hay excepciones: `.help` reemplaza tu mensaje por el menú del bot asistente, `.dev tuclave` borra tu mensaje para no dejar la clave a la vista y `$nombre` lo reemplaza por el snip.

Los textos de las respuestas siguen el idioma elegido en el asistente (`/start` → Idioma).

### Snips

Guarda un mensaje con un nombre y envíalo cuando quieras.

| Qué haces | Resultado |
| --- | --- |
| `.snip nombre` respondiendo a un mensaje | Guarda su texto con formato, foto, video, GIF, sticker, nota de voz, audio o archivo |
| `.snip nombre texto` | Guarda ese texto |
| `$nombre` | Envía el snip y borra tu mensaje (si respondes a otro mensaje, se envía como respuesta) |
| `.snips` | Lista los snips guardados |
| `.delsnip nombre` | Elimina un snip |

Los snips se guardan en SQLite (`data/kitdev.sqlite3`). Los de multimedia guardan el `file_id` de Telegram, que es de tu cuenta: si cambias de cuenta o de sesión, solo los de texto siguen funcionando.

### Administración de grupos

Los mismos comandos funcionan de dos maneras: con tu cuenta, escritos con `.`, y con el [bot asistente](#bot-asistente), escritos con `/`. Se indica a la persona respondiendo a su mensaje o con `@usuario` / ID. El tiempo se escribe `30m`, `2h`, `1d` o `1w`.

| Comandos | Qué hacen | Permiso de admin |
| --- | --- | --- |
| `ban`, `unban`, `kick`, `mute`, `unmute` | Banear, desbanear, expulsar y silenciar (`ban` y `mute` admiten tiempo y motivo) | Bloquear usuarios |
| `warn`, `unwarn`, `warns`, `resetwarns` | Advertir, quitar la última, ver y reiniciar las advertencias | `warn`: Bloquear usuarios |
| `warnlimit`, `warnmode` | Límite de advertencias (de 1 a 10) y qué pasa al llegar: banear, expulsar o silenciar | Ninguno (solo el dueño) |
| `pin`, `unpin` | Fijar y desfijar mensajes (`pin silent` no avisa; `unpin all` quita todos) | Fijar mensajes |
| `purge` | Borra los mensajes desde el que respondes hasta el tuyo (máximo 1000) | Eliminar mensajes |
| `promote`, `fullpromote`, `demote`, `title` | Ascender con permisos normales, con todos los permisos (menos anónimo), quitar el admin y cambiar el título | Añadir administradores |

- `promote` y `fullpromote` aceptan un título opcional (hasta 16 caracteres, sin emojis): `.promote @usuario Moderador`.
- No se actúa sobre ti ni sobre otros admins del grupo, y nadie puede dar permisos que no tiene.
- Las advertencias se guardan en la base de datos y se comparten entre el userbot y el bot.

## Bot asistente

KitDev crea un bot con BotFather y lo deja listo. Escríbele `/start` para abrir el menú:

| Botón | Qué hace |
| --- | --- |
| Idioma | Español o inglés |
| Ajustes | PM Bot, Alive y modo administrador |
| Stats | Cuenta, uptime, usuarios y comandos |
| Broadcast | Envía un mensaje a todos los que han iniciado el bot, con confirmación |
| Zona horaria | Elige tu zona (por ciudad, por ejemplo `Guayaquil`); se usa en la variable `{time}` de `.alive` |
| Cambiar foto | Pone una foto nueva al bot |

**PM Bot.** Quien escriba al asistente puede hablar contigo: sus mensajes te llegan al chat del bot o al grupo de logs y respondes **respondiendo al mensaje**. Puedes activarlo, elegir dónde recibir, cambiar la bienvenida y su media, y editar los avisos (PM desactivado, límite de mensajes y confirmación de envío). El antispam bloquea a quien escriba en alfabetos que elijas (chino, árabe o ruso), con un mensaje configurable. `/ban` y `/unban` bloquean y desbloquean.

**Modo administrador.** En **Ajustes → Admin** puedes activar que el bot modere los grupos donde lo agregues, con los mismos comandos de [administración](#administración-de-grupos) escritos con `/`. El bot debe ser admin del grupo; si le falta un permiso para un comando, responde cuál. Por defecto solo tú puedes usarlos; puedes permitirlo también a los admins del grupo que tengan el permiso de cada comando.

## Contribuir

1. Haz un fork o crea una rama: `git checkout -b mi-cambio`
2. Pon un comentario con la ruta del archivo en la primera línea de cada archivo nuevo (por ejemplo `# kitdev/plugins/hola.py`)
3. Haz commit y push de tu rama
4. Abre un Pull Request

Cómo crear un plugin: [Plugins y estructura](docs/plugins.md).

## Aviso legal

```
TE ADVERTIMOS
Tu cuenta de Telegram puede ser limitada o baneada.
KitDev y sus autores no se hacen responsables de lo que le ocurra a tu cuenta.

Este userbot está pensado para automatizar tareas y ayudar con
algunos comandos útiles, no para hacer spam ni abusar de la API.

Si haces spam en grupos, te reportan o terminas en problemas
con Telegram, la responsabilidad es tuya.

No se ofrece soporte personal. Si tienes un problema,
abre un issue en el repositorio.
```

## Créditos

- [Kurigram](https://github.com/kurigram-org/kurigram): framework MTProto de Telegram para Python (LGPL-3.0)
- [Pyrogram](https://github.com/pyrogram/pyrogram): el proyecto original del que nace Kurigram
- [TgCrypto](https://github.com/pyrogram/tgcrypto) y [uvloop](https://github.com/MagicStack/uvloop): rendimiento extra, se instalan con `kurigram[fast]`
- [python-dotenv](https://github.com/theskumar/python-dotenv): carga del archivo `.env`
- Inspirado en [Ultroid](https://github.com/TeamUltroid/Ultroid)

Hecho por [ronnypro1](https://github.com/ronnypro1).

## Licencia

[![AGPLv3](https://www.gnu.org/graphics/agplv3-with-text-162x68.png)](https://www.gnu.org/licenses/agpl-3.0.html)

Copyright (C) 2026 darkangeldev

KitDev es software libre: puedes redistribuirlo y modificarlo bajo los términos de la
[GNU Affero General Public License v3.0](LICENSE). Si distribuyes una versión modificada,
o la ofreces como servicio en red, debes publicar su código fuente bajo la misma licencia.

## Contacto

- Web: [darkangelbots.dev](https://darkangelbots.dev)
- Telegram: [@darkangeldev](https://t.me/darkangeldev)
- Correo: contacto@darkangelbots.dev
