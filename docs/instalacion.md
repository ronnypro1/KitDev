# Instalación

[← Volver al README](../README.md) · [Todas las guías](README.md)

## Requisitos

- Un VPS o una PC con Linux o Windows
- Python **3.11 o superior** (recomendado 3.12 o superior)
- Git 2.34 o superior y OpenSSH con `ssh-keygen` para comprobar firmas SSH
- Una cuenta de Telegram
- `API_ID` y `API_HASH` de tu cuenta (se obtienen en el paso 2)

## Despliegue paso a paso

> [!IMPORTANT]
> Para Linux y Termux utiliza el instalador oficial confiable con verificación de firmas. Los pasos manuales de desarrollo, Windows y otros métodos no aportan por sí solos esa protección; antes de ejecutar código verifica la versión desde un verificador confiable. Consulta [Firmas de versiones](firmas-versiones.md) y la migración inicial.

> [!NOTE]
> ¿Usas Linux? Hay un [instalador automático](#linux-instalador-automático) de un solo comando que hace todo esto por ti.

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

(En Windows usa `python --version`.) Debe mostrar Python 3.11 o superior.

### 2. Obtener tu API_ID y API_HASH

1. Entra a [my.telegram.org](https://my.telegram.org) e inicia sesión con tu número.
2. Abre **API development tools**.
3. Crea una aplicación (el nombre es libre).
4. Copia el `api_id` y el `api_hash`.

### 3. Descargar y verificar la versión oficial

Si estás en Linux o Termux, se recomienda el instalador oficial confiable. Para una instalación manual, descarga Git sin materializar el código:

```bash
git clone --no-checkout https://github.com/ronnypro1/KitDev.git
cd KitDev
git rev-parse origin/main
```

Copia el SHA completo mostrado. Obtén previamente, de forma independiente y confiable, el verificador `kitdev/core/release_signatures.py` con su clave pública oficial fijada (por ejemplo, de una copia de KitDev ya autenticada). **No ejecutes un verificador del candidato que estás intentando autenticar.** Si no dispones de una raíz de confianza, detente y consulta [Firmas de versiones](firmas-versiones.md#migración-y-límites).

Reemplaza la ruta y `SHA_COMPLETO` por los valores reales; desde el clon sin checkout ejecuta el verificador confiable:

```bash
python3 /ruta/a/copia-confiable/kitdev/core/release_signatures.py main SHA_COMPLETO --repo . --fetch
```

En Windows usa `python` en lugar de `python3` y la ruta correspondiente. Solo después de ver `Verified:` para ese SHA, materializa **ese mismo commit** en la rama local `main` (solo para el clon nuevo sin checkout):

```bash
git switch -C main SHA_COMPLETO
```

No continúes ante un error de firma ni sustituyas una etiqueta, y no actualices esta instalación manual con un `git pull` sin verificación. Para desarrollo en un fork independiente, usa el [flujo de contribución](../CONTRIBUTING.md) y un entorno aislado.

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
python tools/install_dependencies.py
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

¿Quieres generarla en otro dispositivo, por ejemplo tu celular, sin clonar el repositorio? Hay un comando por sistema (Linux, macOS, Windows y Termux) en [Obtener la SESSION_STRING](../README.md#obtener-la-session_string).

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
| `API_HASH` | Sí | Hash de my.telegram.org (32 caracteres); entrada oculta en ambos instaladores |
| `SESSION_STRING` | Sí | Sesión generada con `gen_session.py` |
| `PREFIX` | No | Prefijo de los comandos (por defecto `.`). Vale cualquier símbolo o emoji, de 1 a 3 caracteres y sin espacios, por ejemplo `🔥` o `𑂅`. También se cambia desde los ajustes del [asistente](asistente.md#prefijo-de-los-comandos), sin reiniciar, y eso manda sobre el `.env` |
| `SUDO_PREFIX` | No | Prefijo que usan las personas con [sudo](sudo.md) (por defecto `!`) |
| `DATABASE_URL` | No | Base de datos: vacía usa SQLite; `mongodb://...` o `mongodb+srv://...` usa MongoDB, local o Atlas; `postgresql://...` usa PostgreSQL, local, Supabase o Neon (mira [Base de datos](base-de-datos.md)) |
| `DATABASE_NAME` | No | Nombre de la base en MongoDB (por defecto, el de la URI o `kitdev`); en PostgreSQL va en la URI |
| `AUTO_RESTORE` | No | Con el disco vacío y `LOG_CHAT_ID` fijo, restaura la última [copia automática](backup.md#copias-automáticas) del grupo de logs (por defecto `true`; la opción Instalación nueva configura `false`) |
| `LOG_CHAT_ID` | No | ID de un grupo propio para los logs. Si lo dejas vacío, KitDev crea uno automáticamente |
| `BOT_TOKEN` | No | Token de un bot propio. Si lo dejas vacío, KitDev crea el [bot asistente](asistente.md) solo |
| `DEV_MODE` | No | `true` activa el [modo dev](modo-dev.md). Por defecto está apagado |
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

La consola muestra el logo de KitDev, una barra de progreso al cargar los plugins y `KitDev v0.1.1 iniciado como Nombre (@usuario, id ...)`. Para detenerlo usa `Ctrl+C`.

**En la primera ejecución** KitDev prepara todo solo, y tarda unos segundos más:

1. Crea el [bot asistente](asistente.md) con BotFather, le pone una foto y activa su modo inline.
2. Crea un supergrupo privado llamado **KitDev Logs** y añade al bot.
3. Cuando la consola muestra «KitDev activo», el bot envía ahí el mensaje «¡KitDev se ha desplegado!» (mira [Despliegue y actualizaciones](actualizaciones.md)). Al detenerlo envía `🛑 KitDev detenido`.

El ID del grupo, el token del bot y los valores que guardes con [`.setdb`](modo-dev.md) se guardan en `data/state.json`. Si borras el grupo de logs, KitDev crea uno nuevo en el siguiente arranque.

> [!CAUTION]
> `data/state.json` contiene el **token de tu bot asistente**. Está en el `.gitignore`: no lo subas ni lo compartas. En Linux se guarda con permisos solo para tu usuario. Tampoco lo borres entero, porque se perdería el token (se crearía otro bot) y los valores guardados con `.setdb`. Para cambiar solo el grupo de logs, usa `LOG_CHAT_ID` en el `.env`.

> [!NOTE]
> La carpeta `data/` guarda todo lo tuyo: `state.json`, la base `kitdev.sqlite3` (usuarios del bot, [snips](snips.md) y advertencias), `addons/` y `media/`. Está en el `.gitignore`. Si cambias de servidor, copia `data/` completa.

> [!NOTE]
> Telegram puede aplicar a los grupos nuevos la autoeliminación de mensajes que tengas configurada en tu cuenta. Si quieres conservar los logs, desactívala en los ajustes del grupo.

Si cierras la terminal, el userbot se detiene. Para dejarlo siempre encendido, mira [Segundo plano](segundo-plano.md).

## Linux: instalador automático

En Linux (Debian, Ubuntu, Mint, Fedora, Arch, openSUSE y derivadas; también en WSL) un solo comando lo hace todo, con un menú de números:

```bash
curl -fsSLo install-linux https://darkangelbots.dev/kitdev/install-linux.sh && bash install-linux
```

El instalador te guía paso a paso, con la misma barra de progreso de la consola de KitDev:

1. Detecta tu distribución (`apt`, `dnf`, `pacman` o `zypper`) y, **solo si faltan**, instala Python 3.11 o superior, `venv` y Git con `sudo`. Después te ofrece instalar solo los paquetes opcionales que falten (compilador, `ffmpeg`, `tmux` o `nano`).
2. Descarga KitDev en `~/KitDev`, crea el entorno virtual e instala las dependencias (si `pip` falla, prueba solo lo mínimo).
3. Te pide el `API_ID` y el `API_HASH` y **genera tu sesión** ahí mismo, sin que copies nada. Si ya tienes una, eliges **Omitir** (se queda la del `.env`) o **pegarla**.
4. Te pregunta el prefijo, si activas los addons, si quieres tu propio bot y grupo de logs y qué [base de datos](base-de-datos.md) usar (SQLite, MongoDB o PostgreSQL).
5. Crea el **comando corto `kitdev`** y te deja iniciar KitDev o dejarlo en segundo plano con `tmux`.

Desde ese momento ya no necesitas la dirección: basta con escribir `kitdev`.

```bash
kitdev          # abre el menú
kitdev start    # inicia KitDev en esta terminal
kitdev bg       # lo deja en segundo plano (tmux)
kitdev attach   # ve lo que hace en segundo plano (salir: Ctrl+B y luego D)
kitdev stop     # lo detiene
kitdev status   # dice si está instalado y corriendo
kitdev pm2      # menú de PM2 (Linux, opcional)
kitdev update   # actualiza KitDev
kitdev branch   # selecciona main o dev (detén primero KitDev)
kitdev session  # genera la sesión (SESSION_STRING)
kitdev config   # configura el .env paso a paso
kitdev env      # edita el .env con nano
kitdev quote    # instala la API de citas local
kitdev lang     # cambia el idioma del instalador
kitdev help     # la lista completa
```

- `sudo` solo se utiliza si faltan paquetes. Si la sesión permite `sudo -n true`, se intenta instalar sin pedir contraseña. Si requiere autenticación, el instalador pregunta si quieres introducirla (solo en una terminal interactiva). Puedes omitir paquetes opcionales sin permisos de administrador; si faltan imprescindibles, se muestra el comando de instalación manual y se detiene ese paso. No modifica SSH ni la política de SUDO.
- Si `~/.local/bin` no está en tu `PATH`, te pregunta si lo añade a tu `.bashrc` (o `.zshrc`) para que `kitdev` funcione.
- Si el repositorio es privado, el instalador te pide un token de GitHub de solo lectura al descargar y al actualizar. No se guarda en ningún archivo.
- El **idioma** (español, inglés o portugués) se pregunta la primera vez y se recuerda; `kitdev lang` lo cambia y `KITDEV_LANG=en kitdev` lo fija sin preguntar.
- `kitdev bg` usa `tmux`, que no sobrevive a un reinicio del servidor: para que arranque solo, mira [Segundo plano](segundo-plano.md). `kitdev quote` instala la [API de citas local](addons.md) como servicio de systemd.
- Probado en Ubuntu 24.04 y CachyOS (Arch). En Fedora y openSUSE los comandos de cada gestor se verificaron con simulación; si usas otra distribución, el instalador te dice qué instalar a mano.
- La opción 10 del menú o `kitdev branch dev` / `kitdev branch main` permite cambiar de rama. Detén primero KitDev, conserva una copia de tus datos y revisa cualquier cambio local. El instalador conserva `.env` y `data/` e instala las dependencias de destino.

## Termux (Android)

KitDev corre en Termux. Está probado en una tablet Android (aarch64, Python 3.14). Instala Termux desde [F-Droid](https://f-droid.org/packages/com.termux/) o desde [GitHub](https://github.com/termux/termux-app/releases): la versión de Google Play puede estar desactualizada.

### Instalador automático (recomendado)

Un solo comando lo hace todo, con un menú de números:

```bash
wget -O install-termux https://darkangelbots.dev/kitdev/install-termux.sh && bash install-termux
```

El instalador te guía paso a paso, con la misma barra de progreso de la consola de KitDev:

1. Instala los paquetes de Termux y descarga KitDev en `~/KitDev`.
2. Crea el entorno virtual e instala las dependencias obligatorias; si es necesario utiliza `python-cryptography` nativo de Termux y verifica Ed25519.
3. Te pide el `API_ID` y el `API_HASH` y **genera tu sesión** ahí mismo, sin que copies nada. Si ya tienes una, eliges **Omitir** (se queda la del `.env`) o **pegarla**.
4. Te pregunta el prefijo, si activas los addons, si quieres tu propio bot y grupo de logs y qué [base de datos](base-de-datos.md) usar (SQLite, MongoDB o PostgreSQL con una URI; instala `pymongo` o `pg8000` y pasa tus datos si hace falta).
5. Te deja iniciar KitDev o dejarlo en segundo plano con `tmux` y `termux-wake-lock`.

Cuando termina, `kitdev` (o `bash ~/KitDev/install-termux.sh`) vuelve a abrir el menú: ahí puedes **generar la sesión**, **configurar el `.env`**, **actualizar** KitDev, iniciarlo, editar el `.env` con `nano` o **instalar la API de citas local** del addon `quote` (opción 8). Con KitDev detenido, la opción 9 permite cambiar entre `main` (estable) y `dev` (pruebas), conservando los datos y la configuración. Lo puedes ejecutar las veces que quieras: no borra nada y, si pulsas Enter, conserva lo que ya tengas en el `.env`.

**Comandos de Termux** (tras una actualización desde el instalador antiguo, ejecuta una vez `bash ~/KitDev/install-termux.sh launcher`; verifica la firma y crea el comando en `$PREFIX/bin` sin sobrescribir un comando ajeno):

| Comando | Acción |
| --- | --- |
| `kitdev` | Menú |
| `kitdev start` | Primer plano (Ctrl+C para detener) |
| `kitdev bg` | Segundo plano con tmux |
| `kitdev stop` | Detener la sesión tmux propia |
| `kitdev restart` | Reiniciar en tmux |
| `kitdev status` | Estado local y rama |
| `kitdev logs` | Abrir sesión tmux (Ctrl+B, D para salir sin detener) |
| `kitdev update` | Actualizar después de detener KitDev |
| `kitdev branch main` / `kitdev branch dev` | Cambiar rama con KitDev detenido |
| `kitdev backup-key` | Configurar la clave de backup |
| `kitdev backup-mode` | Elegir restauración o instalación nueva (KitDev detenido) |

La secuencia en segundo plano es `kitdev stop`, `kitdev update`, `kitdev bg`.
Si falla la actualización, no inicies hasta resolver el error. PM2 no forma parte de este instalador Android.

- Si el repositorio es privado, el instalador te pide un token de GitHub de solo lectura al descargar y al actualizar. No se guarda en ningún archivo.
- Lo primero que pregunta es el **idioma** del instalador: español, inglés o portugués (propone el de tu teléfono). Para fijarlo sin preguntar: `KITDEV_LANG=en bash install-termux` (`es`, `en` o `pt`).
- Para otra carpeta o rama: `KITDEV_DIR=~/mi-kitdev KITDEV_BRANCH=dev bash install-termux`.
- Es solo para Termux: en otros sistemas sigue los pasos de las secciones de arriba.

### A mano

Si prefieres hacerlo tú:

```bash
pkg update -y && pkg upgrade -y
pkg install -y python git clang make nano python-cryptography
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
python -m venv --system-site-packages venv
source venv/bin/activate
python tools/install_dependencies.py --termux
python gen_session.py
cp .env.example .env
nano .env
python -m kitdev
```

Así se ve en una tablet Android (aarch64, Python 3.14):

<p align="center">
  <img src="../assets/termux-preparar.png" alt="Termux: versión de Python y arquitectura" width="640">
</p>

<p align="center">
  <img src="../assets/termux-pip.png" alt="Termux: instalación de dependencias terminando bien" width="420">
</p>

```text
KitDev · inicio en Termux (ejemplo ilustrativo)
100% plugins cargados
✓ Conectado con Telegram
✓ Grupo de logs disponible
✓ Bot asistente en línea
```

Ejemplo ilustrativo: oculta siempre los usuarios, nombres de bots, IDs y credenciales al compartir capturas de tu instalación.

- **Ctrl en el teclado:** usa la tecla `CTRL` de la fila extra de Termux. En `nano`, `Ctrl+O` y `Enter` guardan, y `Ctrl+X` sale.
- **Primer arranque:** tarda unos segundos más, porque crea el grupo de logs y el bot asistente.
- **Una sesión por instalación:** si ya usas KitDev en un VPS, genera una sesión nueva para el celular. Con la misma sesión en dos lugares, Telegram la invalida.

**Si `pip install -r requirements.txt` falla.** Usa la opción 4 del instalador: conserva las dependencias obligatorias y solo omite los aceleradores opcionales si es necesario. Si falla `cryptography` por una biblioteca de OpenSSL ausente, actualiza todos los paquetes con `pkg upgrade` y vuelve a intentarlo. Nunca desactives la verificación de firmas; no se admiten actualizaciones parciales de Termux.

**Dejarlo encendido.** Android puede cerrar Termux para ahorrar batería. Para reducir el riesgo:

```bash
termux-wake-lock
pkg install -y tmux
tmux new -s kitdev
```

Ejecuta `python -m kitdev` dentro de `tmux` y sal con `Ctrl+B` y luego `D`. Además, desactiva la optimización de batería para Termux en los ajustes de Android. Para un uso continuo es mejor un VPS: mira [Segundo plano](segundo-plano.md).

## Actualizar

En Linux puedes elegir **tmux o PM2** desde la opción 6 del instalador. PM2 es opcional y está recomendado para VPS por su reinicio automático y arranque configurable. Si ya lo usas, revisa la [guía de segundo plano](segundo-plano.md) antes de migrar una entrada antigua.

Para instalaciones manuales (sin abrir el menú), detén tu proceso y ejecuta desde el clon confiable:

```bash
cd ~/KitDev
bash install-linux.sh update
```

Si usas PM2 gestionado por KitDev, usa `bash install-linux.sh pm2 stop` antes y `bash install-linux.sh pm2 start` después de una actualización correcta.

En Linux y Termux, detén KitDev y selecciona **Actualizar KitDev** en el instalador confiable, o utiliza el botón de actualización como propietario. Se verifica automáticamente la firma del commit exacto antes de aplicar el código, sin pedir una confirmación de firma ni una clave privada al usuario. Si falta la etiqueta de una versión ya instalada, KitDev intenta recuperarla sin modificar el código. Evita `git pull` directo en una instalación de producción. Luego reinicia según el método que uses. `.restart` también aplica los cambios que hagas en el `.env`.

Kurigram está fijado en una versión exacta (`2.2.28`). Si instalas otra, KitDev lo avisa al arrancar y te dice cómo volver a la versión probada.

Si algo falla, revisa la [solución de problemas](solucion-de-problemas.md).

---

Siguiente: [Segundo plano →](segundo-plano.md)

[← Volver al README](../README.md) · [Todas las guías](README.md)

## Migrar desde Python 3.10

KitDev requiere Python 3.11 o superior; usa preferiblemente Python 3.12. Los entornos
virtuales no se actualizan automáticamente. Antes de instalar una nueva versión:
detén KitDev, crea un backup cifrado y verifica que tienes el ejecutable Python
nuevo. Conserva la carpeta `venv` anterior renombrándola (por ejemplo,
`venv.previous-3.10`) y crea otra `venv` con el Python nuevo. No borres
`.env`, `data/` ni tu clave de respaldo. Instala las dependencias de la versión
firmada y prueba el inicio antes de eliminar el entorno anterior. No uses la
actualización inline desde Python 3.10; migra primero. En Ubuntu 22.04 instala
un Python compatible en paralelo, sin sustituir el Python del sistema. En Termux
actualiza todos los paquetes juntos y vuelve a ejecutar el instalador oficial.
