"""Read-only process measurements, without credentials, addresses or user data."""
import asyncio
import threading
import time
from pathlib import Path

from kitdev.core import autosend, contacts, store


def rss_mib():
    """Current RSS on Linux/Termux, not the historical peak."""
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except (OSError, ValueError, IndexError):
        pass
    return None


async def latency(operation, timeout=5):
    start = time.perf_counter()
    try:
        await asyncio.wait_for(operation(), timeout)
    except Exception:
        return None
    return (time.perf_counter() - start) * 1000


async def sample():
    wall, cpu = time.perf_counter(), time.process_time()
    await asyncio.sleep(0.25)
    elapsed = time.perf_counter() - wall
    return ((time.process_time() - cpu) / elapsed * 100, max(0, elapsed - 0.25) * 1000)


async def collect(telegram_ping):
    from kitdev.core import pmpermit
    (cpu, lag), db_ms, tg_ms = await asyncio.gather(
        sample(),
        latency(lambda: store.first("afk", {"id": 1}, fields=["id"])),
        latency(telegram_ping),
    )
    return {
        "cpu": cpu, "lag": lag, "rss": rss_mib(), "db_ms": db_ms, "tg_ms": tg_ms,
        "db": store.db_label(), "tasks": len(asyncio.all_tasks()),
        "threads": threading.active_count(), "automatic": len(autosend._ids),
        "windows": len(autosend._at), "pmp": len(pmpermit._touched),
        "contacts": len(contacts._tasks),
    }
