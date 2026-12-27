<p align="center">
  <img src="assets/banner.png" alt="KitDev" width="500">
</p>

<h1 align="center">KitDev</h1>

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=18&pause=1200&color=58A6FF&center=true&vCenter=true&width=520&lines=Userbot+de+Telegram+multifunci%C3%B3n;Hecho+con+Kurigram;Bot+asistente+incluido;Modular,+en+espa%C3%B1ol+e+ingl%C3%A9s" alt="KitDev">
</p>

<p align="center">
  Userbot de Telegram avanzado y multifunción, hecho con
  <a href="https://github.com/kurigram-org/kurigram">Kurigram</a>.
</p>

<p align="center">
  Con bot asistente, PM Permit, administración de grupos, stickers, addons
  y mucho más, en español e inglés.
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://github.com/kurigram-org/kurigram"><img src="https://img.shields.io/badge/Kurigram-2.2.26-0088cc" alt="Kurigram"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="Licencia AGPL v3"></a>
  <img src="https://img.shields.io/badge/Linux%20%7C%20Windows%20%7C%20Termux%20%7C%20Docker-lightgrey" alt="Plataformas">
  <a href="https://t.me/kitDev_userbot"><img src="https://img.shields.io/badge/Telegram-canal-26A5E4?logo=telegram&logoColor=white" alt="Canal de Telegram"></a>
  <img src="https://img.shields.io/github/stars/ronnypro1/KitDev?logo=github" alt="Estrellas">
  <img src="https://img.shields.io/github/last-commit/ronnypro1/KitDev" alt="Último commit">
</p>

<p align="center">
  <a href="https://darkangelbots.dev/kitdev/kitdev">Documentación</a> ·
  <a href="https://darkangelbots.dev/kitdev/docs/index.html">Guías</a> ·
  <a href="https://darkangelbots.dev/kitdev/kitdev#comandos">Comandos</a> ·
  <a href="https://t.me/kitDev_userbot">Canal</a>
</p>

> [!WARNING]
> Un userbot controla tu cuenta personal de Telegram. Telegram puede limitar o banear cuentas que hagan spam o abusen de la API. Úsalo bajo tu propia responsabilidad.

## Características

- Bot asistente que se crea solo con BotFather, con menú `/start` y ajustes
- Plugins que se cargan solos y addons con `.install` o desde el canal oficial
- Administración de grupos con tu cuenta o con el asistente, y baneo global (gban)
- PM Permit y PM Bot: filtro de tu privado y mensajes de otras personas al asistente
- Snips, stickers (`.kang`, `.tiny`, `.toimg`), modo AFK y mensajes secretos
- Backup y restauración para mudarte de VPS o Termux sin perder datos, y copias automáticas al grupo de logs
- SQLite por defecto, MongoDB (local o Atlas) o PostgreSQL (local, Supabase o Neon) con una sola variable, y una herramienta para migrar tus datos
- Español e inglés, con menú `.help` con foto y botones
- Sin Redis ni servicios externos: guarda tus datos en local
- Funciona en Linux, Windows, Termux y Docker
- Solo responde a tu cuenta, salvo a quien tú des [sudo o fullsudo](docs/sudo.md) con `.addsudo` y `.fullsudo`

## Demo

```text
KitDev · inicio en Termux (ejemplo ilustrativo)
100% plugins cargados
✓ Conectado con Telegram
✓ Grupo de logs disponible
✓ Bot asistente en línea
```

Ejemplo ilustrativo del inicio en Termux, sin identificadores de una instalación real.

## Inicio rápido

