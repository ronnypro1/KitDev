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
  Sin Redis: un núcleo pequeño, un cargador automático de plugins, un bot asistente
  que se crea solo y unos pocos comandos útiles, en español e inglés.
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://github.com/kurigram-org/kurigram"><img src="https://img.shields.io/badge/Kurigram-2.2.26-0088cc" alt="Kurigram"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="Licencia AGPL v3"></a>
  <img src="https://img.shields.io/badge/Linux%20%7C%20Windows%20%7C%20Termux-lightgrey" alt="Plataformas">
  <a href="https://t.me/darkangeldev"><img src="https://img.shields.io/badge/Telegram-%40darkangeldev-26A5E4?logo=telegram&logoColor=white" alt="Telegram"></a>
  <img src="https://img.shields.io/github/stars/ronnypro1/KitDev?logo=github" alt="Estrellas">
  <img src="https://img.shields.io/github/last-commit/ronnypro1/KitDev" alt="Último commit">
</p>

<p align="center">
  <a href="#inicio-rápido">Inicio rápido</a> ·
  <a href="#obtener-la-session_string">Sesión</a> ·
  <a href="#guías">Guías</a> ·
  <a href="#comandos">Comandos</a> ·
  <a href="#licencia">Licencia</a>
</p>

> [!WARNING]
> Un userbot controla tu cuenta personal de Telegram. Telegram puede limitar o banear cuentas que hagan spam o abusen de la API. Úsalo bajo tu propia responsabilidad.

## Características

- Bot asistente que se crea solo con BotFather, con menú `/start` y ajustes
- Español e inglés
- Menú `.help` con foto y botones para navegar
- Carga automática de plugins desde `kitdev/plugins/` y addons con `.install`
- Snips: guarda mensajes y envíalos con `$nombre`
- Info: datos públicos de un usuario (ID, usernames, DC, foto y más)
- Stickers: `.kang` (también emojis premium), `.tiny`, `.toimg`, `.mypacks` con botones y más
- Addons: instálalos con `.install` o solos desde el canal oficial (`.type`, `.q` cita mensajes como sticker, `.ftyping` y otras acciones falsas)
- Administración de grupos con tu cuenta o con el bot asistente
- PM Bot: quien escriba al asistente puede hablar contigo
- PM Permit: filtro de tu privado con avisos y botones Aceptar, Rechazar y Bloquear
- Modo dev con clave y una pequeña base de datos (`.setdb`, `.getdb`)
- Emojis premium opcionales, con el emoji normal de respaldo
- Solo responde a tu cuenta: los comandos y el menú son solo para ti
- Logo al arrancar, logs en un grupo privado y revisión del `.env`
- Kurigram fijado en una versión probada (`2.2.26`)

## Demo

<p align="center">
  <img src="assets/termux-ejecucion.png" alt="KitDev arrancando en Termux (Android)" width="460">
</p>

<p align="center"><em>KitDev arrancando en Termux: carga los plugins, crea el grupo de logs y el bot asistente.</em></p>

Próximamente: un GIF de KitDev funcionando en Telegram.

<!--
Cuando tengas el GIF, borra la línea "Próximamente" de arriba y quita los
marcadores de comentario de este bloque. Guárdalo en assets/ con este nombre
(o cambia el nombre aquí).

<p align="center">
  <img src="assets/demo.gif" alt="KitDev en Telegram" width="420">
</p>
-->

## Inicio rápido

