# Docker

[← Volver al README](../README.md) · [Todas las guías](README.md)

Con Docker, KitDev corre dentro de un contenedor que ya trae Python y todas sus dependencias. Funciona igual en cualquier VPS o PC, no necesitas instalar Python ni crear un entorno virtual, y se reinicia solo si se cae o si reinicias el servidor.

Si prefieres no usar Docker, sigue la [instalación](instalacion.md) normal y la guía de [segundo plano](segundo-plano.md).

## Requisitos

- Un VPS o una PC con Linux, Windows o macOS
- **Docker Engine** con **Docker Compose v2** (el comando `docker compose`). En Windows y macOS, **Docker Desktop**
- Git
- `API_ID` y `API_HASH` de [my.telegram.org](https://my.telegram.org)

> [!NOTE]
> Termux (Android) no puede ejecutar Docker. Allí usa la [instalación](instalacion.md) normal.

## 1. Instalar Docker

En Linux, el script oficial lo instala todo. Después, añade tu usuario al grupo `docker` y cierra y vuelve a abrir la sesión SSH para poder usarlo sin `sudo`:

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
```

Comprueba que funciona:

```bash
docker --version
docker compose version
```

En Windows y macOS instala [Docker Desktop](https://www.docker.com/products/docker-desktop/) y ábrelo antes de continuar. En Windows usa PowerShell.

## 2. Descargar KitDev

Crea la carpeta `data` tú mismo antes de arrancar: si la crea Docker, será de `root` y KitDev no podrá escribir en ella.

```bash
git clone https://github.com/ronnypro1/KitDev.git
cd KitDev
mkdir -p data
cp .env.example .env
```

## 3. Obtener la SESSION_STRING

La sesión se genera dentro del contenedor, con tu propio dispositivo. Te pedirá `API_ID`, `API_HASH`, tu número de teléfono y el código que te llega a Telegram. Al final envía la `SESSION_STRING` a tus **Mensajes guardados**.

```bash
docker compose build
docker compose run --rm kitdev python gen_session.py
```

> [!WARNING]
> Genera la sesión solo en tu propio dispositivo. No uses páginas web, bots ni servicios de terceros para hacerlo: verían tu código de inicio de sesión y tendrían acceso a tu cuenta. Usa una sesión distinta en cada instalación: con la misma sesión en dos lugares a la vez, Telegram la invalida.

## 4. Completar el .env

Abre el `.env` con `nano .env` y rellena estas variables. Después del `=` va el valor, sin comillas ni espacios:

```
API_ID=123456
API_HASH=tu_api_hash
SESSION_STRING=la_cadena_completa
PREFIX=.
```

El `.env` no se copia a la imagen: Docker Compose lo lee desde tu carpeta y se lo pasa al contenedor como variables de entorno. El resto de variables opcionales están en la guía de [instalación](instalacion.md).

## 5. Arrancar

```bash
docker compose up -d --build
docker compose logs -f
```

`-d` lo deja en segundo plano. Los logs muestran el logo, los plugins cargados y **KitDev activo**; con `Ctrl+C` sales de los logs sin detener KitDev. En el primer arranque crea el bot asistente y el grupo **KitDev Logs**, igual que en cualquier otra instalación.

## Comandos útiles

Ejecútalos dentro de la carpeta `KitDev`.

| Qué quieres hacer | Comando |
| --- | --- |
| Ver los logs en vivo | `docker compose logs -f` |
| Ver si está corriendo | `docker compose ps` |
| Reiniciarlo | `docker compose restart` (o `.restart` desde Telegram) |
| Detenerlo | `docker compose stop` |
| Detenerlo y borrar el contenedor | `docker compose down` (`data/` no se borra) |
| Aplicar cambios del `.env` | `docker compose up -d --force-recreate` |
| Abrir una consola dentro | `docker compose exec kitdev sh` |

## Datos y copia de seguridad

La carpeta `data/` de tu servidor se monta dentro del contenedor, así que tus datos sobreviven aunque borres o reconstruyas el contenedor. Ahí están `state.json` (con el **token de tu bot asistente**), la base `kitdev.sqlite3`, `addons/` y `media/`.

- `.backup` y `.restore` funcionan igual que siempre: mira [Backup y mudanza](backup.md).
- Para mudarte, copia `data/` y el `.env` al servidor nuevo y arranca con `docker compose up -d --build`.

> [!WARNING]
> No uses la misma `SESSION_STRING` en dos sitios a la vez. Antes de arrancar en el servidor nuevo, detén el viejo con `docker compose down`.

## Actualizar

```bash
cd KitDev
git pull
docker compose up -d --build
```

`data/` y `.env` no se tocan. El botón **Actualización disponible** de Telegram no aparece con Docker, porque el contenedor no incluye el repositorio de git: actualiza siempre con los comandos de arriba.

## Sin Docker Compose

Si solo tienes Docker, construye la imagen y arranca el contenedor a mano. En PowerShell cambia `$(pwd)` por `${PWD}`.

```bash
docker build -t kitdev .
docker run -d --name kitdev --init --restart unless-stopped --env-file .env -v "$(pwd)/data:/app/data" kitdev
```

## Problemas comunes

| Problema | Solución |
| --- | --- |
| `Permission denied` al escribir en `data/` | La carpeta es de otro usuario. Ejecuta `sudo chown -R 1000:1000 data` |
| Se detiene al arrancar con «Revisa tu archivo .env» | Falta o está mal alguna variable. Corrígela en el `.env` y ejecuta `docker compose up -d --force-recreate` |
| Cambié el `.env` y no pasa nada | Docker lee el `.env` al crear el contenedor: ejecuta `docker compose up -d --force-recreate` |
| `env file .env not found` | Falta el archivo. Créalo con `cp .env.example .env` |
| `docker: command not found` o `permission denied` en el socket | Instala Docker (paso 1) o cierra y vuelve a abrir la sesión tras `usermod` |
| Más errores | Mira [Solución de problemas](solucion-de-problemas.md) |

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
