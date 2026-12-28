"""Own the CLI signal lifecycle without depending on Kurigram's idle handlers."""
import asyncio
import signal


async def run_client(client):
    """Start once, wait for SIGINT/SIGTERM, then stop once while the loop is alive.

    Android can expose native signal handlers as None. Python cannot restore
    those handlers, so leave them untouched (including the native SIGABRT).
    """
    loop = asyncio.get_running_loop()
    stopping = asyncio.Event()
    previous = {}

    def request_stop(_number, _frame):
        loop.call_soon_threadsafe(stopping.set)

    try:
        for number in (signal.SIGINT, signal.SIGTERM):
            handler = signal.getsignal(number)
            if handler is None:
                # A C-level handler cannot be round-tripped through signal().
                continue
            previous[number] = signal.signal(number, request_stop)
        await client.start()
        try:
            await stopping.wait()
        finally:
            await client.stop()
    finally:
        for number, handler in previous.items():
            # An unrepresentable native handler must never reach signal().
            if handler is not None:
                signal.signal(number, handler)


def run(client):
    """Use the same event-loop runner as Kurigram 2.2.28's no-argument Client.run."""
    from pyrogram.utils import loops

    return loops.run(run_client(client))