Método tradicional, en un VPS o en tu PC. Necesitas Python 3.10 o superior, Git y tu `API_ID` y `API_HASH` de [my.telegram.org](https://my.telegram.org). Si te falta Git o Python, el [paso 1 de la guía de instalación](docs/instalacion.md#1-instalar-git-python-y-un-editor) los instala en Debian, Ubuntu, Arch y Windows.

Elige tu sistema y copia el bloque completo:

**Linux / macOS** (bash o zsh)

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

**Linux con fish**

```fish
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
python3 -m venv venv
source venv/bin/activate.fish
pip install -r requirements.txt
python3 gen_session.py
cp .env.example .env
nano .env
python3 -m kitdev
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python gen_session.py
copy .env.example .env
notepad .env
python -m kitdev
```

Si PowerShell bloquea el script de activación, ejecuta `Set-ExecutionPolicy -Scope Process Bypass` y repite ese paso.

- **VPS:** conéctate por SSH (`ssh usuario@IP_DEL_SERVIDOR`), sigue los pasos de Linux y mira [Segundo plano](docs/segundo-plano.md) para dejarlo siempre encendido.
- **Termux (Android):** probado en una tablet Android (aarch64, Python 3.14). Los pasos están en la [guía de instalación](docs/instalacion.md#termux-android).

`gen_session.py` envía tu `SESSION_STRING` a tus **Mensajes guardados**. Cópiala en el `.env`, junto con `API_ID` y `API_HASH`, y arranca. Las demás variables y lo que pasa en el primer arranque están en la [guía de instalación](docs/instalacion.md#7-configurar-el-archivo-env). ¿Prefieres generar la sesión en otro dispositivo, por ejemplo desde el celular? Mira [Obtener la SESSION_STRING](#obtener-la-session_string).

> [!CAUTION]
> La `SESSION_STRING` da acceso total a tu cuenta. No la compartas con nadie, no la subas a GitHub y no la pegues en capturas de pantalla.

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
| [Bot asistente](docs/asistente.md) | Cómo se crea, menú `/start`, idioma, zona horaria, `.alive`, estadísticas y broadcast |
| [PM Bot](docs/pm-bot.md) | Mensajes de otras personas al bot, bienvenida, textos y antispam |
| [PM Permit](docs/pm-permit.md) | Filtro de mensajes privados: avisos, aceptar, rechazar y bloquear |
| [Contactos guardados](docs/contactos.md) | Quién te escribe o inicia el asistente se guarda en la base de datos, con todo lo que Telegram permite |
| [Despliegue y actualizaciones](docs/actualizaciones.md) | El mensaje de «KitDev se ha desplegado» y el botón para actualizar con git pull |
| [Administración de grupos](docs/administracion.md) | Banear, silenciar, advertir y más, con tu cuenta o con el bot asistente |
| [Snips](docs/snips.md) | Guardar mensajes y enviarlos con `$nombre` |
| [Info](docs/info.md) | Información pública de un usuario con `.info` |
| [Emojis premium](docs/emojis-premium.md) | Emojis personalizados con respaldo normal |
| [Modo dev](docs/modo-dev.md) | Clave, base de datos y comandos de administración |
| [Stickers](docs/stickers.md) | `.kang`, `.tiny`, `.toimg`, `.mypacks` con botones, `.stickerinfo` y más |
| [Addons](docs/addons.md) | Instalar addons con `.install` o desde el canal oficial, y los addons `.type`, `.q` y `.ftyping`… |
| [Plugins y estructura](docs/plugins.md) | Crear y traducir plugins, instalar addons y cómo está organizado el proyecto |
| [Solución de problemas](docs/solucion-de-problemas.md) | Errores comunes y cómo arreglarlos |

## Comandos

| Comando | Descripción |
| --- | --- |
| `.help` | Muestra el menú de ayuda con foto y botones |
| `.ping` | Muestra la latencia |
| `.alive` | Muestra el estado, el uptime y las versiones |
| `.id` | Muestra el ID del chat y del usuario (responde a un mensaje para ver el ID de otra persona) |
| `.botfoto` | Cambia la foto del bot asistente por una al azar de `assets/avatars/` |
| `.restart` | Reinicia el userbot |
| `.dev` | Activa o desactiva el [modo dev](docs/modo-dev.md) con tu clave |
| `.setdb`, `.getdb`, `.deldb`, `.listdb` | Base de datos de claves y valores (solo con el modo dev activo) |
| `.install`, `.uninstall`, `.addons` | Instala o quita addons y los sincroniza con el canal oficial (modo dev). Ver [Addons](docs/addons.md) |
| `.snip`, `.snips`, `.delsnip`, `$nombre` | Guarda, lista, borra y envía [snips](docs/snips.md) |
| `.ban`, `.mute`, `.warn`, `.pin`, `.purge`, `.promote`... | [Administración de grupos](docs/administracion.md) |

Los comandos se escriben en cualquier chat con tu cuenta. El mensaje se edita con la respuesta. Hay excepciones: `.help` reemplaza tu mensaje por el menú del bot asistente, `.dev tuclave` borra tu mensaje para no dejar la clave a la vista y `$nombre` lo reemplaza por el snip.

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
