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
    loaded = []
    try:
        for step, (kind, item) in enumerate(entries, 1):
            label = item if kind == "plugin" else item.stem
            progress.update(step, f"Cargando {kind} {label}")
            if kind == "plugin":
                ok = loader.load_plugin(item)
            else:
                ok = loader.load_addon(item)
            if ok:
                loaded.append((kind, item))
        progress.close(f"{len(loaded)} de {len(entries)} plugins cargados")
        banner.LOADED = len(loaded)
    finally:
        progress.close()
    names = [item if kind == "plugin" else f"{item.stem} (addon)" for kind, item in loaded]
    log.info("Plugins: %s", ", ".join(names))
    verified, blocked = loader.official_status()
    log.info("Firmas oficiales locales (antes de sincronizar): %d verificadas · %d bloqueadas", len(verified), len(blocked))
    for label, reason in loader.FAILED.items():
        if label.startswith("addon ") and label[6:] in blocked:
            continue
        log.warning("No se cargó %s: %s", label, reason)


def main():
    setup_logging()
    from kitdev.core.backup import apply_pending

    apply_pending()  # si pediste .restore, se aplica ahora, antes de abrir la base
    show_banner()
    report_problems()
    warn_kurigram_version()
    from kitdev.core import autobackup, store

    # Primero la restauración (con el disco vacío, p. ej. en Heroku, recupera la última copia del grupo de logs)
    # y después abrir la base: al abrirla se crea data/kitdev.sqlite3 y ya no se vería el disco como vacío.
    autobackup.restore_if_empty()
    store.bootstrap()  # SQLite, o MongoDB / PostgreSQL si hay DATABASE_URL (carga también los ajustes)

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

