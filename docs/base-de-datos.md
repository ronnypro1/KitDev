# Base de datos (SQLite, MongoDB y PostgreSQL)

[← Volver al README](../README.md) · [Todas las guías](README.md)

KitDev guarda sus datos (usuarios del bot, advertencias, gban, PM Permit, contactos, snips, sudo, AFK y tus ajustes) en una base de datos. Por defecto usa **SQLite**, sin configurar nada, en la carpeta `data/`. Si lo prefieres, puedes usar **MongoDB** (local o Atlas) o **PostgreSQL** (local, Supabase, Neon...), con una sola variable en el `.env`.

> [!NOTE]
> Está probado con SQLite, con un MongoDB simulado en memoria y con un PostgreSQL real (local, con SSL y detrás de un pgbouncer en modo transacción). También se ha probado desde Termux con un Atlas, un Supabase y un Neon reales (planes gratis).

## Cuál usar

| | SQLite (por defecto) | MongoDB | PostgreSQL |
| --- | --- | --- | --- |
| Configuración | Ninguna | `DATABASE_URL` en el `.env` | `DATABASE_URL` en el `.env` |
| Dónde están los datos | En `data/`, en tu equipo | En el servidor de MongoDB | En el servidor de PostgreSQL |
| Si el servidor se reinicia o se borra | Se conservan solo si `data/` se conserva | Se conservan siempre | Se conservan siempre |
| Ideal para | VPS, Termux o tu PC | Heroku y similares (disco efímero), o cuando quieres los datos fuera del servidor | Lo mismo, si prefieres Supabase o Neon, o ya tienes un PostgreSQL |
| Copias de seguridad | [`.backup` y copias automáticas](backup.md) | [`.backup`](backup.md#con-mongodb-o-postgresql), las de Atlas o `mongodump` | [`.backup`](backup.md#con-mongodb-o-postgresql), las de tu proveedor o `pg_dump` |

## Activar MongoDB

1. El cliente de MongoDB (`pymongo`) ya viene en `requirements.txt`. Si instalaste KitDev a mano sin ese archivo, instálalo en el entorno de KitDev:

```bash
python tools/install_dependencies.py
```

2. Pon la URI en el `.env`. Con Atlas se parece a la primera línea; con un MongoDB local, a la segunda:

```bash
DATABASE_URL=mongodb+srv://usuario:clave@cluster0.xxxxx.mongodb.net/kitdev
DATABASE_URL=mongodb://localhost:27017/kitdev
# En un servidor remoto, usa TLS con un certificado válido.
# DATABASE_URL=mongodb://usuario:clave@db.example.org:27017/kitdev?tls=true
```

En MongoDB remoto, KitDev solicita TLS por defecto si la URI no lo especifica. En localhost conserva la conexión local habitual. Si eliges explícitamente una configuración antigua sin TLS o sin validar certificados, se muestra una advertencia; no la uses en Internet. Para certificados privados, configura la CA correspondiente en la URI.

3. Si ya usabas KitDev, [pasa tus datos](#migrar-tus-datos) antes de arrancar.
4. Arranca KitDev como siempre.

El nombre de la base es el que va al final de la URI. Si no hay ninguno, se llama `kitdev`; también puedes ponerlo con `DATABASE_NAME`. `MONGO_URI` funciona igual que `DATABASE_URL`. Para volver a SQLite, quita la variable: tus archivos de `data/` no se borran nunca.

## Atlas (plan gratis)

[MongoDB Atlas](https://www.mongodb.com/atlas) tiene un plan gratis (M0) con 512 MB y hasta 100 operaciones por segundo. KitDev usa mucho menos.

1. Crea una cuenta y un cluster **M0**.
2. En **Database Access**, crea un usuario con su clave y el rol **readWrite** limitado a la base de KitDev: con un rol de solo lectura KitDev no podría guardar nada. Evita permisos de administrador o de escritura en otras bases.
3. En **Network Access** (**IP Access List**), pulsa **Add IP Address**, escribe la IP de salida pública de tu servidor en **Access List Entry** (por ejemplo, `192.0.2.10/32`, una dirección reservada para documentación; sustitúyela por la tuya) y pulsa **Confirm**. Si tu IP cambia, actualiza la lista con la IP de salida autorizada o usa una salida estable. No abras la base a todas las IP. Tras **Confirm**, espera a que la entrada pase a **Active**: Atlas tarda un momento en aplicarla.
4. En tu cluster pulsa **Connect** y elige conectar con una librería cliente (la pantalla se titula **Connecting with MongoDB Client Library**). Deja **Language: Python** (C), copia la URI con el botón de copiar (D) y reemplaza `<db_username>` y `<db_password>` (E) por tu usuario y tu clave, **quitando también los `<` y `>`**. Si la clave tiene caracteres como `@`, `/` o `:`, escríbelos codificados (`%40`, `%2F`, `%3A`).
5. Añade el nombre de la base al final de la URI (`.../kitdev?...`); si no pones ninguno, KitDev usa `kitdev`. No hace falta crear la base ni las colecciones en Atlas: KitDev las crea solo.

En Termux (Android) la URI `mongodb+srv://` también funciona: el sistema no tiene `/etc/resolv.conf`, que es lo que usa Python para resolverla, así que KitDev usa el DNS de Termux o, si no lo hay, los públicos `1.1.1.1` y `8.8.8.8`.

Así se ve el panel de conexión de Atlas; sus campos pueden cambiar con el tiempo. Busca la cadena de conexión de tu cluster en **Connect**.

<p align="center">
  <img src="../assets/atlas-conexion.png" alt="Atlas, Connect: Language Python (C), botón de copiar (D) y marcadores db_username y db_password (E)" width="560">
</p>

## Activar PostgreSQL

1. El cliente de PostgreSQL (`pg8000`) ya viene en `requirements.txt`. Está escrito en Python puro, así que también se instala en Termux. Si instalaste KitDev a mano sin ese archivo, instálalo en el entorno de KitDev:

```bash
python tools/install_dependencies.py
```

2. Pon la URI en el `.env`. Sirven `postgresql://` y `postgres://`:

```bash
DATABASE_URL=postgresql://usuario:clave@host:5432/nombre_de_la_base?sslmode=verify-full
DATABASE_URL=postgresql://usuario:clave@localhost:5432/kitdev
```

3. Si ya usabas KitDev, [pasa tus datos](#migrar-tus-datos) antes de arrancar.
4. Arranca KitDev como siempre. Crea las tablas él solo: no hace falta ejecutar nada de SQL. Con un PostgreSQL local, crea antes la base vacía (por ejemplo, `createdb kitdev`).

Detalles de la URI:

- La base es la que va al final de la URI; en PostgreSQL no se usa `DATABASE_NAME`.
- Si la clave tiene caracteres como `@`, `/`, `:`, `#` o `?`, escríbelos codificados (`%40`, `%2F`, `%3A`, `%23`, `%3F`).
- `?sslmode=` admite `disable`, `allow`, `prefer`, `require`, `verify-ca` y `verify-full`. Por defecto, las conexiones remotas verifican el certificado y el nombre del servidor (`verify-full`); localhost conserva `prefer`. Si necesitas una CA privada, indica `sslrootcert=ruta`. Los modos explícitos menos estrictos generan una advertencia en conexiones remotas. Supabase y Neon ofrecen TLS; los parámetros que KitDev no usa (como `channel_binding`) se ignoran.
- KitDev usa una sola conexión. Si el servidor la cierra por inactividad, se reconecta sola y repite la operación.
- No usa sentencias preparadas con nombre, así que debería servir también a través de un pooler en modo transacción (probado con pgbouncer y con el de Neon; no con el Transaction pooler de Supabase).
- KitDev activa la seguridad por filas (RLS) en sus tablas sin crear políticas públicas. Si hay políticas preexistentes o no logra activar RLS, avisa para que el propietario revise los permisos; no elimina políticas ajenas. En Supabase evita que su API REST las exponga con la clave `anon`; tu conexión de KitDev, que es la dueña de las tablas, sigue leyéndolas y escribiéndolas con normalidad. Si lees esas tablas con otro rol, tendrá que poder saltarse la RLS.

## Supabase y Neon (planes gratis)

**Supabase** ([supabase.com](https://supabase.com)):

1. Crea una cuenta y un proyecto; guarda la clave de la base de datos que eliges al crearlo.
2. Arriba, pulsa **Connect**. En la pestaña **Direct Connection string** (A), en **Connection Method** elige **Session pooler** (B) y en **Type**, **URI** (C). La conexión directa (`db.<proyecto>.supabase.co`) usa IPv6 en el plan gratis; si tu servidor o tu Termux solo tienen IPv4, el Session pooler sí funciona. El **Transaction pooler** (puerto 6543) debería servir también.
3. Copia la URI y reemplaza `[YOUR-DATABASE-PASSWORD]` (D) por tu clave, **quitando también los corchetes**: si tu clave es `abc123`, queda `postgres.<proyecto>:abc123@...`, no `:[abc123]@...`. Si la clave tiene símbolos, codifícalos. Con los pooler, el usuario tiene la forma `postgres.<proyecto>`.
4. El plan gratis da 500 MB de base de datos por proyecto. Los proyectos gratis se pausan tras una semana de inactividad y hay que reactivarlos a mano desde el panel.

Así se ve el panel de Supabase; las letras A a D marcan lo que se explica en los pasos 2 y 3. Puede cambiar con el tiempo: si un nombre ya no coincide, busca la cadena de conexión del **Session pooler** en **Connect**.

<p align="center">
  <img src="../assets/supabase-metodo.png" alt="Supabase, Connect: pestaña Direct Connection string (A), Session pooler (B) y Type URI (C)" width="560">
</p>

<p align="center">
  <img src="../assets/supabase-uri.png" alt="Supabase: cadena de conexión del Session pooler con [YOUR-DATABASE-PASSWORD] (D)" width="560">
</p>

**Neon** ([neon.com](https://neon.com)):

1. Crea una cuenta y un proyecto.
2. Pulsa **Connect**. Elige la base de datos y el rol (A). El interruptor **Connection pooling** (B) es opcional: sirven las dos cadenas (la de pooler lleva `-pooler` en el host). Pulsa **Show password** (C) para ver la clave y copia la cadena (D), por ejemplo con **Copy snippet** (E); al pegarla, comprueba que lleva tu clave y no asteriscos. Sustituye los parámetros TLS de la cadena por `?sslmode=verify-full` para verificar el certificado y el nombre del servidor. KitDev no aplica `channel_binding`; no confíes en ese parámetro como protección adicional.
3. El plan gratis da 1 GB por proyecto. El servidor se suspende tras 5 minutos sin actividad y se reanuda en la siguiente consulta; KitDev se reconecta solo.

Así se ve el panel de Neon; las letras A a E marcan lo que explica el paso 2. Puede cambiar con el tiempo: si un nombre ya no coincide, busca la cadena de conexión de Postgres en **Connect**.

<p align="center">
  <img src="../assets/neon-conexion.png" alt="Neon, Connect: base de datos y rol (A), Connection pooling (B), Show password (C), cadena de conexión (D) y Copy snippet (E)" width="560">
</p>

## Migrar tus datos

Con tu SQLite actual y la URI en el `.env`, ejecuta desde la carpeta de KitDev:

```bash
python -m kitdev.migrate --dry-run
python -m kitdev.migrate
python -m kitdev.migrate --to prompt --force
python -m kitdev.migrate --from env --to sqlite
python -m kitdev.migrate --from prompt --to prompt
```

- La primera línea solo cuenta lo que se pasaría, sin escribir nada.
- La segunda pasa todas las tablas y tus ajustes (`state.json`) y comprueba al final, fila por fila, que el destino quedó igual que el origen. Sirve igual para MongoDB y para PostgreSQL, según la URI.
- Funciona **en cualquier dirección** entre SQLite, MongoDB y PostgreSQL: `--from` indica el origen y `--to` el destino. Cada uno puede ser `prompt` (URI introducida sin mostrarla ni dejarla en el historial), una URI, un archivo SQLite (`.sqlite3`, `.sqlite` o `.db`) o la palabra `sqlite` (`data/kitdev.sqlite3`). En `--from`, `env` significa el `DATABASE_URL` de tu `.env`, para no escribir la clave en la terminal. Sin `--from` se lee tu SQLite de `data/`; sin `--to` se escribe en el `DATABASE_URL`. Las dos últimas líneas pasan la base del `.env` a SQLite y de MongoDB a PostgreSQL.
- Si la base ya tiene datos, se detiene para no pisarlos con otros más viejos. Con `--force` los mezcla (se puede repetir sin duplicar nada).
- `--to` indica el destino en vez de leerlo del `.env`; `--db` y `--state` cambian los archivos SQLite de origen.
- No modifica ni borra el origen. Si el destino es SQLite, para KitDev antes de migrar: sus ajustes en memoria pisarían `data/state.json`. Después, quita `DATABASE_URL` del `.env` y reinicia.

Si arrancas con una base remota sin migrar y tienes ajustes en `data/state.json`, KitDev empieza sin ellos y te avisa en los logs: migra y reinicia.

## Migrar desde Telegram

Con KitDev ya funcionando no necesitas la consola: el comando `.migrate` pasa la base **que usas ahora** a otra.

- Úsalo así: `.migrate sqlite`, `.migrate mongodb+srv://…` o `.migrate postgresql://…`, con la URI completa del destino.
- Escríbelo en **Mensajes guardados**: la URI lleva tu clave. Si lo escribes en otro chat, KitDev borra tu mensaje y te avisa; si alguien pudo verlo, cambia la clave de esa base.
- Antes de escribir nada, el asistente te pide confirmar con botones y te dice a qué base vas, cuántas filas pasan y qué cambiará. Con `-y` no pregunta.
- Copia las tablas y tus ajustes, comprueba el resultado fila por fila y, solo si todo coincide, cambia `DATABASE_URL` en tu `.env` (queda vacío si vuelves a SQLite) y se reinicia. Tu base anterior no se modifica.
- Si el destino ya tiene datos, se detiene; con `-f` los mezcla.
- Si no hay un `.env` que se pueda editar (Heroku, Docker con variables), te dice el paso que falta: poner o quitar `DATABASE_URL` en las variables de tu servicio y reiniciar.
- También lo tienes con botones en el asistente: **Ajustes → 🗄 Base de datos** ofrece los destinos (SQLite, MongoDB, PostgreSQL). Para MongoDB y PostgreSQL te pide la URI por el chat del asistente y borra tu mensaje al instante; si el destino ya tiene datos, un botón **Mezclar** lo permite. La confirmación caduca a los 5 minutos.
- Solo lo puede usar el dueño: no se le puede dar a un sudo.

## Qué cambia con MongoDB o PostgreSQL

- **Ajustes:** también pasan a la base. Se leen de memoria y se guardan en segundo plano; al cerrar KitDev se guarda lo pendiente.
- **Copias:** `.backup` y `.restore` exportan e importan la base y tus ajustes en un archivo cifrado `.kitbak` (mira [Backup](backup.md#con-mongodb-o-postgresql)). Las [copias automáticas](backup.md#copias-automáticas) no se usan, porque la base remota ya conserva tus datos; el panel **💾 Copias** lo explica. También sirven las copias de tu proveedor, `mongodump` o `pg_dump`. Los archivos de `data/` (addons y media) siguen siendo locales y no van en el `.kitbak`.
- **Heroku:** ya no pierdes datos al reiniciar, sin depender de las copias. Mira la guía de [Heroku](heroku.md).
- **Velocidad:** cada consulta viaja por la red (unos 50 a 150 ms con un servicio en la nube). Lo que se usa en cada mensaje (sudo, gban y AFK) está en memoria, así que no se nota.
- **Al arrancar:** si no puede conectar con la base, KitDev se detiene con un mensaje claro en vez de empezar con los datos vacíos.

## Si algo falla

| Qué pasa | Qué hacer |
| --- | --- |
| `No pude conectar con MongoDB` | Revisa la URI, tu conexión y que tu IP esté permitida en **Network Access** |
| `No pude conectar con PostgreSQL` | Revisa la URI, tu conexión y el `sslmode`. Con Supabase desde una red IPv4, usa el **Session pooler** |
| `No replica set members found yet` | MongoDB no contestó. KitDev prueba la red y te dice la causa probable. Si dice que el puerto abre pero Atlas no contesta al saludo seguro (TLS), tu IP no está permitida: añádela en **Network Access** (si cambia, utiliza una IP de salida estable autorizada) y espera a que esté **Active**. Si dice que la red no llega al puerto 27017, prueba con otra red o con una VPN. Si el saludo TLS funciona, revisa si el cluster está pausado, la hora del equipo y el usuario y la clave |
| `cannot open /etc/resolv.conf` | Android y Termux no tienen ese archivo. Actualiza KitDev: ahora usa otro DNS para resolver `mongodb+srv://`. Si sigue fallando con un error de DNS, revisa que tu red permita consultas DNS |
| `falta pymongo` | Ejecuta `python tools/install_dependencies.py` en el entorno de KitDev |
| `falta pg8000` | Ejecuta `python tools/install_dependencies.py` en el entorno de KitDev |
| `bad auth` o `Authentication failed` (MongoDB) | Revisa el usuario y la clave; si tiene caracteres especiales, codifícalos |
| `password authentication failed` (PostgreSQL) | Revisa el usuario y la clave; si tiene caracteres especiales, codifícalos. En Supabase con pooler, el usuario es `postgres.<proyecto>` |
| `does not appear to be an IPv4 or IPv6 address` | Dejaste los corchetes `[ ]` alrededor de la clave en la URI: quítalos |
| `Can't create a connection to host db.<proyecto>.supabase.co` | La conexión directa de Supabase usa IPv6 y tu red no lo tiene: usa el **Session pooler** |
| `DATABASE_URL debe empezar por...` | La URI está mal escrita; copia la de tu proveedor entera |
| `DATABASE_URL no es válida` | El puerto o el `sslmode` de la URI no son correctos |
| Tus ajustes o datos aparecen vacíos | No migraste: ejecuta `python -m kitdev.migrate` y reinicia |
| TLS o certificado no válido | Revisa el nombre del servidor y la CA. En PostgreSQL usa `sslmode=verify-full` con `sslrootcert` si corresponde; en MongoDB usa TLS y una CA válida. No desactives la validación para resolverlo. |
| Quieres volver a SQLite | Quita `DATABASE_URL` del `.env`; tus archivos de `data/` siguen ahí. Para llevarte lo que guardaste en la base remota, ejecuta antes `python -m kitdev.migrate --from env --to sqlite --force` |

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
