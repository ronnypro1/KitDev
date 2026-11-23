# Base de datos (SQLite y MongoDB)

[← Volver al README](../README.md) · [Todas las guías](README.md)

KitDev guarda sus datos (usuarios del bot, advertencias, gban, PM Permit, contactos, snips, sudo, AFK y tus ajustes) en una base de datos. Por defecto usa **SQLite**, sin configurar nada, en la carpeta `data/`. Si lo prefieres, puedes usar **MongoDB**, local o en la nube (Atlas), con una sola variable en el `.env`.

> [!NOTE]
> Está probado con un MongoDB simulado en memoria y con SQLite. Todavía no se ha probado contra un Atlas real.

## Cuál usar

| | SQLite (por defecto) | MongoDB |
| --- | --- | --- |
| Configuración | Ninguna | `DATABASE_URL` en el `.env` |
| Dónde están los datos | En `data/`, en tu equipo | En el servidor de MongoDB |
| Si el servidor se reinicia o se borra | Se conservan solo si `data/` se conserva | Se conservan siempre |
| Ideal para | VPS, Termux o tu PC | Heroku y similares (disco efímero), o cuando quieres los datos fuera del servidor |
| Copias de seguridad | [`.backup` y copias automáticas](backup.md) | Las de Atlas o `mongodump` |

## Activar MongoDB

1. El cliente de MongoDB (`pymongo`) ya viene en `requirements.txt`. Si instalaste KitDev a mano sin ese archivo, instálalo en el entorno de KitDev:

```bash
pip install pymongo
```

2. Pon la URI en el `.env`. Con Atlas se parece a la primera línea; con un MongoDB local, a la segunda:

```bash
DATABASE_URL=mongodb+srv://usuario:clave@cluster0.xxxxx.mongodb.net/kitdev
DATABASE_URL=mongodb://localhost:27017/kitdev
```

3. Si ya usabas KitDev, [pasa tus datos](#migrar-tus-datos) antes de arrancar.
4. Arranca KitDev como siempre.

El nombre de la base es el que va al final de la URI. Si no hay ninguno, se llama `kitdev`; también puedes ponerlo con `DATABASE_NAME`. `MONGO_URI` funciona igual que `DATABASE_URL`. Para volver a SQLite, quita la variable: tus archivos de `data/` no se borran nunca.

## Atlas (plan gratis)

[MongoDB Atlas](https://www.mongodb.com/atlas) tiene un plan gratis (M0) con 512 MB y hasta 100 operaciones por segundo. KitDev usa mucho menos.

1. Crea una cuenta y un cluster **M0**.
2. En **Database Access**, crea un usuario con su clave.
3. En **Network Access**, permite la IP de tu servidor. Si cambia (como en Heroku o Termux), permite `0.0.0.0/0`.
4. En **Connect → Drivers**, copia la URI y cambia `<password>` por tu clave. Si la clave tiene caracteres como `@`, `/` o `:`, escríbelos codificados (`%40`, `%2F`, `%3A`).
5. Añade el nombre de la base al final de la URI (`.../kitdev?...`).

## Migrar tus datos

Con tu SQLite actual y la URI en el `.env`, ejecuta desde la carpeta de KitDev:

```bash
python -m kitdev.migrate --dry-run
python -m kitdev.migrate
python -m kitdev.migrate --to "mongodb+srv://usuario:clave@cluster0.xxxxx.mongodb.net/kitdev" --force
```

- La primera línea solo cuenta lo que se pasaría, sin escribir nada.
- La segunda pasa todas las tablas y tus ajustes (`state.json`) y comprueba al final que no falte ninguna fila.
- Si MongoDB ya tiene datos, se detiene para no pisarlos con otros más viejos. Con `--force` los mezcla (se puede repetir sin duplicar nada).
- `--to` indica la URI en vez de leerla del `.env`; `--db` y `--state` cambian los archivos de origen.
- No modifica ni borra tu `data/`.

Si arrancas con MongoDB sin migrar y tienes ajustes en `data/state.json`, KitDev empieza sin ellos y te avisa en los logs: migra y reinicia.

## Qué cambia con MongoDB

- **Ajustes:** también pasan a MongoDB. Se leen de memoria y se guardan en segundo plano; al cerrar KitDev se guarda lo pendiente.
- **Copias:** `.backup`, `.restore` y las [copias automáticas](backup.md#copias-automáticas) no se usan, porque tus datos no están en `data/`. El panel **💾 Copias** lo explica. Usa las copias de Atlas o `mongodump`. Los archivos de `data/` (addons y media) siguen siendo locales.
- **Heroku:** ya no pierdes datos al reiniciar, sin depender de las copias. Mira la guía de [Heroku](heroku.md).
- **Velocidad:** cada consulta viaja por la red (unos 50 a 150 ms con Atlas). Lo que se usa en cada mensaje (sudo, gban y AFK) está en memoria, así que no se nota.
- **Al arrancar:** si no puede conectar con MongoDB, KitDev se detiene con un mensaje claro en vez de empezar con los datos vacíos.

## Si algo falla

| Qué pasa | Qué hacer |
| --- | --- |
| `No pude conectar con MongoDB` | Revisa la URI, tu conexión y que tu IP esté permitida en **Network Access** |
| `falta pymongo` | Ejecuta `pip install pymongo` en el entorno de KitDev |
| `bad auth` o `Authentication failed` | Revisa el usuario y la clave; si tiene caracteres especiales, codifícalos |
| `DATABASE_URL debe empezar por mongodb://` | La URI está mal escrita; copia la de Atlas entera |
| Tus ajustes o datos aparecen vacíos | No migraste: ejecuta `python -m kitdev.migrate` y reinicia |
| Quieres volver a SQLite | Quita `DATABASE_URL` del `.env`; tus archivos de `data/` siguen ahí |

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
