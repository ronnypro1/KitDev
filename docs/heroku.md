# Heroku

[← Volver al README](../README.md) · [Todas las guías](README.md)

Esta guía explica cómo correr KitDev en [Heroku](https://www.heroku.com) como un proceso `worker`. Si prefieres un servidor propio, mira [Docker](docker.md) o [segundo plano](segundo-plano.md).

> [!NOTE]
> Está escrita con la documentación oficial de Heroku (consultada en noviembre de 2026) y todavía no se ha probado en un despliegue real.

## Antes de empezar: costos y límites

Heroku ya no tiene plan gratis. KitDev no abre puertos, así que corre como `worker`. Estos son los planes que sirven, con los precios de la documentación de Heroku:

| Dyno | Precio | Para KitDev |
| --- | --- | --- |
| **Eco** | 5 USD al mes por 1000 horas, compartidas entre todos tus dynos Eco | Un `worker` Eco no se duerme y gasta unas 744 horas al mes, así que cabe en la bolsa de horas. Si lo agotas, todos tus dynos Eco se duermen hasta el mes siguiente |
| **Basic** | 7 USD al mes como máximo | No se duerme y no tiene límite de horas |

Los dos tienen 512 MB de RAM. No necesitas un plan mayor.

> [!WARNING]
> **El disco de Heroku es efímero.** Heroku reinicia cada dyno al menos una vez al día (entre 24 horas y 24 horas más 216 minutos), y también cada vez que despliegas código o cambias una variable, y en cada reinicio **borra todo lo que se escribió en el disco**.

KitDev guarda todo en la carpeta `data/`, así que en cada reinicio se borra: la base de datos `kitdev.sqlite3` (gban, advertencias, contactos, lista de [sudo](sudo.md), personas aceptadas del PM Permit y usuarios del bot para el broadcast), `state.json` (todos los ajustes: bienvenida, PM Permit, textos, foto del asistente...), tus snips y los addons descargados.

Para que no lo pierdas, KitDev trae [copias automáticas](backup.md#copias-automáticas): envía una copia de `data/` a tu grupo de logs cuando los datos cambian y otra al cerrarse, y **al arrancar con el disco vacío restaura la última**. Por eso `LOG_CHAT_ID` es obligatorio en Heroku. Lo que se conserva sin copias son tus variables de entorno (sesión, token del bot, grupo de logs, prefijos) y tu cuenta de Telegram.

Lo que **no** se recupera:

- Lo que cambió desde la última copia, si Heroku mata el dyno sin avisar (por ejemplo, por falta de memoria). Como mucho, el tiempo mínimo que tengas elegido en el panel (1 hora por defecto).
- La copia que se envía al cerrarse tiene unos 20 segundos para subirse, porque Heroku avisa con SIGTERM y cierra a los 30 segundos. Si tus datos pesan mucho (por ejemplo, mucha media), puede no llegar a tiempo.

Si prefieres no depender de las copias, usa una base de datos MongoDB o PostgreSQL (por ejemplo, Atlas, Supabase o Neon, gratis): con `DATABASE_URL` tus datos y ajustes viven fuera de Heroku y **no se pierden al reiniciar**. Mira [Base de datos](base-de-datos.md).

Con eso Heroku sirve también para un uso normal, con esas limitaciones. Si no puedes perder nada, un servidor donde `data/` se conserve, como un VPS con [Docker](docker.md), sigue siendo lo más seguro.

## Requisitos

- Una cuenta de Heroku con un método de pago
- `API_ID` y `API_HASH` de [my.telegram.org](https://my.telegram.org)
- Un equipo propio donde generar la sesión (Python 3.11 o superior)
- Un bot de [@BotFather](https://t.me/BotFather) y un grupo para los logs
- Para la opción de la terminal: Git y la [Heroku CLI](https://devcenter.heroku.com/articles/heroku-cli)

## 1. Preparar los datos

Como el disco se borra, KitDev no puede recordar estos datos entre reinicios: estas cinco variables son **obligatorias** en Heroku.

| Variable | Cómo conseguirla |
| --- | --- |
| `API_ID` y `API_HASH` | En [my.telegram.org](https://my.telegram.org), en tu app |
| `SESSION_STRING` | Ejecuta `python3 gen_session.py` **en tu propio equipo** (mira [Generar tu sesión](instalacion.md#6-generar-tu-sesión-session_string)). Cópiala entera |
| `BOT_TOKEN` | Crea un bot en @BotFather y copia su token (`123456789:ABC...`). Sin él, el [asistente](asistente.md) se crearía de nuevo en cada reinicio |
| `LOG_CHAT_ID` | Crea un grupo (o usa el que KitDev creó al arrancar en tu equipo), añade al bot asistente como administrador y escribe `.id` en él. Es el número que empieza por `-100`. Sin él, se crearía un grupo nuevo en cada reinicio y KitDev no encontraría tus copias |

> [!CAUTION]
> La `SESSION_STRING` da acceso total a tu cuenta. Pégala solo en las variables de tu app de Heroku, nunca en un archivo del repositorio.

`DATABASE_URL` (una URI de [MongoDB o PostgreSQL](base-de-datos.md)) es opcional pero muy recomendable: con ella no hace falta nada más para conservar tus datos. `PREFIX`, `SUDO_PREFIX`, `ADDONS` y `AUTO_RESTORE` son opcionales; sus valores por defecto están en [instalación](instalacion.md).

## 2. Desplegar con el botón

El repositorio trae un `app.json` con las variables, el `worker` y los buildpacks ya definidos.

[![Deploy](https://www.herokucdn.com/deploy/button.svg)](https://www.heroku.com/deploy?template=https://github.com/ronnypro1/KitDev)

1. Pulsa el botón e inicia sesión en Heroku.
2. Pon un nombre a tu app y rellena las variables del paso anterior.
3. Pulsa **Deploy app** y espera a que termine la construcción.
4. En la pestaña **Resources** comprueba que el `worker` está encendido.

El botón usa la rama por defecto del repositorio. Para otra rama, añade `/tree/nombre-de-la-rama` a la URL del repositorio dentro del enlace.

## 3. Desplegar con la terminal

Desde la carpeta de KitDev:

```bash
heroku login
heroku create mi-kitdev
heroku buildpacks:add https://github.com/jonathanong/heroku-buildpack-ffmpeg-latest.git
heroku buildpacks:add heroku/python
heroku config:set API_ID=123456 API_HASH=tu_api_hash SESSION_STRING=la_cadena_completa BOT_TOKEN=123456789:ABC LOG_CHAT_ID=-1001234567890
git push heroku main
heroku ps:scale worker=1
heroku logs --tail
```

- Heroku solo despliega la rama `main` o `master` del remoto. Si trabajas en otra, usa `git push heroku dev:main`.
- El `Procfile` declara solo un proceso `worker`. Heroku arranca el `web` por su cuenta, pero el `worker` hay que escalarlo a 1 (`heroku ps:scale worker=1`); el botón ya lo hace.
- El `.python-version` pide Python 3.12. El archivo `runtime.txt` está en desuso en Heroku.
- El buildpack de ffmpeg es de la comunidad, no de Heroku. ffmpeg solo se usa para los stickers de video y la animación del mensaje de despliegue; sin él, esa animación sale como GIF.
- Para pasar a Basic: `heroku ps:resize worker=basic`.

## 4. Qué cambia en Heroku

- **Actualizar:** el código de Heroku no es un clon de Git, así que no hay `git pull` ni botón «Actualización disponible». Se actualiza con `git push heroku main`. Cada despliegue reinicia el dyno: KitDev guarda una copia al cerrarse y restaura la última al volver a arrancar.
- **Copias de seguridad:** son automáticas (mira [copias automáticas](backup.md#copias-automáticas)). En **⚙️ Ajustes → 💾 Copias** del asistente cambias cada cuánto se envían o las apagas. Después de un reinicio, en los logs de Heroku verás «Datos restaurados desde la copia automática». La primera vez no hay copias: KitDev empieza de cero y envía la primera unos minutos después de arrancar.
- **`.restart`:** reinicia solo el proceso de KitDev, sin pasar por Heroku, y `data/` se conserva.
- **Mensajes de arranque:** en cada reinicio del dyno (cada día o más seguido) el asistente envía a tu grupo de logs «KitDev detenido» y, al volver, el mensaje de [despliegue](actualizaciones.md).
- **Cierre:** Heroku avisa al dyno con SIGTERM y KitDev lo atiende como un cierre normal.

## 5. Apagar o cambiar de plan

- `heroku ps:scale worker=0` apaga KitDev. Con Basic dejas de pagar ese dyno; con Eco la cuota de 5 USD se cobra igual aunque no lo uses.
- `heroku ps:scale worker=1` lo vuelve a encender: arranca con el disco vacío y restaura la última copia.
- Cambiar una variable (`heroku config:set`) también reinicia el dyno: se guarda una copia al cerrar y se restaura al volver.

## Si algo falla

Mira siempre los logs con `heroku logs --tail`. KitDev explica en ellos qué variable está mal.

| Qué pasa | Qué hacer |
| --- | --- |
| No hay ningún dyno encendido | Ejecuta `heroku ps:scale worker=1` |
| `SESSION_STRING: falta` o `parece incompleta` | Copia la sesión entera, sin espacios ni comillas |
| `BOT_TOKEN: formato inválido` | Debe verse como `123456789:ABC...` |
| El dyno se reinicia una y otra vez | Heroku espera cada vez más entre intentos (hasta unas 5 horas). Corrige el error de los logs y reinicia con `heroku restart` |
| Se crea un bot o un grupo nuevo en cada reinicio | Faltan `BOT_TOKEN` o `LOG_CHAT_ID` |
| Después de un reinicio los datos no vuelven | Comprueba que `LOG_CHAT_ID` esté fijado, que `AUTO_RESTORE` no sea `false` y que haya copias con `#kitdev_backup` en el grupo de logs. Si se restauraron, los logs lo dicen |

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
