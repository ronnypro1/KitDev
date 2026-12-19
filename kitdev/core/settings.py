# kitdev/core/settings.py

from kitdev.core import state

NAMESPACE = "settings"

DEFAULTS = {
    "lang": "es",
    "timezone": "UTC",
    "warn_limit": 3,
    "warn_mode": "ban",
    "admin_bot": False,
    "admin_members": False,
    "pm_enabled": False,
    "pm_mode": "bot",  # "bot": chat del bot, "log": grupo de logs
    "welcome_text": None,
    "welcome_media": None,  # {"type": "photo" | "video" | "animation", "path": "..."}
    "alive_text": None,
    "alive_media": None,
    "spam_enabled": False,
    "spam_scripts": ["zh", "ar", "ru"],
    "spam_text": None,
    "pm_off_text": None,
    "pm_limit_text": None,
    "pm_sent_text": None,
    "emoji_overrides": {},  # {"info_name": ["🦊", "ID premium o vacío"]}
    "help_media": None,  # {"type": "photo" | "video" | "animation", "path": "..."}
    "pmp_enabled": False,
    "pmp_text": None,
    "pmp_media": None,  # {"type": "photo" | "video" | "animation", "path": "..."}
    "pmp_limit": 3,
    "ephemeral_enabled": False,  # menú y confirmaciones efímeros (solo los ves tú; el bot debe ser admin del grupo)
    "pmp_mode": "inline",  # cómo se envía el aviso: "inline" (asistente, con botones) o "userbot" (tu cuenta, emojis premium, sin botones)
    "pmp_expire_days": 7,  # días sin que te escriba una persona aceptada para quitarle la aceptación (0 = nunca)
    "afk_cooldown": 10,  # segundos mínimos entre respuestas del AFK a la misma persona y chat
    "pmf_enabled": False,  # reenviar los privados que te escriben
    "pmf_chat": None,  # None = grupo de logs; si no, el ID del grupo elegido
    "gmf_enabled": False,  # reenviar con botones lo que te mencionan o te responden en grupos (mismo destino que pmf_chat)
    "sanc_enabled": True,  # avisar en el grupo de logs cuando te banean, expulsan, silencian o te cambian los permisos en un grupo
    "start_buttons": [],  # botones con enlace bajo la bienvenida del asistente: [{"text": "...", "url": "..."}]
    "welcome_rich": False,  # bienvenida como mensaje rico (media dentro, tablas)
    "welcome_compact": True,  # celdas compactas en las tablas del mensaje rico
    "start_btn_rich": False,  # botones de inicio dentro del mensaje rico y con color; False = teclado inline debajo
    "start_btn_premium": True,  # emoji premium delante del texto de los botones de inicio que lo tengan
    "autobackup": True,  # copias automáticas de data/ al grupo de logs cuando cambian los datos
    "autobackup_minutes": 60,  # minutos mínimos entre una copia automática y la siguiente
    "autodelete": 0,  # segundos tras los que se borra la respuesta de tus comandos (2 o 5); 0 = apagado
    "prefix": None,  # prefijo de los comandos elegido en los ajustes del asistente; None = el del .env
    "sudo_user_commands": {},  # lista propia de comandos de una persona con sudo: {"<ID>": [nombres]}; manda sobre la general
    "sudo_commands": None,  # comandos que puede usar un sudo (no un fullsudo): lista de nombres; None = la lista por defecto de core/sudo.py
    "welcome_premium": True,  # emojis premium en la bienvenida (si Telegram no los acepta, se envía con los normales)
}


def get(key):
    return state.load().get(NAMESPACE, {}).get(key, DEFAULTS[key])


def put(key, value):
    data = state.load()
    data.setdefault(NAMESPACE, {})[key] = value
    state.save(data)


def reset(key):
    data = state.load()
    if data.get(NAMESPACE, {}).pop(key, None) is not None:
        state.save(data)