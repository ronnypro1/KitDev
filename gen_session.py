# gen_session.py

from pyrogram import Client

api_id = int(input("API_ID: "))
api_hash = input("API_HASH: ")

with Client("gen", api_id=api_id, api_hash=api_hash, in_memory=True) as app:
    session = app.export_session_string()
    app.send_message(
        "me",
        f"**KitDev SESSION_STRING**\n\n`{session}`\n\nNo la compartas con nadie.",
    )
    print("Sesión enviada a tus Mensajes guardados.")