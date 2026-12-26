"""Redact credentials before emitting logs or error reports."""
import logging
import os
import re
from urllib.parse import unquote

NAMES = ("BACKUP_ENCRYPTION_KEY", "API_HASH", "SESSION_STRING", "BOT_TOKEN", "DEV_KEY", "DATABASE_URL", "MONGO_URI",
         "GITHUB_TOKEN", "GH_TOKEN", "KITDEV_TOKEN", "KITDEV_GIT_TOKEN")
PATTERNS = (
    re.compile(r"(?:mongodb(?:\+srv)?|postgres(?:ql)?)://[^\s<>\"']+", re.I),
    re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}"),
    re.compile(r"(?:github_pat_|gh[pousr]_)[A-Za-z0-9_]{16,}"),
    re.compile(r"[A-Za-z0-9_=-]{150,}"),
)


def redact(text):
    text = str(text)
    values = {os.environ.get(name, "") for name in NAMES}
    for value in sorted(values | {unquote(value) for value in values}, key=len, reverse=True):
        if len(value) >= 6:
            text = text.replace(value, "***")
    for pattern in PATTERNS:
        text = pattern.sub("***", text)
    return text


class RedactingFormatter(logging.Formatter):
    def format(self, record):
        return redact(super().format(record))
