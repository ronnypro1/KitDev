<p align="center">
  <img src="assets/banner.png" alt="KitDev" width="500">
</p>

<h1 align="center">KitDev</h1>

<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=18&pause=1200&color=58A6FF&center=true&vCenter=true&width=520&lines=Userbot+de+Telegram+modular;Hecho+con+Kurigram;Sin+cosas+innecesarias" alt="KitDev">
</p>

<p align="center">
  Userbot de Telegram modular y minimalista, hecho con
  <a href="https://github.com/kurigram-org/kurigram">Kurigram</a>.
</p>

<p align="center">
  Sin bot asistente, sin Redis y sin addons externos: solo un núcleo pequeño,
  un cargador automático de plugins y unos pocos comandos útiles.
</p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://github.com/kurigram-org/kurigram"><img src="https://img.shields.io/badge/Kurigram-MTProto-0088cc" alt="Kurigram"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-AGPL%20v3-blue.svg" alt="Licencia AGPL v3"></a>
  <img src="https://img.shields.io/badge/Linux%20%7C%20Windows-lightgrey" alt="Plataformas">
  <a href="https://t.me/darkangeldev"><img src="https://img.shields.io/badge/Telegram-%40darkangeldev-26A5E4?logo=telegram&logoColor=white" alt="Telegram"></a>
  <img src="https://img.shields.io/github/stars/ronnypro1/KitDev?logo=github" alt="Estrellas">
  <img src="https://img.shields.io/github/last-commit/ronnypro1/KitDev" alt="Último commit">
</p>

<p align="center">
  <a href="#despliegue-paso-a-paso">Instalación</a> ·
  <a href="#comandos">Comandos</a> ·
  <a href="#crear-un-plugin">Plugins</a> ·
  <a href="#licencia">Licencia</a>
</p>

> [!WARNING]
> Un userbot controla tu cuenta personal de Telegram. Telegram puede limitar o banear cuentas que hagan spam o abusen de la API. Úsalo bajo tu propia responsabilidad.

## Índice

