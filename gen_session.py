# gen_session.py

import os
from getpass import getpass, GetPassWarning
import warnings

from pyrogram import Client

# Idioma de los mensajes: KITDEV_LANG=es|en|pt (el instalador de Termux lo pasa; por omisión, español)
TEXT = {
    "es": {
        "saved": "**KitDev SESSION_STRING**\n\n`{session}`\n\nNo la compartas con nadie.",
        "done": "Sesión enviada a tus Mensajes guardados.",
    },
    "en": {
        "saved": "**KitDev SESSION_STRING**\n\n`{session}`\n\nDon't share it with anyone.",
        "done": "Session sent to your Saved Messages.",
    },
    "pt": {
        "saved": "**KitDev SESSION_STRING**\n\n`{session}`\n\nNão a compartilhe com ninguém.",
        "done": "Sessão enviada às suas Mensagens salvas.",
    },
}
lang = os.environ.get("KITDEV_LANG", "es")
text = TEXT.get(lang, TEXT["es"])

# Con API_ID y API_HASH en el entorno no los pregunta; con KITDEV_SESSION_FILE guarda también ahí la sesión.
# Así lo usa el instalador de Termux (install-termux.sh) para llenar el .env sin que copies nada a mano.
api_id = int(os.environ.get("API_ID") or input("API_ID: "))
with warnings.catch_warnings():
    warnings.simplefilter("error", GetPassWarning)
    api_hash = os.environ.get("API_HASH") or getpass("API_HASH: ")

with Client("gen", api_id=api_id, api_hash=api_hash, in_memory=True) as app:
    session = app.export_session_string()
    app.send_message("me", text["saved"].format(session=session))
    out = os.environ.get("KITDEV_SESSION_FILE")
    if out:
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # solo tú puedes leerlo
        with os.fdopen(fd, "w") as f:
            f.write(session)
    print(text["done"])
