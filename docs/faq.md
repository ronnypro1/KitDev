# Preguntas frecuentes

[← Volver al README](../README.md) · [Todas las guías](README.md)

Respuestas cortas a lo que más se pregunta. Cada una enlaza con la guía donde está el detalle.

## Instalar y arrancar

### ¿Qué necesito para usar KitDev?

Una cuenta de Telegram, Python 3.10 o superior, Git y el `API_ID` y `API_HASH` de tu cuenta. Los pasos están en el [Inicio rápido](inicio-rapido.md) y en la [instalación](instalacion.md).

### ¿En qué sistemas funciona?

En Linux, macOS y Windows, y en Android con Termux. También puedes desplegarlo con [Docker](docker.md) o en [Heroku](heroku.md).

### ¿Hay un instalador de un solo comando?

Sí, en Linux y en Termux (Android). En Linux: `curl -fsSLo install-linux https://darkangelbots.dev/kitdev/install-linux.sh && bash install-linux`; después basta con escribir `kitdev`. Mira la [instalación](instalacion.md#linux-instalador-automático).

### ¿Necesito un servidor?

No para probarlo: puedes ejecutarlo en tu PC. Pero si cierras la terminal, el userbot se detiene. Para dejarlo siempre encendido usa un VPS con [Segundo plano](segundo-plano.md), Docker o Heroku.

### ¿Qué pasa en el primer arranque?

KitDev crea solo el [bot asistente](asistente.md) con BotFather y un supergrupo privado llamado «KitDev Logs». Cuando la consola muestra «KitDev activo», el bot envía ahí el mensaje «¡KitDev se ha desplegado!».

### ¿Cómo lo actualizo?

Con el botón de actualizar del mensaje «¡KitDev se ha desplegado!» o con el instalador oficial confiable (`bash install-linux.sh update` en Linux). La firma se verifica automáticamente. Mira [Despliegue y actualizaciones](actualizaciones.md).

### Me sale un error al arrancar, ¿qué hago?

KitDev revisa el `.env` y te dice qué variable falta o está mal escrita, sin pedirte el teléfono. Si el error es otro, mira [Solución de problemas](solucion-de-problemas.md).

## Cuenta y seguridad

### ¿Pueden banear mi cuenta?

Telegram puede limitar o banear una cuenta que hace spam o abusa de la API, y los autores de KitDev no se hacen responsables. Úsalo para automatizar tareas, no para spam. Mira [Uso responsable](seguridad.md#uso-responsable).

### ¿Qué es la `SESSION_STRING` y puedo compartirla?

Es la llave de tu cuenta: quien la tenga entra sin código de verificación. No la compartas nunca ni la subas a GitHub. Mira [Seguridad](seguridad.md).

### ¿Qué hago si se filtra mi sesión?

En Telegram, entra en *Ajustes → Privacidad y seguridad → Dispositivos*, cierra la sesión de KitDev y genera una nueva. Los pasos están en [Seguridad](seguridad.md).

## Bot asistente y datos

### ¿Qué es el bot asistente?

Es un bot que KitDev crea solo. Da el menú `.help` con botones, el menú `/start` con tus ajustes y el [PM Bot](pm-bot.md). Si prefieres uno tuyo, pon su token en `BOT_TOKEN`. Mira [Bot asistente](asistente.md).

### ¿Por qué hay un grupo «KitDev Logs»?

Ahí llegan los avisos de errores y las copias automáticas. Mantenlo privado. Mira [Privacidad y datos](privacidad.md).

### ¿Dónde se guardan mis datos?

En la carpeta `data/` de tu equipo (SQLite por defecto) o en la base de datos que elijas. Los autores de KitDev no reciben nada. Mira [Privacidad y datos](privacidad.md).

### ¿Puedo usar MongoDB o PostgreSQL?

Sí: MongoDB (local o Atlas) o PostgreSQL (local, Supabase o Neon). Mira [Base de datos](base-de-datos.md).

### ¿Cómo hago una copia de seguridad o me mudo de servidor?

Con `.backup`, que te envía un archivo a *Mensajes guardados*, y `.restore`, respondiendo a ese archivo. No incluye el `.env`. Mira [Backup y mudanza](backup.md).

## Uso

### ¿Cómo cambio el prefijo de los comandos?

Con la variable `PREFIX` del `.env` o desde los ajustes del asistente. Por defecto es `.`. Mira la [instalación](instalacion.md).

### ¿En qué idiomas está?

El asistente y los comandos están en español (por defecto) e inglés, y lo eliges en **🌐 Idioma** del menú `/start`. Esta documentación está en español, inglés y portugués. Mira [Bot asistente](asistente.md).

### ¿Cómo instalo plugins y addons?

Los addons se instalan con `.install` o desde el canal oficial, y puedes [crear tus propios plugins](plugins.md). Corren con acceso a tu cuenta: lee el código antes de instalar algo de otra persona. Mira [Addons](addons.md) y [Seguridad](seguridad.md).

### ¿Puedo dar acceso a otra persona?

Sí, con `.addsudo` (y `.fullsudo` para dar todos los comandos). Dalo solo a quien le tengas mucha confianza. Mira [Sudo](sudo.md).

### ¿Dónde veo la lista de comandos?

Escribe `.help` en Telegram o mira la [lista de comandos](../README.md#comandos) de la web.

### ¿Cómo reporto un error o una vulnerabilidad?

Un error: abre un [issue en GitHub](https://github.com/ronnypro1/KitDev/issues) con tu sistema, tu versión de Python y el mensaje, sin tu sesión ni tu `.env`. Una vulnerabilidad: no abras un issue público. Mira [Cómo avisar de una vulnerabilidad](seguridad.md#cómo-avisar-de-una-vulnerabilidad).

---

[← Volver al README](../README.md) · [Todas las guías](README.md)