Necesitas Python 3.11 o superior, Git y tu `API_ID` y `API_HASH` de [my.telegram.org](https://my.telegram.org).

```bash
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
python3 -m venv venv
source venv/bin/activate
python tools/install_dependencies.py
python3 gen_session.py
cp .env.example .env
nano .env
python3 -m kitdev
```

`gen_session.py` envía tu `SESSION_STRING` a tus **Mensajes guardados**. Cópiala al `.env`, junto con `API_ID` y `API_HASH`, y arranca.

> [!CAUTION]
> La `SESSION_STRING` da acceso total a tu cuenta. No la compartas, no la subas a GitHub y genérala solo en tu propio dispositivo, nunca en webs o bots de terceros.

¿Usas Termux (Android)? Un solo comando lo instala todo con un menú guiado y genera tu sesión:

```bash
wget -O install-termux https://darkangelbots.dev/kitdev/install-termux.sh && bash install-termux
```

En Termux también tienes el comando corto `kitdev` (menú), `kitdev update`,
`kitdev start` (primer plano), `kitdev bg` (tmux), `kitdev stop`, `kitdev restart`,
`kitdev status`, `kitdev logs`, `kitdev branch main` y `kitdev backup-key`.
Si actualizaste desde un instalador anterior, después de actualizar la versión
firmada ejecuta `bash ~/KitDev/install-termux.sh launcher` una sola vez.
Detén KitDev antes de actualizar. PM2 sigue siendo exclusivo de Linux en estos instaladores.

¿Usas Linux? Igual: un solo comando, y después el comando corto `kitdev` para iniciarlo, dejarlo en segundo plano, detenerlo y actualizarlo:

```bash
curl -fsSLo install-linux https://darkangelbots.dev/kitdev/install-linux.sh && bash install-linux
```

### Cambiar entre la versión estable y la de desarrollo

En los instaladores actualizados, el menú muestra la rama actual. Detén KitDev antes de cambiar de rama y conserva una copia de seguridad de tus datos.

- Termux: opción **9 — Cambiar rama (main / dev)**.
- Linux: opción **10 — Cambiar rama (main / dev)** o `kitdev branch dev` / `kitdev branch main`.

`main` es la versión estable; `dev` es para pruebas. El selector no descarta cambios locales, mantiene `.env` y `data/`, solicita acceso de lectura si el repositorio es privado e instala las dependencias de la rama elegida. Si las dependencias fallan, usa **Actualizar KitDev** antes de iniciarlo. No se reinicia el userbot automáticamente.

¿Usas Windows? Mira la [guía de instalación](https://darkangelbots.dev/kitdev/docs/instalacion.html) y cómo [dejarlo siempre encendido](https://darkangelbots.dev/kitdev/docs/segundo-plano.html). ¿Prefieres Docker? Sigue la [guía de Docker](https://darkangelbots.dev/kitdev/docs/docker.html). ¿Quieres probar Heroku? Mira la [guía de Heroku](https://darkangelbots.dev/kitdev/docs/heroku.html) (ojo: ya no es gratis y su disco se borra al reiniciar).

## Documentación

Todo el detalle está en la [página de documentación](https://darkangelbots.dev/kitdev/kitdev) y en las [guías](https://darkangelbots.dev/kitdev/docs/index.html): configuración del `.env`, bot asistente, PM Permit, administración, sudo y fullsudo, addons, Docker, Heroku, backup, solución de problemas y más. Las guías en Markdown también están en [`docs/`](docs/).

## Versiones oficiales firmadas

Los instaladores actualizados de Linux y Termux y el botón de actualización verifican una etiqueta Git Ed25519 del commit exacto, utilizando una clave pública propia de KitDev distinta de la de addons. No se acepta una versión sin firma válida. El botón de actualización es exclusivo del propietario. Consulta [Firmas de versiones](docs/firmas-versiones.md) para el procedimiento, sus límites y la primera migración de confianza.

KitDev busca versiones firmadas en segundo plano aproximadamente cada diez minutos, sin reiniciar ni detener tu sesión. Si encuentra una actualización de tu rama, envía al grupo de logs un mensaje enriquecido con imagen Carbon, cita expandible, tabla compacta y botones nativos de actualización, cambios y guía oficial (con respaldo de fotografía y teclado inline si Telegram lo rechaza), una sola vez por versión. Solo el propietario puede pulsarlo; la firma y el commit se comprueban otra vez antes de instalar. Si origin es privado, el aviso requiere una credencial Git de lectura o el valor opcional `KITDEV_GIT_TOKEN`; si origin es público, no es necesario. También puedes seguir usando `kitdev update` desde la terminal. Si el token se introdujo únicamente al ejecutar ese comando, no queda guardado para el monitor: configura una credencial Git de solo lectura accesible al proceso o `KITDEV_GIT_TOKEN` de forma privada si necesitas los avisos en un repositorio privado. Nunca envíes el token por Telegram. Para probar el aviso, inicia una versión que ya incluya el monitor, publica una nueva versión firmada de su misma rama y espera al siguiente ciclo; no actualices por terminal antes de que llegue el aviso.

## Comandos

| Comando | Descripción |
| --- | --- |
| `.help` | Menú de ayuda con foto y botones |
| `.ping` | Latencia |
| `.alive` | Estado, uptime y versiones |
| `.diagnostico` | CPU, RAM, latencia, tareas y cachés (solo propietario, Mensajes guardados) |
| `.snip`, `$nombre` | Guarda y envía [snips](docs/snips.md) |
| `.ban`, `.mute`, `.warn`, `.purge`... | [Administración de grupos](docs/administracion.md) |
| `.install`, `.addons` | [Addons](docs/addons.md) |
| `.addsudo`, `.fullsudo`, `.delsudo`, `.listsudo` | [Sudo y fullsudo](docs/sudo.md) |

Los comandos se escriben con tu cuenta en cualquier chat y el mensaje se edita con la respuesta. Lista completa: [comandos](https://darkangelbots.dev/kitdev/kitdev#comandos).

## Contribuir

1. Haz un fork o crea una rama: `git checkout -b mi-cambio`
2. Pon un comentario con la ruta del archivo en la primera línea de cada archivo nuevo (por ejemplo `# kitdev/plugins/hola.py`)
3. Haz commit y push de tu rama
4. Abre un Pull Request

Cómo crear un plugin: [Plugins y estructura](docs/plugins.md).

## Aviso legal

KitDev y sus autores no se hacen responsables de lo que le ocurra a tu cuenta. Este userbot está pensado para automatizar tareas, no para hacer spam ni abusar de la API. No se ofrece soporte personal: si tienes un problema, abre un issue.

## Créditos

- [Kurigram](https://github.com/kurigram-org/kurigram): framework MTProto de Telegram para Python (LGPL-3.0)
- [Pyrogram](https://github.com/pyrogram/pyrogram): el proyecto original del que nace Kurigram
- [TgCrypto](https://github.com/pyrogram/tgcrypto) y [uvloop](https://github.com/MagicStack/uvloop): rendimiento extra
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
- Canal: [@kitDev_userbot](https://t.me/kitDev_userbot)
- Telegram: [@darkangeldev](https://t.me/darkangeldev)
- Correo: contacto@darkangelbots.dev
