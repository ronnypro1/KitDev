# Modo dev

[← Volver al README](../README.md) · [Todas las guías](README.md)

Una zona protegida con clave para los comandos de administración. Está apagada por defecto.

Con el modo dev activo puedes usar la [base de datos](#base-de-datos) (`.setdb`, `.getdb`, `.deldb`, `.listdb`) e instalar o quitar addons con `.install` y `.uninstall` (ver [Plugins](plugins.md#addons-con-install)).

## Activarlo

En el `.env` pon `DEV_MODE=true` y una clave larga y única, que no uses en ningún otro sitio, y reinicia:

```
DEV_MODE=true
DEV_KEY=una_clave_larga_y_unica
```

Con `DEV_MODE=false`, o sin `DEV_KEY`, los comandos del modo dev responden con un aviso que indica qué falta.

## Desbloquearlo desde Telegram

| Comando | Qué hace |
| --- | --- |
| `.dev tuclave` | Activa el modo dev durante 10 minutos. El mensaje con la clave se borra solo |
| `.dev` | Muestra si está activo y cuánto falta para que se bloquee |
| `.dev off` | Lo bloquea al momento |

Se bloquea solo a los 10 minutos y al reiniciar. Tras 3 claves incorrectas seguidas se bloquea 5 minutos. Las activaciones, los bloqueos y los intentos fallidos quedan registrados en el grupo de logs.

La clave no puede ser `off`, porque `.dev off` es el comando para bloquear.

## Base de datos

Con el modo dev activo puedes guardar valores sin tocar archivos. No necesita MongoDB ni Redis: se guardan en `data/state.json`, en un apartado propio separado del token del bot.

| Comando | Qué hace |
| --- | --- |
| `.setdb clave valor` | Guarda un valor |
| `.getdb clave` | Muestra un valor |
| `.deldb clave` | Elimina una clave |
| `.listdb` | Lista las claves guardadas |

Las claves admiten letras, números y `_ . -` (hasta 64 caracteres). Los valores se guardan como texto, hasta 3500 caracteres.

## Usarlo desde un plugin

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

Aunque el mensaje con la clave se borra, puede verse un momento en las notificaciones de otros dispositivos. Usa una clave exclusiva para esto.

Si algo no funciona, mira la [solución de problemas](solucion-de-problemas.md).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
