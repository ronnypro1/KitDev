# kitdev/__main__.py

from pyrogram.errors import RPCError

from kitdev.core import banner
from kitdev.core.banner import Progress, show_banner
from kitdev.core.checks import (
    explain_rpc_error,
    report_problems,
    warn_kurigram_version,
)
from kitdev.core.logs import log, setup_logging


def load_plugins():
    from kitdev.core import loader

    entries = [("plugin", name) for name in loader.plugin_names()]
    entries += [("addon", path) for path in loader.addon_files()]
    progress = Progress(len(entries))
    try:
        for step, (kind, item) in enumerate(entries, 1):
            label = item if kind == "plugin" else item.stem
            progress.update(step, f"Cargando {kind} {label}")
            if kind == "plugin":
                loader.load_plugin(item)
            else:
                loader.load_addon(item)
        progress.close(f"{len(entries)} plugins cargados")
        banner.LOADED = len(entries)
    finally:
        progress.close()
    names = [item if kind == "plugin" else f"{item.stem} (addon)" for kind, item in entries]
    log.info("Plugins: %s", ", ".join(names))
    for label, reason in loader.FAILED.items():
        log.warning("No se cargó %s: %s", label, reason)


def main():
    setup_logging()
    from kitdev.core.backup import apply_pending

    apply_pending()  # si pediste .restore, se aplica ahora, antes de abrir la base
    show_banner()
    report_problems()
    warn_kurigram_version()
    from kitdev.core import autobackup

    autobackup.restore_if_empty()  # con el disco vacío (Heroku), recupera la última copia del grupo de logs

    # El cliente se crea al importarlo, por eso se importa después de revisar el .env
    from kitdev.core.client import app

    load_plugins()
    log.info("Conectando con Telegram...")
    try:
        app.run()
    except RPCError as e:
        explain_rpc_error(e)
        raise SystemExit(1)


if __name__ == "__main__":
    main()