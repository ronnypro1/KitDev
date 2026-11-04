# Addons

[← Volver al README](../README.md) · [Todas las guías](README.md)

Un addon es un plugin extra que se instala sin tocar el código. Los addons oficiales viven en `kitdev/addons/` (el dev los sube al canal desde ahí; esa carpeta no se carga sola). Se guardan en `data/addons/` (no se suben a Git) y aparecen en `.help` → 🧩 Addons.

## Dos formas de instalarlos

**1. Respondiendo a su archivo con `.install`**

Respondes a un archivo `.py` con `.install` y queda cargado, sin reiniciar. Necesita el [modo dev](modo-dev.md) activo. Más detalles en [Plugins](plugins.md#addons-con-install).

**2. Desde el canal oficial: [@addons_kitdevs](https://t.me/addons_kitdevs)**

Ahí se publican los addons oficiales como archivos `.py`. Para que tu userbot los instale y actualice solo, actívalo de una de estas formas:

```text
.setdb Addons true        (necesita el modo dev; manda sobre el .env)
```

o en el `.env`:

```env
ADDONS=true
```

- Se sincroniza poco después de arrancar y luego cada 6 horas. `.addons sync` lo hace ahora mismo.
- Cada archivo pasa por la misma **revisión de seguridad** que `.install`. Si encuentra avisos, no lo instala y te dice por qué; si confías, instálalo a mano con `.install force`.
- Se omiten los que usan el nombre de un plugin incluido, repiten comandos que ya existen, pesan demasiado o fallan al cargar. Si falla una actualización, se conserva la versión que ya funcionaba.
- Un addon que instalaste **a mano** con `.install` no se toca.
- Si quitas con `.uninstall` uno que vino del canal, **no vuelve solo**. Para traerlo de nuevo: `.addons install nombre`.
- Para actualizar un addon, el dev vuelve a subir el archivo con el mismo nombre (o edita el mensaje): en la siguiente sincronización se actualiza.
- Para apagarlo: `.setdb Addons false`. El canal se puede cambiar con `ADDONS_CHANNEL` en el `.env`.

> Lo que publica el canal corre con acceso a tu cuenta, igual que cualquier plugin. Confía solo en el canal oficial y mantén protegida la cuenta que lo administra (verificación en dos pasos).

## Comandos

| Comando | Qué hace |
| --- | --- |
| `.addons` | Muestra el canal, si la sincronización está activa y los addons instalados (🌐 = vienen del canal) |
| `.addons sync` | Busca addons nuevos o actualizados en el canal (modo dev) |
| `.addons install nombre` | Vuelve a instalar un addon del canal que quitaste (modo dev) |
| `.install` / `.uninstall nombre` | Instala (respondiendo a un `.py`) o quita un addon (modo dev) |

## Addons oficiales

### `typewriter`: `.type`

Escribe un texto como una máquina de escribir: edita tu mensaje y va añadiendo una letra cada 3 segundos, con un cursor `▒` que desaparece al terminar.

```text
.type hola
```

- Máximo 200 caracteres.
- La velocidad se cambia con `.setdb type_delay 0.5` (entre 0.5 y 10 segundos por letra; por debajo de 0.5 Telegram limita las ediciones).
- Si borras el mensaje mientras escribe, se detiene.

Su código está en [`kitdev/addons/typewriter.py`](../kitdev/addons/typewriter.py).

## Publicar un addon (para el dev)

1. Escribe el addon como un plugin normal (`@cmd(...)`, ver [Plugins](plugins.md)), con la ruta en la primera línea (`# kitdev/addons/nombre.py`).
2. El nombre del archivo es el del addon: minúsculas, números y `_` (máximo 32). Un addon por archivo.
3. Súbelo al canal como documento. Evita lo que la revisión marca (`eval`, `subprocess`, `os.system`…) o el addon se omitirá en los userbots.
4. Los textos van dentro del addon (no puede añadir claves a los JSON). El idioma actual se lee con `settings.get("lang")`.
