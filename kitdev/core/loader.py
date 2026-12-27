# kitdev/core/loader.py

import importlib
import importlib.util
import logging
import pkgutil
import sys
from pathlib import Path

from kitdev import plugins
from kitdev.core.addon_policy import OfficialAddonError
from kitdev.core.decorators import ADDON_PREFIX, forget
from kitdev.core.errors import report
from kitdev.core.secrets import redact

log = logging.getLogger("kitdev")

ADDONS_DIR = Path("data/addons")

FAILED = {}  # nombre del plugin -> motivo del fallo
VERIFIED_ADDONS = {}  # firmas comprobadas durante una carga exitosa en este proceso
BLOCKED_OFFICIAL = set()


def plugin_names():
    return sorted(m.name for m in pkgutil.iter_modules(plugins.__path__))


def addon_files():
    return sorted(ADDONS_DIR.glob("*.py")) if ADDONS_DIR.is_dir() else []


def _guard(label, func):
    """Ejecuta una carga. Si falla, el userbot sigue y se anota el motivo."""
    try:
        func()
    except (Exception, SystemExit) as e:
        FAILED[label] = redact(f"{type(e).__name__}: {e}")[:200]
        if isinstance(e, OfficialAddonError):
            log.warning("%s bloqueado: %s", label, e)
        else:
            report(e, f"cargar {label}", notify=False)
        return False
    FAILED.pop(label, None)
    return True


def load_plugin(name):
    ok = _guard(
        f"plugin {name}",
        lambda: importlib.import_module(f"kitdev.plugins.{name}"),
    )
    if not ok:
        forget(f"kitdev.plugins.{name}")
    return ok


def addon_loaded(name):
    return f"{ADDON_PREFIX}{name}" in sys.modules


def loaded_count():
    """Count currently loaded modules, including addons recovered after startup."""
    return sum(f"kitdev.plugins.{name}" in sys.modules for name in plugin_names()) + sum(
        addon_loaded(path.stem) for path in addon_files()
    )


def official_status():
    """Report only live verification results, not persisted metadata from a past boot."""
    return ({name: dict(meta) for name, meta in VERIFIED_ADDONS.items() if addon_loaded(name)},
            set(BLOCKED_OFFICIAL))


def load_addon(path):
    name = path.stem
    VERIFIED_ADDONS.pop(name, None)
    BLOCKED_OFFICIAL.discard(name)
    if name in plugin_names():
        FAILED[f"addon {name}"] = "Nombre reservado a un plugin incluido"
        return False
    module_name = f"{ADDON_PREFIX}{name}"

    candidate = False
    signed_meta = None

    def run():
        nonlocal candidate, signed_meta
        from kitdev.core import addon_policy

        # Verification and compilation use the same in-memory bytes.
        candidate = name in addon_policy.official_names()
        raw = path.read_bytes()
        candidate = candidate or raw.startswith(addon_policy.PREFIX)
        source, signed_meta = addon_policy.verified_source(name, raw)
        text = source.decode("utf-8")
        if signed_meta is not None:
            from kitdev.core import scanner

            result = scanner.scan(text)
            if result["error"] or any(f[0] == "high" for f in result["findings"]):
                raise addon_policy.OfficialAddonError("La revisión estática del addon oficial fue rechazada")
        code = compile(text, str(path), "exec")
        spec = importlib.util.spec_from_file_location(module_name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        # Avoid stale .pyc files: execute precisely the source on disk.
        exec(code, module.__dict__)
        addon_policy.remember_verified(signed_meta)

    ok = _guard(f"addon {name}", run)
    if not ok:
        forget(module_name)
        sys.modules.pop(module_name, None)
        if candidate:
            BLOCKED_OFFICIAL.add(name)
            if not FAILED.get(f"addon {name}", "").startswith("OfficialAddonError:"):
                log.warning("Addon oficial bloqueado: %s", name)
    elif signed_meta is not None:
        VERIFIED_ADDONS[name] = dict(signed_meta)
        log.info("Addon oficial verificado: %s v%s | Ed25519 | SHA-256 %s",
                 name, signed_meta["version"], signed_meta["sha256"])
    return ok


def unload_addon(name):
    VERIFIED_ADDONS.pop(name, None)
    BLOCKED_OFFICIAL.discard(name)
    module_name = f"{ADDON_PREFIX}{name}"
    forget(module_name)
    sys.modules.pop(module_name, None)
    FAILED.pop(f"addon {name}", None)


MAX_NOTE = 700  # la explicación debe caber en el pie de foto del menú de ayuda


def command_groups(kind, commands, prefix):
    """Agrupa los comandos que tienen exactamente la misma descripción: [([comandos], descripción)].

    Así los alias (por ejemplo .approve y .aprobar) salen juntos y la descripción no se repite.
    Los plugins incluidos traen la descripción traducida (cmd.<comando>).
    """
    groups, index = [], {}
    for command, desc in commands:
        if kind == "plugin":
            from kitdev.core.i18n import lookup

            desc = lookup(f"cmd.{command}", desc, prefix=prefix)
        if desc in index:
            groups[index[desc]][0].append(command)
        else:
            index[desc] = len(groups)
            groups.append(([command], desc))
    return groups


def help_note(name, kind, prefix):
    """Explicación que sale bajo el título en la ayuda.

    Los plugins incluidos la traen en los textos (plugin.<nombre>). Un addon la define en una
    variable ADDON_HELP: un texto o un dict por idioma, {"es": "...", "en": "..."}, con {prefix}
    donde va el prefijo de comandos.
    """
    if kind == "plugin":
        from kitdev.core.i18n import lookup

        return lookup(f"plugin.{name}", prefix=prefix)
    text = getattr(sys.modules.get(f"{ADDON_PREFIX}{name}"), "ADDON_HELP", None)
    if isinstance(text, dict):
        from kitdev.core import settings

        text = text.get(settings.get("lang")) or text.get("es") or next(iter(text.values()), None)
    if not isinstance(text, str) or not text.strip():
        return None
    text = text.strip().replace("{prefix}", prefix)
    if len(text) > MAX_NOTE:  # recortar con etiquetas HTML rompería el mensaje: se envía sin formato
        import html
        import re

        text = html.escape(re.sub(r"<[^>]+>", "", text))[: MAX_NOTE - 1] + "…"
    return text


CREDIT = "© @kitDev_userbot"  # firma del proyecto
CREDIT_URL = "https://t.me/kitDev_userbot"  # canal oficial
CREDIT_HTML = f'<blockquote>© <a href="{CREDIT_URL}">@kitDev_userbot</a></blockquote>'  # firma en cita, con enlace


def help_credit(name, kind):
    """Firma al pie de la ayuda.

    Plugins incluidos: la del proyecto. Addons: su ADDON_CREDIT; y si no la define pero viene del
    canal oficial (no instalado a mano), también la del proyecto.
    """
    import html

    if kind == "plugin":
        return CREDIT_HTML
    credit = getattr(sys.modules.get(f"{ADDON_PREFIX}{name}"), "ADDON_CREDIT", None)
    if isinstance(credit, str) and credit.strip():
        return f"<blockquote>{html.escape(credit.strip().splitlines()[0][:60])}</blockquote>"
    from kitdev.core import state

    tracked = state.load().get("addons_channel", {}).get(name)
    if tracked and not tracked.get("removed"):
        return CREDIT_HTML  # es un addon del canal oficial
    return None



