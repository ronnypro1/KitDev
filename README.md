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
  <a href="https://github.com/kurigram-org/kurigram"><img src="https://img.shields.io/badge/Kurigram-2.2.28-0088cc" alt="Kurigram"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="Licencia AGPL v3"></a>
  <img src="https://img.shields.io/badge/Linux%20%7C%20Windows%20%7C%20Termux%20%7C%20Docker-lightgrey" alt="Plataformas">
  <a href="https://t.me/kitDev_userbot"><img src="https://img.shields.io/badge/Telegram-canal-26A5E4?logo=telegram&logoColor=white" alt="Canal de Telegram"></a>
  <a href="https://github.com/ronnypro1/KitDev/releases/latest"><img src="https://img.shields.io/github/v/release/ronnypro1/KitDev?label=Release" alt="Última release"></a>
  <a href="https://github.com/ronnypro1/KitDev/actions/workflows/database-tests.yml"><img src="https://github.com/ronnypro1/KitDev/actions/workflows/database-tests.yml/badge.svg?branch=main" alt="Pruebas y dependencias"></a>
  <a href="https://github.com/ronnypro1/KitDev/actions/workflows/secret-scan.yml"><img src="https://github.com/ronnypro1/KitDev/actions/workflows/secret-scan.yml/badge.svg?branch=main" alt="Escaneo de secretos"></a>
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

