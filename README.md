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
  Sin Redis y sin addons externos: solo un núcleo pequeño, un cargador automático
  de plugins, un bot asistente que se crea solo y unos pocos comandos útiles.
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
  <a href="#despliegue-paso-a-paso">Instalación</a> ·
  <a href="#bot-asistente">Bot asistente</a> ·
  <a href="#modo-dev">Modo dev</a> ·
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
- [Bot asistente](#bot-asistente)
- [Emojis premium](#emojis-premium)
- [Modo dev](#modo-dev)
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
- Bot asistente que se crea solo con BotFather (nombre, username y foto)
- Menú `.help` con foto y botones para navegar
- `/start` privado en el asistente, con un botón para cambiar su foto de perfil
- Carga automática de plugins desde `kitdev/plugins/`
- Prefijo de comandos configurable (por defecto `.`)
- Solo responde a tus propios mensajes; el menú con botones y el asistente también son solo para ti
- Emojis premium opcionales, con el emoji normal de respaldo si la cuenta no tiene Premium
- Modo dev con clave y una pequeña base de datos para guardar valores desde Telegram (`.setdb`, `.getdb`)
- Logo y barra de progreso al arrancar
- Logs en consola y en un supergrupo privado de Telegram (se crea solo)
- Revisa el `.env` al arrancar y avisa de variables faltantes o mal escritas
- Kurigram fijado en una versión probada (`2.2.26`) para evitar sorpresas
- Se ejecuta como paquete: `python3 -m kitdev`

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

## Requisitos

- Un VPS o una PC con Linux o Windows
- Python **3.10 o superior** (probado en 3.12 y 3.14)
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
>
> Usa **una sesión distinta en cada instalación** (tu PC, tu VPS, etc.). Si la misma sesión se usa en dos lugares a la vez, Telegram la invalida.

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
BOT_TOKEN=
DEV_MODE=false
DEV_KEY=
```

| Variable | Obligatoria | Descripción |
| --- | --- | --- |
| `API_ID` | Sí | ID numérico de my.telegram.org |
| `API_HASH` | Sí | Hash de my.telegram.org (32 caracteres) |
| `SESSION_STRING` | Sí | Sesión generada con `gen_session.py` |
| `PREFIX` | No | Prefijo de los comandos (por defecto `.`) |
| `LOG_CHAT_ID` | No | ID de un grupo propio para los logs. Si lo dejas vacío, KitDev crea uno automáticamente |
| `BOT_TOKEN` | No | Token de un bot propio. Si lo dejas vacío, KitDev crea el [bot asistente](#bot-asistente) solo |
| `DEV_MODE` | No | `true` activa el [modo dev](#modo-dev). Por defecto está apagado |
| `DEV_KEY` | Solo con `DEV_MODE=true` | Clave para desbloquear el modo dev desde Telegram |

**Guardar y salir según el editor:**

- **nano:** `Ctrl+O` y `Enter` para guardar, `Ctrl+X` para salir.
- **vim:** pulsa `i` para editar, luego `Esc`, escribe `:wq` y `Enter` para guardar y salir. Para salir sin guardar, `Esc` y `:q!`.
- **VS Code:** abre el archivo y guarda con `Ctrl+S`.
- **Windows:** `notepad .env`.

El archivo `.env` está en el `.gitignore`, así que no se sube al repositorio.

Al arrancar, KitDev revisa el `.env`. Si falta una variable o está mal escrita, lo dice y se detiene sin pedir tu teléfono. Si te equivocas en un nombre (por ejemplo `SESSION=` en vez de `SESSION_STRING=`), te indica cómo renombrarlo.

### 8. Ejecutar

```bash
python3 -m kitdev
```

(En Windows: `python -m kitdev`.)

La consola muestra el logo de KitDev, una barra de progreso al cargar los plugins y `KitDev v0.1.0 iniciado como Nombre (@usuario, id ...)`. Para detenerlo usa `Ctrl+C`.

**En la primera ejecución** KitDev prepara todo solo, y tarda unos segundos más:

1. Crea el [bot asistente](#bot-asistente) con BotFather, le pone una foto y activa su modo inline.
2. Crea un supergrupo privado llamado **KitDev Logs** y añade al bot.
3. El bot envía ahí `✅ KitDev iniciado`. Al detenerlo envía `🛑 KitDev detenido`.

El ID del grupo, el token del bot y los valores que guardes con [`.setdb`](#modo-dev) se guardan en `data/state.json`. Si borras el grupo de logs, KitDev crea uno nuevo en el siguiente arranque.

> [!CAUTION]
> `data/state.json` contiene el **token de tu bot asistente**. Está en el `.gitignore`: no lo subas ni lo compartas. En Linux se guarda con permisos solo para tu usuario. Tampoco lo borres entero, porque se perdería el token (se crearía otro bot) y los valores guardados con `.setdb`. Para cambiar solo el grupo de logs, usa `LOG_CHAT_ID` en el `.env`.

> [!NOTE]
> Telegram puede aplicar a los grupos nuevos la autoeliminación de mensajes que tengas configurada en tu cuenta. Si quieres conservar los logs, desactívala en los ajustes del grupo.

## Bot asistente

Una cuenta de usuario no puede enviar botones en Telegram, solo un bot puede. Por eso KitDev crea un **bot asistente** y lo ejecuta dentro del mismo proceso mientras el userbot está encendido.

- **Se crea solo:** el userbot habla con [@BotFather](https://t.me/BotFather) desde tu cuenta, con el nombre `KitDev Assistant` y un username aleatorio como `kitdev_a1b2c3_bot`.
- **Foto:** al crearlo se le pone una imagen al azar de `assets/avatars/`. Puedes cambiarla cuando quieras con `.botfoto`, o eligiendo tú la foto desde su chat privado (ver más abajo).
- **Logs:** el bot publica en el grupo **KitDev Logs** los avisos de inicio y de parada.
- **Menú `.help`:** el userbot le pide el menú al bot mediante el modo inline, que se activa solo con BotFather. El menú aparece como "vía @tu_bot", con una foto y botones para cambiar de página.
- **Solo para ti:** si otra persona pulsa un botón de `.help`, ve un aviso y no pasa nada.

**Cambiar su foto desde Telegram:**

1. Abre el chat privado del bot y pulsa **Iniciar** (`/start`). Solo tú, el dueño, ves la bienvenida con el botón **🖼 Cambiar foto del bot**. Cualquier otra persona solo ve "Este bot es de uso privado".
2. Pulsa el botón y envíale la foto que quieras, como **foto normal** (no como archivo). Tienes 5 minutos. El botón **✖ Cancelar** vuelve a la bienvenida.
3. El bot responde `⏳ Procesando la foto...` y después `✅ Foto actualizada.` La foto la aplica el userbot con BotFather, así que KitDev debe estar encendido.

**Añadir tus propias imágenes para la elección al azar:** copia archivos `.png`, `.jpg` o `.jpeg` a `assets/avatars/`. Mejor cuadradas, de 512×512 o más y de menos de 1 MB. KitDev elige una al azar cada vez.

**Usar un bot propio:** pon su token en `BOT_TOKEN`. Para que `.help` pueda usar botones, el bot debe pertenecer a tu misma cuenta en BotFather (KitDev activa su modo inline automáticamente). Si no es así, el menú se muestra como texto simple.

**Límites:** BotFather limita cuántos bots puede crear una cuenta y puede pedir esperar si se crean muchos seguidos, o si cambias la foto muchas veces seguidas. Si algo falla, KitDev lo indica en la consola, sigue funcionando sin el asistente y `.help` se muestra como texto.

## Emojis premium

KitDev usa emojis normales y, si tu cuenta tiene Telegram Premium, puede usar emojis personalizados en su lugar. Todos están en un solo archivo, `kitdev/core/emoji.py`:

```python
EMOJIS = {
    "alive": ("⚡", ""),
    "uptime": ("⏱️", ""),
    "python": ("🐍", ""),
    "kurigram": ("📦", ""),
}
```

Cada entrada es `nombre: (emoji normal, ID del emoji premium)`. Pega el ID entre las comillas, solo con dígitos. Si el ID está vacío, o la cuenta no tiene Premium, se usa el emoji normal, que también sirve de respaldo.

Al arrancar, la consola indica `Emojis premium: activados` o `desactivados (la cuenta no tiene Premium)`.

Para usar un emoji en un plugin, importa `e` y pide el nombre. Los mensajes con emojis se escriben en HTML:

```python
# kitdev/plugins/ejemplo.py

from kitdev.core.decorators import cmd
from kitdev.core.emoji import e


@cmd("estado", "Muestra un mensaje con emoji")
async def estado(client, message):
    await message.edit_text(f"{e('alive')} <b>Todo en orden</b>")
```

Por ahora los usa `.alive`. Para añadir uno nuevo, agrega una línea al diccionario `EMOJIS`.

## Modo dev

Una zona protegida con clave para los comandos de administración. Está apagada por defecto.

**Activarlo:** en el `.env` pon una clave larga y única, que no uses en ningún otro sitio, y reinicia.

```
DEV_MODE=true
DEV_KEY=una_clave_larga_y_unica
```

**Desbloquearlo desde Telegram:**

| Comando | Qué hace |
| --- | --- |
| `.dev tuclave` | Activa el modo dev durante 10 minutos. El mensaje con la clave se borra solo |
| `.dev` | Muestra si está activo y cuánto falta para que se bloquee |
| `.dev off` | Lo bloquea al momento |

Se bloquea solo a los 10 minutos y al reiniciar. Tras 3 claves incorrectas seguidas se bloquea 5 minutos. Las activaciones, los bloqueos y los intentos fallidos quedan registrados en el grupo de logs.

**Base de datos:** con el modo dev activo puedes guardar valores sin tocar archivos. No necesita MongoDB ni Redis: se guardan en `data/state.json`, en un apartado propio separado del token del bot.

| Comando | Qué hace |
| --- | --- |
| `.setdb clave valor` | Guarda un valor |
| `.getdb clave` | Muestra un valor |
| `.deldb clave` | Elimina una clave |
| `.listdb` | Lista las claves guardadas |

Las claves admiten letras, números y `_ . -` (hasta 64 caracteres). Los valores se guardan como texto, hasta 3500 caracteres.

**Desde un plugin:**

```python
# kitdev/plugins/saludo.py

from kitdev.core import db
from kitdev.core.decorators import cmd
from kitdev.core.devmode import dev_only


@cmd("saludo", "Muestra el saludo guardado (dev)")
@dev_only
async def saludo(client, message):
    texto = db.get_key("saludo", "no hay saludo guardado")
    await message.edit_text(texto)
```

`db` ofrece `get_key`, `set_key`, `del_key` y `all_keys`. El decorador `@dev_only` va debajo de `@cmd` y hace que el comando solo funcione con el modo dev activo.

> [!WARNING]
> La clave protege tu cuenta si alguien usa tu Telegram abierto sin permiso, pero no si alguien ya tiene acceso a tu servidor, donde la clave está en el `.env` junto a la sesión.

## Mantenerlo corriendo en segundo plano

Si cierras la terminal o se corta la conexión SSH, el userbot se detiene. Para que siga vivo, ejecútalo dentro de **screen**, **tmux** o **pm2**. Elige solo una opción.

Entra siempre a la carpeta del proyecto y activa el entorno virtual antes de arrancar. Con pm2, el logo se muestra sin animación para no ensuciar los logs.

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
| `.help` | Muestra el menú de ayuda con foto y botones |
| `.ping` | Muestra la latencia |
| `.alive` | Muestra el estado, el uptime y las versiones |
| `.id` | Muestra el ID del chat y del usuario (responde a un mensaje para ver el ID de otra persona) |
| `.botfoto` | Cambia la foto del bot asistente por una al azar de `assets/avatars/` |
| `.restart` | Reinicia el userbot |
| `.dev` | Activa o desactiva el [modo dev](#modo-dev) con tu clave |
| `.setdb`, `.getdb`, `.deldb`, `.listdb` | Base de datos de claves y valores (solo con el modo dev activo) |

Los comandos se escriben en cualquier chat con tu cuenta. El mensaje se edita con la respuesta. Hay dos excepciones: `.help` reemplaza tu mensaje por el menú del bot asistente (y si el bot no está disponible, se edita con la lista en texto), y `.dev tuclave` borra tu mensaje para no dejar la clave a la vista.

## Actualizar

Desde la carpeta del proyecto, con el entorno virtual activo:

```bash
git pull
pip install -r requirements.txt
```

Luego reinicia con `.restart` en Telegram, o detén y arranca de nuevo según el método que uses. `.restart` también aplica los cambios que hagas en el `.env`.

Kurigram está fijado en una versión exacta (`2.2.26`). Si instalas otra, KitDev lo avisa al arrancar y te dice cómo volver a la versión probada.

## Estructura del proyecto

```
KitDev/
├── assets/
│   ├── avatars/            # fotos del bot asistente y del menú .help
│   └── banner.png
├── data/                   # se crea solo: estado, token y base de datos (no se sube a Git)
├── kitdev/
│   ├── __init__.py
│   ├── __main__.py
│   ├── config.py
│   ├── core/
│   │   ├── assistant.py    # bot asistente y BotFather
│   │   ├── banner.py       # logo y barra de progreso
│   │   ├── checks.py       # revisión del .env y versiones
│   │   ├── client.py
│   │   ├── db.py           # base de datos de claves y valores
│   │   ├── decorators.py
│   │   ├── devmode.py      # clave, bloqueo y decorador dev_only
│   │   ├── emoji.py        # emojis normales y premium
│   │   ├── inline.py       # menú .help con botones
│   │   ├── logs.py
│   │   ├── state.py
│   │   └── welcome.py      # /start del asistente y cambio de foto
│   └── plugins/
│       ├── alive.py
│       ├── botfoto.py
│       ├── dev.py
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

Reinicia el userbot con `.restart`. El plugin se carga solo y el comando aparece en el menú de `.help`, con la descripción que le pusiste.

Para usar [emojis premium](#emojis-premium) o guardar datos y proteger comandos con el [modo dev](#modo-dev), mira esas secciones.

## Solución de problemas

<details>
<summary><b>Ver los problemas más comunes</b></summary>

| Problema | Solución |
| --- | --- |
| `No module named kitdev` | Ejecuta el comando desde la carpeta raíz del proyecto (`KitDev/`), no desde dentro de `kitdev/` |
| `externally-managed-environment` al usar pip | Activa primero el entorno virtual (paso 4) |
| Falla la instalación de `tgcrypto` o `uvloop` | En Debian / Ubuntu instala `build-essential python3-dev`. Si sigue fallando, crea el entorno con Python 3.12 o 3.13 |
| `Revisa tu archivo .env` al arrancar | Lee la lista que aparece debajo: indica qué variable falta o está mal escrita. Si el nombre está mal, sugiere el correcto |
| Pide número de teléfono o `Enter phone number or bot token` | Es una versión antigua de KitDev y falta `SESSION_STRING`. Haz `git pull` y revisa el `.env` |
| `AUTH_KEY_UNREGISTERED` o sesión inválida | La sesión se cerró o se copió mal. Genera una nueva con `gen_session.py` |
| `AUTH_KEY_DUPLICATED` | La misma sesión se usa en dos lugares a la vez. Genera una sesión distinta para cada instalación |
| Los comandos no responden | Revisa el `PREFIX` del `.env` y escribe los comandos desde la cuenta de la sesión |
| `.help` sale como texto, sin foto ni botones | Mira la consola: debe decir `Bot asistente en línea`. Si no, revisa el aviso que aparece. Comprueba también `assets/avatars/` y que Kurigram sea la versión fijada con `pip install -r requirements.txt` |
| `Unknown thumbnail_source` | Kurigram desactualizado: `pip install -r requirements.txt` |
| `No se pudo preparar el bot asistente` | BotFather no respondió, pidió esperar o la cuenta llegó a su límite de bots. Reinicia más tarde, o pon un bot propio en `BOT_TOKEN` |
| El bot no cambia la foto desde `/start` | Envíala como foto normal, no como archivo. La foto la aplica el userbot con BotFather, así que debe estar encendido. Si falla, mira el aviso de la consola |
| `Waiting for N seconds` | Telegram limita temporalmente algunas peticiones. KitDev espera y continúa. Evita reiniciar muchas veces seguidas |
| El grupo de logs no se crea o da `CHANNEL_INVALID` | KitDev crea uno nuevo si el guardado ya no existe. Si persiste, mira el aviso de la consola o usa tu propio grupo en `LOG_CHAT_ID` |
| `Modo dev desactivado` | Pon `DEV_MODE=true` en el `.env` y reinicia con `.restart` |
| `Falta la clave del modo dev` | Define `DEV_KEY` en el `.env` y reinicia |
| `Demasiados intentos` | Espera 5 minutos antes de volver a probar la clave |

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
