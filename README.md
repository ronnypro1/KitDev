# KitDev

Userbot de Telegram modular y minimalista, hecho con [Kurigram](https://github.com/kurigram-org/kurigram).

Sin bot asistente, sin Redis y sin addons externos: solo un núcleo pequeño, un cargador automático de plugins y unos pocos comandos útiles.

> **Aviso:** un userbot controla tu cuenta personal de Telegram. Telegram puede limitar o banear cuentas que hagan spam o abusen de la API. Úsalo bajo tu propia responsabilidad.

## Características

- Un solo cliente con Kurigram y `SESSION_STRING`
- Carga automática de plugins desde `kitdev/plugins/`
- Prefijo de comandos configurable (por defecto `.`)
- Solo responde a tus propios mensajes
- Logs en consola y en un supergrupo privado de Telegram (se crea solo)
- Se ejecuta como paquete: `python3 -m kitdev`

## Requisitos

- Python **3.10 o superior** (probado en 3.14)
- Git
- Una cuenta de Telegram
- `API_ID` y `API_HASH` de tu cuenta (ver el paso 4)

## Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
```

### 2. Crear y activar el entorno virtual

Linux y macOS (bash/zsh):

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

### 3. Instalar las dependencias

```bash
pip install -r requirements.txt
```

### 4. Obtener tu API_ID y API_HASH

1. Entra a [my.telegram.org](https://my.telegram.org) e inicia sesión con tu número.
2. Abre **API development tools**.
3. Crea una aplicación (el nombre es libre).
4. Copia el `api_id` y el `api_hash`.

### 5. Generar tu sesión (`SESSION_STRING`)

Con el entorno virtual activo, ejecuta:

```bash
python3 gen_session.py
```

El script te pedirá, en orden:

1. `API_ID`
2. `API_HASH`
3. Tu número de teléfono con código de país (por ejemplo `+593...`)
4. El código que Telegram te envía a la app
5. Tu contraseña de verificación en dos pasos, solo si la tienes activada

Al terminar, la sesión llega a tus **Mensajes guardados** de Telegram, en un mensaje que dice `KitDev SESSION_STRING`. Cópiala desde ahí, sin los acentos graves (`` ` ``).

> La `SESSION_STRING` da acceso total a tu cuenta. No la compartas con nadie, no la subas a GitHub y no la pegues en capturas de pantalla.

### 6. Configurar el archivo `.env`

Copia la plantilla:

```bash
cp .env.example .env
```

Abre `.env` y rellénalo. Después del `=` va el valor, sin comillas ni espacios:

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

El archivo `.env` está en el `.gitignore`, así que no se sube al repositorio.

### 7. Ejecutar

```bash
python3 -m kitdev
```

La consola mostrará los plugins cargados y `KitDev v0.1.0 iniciado como ...`. Para detenerlo usa `Ctrl+C`.

En la primera ejecución, KitDev crea un supergrupo privado llamado **KitDev Logs** y guarda su ID en `data/state.json`. Ahí llegan los avisos de inicio y de parada. Si borras ese grupo y quieres que se cree otro, elimina `data/state.json`.

## Comandos

| Comando | Descripción |
| --- | --- |
| `.help` | Lista los comandos disponibles |
| `.ping` | Muestra la latencia |
| `.alive` | Muestra el estado, el uptime y las versiones |
| `.id` | Muestra el ID del chat y del usuario (responde a un mensaje para ver el ID de otra persona) |
| `.restart` | Reinicia el userbot |

Los comandos se escriben en cualquier chat con tu cuenta. El mensaje se edita con la respuesta.

## Estructura del proyecto

```
KitDev/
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

## Contribuir

1. Haz un fork o crea una rama: `git checkout -b mi-cambio`
2. Pon un comentario con la ruta del archivo en la primera línea de cada archivo nuevo (por ejemplo `# kitdev/plugins/hola.py`)
3. Haz commit y push de tu rama
4. Abre un Pull Request

## Licencia

Pendiente de definir.
