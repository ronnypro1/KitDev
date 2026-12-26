# Sudo y fullsudo

[← Volver al README](../README.md) · [Todas las guías](README.md)

Dan a otras personas acceso a tu userbot y a tu [bot asistente](asistente.md) sin darles tu cuenta. Hay dos niveles:

| Nivel | Qué puede hacer |
| --- | --- |
| **sudo** | Solo los comandos que tú elijas, los mismos para todos o distintos para cada persona (por defecto, consultas y moderación de grupos) |
| **fullsudo** | Comandos operativos (addons incluidos) y ajustes permitidos del asistente. Es peligroso |

> ⚠️ Un comando de sudo **se ejecuta con tu cuenta**, así que lleva tus permisos de admin en cada grupo donde seas admin. Un fullsudo puede hacer casi todo lo que haces tú, incluido `.restart`, pero no acceder a copias, modo dev, instalación de código ni base de datos. Dáselo solo a quien confíes del todo.

## Comandos

Estos comandos los escribes tú, con tu prefijo (`.`). Un fullsudo **no** puede crear ni quitar sudos.

| Comando | Qué hace |
| --- | --- |
| `.addsudo [@usuario\|ID]` | Da **sudo** |
| `.fullsudo [@usuario\|ID]` | Da **fullsudo** |
| `.delsudo [@usuario\|ID]` | Quita el sudo o el fullsudo |
| `.listsudo` | Tabla con nombre (mención), ID, usuario y nivel. Tú, o un fullsudo con `!listsudo` |

Funcionan con un `@usuario`, con un ID o **respondiendo a un mensaje** de la persona. Si ya tiene un nivel, `.addsudo` y `.fullsudo` lo cambian (sube o baja) y te lo dicen. No se puede dar sudo a un bot ni a ti mismo. `.delsudo @usuario` también funciona con quien Telegram ya no resuelve, si estaba en la lista. La persona se guarda por su **ID**, no por su usuario, que puede cambiar.

`.listsudo` se envía como tabla con el asistente; sin asistente (o si Telegram rechaza la tabla) sale como lista de texto.

## Panel de sudo

Todo lo que hacen los comandos también se puede hacer desde el asistente: **`/start` → ⚙️ Ajustes → 🔑 Sudo**. Es un mensaje rico con una tabla compacta (nombre, ID, usuario y nivel) y botones de color: 🔑 azul para sudo, 👑 rojo para fullsudo y verde para añadir.

- **Tocar a una persona** abre su ficha, con **⬆️ Pasar a fullsudo**, **⬇️ Pasar a sudo** o **🗑 Quitar**.
- **🛠 Comandos de sudo** abre la lista **general**, la que usan todos los sudo que no tengan lista propia: toca un plugin y, dentro, un comando para **darlo** (✅ verde) o **quitarlo** (▫️).
- **Tocar a una persona → 🛠 Comandos de esta persona** abre su lista **propia**: al cambiar un comando, esa persona parte de la general de ese momento y deja de seguir sus cambios; **↩️ Usar la lista general** la devuelve. Si la quitas con `.delsudo`, su lista propia se borra. Los delicados (reinicio, baneo global, purga de usuario, quitar todas las aprobaciones y promoción completa) piden confirmación al darlos. **↩️ Restablecer** vuelve a la lista por defecto. Un fullsudo puede usar los comandos operativos. Los comandos exclusivos del dueño nunca se pueden dar.
- **➕ Sudo** y **➕ Fullsudo** te piden el `@usuario` o el ID de la persona, o que le **reenvíes un mensaje suyo** (si tiene oculto el reenvío, no sirve).
- **Dar fullsudo desde el panel siempre pide confirmación**, con botones verde (**Sí, dar fullsudo**) y rojo (**Cancelar**), tanto con ➕ Fullsudo como con ⬆️. El comando `.fullsudo` también pide confirmación; sin asistente no concede acceso.
- **Solo el dueño** ve el botón 🔑 Sudo y puede usar esta sección: un fullsudo entra a los ajustes operativos permitidos.
- Si Telegram no admite el mensaje rico, el panel sale con texto normal y los mismos botones de color.

Los comandos y el panel usan la misma lista, así que se pueden combinar.

## Qué puede usar un sudo

