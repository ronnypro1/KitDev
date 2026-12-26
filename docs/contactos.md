# Contactos guardados

[← Volver al README](../README.md) · [Todas las guías](README.md)

KitDev guarda en la base de datos a las personas que **te escriben al privado** o que **inician tu [bot asistente](asistente.md)**, con su identificador, nombre, usuario y contadores. La captura de datos ampliados está desactivada por defecto.

## Elegir el nivel de privacidad

Configura `CONTACTS_PROFILE` en tu `.env` y reinicia KitDev:

| Valor | Qué hace |
| --- | --- |
| `basic` (predeterminado) | Solo identidad básica y contadores de interacción. No pide perfiles completos. |
| `full` | Añade los campos de perfil indicados abajo (si Telegram los entrega); no guarda objetos de Telegram arbitrarios. |
| `off` | No registra ni actualiza contactos nuevos. No desactiva las otras funciones de moderación. |

Cambiar el nivel **no borra registros históricos ni copias**. Si antes guardabas información ampliada, seguirá en la base hasta que decidas eliminarla.

## Qué se guarda

La tabla `contacts` de `data/kitdev.sqlite3` tiene una fila por persona:

| Columna | Qué contiene |
| --- | --- |
| `user_id`, `first_name`, `last_name`, `username` | Identificador, nombre y usuario |
| `language_code`, `dc_id`, `is_premium`, `is_bot` | Idioma, centro de datos, si tiene Premium y si es bot |
| `phone_number` | Teléfono, solo si la persona lo deja ver |
| `bio`, `birthday` | Biografía y cumpleaños (`AAAA-MM-DD`, o `----MM-DD` sin año) |
| `data` | Campos de perfil autorizados según el nivel, en JSON. Los registros antiguos pueden conservar otros campos. |
| `first_seen`, `updated_at` | Cuándo la viste por primera vez y la última actualización (hora Unix) |
| `pm_count`, `pm_first`, `pm_last` | Mensajes privados que te escribió, y cuándo fue el primero y el último |
| `start_count`, `start_first`, `start_last` | Veces que inició el asistente, y cuándo fue la primera y la última |

- El idioma, centro de datos, Premium, teléfono, bio y cumpleaños solo se capturan de nuevo en modo `full`.
- Lo que la persona oculta con su privacidad (teléfono, última conexión, cumpleaños...) no llega, así que queda vacío.
- No se guarda el contenido de mensajes ni de historias, solo los datos del perfil.
- No se guardan bots ni cuentas oficiales de Telegram que te escriban.
- Al iniciar el asistente solo se guarda a quien el asistente atiende (no a quien tienes bloqueado en el [PM Bot](pm-bot.md)).

## Cuándo se actualiza

- Cada mensaje privado o cada inicio del asistente actualiza el nombre, el usuario y demás datos básicos, y suma al contador.
- Solo en modo `full`, el perfil ampliado (bio y cumpleaños) se pide en segundo plano, **como máximo una vez por semana** por persona. Si Telegram no lo entrega, se reintenta pasada una hora. Con el asistente puede no estar disponible: es algo que no pude comprobar en Telegram real.
- Los datos nuevos reemplazan a los anteriores; no se guarda historial de cambios.

## Consultarlos

Con la herramienta `sqlite3` desde la carpeta del proyecto:

```bash
sqlite3 data/kitdev.sqlite3 "SELECT user_id, first_name, username, pm_count, start_count FROM contacts ORDER BY updated_at DESC LIMIT 20;"
sqlite3 data/kitdev.sqlite3 "SELECT data FROM contacts WHERE user_id = 123456789;"
```

## Notas

- Entran en `.backup` porque viven en la misma base de datos que el resto, y no se suben a Git.
- Es información de terceros: cuida el acceso a `data/` y a los backups.

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