- [Características](#características)
- [Demo](#demo)
- [Requisitos](#requisitos)
- [Despliegue paso a paso](#despliegue-paso-a-paso)
- [Mantenerlo corriendo en segundo plano](#mantenerlo-corriendo-en-segundo-plano)
- [Comandos](#comandos)
- [Actualizar](#actualizar)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Crear un plugin](#crear-un-plugin)
- [Solución de problemas](#solución-de-problemas)
- [Contribuir](#contribuir)
- [Aviso legal](#aviso-legal)
- [Créditos](#créditos)
- [Licencia](#licencia)
- [Contacto](#contacto)

## Características

- Un solo cliente con Kurigram y `SESSION_STRING`
- Carga automática de plugins desde `kitdev/plugins/`
- Prefijo de comandos configurable (por defecto `.`)
- Solo responde a tus propios mensajes
- Logs en consola y en un supergrupo privado de Telegram (se crea solo)
- Se ejecuta como paquete: `python3 -m kitdev`

## Demo

Próximamente: capturas y un GIF de KitDev funcionando.

<!--
Cuando tengas la imagen, borra la línea "Próximamente" de arriba y quita los
marcadores de comentario de este bloque. Guarda el archivo como assets/demo.gif
(o assets/demo.png y cambia la extensión aquí).

<p align="center">
  <img src="assets/demo.gif" alt="KitDev en Telegram" width="420">
</p>
-->

## Requisitos

- Un VPS o una PC con Linux o Windows
- Python **3.10 o superior** (probado en 3.14)
- Git
- Una cuenta de Telegram
- `API_ID` y `API_HASH` de tu cuenta (se obtienen en el paso 2)

## Despliegue paso a paso

Si usas un VPS, conéctate primero por SSH:

```bash
ssh usuario@IP_DEL_SERVIDOR
```

### 1. Instalar Git, Python y un editor

Linux (Debian / Ubuntu):

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git python3 python3-pip python3-venv nano build-essential python3-dev
```

Linux (Arch / CachyOS / Manjaro):

```bash
sudo pacman -Syu --needed git python python-pip nano base-devel
```

Windows (PowerShell):

```powershell
winget install Git.Git
winget install Python.Python.3.12
```

En Windows también puedes instalar Python desde [python.org](https://www.python.org/downloads/) y Git desde [git-scm.com](https://git-scm.com/). Durante la instalación de Python marca la casilla **Add Python to PATH**. Cierra y vuelve a abrir la terminal al terminar.

Comprueba que todo quedó instalado:

```bash
git --version
python3 --version
```

(En Windows usa `python --version`.) Debe mostrar Python 3.10 o superior.

### 2. Obtener tu API_ID y API_HASH

1. Entra a [my.telegram.org](https://my.telegram.org) e inicia sesión con tu número.
2. Abre **API development tools**.
3. Crea una aplicación (el nombre es libre).
4. Copia el `api_id` y el `api_hash`.

### 3. Clonar el repositorio

```bash
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
```

### 4. Crear y activar el entorno virtual

Linux y macOS (bash / zsh):

```bash
python3 -m venv venv
source venv/bin/activate
```

Linux con fish:

```bash
python3 -m venv venv
source venv/bin/activate.fish
```

Windows (PowerShell):

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

Si PowerShell bloquea el script, ejecuta primero `Set-ExecutionPolicy -Scope Process Bypass` y repite el comando.

Cuando el entorno está activo, la terminal muestra `(venv)` al inicio de la línea.

### 5. Instalar las dependencias

```bash
pip install -r requirements.txt
```

### 6. Generar tu sesión (`SESSION_STRING`)

Con el entorno virtual activo, ejecuta:

```bash
python3 gen_session.py
```

(En Windows: `python gen_session.py`.)

El script te pedirá, en orden:

1. `API_ID`
2. `API_HASH`
3. Tu número de teléfono con código de país (por ejemplo `+593...`)
4. El código que Telegram te envía a la app
5. Tu contraseña de verificación en dos pasos, solo si la tienes activada

Al terminar, la sesión llega a tus **Mensajes guardados** de Telegram, en un mensaje que dice `KitDev SESSION_STRING`. Cópiala desde ahí, sin los acentos graves (`` ` ``).

> [!CAUTION]
> La `SESSION_STRING` da acceso total a tu cuenta. No la compartas con nadie, no la subas a GitHub y no la pegues en capturas de pantalla. Si crees que se filtró, ve a Telegram → Ajustes → Privacidad y seguridad → Dispositivos y cierra esa sesión.

### 7. Configurar el archivo `.env`

Copia la plantilla:

```bash
cp .env.example .env
```

(En Windows: `copy .env.example .env`.)

Abre `.env` con el editor que prefieras:

```bash
nano .env
```

Rellénalo. Después del `=` va el valor, sin comillas ni espacios:

```
API_ID=123456
API_HASH=tu_api_hash
SESSION_STRING=la_cadena_completa
PREFIX=.
LOG_CHAT_ID=
```

| Variable | Obligatoria | Descripción |
| --- | --- | --- |
| `API_ID` | Sí | ID numérico de my.telegram.org |
| `API_HASH` | Sí | Hash de my.telegram.org |
| `SESSION_STRING` | Sí | Sesión generada con `gen_session.py` |
| `PREFIX` | No | Prefijo de los comandos (por defecto `.`) |
| `LOG_CHAT_ID` | No | ID de un grupo propio para los logs. Si lo dejas vacío, KitDev crea uno automáticamente |

**Guardar y salir según el editor:**

- **nano:** `Ctrl+O` y `Enter` para guardar, `Ctrl+X` para salir.
- **vim:** pulsa `i` para editar, luego `Esc`, escribe `:wq` y `Enter` para guardar y salir. Para salir sin guardar, `Esc` y `:q!`.
- **VS Code:** abre el archivo y guarda con `Ctrl+S`.
- **Windows:** `notepad .env`.

El archivo `.env` está en el `.gitignore`, así que no se sube al repositorio.

### 8. Ejecutar

```bash
python3 -m kitdev
```

(En Windows: `python -m kitdev`.)

La consola mostrará los plugins cargados y `KitDev v0.1.0 iniciado como ...`. Para detenerlo usa `Ctrl+C`.

En la primera ejecución, KitDev crea un supergrupo privado llamado **KitDev Logs** y guarda su ID en `data/state.json`. Ahí llegan los avisos de inicio y de parada. Si borras ese grupo y quieres que se cree otro, elimina `data/state.json`.

> [!NOTE]
> Telegram puede aplicar a los grupos nuevos la autoeliminación de mensajes que tengas configurada en tu cuenta. Si quieres conservar los logs, desactívala en los ajustes del grupo.

## Mantenerlo corriendo en segundo plano

Si cierras la terminal o se corta la conexión SSH, el userbot se detiene. Para que siga vivo, ejecútalo dentro de **screen**, **tmux** o **pm2**. Elige solo una opción.

Entra siempre a la carpeta del proyecto y activa el entorno virtual antes de arrancar.

<details>
<summary><b>Opción A: screen</b></summary>

```bash
sudo apt install -y screen        # Arch: sudo pacman -S screen
screen -S kitdev
source venv/bin/activate
python3 -m kitdev
```

| Acción | Comando |
| --- | --- |
| Salir sin detenerlo | `Ctrl+A` y luego `D` |
| Volver a la sesión | `screen -r kitdev` |
| Ver las sesiones | `screen -ls` |
| Cerrar la sesión | `screen -X -S kitdev quit` |

</details>

<details>
<summary><b>Opción B: tmux</b></summary>

```bash
sudo apt install -y tmux          # Arch: sudo pacman -S tmux
tmux new -s kitdev
source venv/bin/activate
python3 -m kitdev
```

| Acción | Comando |
| --- | --- |
| Salir sin detenerlo | `Ctrl+B` y luego `D` |
| Volver a la sesión | `tmux attach -t kitdev` |
| Ver las sesiones | `tmux ls` |
| Cerrar la sesión | `tmux kill-session -t kitdev` |

</details>

<details>
<summary><b>Opción C: pm2</b></summary>

pm2 necesita Node.js. Instálalo junto con pm2:

```bash
sudo apt install -y nodejs npm    # Arch: sudo pacman -S nodejs npm
sudo npm install -g pm2
```

Desde la carpeta del proyecto, arranca KitDev usando el Python del entorno virtual:

```bash
pm2 start "venv/bin/python -m kitdev" --name kitdev
```

(En Windows el Python del entorno está en `venv\Scripts\python.exe`.)

| Acción | Comando |
| --- | --- |
| Ver los logs | `pm2 logs kitdev` |
| Ver el estado | `pm2 status` |
| Reiniciar | `pm2 restart kitdev` |
| Detener | `pm2 stop kitdev` |
| Eliminar | `pm2 delete kitdev` |

Para que arranque solo al encender el servidor:

```bash
pm2 save
pm2 startup
```

`pm2 startup` imprime un comando; cópialo, pégalo y ejecútalo.

</details>

## Comandos

| Comando | Descripción |
| --- | --- |
| `.help` | Lista los comandos disponibles |
| `.ping` | Muestra la latencia |
| `.alive` | Muestra el estado, el uptime y las versiones |
| `.id` | Muestra el ID del chat y del usuario (responde a un mensaje para ver el ID de otra persona) |
| `.restart` | Reinicia el userbot |

Los comandos se escriben en cualquier chat con tu cuenta. El mensaje se edita con la respuesta.

## Actualizar

Desde la carpeta del proyecto, con el entorno virtual activo:

```bash
git pull
pip install -r requirements.txt
```

Luego reinicia con `.restart` en Telegram, o detén y arranca de nuevo según el método que uses.

## Estructura del proyecto

```
KitDev/
├── assets/
│   └── banner.png
├── kitdev/
│   ├── __init__.py
│   ├── __main__.py
│   ├── config.py
│   ├── core/
│   │   ├── client.py
│   │   ├── decorators.py
│   │   └── logs.py
│   └── plugins/
│       ├── alive.py
│       ├── help.py
│       ├── id.py
│       ├── ping.py
│       └── restart.py
├── gen_session.py
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
└── requirements.txt
```

## Crear un plugin

Crea un archivo en `kitdev/plugins/`, por ejemplo `kitdev/plugins/hola.py`:

```python
# kitdev/plugins/hola.py

from kitdev.core.decorators import cmd


@cmd("hola", "Saluda")
async def hola(client, message):
    await message.edit_text("Hola!")
```

Reinicia el userbot con `.restart`. El plugin se carga solo y el comando aparece en `.help`.

## Solución de problemas

<details>
<summary><b>Ver los problemas más comunes</b></summary>

| Problema | Solución |
| --- | --- |
| `No module named kitdev` | Ejecuta el comando desde la carpeta raíz del proyecto (`KitDev/`), no desde dentro de `kitdev/` |
| `externally-managed-environment` al usar pip | Activa primero el entorno virtual (paso 4) |
| Falla la instalación de `tgcrypto` o `uvloop` | En Debian / Ubuntu instala `build-essential python3-dev`. Si sigue fallando, crea el entorno con Python 3.12 o 3.13 |
| `AUTH_KEY_UNREGISTERED` o sesión inválida | La sesión se cerró o se copió mal. Genera una nueva con `gen_session.py` |
| Los comandos no responden | Revisa el `PREFIX` del `.env` y escribe los comandos desde la cuenta de la sesión |
| El grupo de logs no se crea | Mira la consola: KitDev muestra un aviso con el motivo. Puedes poner tu propio grupo en `LOG_CHAT_ID` |

</details>

## Contribuir

1. Haz un fork o crea una rama: `git checkout -b mi-cambio`
2. Pon un comentario con la ruta del archivo en la primera línea de cada archivo nuevo (por ejemplo `# kitdev/plugins/hola.py`)
3. Haz commit y push de tu rama
4. Abre un Pull Request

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