La persona escribe el comando con el **prefijo de sudo**, que es `!` por defecto (se cambia con `SUDO_PREFIX` en el `.env`), por ejemplo `!ban @usuario spam`. Así no se confunde con tus comandos, que siguen con `.`: si un sudo escribe `.ban`, no pasa nada. Lo escribe en un grupo o en tu privado; tu userbot lo ejecuta y **responde** a su mensaje (no puede editarlo).  Esta tabla es la **lista por defecto**: puedes cambiarla desde el panel (🛠 Comandos de sudo).

| Tipo | Comandos |
| --- | --- |
| Consulta | `ping`, `id`, `info`, `gifts`, `help`, `alive`, `gbans`, `warns`, `toimg`, `getsticker`, `stickerinfo`, `packinfo` |
| Moderación | `ban`, `unban`, `kick`, `mute`, `unmute`, `warn`, `unwarn`, `resetwarns`, `pin`, `unpin`, `del`, `title` |

Todo lo que no esté en la lista se le niega con un aviso (con la lista por defecto: `purge`, `purgeuser`, `promote`, `gban`, `install`, `restart`, `backup`, `restore`, `snip`, ajustes, PM Permit…), y **nunca** puede usar los comandos de un addon. Además:

- Un sudo normal **no puede actuar sobre otras personas con sudo** (por ejemplo banear a un fullsudo).
- Nadie puede banearte a ti: el comando se niega si el objetivo es tu cuenta.
- Si pide `!help`, recibe el resumen en texto, no el menú con botones (los botones son solo tuyos). Ese resumen y algunos avisos de los comandos muestran el prefijo `.`: es el tuyo, no el que debe escribir.
- Si el comando falla, el aviso de error se le envía a él como respuesta.

Las listas que elijas se guardan en los ajustes (`sudo_commands` y `sudo_user_commands`), así que entran en `.backup`, y la usan tanto tu userbot como el modo administrador del asistente. Solo se pueden dar comandos de los plugins incluidos. La lista por defecto está en `DEFAULT_ALLOWED` de `kitdev/core/sudo.py`. En el plugin `snips` hay además una opción `$nombre`: da permiso para enviar tus snips escribiendo `$nombre` (viene apagada).

## Con el asistente

Si activaste el [modo administrador del bot](administracion.md#modo-administrador-del-bot-asistente), un **sudo** puede usar con `/` los comandos de moderación de la lista (`/ban`, `/mute`, `/warn`, `/pin`, `/del`…) en los grupos donde el bot sea admin, **con los permisos del bot** y sin necesidad de ser admin él mismo. Los que no están en la lista (`/purge`, `/promote`…) se siguen regiendo por la opción **👥 Admins del grupo**.

Un **fullsudo** puede usar los comandos operativos del bot y entrar al asistente: `/start`, menú, ajustes, broadcast y todos sus botones, incluidas las confirmaciones permitidas y los botones de PM Permit y stickers. Las confirmaciones que tú ves como mensaje efímero, a un fullsudo se le muestran como mensaje normal del bot.

Lo que **no** se abre a fullsudo: gestión de addons, instalación/desinstalación, copias/restauración, modo dev y sus comandos de datos, migración, ajustes de privacidad y reenvío, administración del bot asistente, prefijo y autoborrado; además, el botón de actualización de versiones, el panel de sudo, el reenvío de mensajes del PM Bot y su respuesta (siguen siendo solo tuyos) y los mensajes secretos de otras personas.

## Cosas a tener en cuenta

- **PM Permit y AFK**: el comando de un sudo no pasa por ellos. Si quien tiene sudo te escribe al privado de otra forma, sí; acéptalo con `.approve` si no quieres que le salga el aviso.
- La lista se guarda en la tabla `sudo` de `data/kitdev.sqlite3`, así que **entra en `.backup`** y vuelve con `.restore`. Si restauras ese backup en otra cuenta, esos IDs seguirán teniendo acceso: revisa `.listsudo`.
- Si quitas a alguien, deja de tener acceso al instante, sin reiniciar.

---

[← Volver al README](../README.md) · [Todas las guías](README.md)

### Confirmaciones y auditoría

Las confirmaciones caducan, solo las puede usar quien inició la acción y no se pueden reutilizar. Si se revoca el permiso antes de confirmar, la acción se bloquea. Los sudos no pueden omitir las confirmaciones de baneo global, purga de usuario o retirada masiva de aprobaciones con `-y`. Los logs de consola registran ID, comando y resultado de autorización, sin argumentos ni credenciales. El modo dev y sus comandos de datos se utilizan exclusivamente en Mensajes guardados.