**Versión estable publicada:** [KitDev v0.1.1 — Seguridad y mantenimiento](https://github.com/ronnypro1/KitDev/releases/tag/v0.1.1) · [Historial de versiones](CHANGELOG.md).

## Características

- Bot asistente que se crea solo con BotFather, con menú `/start` y ajustes
- Plugins que se cargan solos y addons con `.install` o desde el canal oficial
- Administración de grupos con tu cuenta o con el asistente, y baneo global (gban)
- PM Permit y PM Bot: filtro de tu privado y mensajes de otras personas al asistente
- Snips, stickers (`.kang`, `.tiny`, `.toimg`), modo AFK y mensajes secretos
- Backup y restauración para mudarte de VPS o Termux sin perder datos, y copias automáticas al grupo de logs
- SQLite por defecto, MongoDB (local o Atlas) o PostgreSQL (local, Supabase o Neon) con una sola variable, y una herramienta para migrar tus datos
- Español e inglés, con menú `.help` con foto y botones
- Sin Redis; SQLite local por defecto, con servicios y bases remotas opcionales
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

Usa la rama **main** para una instalación estable. Necesitas Python 3.11 o superior, Git, OpenSSH y tu `API_ID` y `API_HASH` de [my.telegram.org](https://my.telegram.org).

> [!IMPORTANT]
> Utiliza los instaladores oficiales obtenidos desde un canal de confianza. Comprueban la firma Ed25519 del commit exacto antes de instalar o actualizar. La primera descarga del instalador y su clave pública debe ser confiable: consulta [firmas de versiones y sus límites](docs/firmas-versiones.md).

### Linux

```bash
curl -fsSLo install-linux https://darkangelbots.dev/kitdev/install-linux.sh && bash install-linux
```

### Termux (Android)

```bash
wget -O install-termux https://darkangelbots.dev/kitdev/install-termux.sh && bash install-termux
```

Los instaladores tienen un menú guiado para configurar tu cuenta, generar una sesión e instalar dependencias.

> [!CAUTION]
> La `SESSION_STRING` da acceso a tu cuenta. No la compartas, no la subas a GitHub y genérala solo en tu propio dispositivo. No uses webs ni bots de terceros para generar sesiones.

En Termux también tienes el comando corto `kitdev` (menú), `kitdev update`,
`kitdev start` (primer plano), `kitdev bg` (tmux), `kitdev stop`, `kitdev restart`,
`kitdev status`, `kitdev logs`, `kitdev branch main` y `kitdev backup-key`.
Si actualizaste desde un instalador anterior, después de actualizar la versión
firmada ejecuta `bash ~/KitDev/install-termux.sh launcher` una sola vez.
Detén KitDev antes de actualizar. PM2 sigue siendo exclusivo de Linux en estos instaladores.

En Linux también puedes usar el menú y el comando corto `kitdev` para iniciar, detener y actualizar la instalación.

### Cambiar entre la versión estable y la de desarrollo

En los instaladores actualizados, el menú muestra la rama actual. Detén KitDev antes de cambiar de rama y conserva una copia de seguridad de tus datos.

- Termux: opción **9 — Cambiar rama (main / dev)**.
- Linux: opción **10 — Cambiar rama (main / dev)** o `kitdev branch dev` / `kitdev branch main`.

`main` es la rama estable recomendada. `dev` es para desarrollo y testers: puede contener cambios aún no publicados como release. Ambas pertenecen al repositorio oficial y no se modifican directamente por usuarios externos. El selector no descarta cambios locales, mantiene `.env` y `data/`, solicita acceso de lectura si el repositorio es privado e instala las dependencias de la rama elegida. Si las dependencias fallan, usa **Actualizar KitDev** antes de iniciarlo. No se reinicia el userbot automáticamente.

**Windows, Docker, Heroku e instalación manual:** sigue las [guías de instalación](docs/instalacion.md), [Docker](docs/docker.md) y [Heroku](docs/heroku.md). Estos flujos no proporcionan por sí solos la misma barrera de arranque que los instaladores oficiales de Linux y Termux: verifica primero el commit con un verificador confiable, conforme a [Firmas de versiones](docs/firmas-versiones.md). Para mantenerlo activo, consulta [Segundo plano](docs/segundo-plano.md).

## Documentación

Todo el detalle está en la [página de documentación](https://darkangelbots.dev/kitdev/kitdev) y en las [guías](https://darkangelbots.dev/kitdev/docs/index.html): configuración del `.env`, bot asistente, PM Permit, administración, sudo y fullsudo, addons, Docker, Heroku, backup, solución de problemas y más. Las guías en Markdown también están en [`docs/`](docs/).

## Seguridad y versiones oficiales firmadas

- Releases y addons oficiales autenticados con claves Ed25519 independientes.
- Dependencias de Python fijadas por versión y hash, con auditoría de dependencias y pruebas de integración.
- Escaneo de secretos en el código y el historial Git, exclusiones de sesiones y datos locales.
- Control de permisos del propietario y revisión previa del código de addons. Un addon no se ejecuta en un sandbox; utiliza solo fuentes confiables.

Consulta [Seguridad](docs/seguridad.md), [Privacidad y datos](docs/privacidad.md) y la [política para reportar vulnerabilidades](SECURITY.md). Las firmas prueban el origen del código autorizado, no garantizan que esté libre de vulnerabilidades.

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

## Plugins y addons

- **Plugins del núcleo:** forman parte del código versionado de KitDev. Desarróllalos en tu propio clon o fork y propón su integración mediante un PR a `dev`.
- **Addons independientes:** puedes crear los tuyos e instalarlos en tu propia instalación con `.install`, sin modificar las ramas oficiales. La instalación manual requiere revisión y confirmación del propietario.
- **Addons oficiales:** se distribuyen desde [@addons_kitdevs](https://t.me/addons_kitdevs) y requieren una firma de la clave oficial de addons. Los addons de terceros no tienen esa garantía.

Guías: [Crear plugins](docs/plugins.md) · [Addons](docs/addons.md). El código de terceros se ejecuta con los permisos de tu cuenta.

## Contribuir

1. Crea un fork de KitDev y una rama de trabajo a partir de `dev` en **tu fork**.
2. Realiza y prueba cambios en tu copia de desarrollo, sin credenciales ni datos reales.
3. Abre un Pull Request de tu rama hacia `ronnypro1/KitDev:dev`. No envíes PR directamente a `main`.
4. El mantenedor revisa el código y los checks. Solo los cambios aprobados se integran; un PR no es una publicación oficial.

Los colaboradores autorizados pueden trabajar en ramas temporales del repositorio oficial mediante PR. `main` y `dev` quedan bajo el control del mantenedor. Solo este autoriza las versiones oficiales mediante la firma Ed25519; no necesitas ninguna clave privada oficial para contribuir.

Consulta [CONTRIBUTING.md](CONTRIBUTING.md), el [código de conducta](CODE_OF_CONDUCT.md) y la [política de seguridad](SECURITY.md). Los forks y addons independientes no deben presentarse como publicaciones oficiales.

## Aviso legal

KitDev y sus autores no se hacen responsables de lo que le ocurra a tu cuenta. Este userbot está pensado para automatizar tareas, no para hacer spam ni abusar de la API. No se ofrece soporte personal: consulta la documentación y abre un issue para fallos o propuestas. Para vulnerabilidades o información sensible, usa los canales privados de [SECURITY.md](SECURITY.md); nunca publiques sesiones, tokens ni datos personales en un issue.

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

KitDev es software libre bajo la [GNU Affero General Public License v3.0](LICENSE). Puedes usarlo, estudiarlo, modificarlo y redistribuirlo, incluso comercialmente, cumpliendo sus condiciones. Si distribuyes una obra cubierta, debes cumplir las obligaciones de licencia y código fuente correspondiente; si modificas el programa y tu versión permite interacción remota por red, debes ofrecer su código fuente correspondiente a quienes interactúan con ella, conforme a la sección 13 de la licencia. Una modificación puramente privada no obliga por sí sola a publicar un repositorio.

La licencia no concede permisos de escritura en el repositorio oficial ni acceso a sus claves de firma. Un fork es una versión independiente, no una release oficial. Las licencias de los componentes de terceros se respetan.

## Contacto

- Web: [darkangelbots.dev](https://darkangelbots.dev)
- Canal: [@kitDev_userbot](https://t.me/kitDev_userbot)
- Telegram: [@darkangeldev](https://t.me/darkangeldev)
- Correo: contacto@darkangelbots.dev
