# gen_session.py

import os

from pyrogram import Client

# Con API_ID y API_HASH en el entorno no los pregunta; con KITDEV_SESSION_FILE guarda también ahí la sesión.
# Así lo usa el instalador de Termux (install-termux.sh) para llenar el .env sin que copies nada a mano.
api_id = int(os.environ.get("API_ID") or input("API_ID: "))
api_hash = os.environ.get("API_HASH") or input("API_HASH: ")

with Client("gen", api_id=api_id, api_hash=api_hash, in_memory=True) as app:
    session = app.export_session_string()
    app.send_message(
        "me",
        f"**KitDev SESSION_STRING**\n\n`{session}`\n\nNo la compartas con nadie.",
    )
    out = os.environ.get("KITDEV_SESSION_FILE")
    if out:
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # solo tú puedes leerlo
        with os.fdopen(fd, "w") as f:
            f.write(session)
    print("Sesión enviada a tus Mensajes guardados.")
