# Emojis premium

[← Volver al README](../README.md) · [Todas las guías](README.md)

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

Por ejemplo, para activar el emoji premium de `alive`:

```python
"alive": ("⚡", "ID_NUMERICO_DEL_EMOJI"),
```

Reinicia con `.restart` para que el cambio se aplique.

Al arrancar, la consola indica `Emojis premium: activados` o `desactivados (la cuenta no tiene Premium)`.

## Usarlos en un plugin

Importa `e` y pide el emoji por su nombre. Los mensajes con emojis se escriben en HTML:

```python
# kitdev/plugins/ejemplo.py

from kitdev.core.decorators import cmd
from kitdev.core.emoji import e


@cmd("estado", "Muestra un mensaje con emoji")
async def estado(client, message):
    await message.edit_text(f"{e('alive')} <b>Todo en orden</b>")
```

Por ahora los usa `.alive`. Para añadir uno nuevo, agrega una línea al diccionario `EMOJIS` con su nombre, y úsalo con `e("nombre")`.

Más sobre cómo crear comandos en [Plugins y estructura](plugins.md).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
