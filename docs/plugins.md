# Plugins y estructura

[← Volver al README](../README.md) · [Todas las guías](README.md)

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

**Convención:** pon un comentario con la ruta del archivo en la primera línea de cada archivo nuevo, como en el ejemplo (`# kitdev/plugins/hola.py`).

## Ir más lejos

- **Emojis, también premium:** [Emojis premium](emojis-premium.md)
- **Guardar datos y proteger comandos con clave:** [Modo dev](modo-dev.md)

## Estructura del proyecto

```
KitDev/
├── assets/
│   ├── avatars/            # fotos del bot asistente y del menú .help
│   └── banner.png
├── data/                   # se crea solo: estado, token y base de datos (no se sube a Git)
├── docs/                   # guías detalladas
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

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
