"""Trust policy for official addons, applied both to downloads and local startup."""
import re

from cryptography.exceptions import InvalidSignature

from kitdev.core import state
from kitdev.core.addon_signatures import PREFIX, verify

TRACK_KEY = "addons_channel"
CATALOG_KEY = "addons_official_catalog"
CUSTOM_TRACK_KEY = "addons_custom_sources"
# The project's published official addons, reserved even on a fresh/offline install.
OFFICIAL_NAMES = frozenset({"typewriter", "fakeaction", "quote", "paste"})

# Maintainer's public verification key. Never commit the private key.
# This key is part of the code trust root and cannot be overridden via environment.
OFFICIAL_PUBLIC_KEY_HEX = "b206c890391983766b2b9f66368350c390067dc6f2053de93d503fcb3dde268f"
MAX_SIGNED_SIZE = 200 * 1024


class OfficialAddonError(ValueError):
    """An official addon was not authorized to execute."""


def public_key():
    """Require a 32-byte Ed25519 public key; no unsigned compatibility mode."""
    value = OFFICIAL_PUBLIC_KEY_HEX
    if not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise OfficialAddonError("Falta una clave pública Ed25519 válida para addons oficiales")
    return bytes.fromhex(value)


def official_names(data=None):
    if data is None:
        data = state.load()
    return OFFICIAL_NAMES | set(data.get(CATALOG_KEY, [])) | set(data.get(TRACK_KEY, {}))


def verify_official(name, raw, previous=None):
    """Check the envelope and reject rollback/reuse of a signed version."""
    if len(raw) > MAX_SIGNED_SIZE:
        raise OfficialAddonError("Addon oficial demasiado grande")
    key = public_key()
    try:
        meta, source = verify(raw, name, key)
        if previous and previous.get("version"):
            old = tuple(map(int, previous["version"].split(".")))
            new = tuple(map(int, meta["version"].split(".")))
            if new < old or (new == old and previous.get("sha256") != meta["sha256"]):
                raise OfficialAddonError("Versión anterior o reutilizada con distinto contenido")
    except OfficialAddonError:
        raise
    except InvalidSignature as exc:
        raise OfficialAddonError("Firma Ed25519 inválida o clave incorrecta") from exc
    except ValueError as exc:
        reason = {
            "Missing or invalid signature envelope": "Falta la cabecera de firma o no es válida",
            "Hash mismatch": "SHA-256 no coincide con el contenido",
            "Addon name mismatch": "El nombre firmado no coincide con el archivo",
        }.get(str(exc), "Formato de la firma inválido")
        raise OfficialAddonError(reason) from exc
    except Exception as exc:
        raise OfficialAddonError("Firma inválida, clave incorrecta o contenido modificado") from exc
    return meta, source


def verified_source(name, raw):
    """Return exactly the signed source for official files; leave legacy external files alone."""
    data = state.load()
    previous = data.get(TRACK_KEY, {}).get(name)
    custom = data.get(CUSTOM_TRACK_KEY, {}).get(name)
    is_official = name in official_names(data) or raw.startswith(PREFIX)
    if not is_official:
        return raw, None
    if custom is not None:
        raise OfficialAddonError("El nombre oficial tiene un origen externo incompatible")
    if previous and previous.get("removed"):
        raise OfficialAddonError("Addon oficial desinstalado por el propietario")
    meta, source = verify_official(name, raw, previous)
    return source, meta


def remember_verified(meta):
    """Preserve the newest successfully loaded signed version, including at startup."""
    if meta is None:
        return
    data = state.load()
    records = data.setdefault(TRACK_KEY, {})
    name = meta["name"]
    previous = records.get(name, {})
    if all(previous.get(key) == value for key, value in meta.items()):
        return
    records[name] = {**previous, **meta}
    state.save(data)


