# kitdev/config.py

import os
from dotenv import load_dotenv

load_dotenv()

API_ID = int(os.getenv("API_ID", 0))
API_HASH = os.getenv("API_HASH", "")
SESSION_STRING = os.getenv("SESSION_STRING", "")
PREFIX = os.getenv("PREFIX", ".")
LOG_CHAT_ID = int(os.getenv("LOG_CHAT_ID") or 0)
BOT_TOKEN = os.getenv("BOT_TOKEN", "")