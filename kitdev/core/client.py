# kitdev/core/client.py

from pyrogram import Client
from kitdev.config import API_ID, API_HASH, SESSION_STRING

app = Client(
    "kitdev",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=SESSION_STRING,
    in_memory=True,
)