# Plugins y estructura

[← Volver al README](../README.md) · [Todas las guías](README.md)

## Crear un plugin

**Trabaja en tu propia instalación de desarrollo o en tu fork.** Los plugins del núcleo forman parte del árbol versionado y firmado. No edites la instalación estable de producción: tus cambios locales no forman parte de una versión oficial y pueden impedir una actualización limpia. Si solo deseas agregar funciones a tu propia instalación, usa un [addon independiente](#addons-con-install), que vive fuera del código versionado.

Si deseas aportar al proyecto, crea una rama desde `dev` en tu fork, prueba tus cambios y abre un PR a la rama oficial `dev`. Sigue [CONTRIBUTING.md](../CONTRIBUTING.md). El mantenedor revisa y, si aprueba, integra y firma la versión oficial; no se requiere ninguna clave privada para desarrollar un plugin.

En tu **copia de desarrollo** revisada, crea un archivo en `kitdev/plugins/`, por ejemplo `kitdev/plugins/hola.py`:

```python
# kitdev/plugins/hola.py

from kitdev.core.decorators import cmd


@cmd("hola", "Saluda")
async def hola(client, message):
    await message.edit_text("Hola!")
```

Reinicia tu instancia de desarrollo con `.restart`. Usa un entorno y una cuenta de pruebas; no anules las verificaciones del instalador oficial para ejecutar código modificado. El plugin se carga solo y el comando aparece en el menú de `.help`, con la descripción que le pusiste.

**Convención:** pon un comentario con la ruta del archivo en la primera línea de cada archivo nuevo, como en el ejemplo (`# kitdev/plugins/hola.py`).

**Autoborrado.** Si el dueño activa el [autoborrado](asistente.md#autoborrado-de-las-respuestas), la respuesta de tu comando se borra sola cuando termina bien. Los comandos de los addons no se borran por omisión y los de los plugins del proyecto sí, salvo los que muestran información. Para cambiarlo en tu comando, usa `keep`: `@cmd("hola", "Saluda", keep=False)` la borra y `keep=True` la conserva.

## Traducir tu plugin

KitDev habla español e inglés, y el idioma lo elige el dueño en el [bot asistente](asistente.md#idioma). Los textos viven en `kitdev/locales/es.json` y `kitdev/locales/en.json`, y se usan con `t()`:

```python
# kitdev/plugins/hola.py

from kitdev.core.decorators import cmd
from kitdev.core.i18n import t


@cmd("hola", "Saluda")
async def hola(client, message):
    await message.edit_text(t("hola.saludo", name=message.from_user.first_name))
```

Agrega la misma clave en los dos archivos:

```json
"hola.saludo": "¡Hola, {name}!"
```

```json
"hola.saludo": "Hi, {name}!"
```

- `t("clave", dato=valor)` reemplaza `{dato}` por el valor. Las demás llaves del texto se dejan tal cual.
- Si la clave no está en el idioma elegido, usa el español; si tampoco está, muestra la clave. Pon siempre la clave en **los dos** archivos, con las mismas variables.
- Escapa con `html.escape` lo que escriban otras personas antes de pasarlo a `t()`.
- Los JSON no admiten comentarios: la primera clave, `_file`, lleva la ruta del archivo.
- La consola y el grupo de logs se quedan en español: no uses `t()` ahí.

**Descripciones en `.help`.** Para los plugins de `kitdev/plugins/` puedes traducir lo que muestra el menú `.help`:

```json
"cmd.hola": "Saluda a quien responde. Ejemplo: {prefix}hola",
"plugin.hola": "Plugin de ejemplo. Admite <code>HTML</code>."
```

`cmd.<comando>` reemplaza la descripción del comando y `plugin.<archivo>` agrega una explicación bajo el título del plugin. `{prefix}` se reemplaza por tu prefijo. Si no existen, se usa la descripción del `@cmd`. Los addons siempre usan la suya.

## Addons con .install

También se pueden instalar desde el canal oficial: mira [Addons](addons.md).

Un addon es un plugin que instalas sin tocar el código: respondes a un archivo `.py` con `.install`, lo revisas y, si lo confirmas, queda cargado sin reiniciar. Se guardan en `data/addons/` (no se suben a Git) y aparecen en `.help` → 🧩 Addons. Necesita el [modo dev](modo-dev.md) activo.

| Comando | Qué hace |
| --- | --- |
| `.install` | Respondiendo a un archivo `.py`, lo revisa y muestra el hash y el comando de confirmación |
| `.install confirm TOKEN` | Confirma el archivo exacto en el mismo chat durante cinco minutos; solo el propietario |
| `.uninstall nombre` | Quita un addon. Sin nombre, lista los instalados |

**Requisitos del archivo:** el nombre en minúsculas, números y `_` (hasta 32 caracteres), de menos de 200 KB, que no se llame como un plugin que ya existe y que sus comandos no repitan los de otro plugin.

**Revisión de seguridad.** Antes de instalar, KitDev analiza el código **sin ejecutarlo** y marca lo delicado con 🔴 (alto) o 🟡 (medio). Mira, entre otras cosas:

- Ejecutar texto como código (`eval`, `exec`) o comandos del sistema
- Leer variables de entorno o datos privados (`API_HASH`, `SESSION_STRING`, el `.env`)
- Borrar o escribir archivos, y cargar datos o código compilado (`pickle`, `marshal`, `ctypes`)
- Usar la API cruda de Telegram o exportar la sesión
- Importar módulos de red

Nunca instala a mano sin confirmación. Lee la revisión y, si confías en el autor y aceptas el riesgo, responde al mismo archivo con el comando `.install confirm TOKEN` mostrado. El token caduca tras cinco minutos y está vinculado al SHA-256; no sirve si cambia el archivo. Los nombres oficiales y las firmas oficiales están reservados al canal oficial. Si el addon falla al cargar, tampoco se instala.

> [!WARNING]
> Un addon corre con acceso a tu cuenta. La revisión es una ayuda, no una garantía: lee el código antes de instalar algo de otra persona.

## Ir más lejos

- **Emojis, también premium:** [Emojis premium](emojis-premium.md)
- **Guardar datos y proteger comandos con clave:** [Modo dev](modo-dev.md)
- **Ejemplos de plugins completos:** `kitdev/plugins/snips.py` (base de datos y traducción) y `kitdev/plugins/admin.py`

## Estructura del proyecto

```
KitDev/
├── assets/
│   ├── avatars/            # fotos del bot asistente y del menú .help
│   └── banner.png
├── data/                   # se crea solo (no se sube a Git)
│   ├── state.json          # token del bot, ajustes y valores de .setdb
│   ├── kitdev.sqlite3      # usuarios del bot, snips y advertencias
│   ├── addons/             # addons instalados con .install
│   └── media/              # media de bienvenida y de .alive
├── docs/                   # guías detalladas
├── kitdev/
│   ├── __init__.py
│   ├── __main__.py
│   ├── addons/             # addons oficiales (se suben al canal; no se cargan solos)
│   ├── config.py
│   ├── core/
│   │   ├── adminbot.py     # modo administrador del bot asistente
│   │   ├── antispam.py     # alfabetos bloqueados del PM Bot
│   │   ├── assistant.py    # bot asistente y BotFather
│   │   ├── banner.py       # logo y barra de progreso
│   │   ├── broadcast.py    # envío masivo del asistente
│   │   ├── checks.py       # revisión del .env y versiones
│   │   ├── client.py
│   │   ├── db.py           # base de datos de claves y valores
│   │   ├── decorators.py
│   │   ├── devmode.py      # clave, bloqueo y decorador dev_only
│   │   ├── emoji.py        # emojis normales y premium
│   │   ├── errors.py       # errores explicados y avisos al grupo de logs
│   │   ├── i18n.py         # textos en español e inglés
│   │   ├── inline.py       # menú .help con botones
│   │   ├── loader.py       # carga de plugins y addons
│   │   ├── logs.py
│   │   ├── scanner.py      # revisión de seguridad de los addons
│   │   ├── settings.py     # ajustes del asistente
│   │   ├── snips.py        # snips en SQLite
│   │   ├── state.py
│   │   ├── tz.py           # zona horaria
│   │   ├── users.py        # usuarios del bot en SQLite
│   │   ├── warns.py        # advertencias en SQLite
│   │   └── welcome.py      # asistente: /start, ajustes, PM Bot y broadcast
│   ├── locales/
│   │   ├── en.json         # textos en inglés
│   │   └── es.json         # textos en español
│   └── plugins/
│       ├── admin.py
│       ├── alive.py
│       ├── botfoto.py
│       ├── dev.py
│       ├── help.py
│       ├── id.py
│       ├── install.py
│       ├── ping.py
│       ├── restart.py
│       └── snips.py
├── gen_session.py
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
└── requirements.txt
```

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
