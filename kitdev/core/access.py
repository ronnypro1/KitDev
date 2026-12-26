"""Small, framework-independent authorization primitives."""
import time
from contextvars import ContextVar
from functools import wraps


def actor_id(event):
    return getattr(getattr(event, "from_user", None), "id", None)


def chat_id(event):
    return getattr(getattr(event, "chat", None), "id", None)


def own_private(event):
    message = getattr(event, "message", event)
    return actor_id(event) is not None and chat_id(message) == actor_id(event)


def confirmation_status(entry, actor, chat, action, entitled, ttl):
    """Validate without consuming a nonce belonging to someone else."""
    if not entry:
        return "expired"
    if actor is None or actor != entry["actor"] or (chat is not None and chat != entry["chat"]):
        return "denied"
    if action not in ("yes", "no"):
        return "denied"
    if time.time() - entry["at"] > ttl:
        return "expired"
    return "ok" if entitled else "denied"


class ActorFlows:
    def __init__(self):
        self.actor = ContextVar("kitdev_flow_actor", default=None)
        self.entries = {}

    def bound(self, func):
        @wraps(func)
        async def wrapped(client, event):
            token = self.actor.set(actor_id(event))
            try:
                return await func(client, event)
            finally:
                self.actor.reset(token)
        return wrapped

    def current(self):
        uid = self.actor.get()
        if uid is None:
            raise RuntimeError("No authenticated assistant actor")
        now = time.time()
        for key, value in list(self.entries.items()):
            if now >= value.get("until", 0):
                self.entries.pop(key, None)
        return self.entries.setdefault(uid, {})

    def reset(self):
        self.entries.pop(self.actor.get(), None)
