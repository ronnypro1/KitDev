# Guías de KitDev

[← Volver al README](../README.md)

Aquí está todo el detalle del proyecto. Si es tu primera vez, empieza por la **instalación**.

| Guía | Qué encontrarás |
| --- | --- |
| [Inicio rápido](inicio-rapido.md) | KitDev funcionando en 3 pasos: prepararlo, instalarlo y arrancarlo |
| [Instalación](instalacion.md) | Requisitos, `API_ID` y `API_HASH`, sesión, `.env`, primer arranque y cómo actualizar |
| [Segundo plano](segundo-plano.md) | Mantenerlo corriendo con screen, tmux o PM2 (Linux, con verificación de firma) |
| [Docker](docker.md) | Desplegar KitDev en un contenedor con Docker y Docker Compose |
| [Heroku](heroku.md) | Desplegar KitDev en Heroku como worker: costos, límites del disco efímero, botón y terminal |
| [Bot asistente](asistente.md) | Cómo se crea, menú `/start`, idioma, zona horaria, `.alive`, estadísticas y broadcast |
| [PM Bot](pm-bot.md) | Mensajes de otras personas al bot, bienvenida, textos y antispam |
| [PM Permit](pm-permit.md) | Filtro de mensajes privados: avisos, aceptar, rechazar y bloquear |
| [Contactos guardados](contactos.md) | Quién te escribe o inicia el asistente se guarda en la base de datos, con todo lo que Telegram permite |
| [Avisos de sanciones](sanciones.md) | Te avisa en el grupo de logs si te banean, expulsan o silencian, o te cambian los permisos, y quién fue |
| [Despliegue y actualizaciones](actualizaciones.md) | El mensaje de «KitDev se ha desplegado» y el botón para actualizar con firma Ed25519 |
| [Administración de grupos](administracion.md) | Banear, silenciar, advertir y más, con tu cuenta o con el bot asistente |
| [Sudo y fullsudo](sudo.md) | Dar acceso a otras personas a tu userbot y a tu asistente: `.addsudo`, `.fullsudo`, `.delsudo` y `.listsudo` |
| [Snips](snips.md) | Guardar mensajes y enviarlos con `$nombre` |
| [Info](info.md) | Información pública de un usuario con `.info` |
| [Emojis premium](emojis-premium.md) | Emojis personalizados con respaldo normal |
| [Modo dev](modo-dev.md) | Clave, base de datos y comandos de administración |
| [Base de datos](base-de-datos.md) | SQLite por defecto, MongoDB (local o Atlas) o PostgreSQL (local, Supabase o Neon): activarlo, migrar tus datos y qué cambia |
| [Backup y mudanza](backup.md) | `.backup` y `.restore` para mudarte de VPS o Termux sin perder tus datos |
| [Modo AFK](afk.md) | `.afk` y `.unafk`: responde por ti cuando te mencionan, te responden o te escriben, con razón y multimedia |
| [Mensajes secretos](mensajes-secretos.md) | Mensajes que solo lee el destinatario, con el modo inline del asistente |
| [Stickers](stickers.md) | `.kang`, `.tiny`, `.toimg`, `.mypacks` con botones, `.stickerinfo` y más |
| [Addons](addons.md) | Instalar addons con `.install` o desde el canal oficial, y los addons `.type`, `.q`, `.ftyping` y `.paste`… |
| [Plugins y estructura](plugins.md) | Crear y traducir plugins, instalar addons y cómo está organizado el proyecto |
| [Privacidad y datos](privacidad.md) | Qué guarda KitDev, qué sale de tu equipo, datos de otras personas y cómo borrarlos |
| [Firmas de versiones](firmas-versiones.md) | Verificar las versiones oficiales y los arranques supervisados |
| [Seguridad](seguridad.md) | Proteger la sesión, addons y plugins, tu servidor y cómo avisar de una vulnerabilidad |
| [Preguntas frecuentes](faq.md) | Respuestas cortas a lo que más se pregunta: instalar, cuenta, datos y uso |
| [Solución de problemas](solucion-de-problemas.md) | Errores comunes y cómo arreglarlos |
| [Novedades](novedades.md) | Qué hay de nuevo en KitDev, de lo más reciente a lo más antiguo |

---

[← Volver al README](../README.md)
