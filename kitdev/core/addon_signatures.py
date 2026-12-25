"""Signed addon envelope v1. Verification never executes addon code."""
import base64
import hashlib
import json
import re
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PREFIX = b"# kitdev-signature-v1 "
DOMAIN = b"KitDev official addon v1\x00"

def payload(name, version, source):
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", name):
        raise ValueError("Invalid addon name")
    if not re.fullmatch(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})", version):
        raise ValueError("Invalid version")
    return {"name": name, "version": version, "sha256": hashlib.sha256(source).hexdigest()}

def canonical(meta):
    return DOMAIN + json.dumps(meta, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")

def sign(source, name, version, private_key):
    if source.startswith(PREFIX):
        raise ValueError("Already signed; use original source")
    meta = payload(name, version, source)
    signature = private_key.sign(canonical(meta))
    envelope = dict(meta, signature=base64.b64encode(signature).decode("ascii"))
    return PREFIX + json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode("ascii") + b"\n" + source

def verify(data, expected_name, public_key_bytes):
    header, sep, source = data.partition(b"\n")
    if not sep or not header.startswith(PREFIX) or len(header) > 2048:
        raise ValueError("Missing or invalid signature envelope")
    envelope = json.loads(header[len(PREFIX):])
    if not isinstance(envelope, dict) or set(envelope) != {"name", "version", "sha256", "signature"}:
        raise ValueError("Invalid metadata")
    # The header is strictly the one-line canonical envelope produced by sign().
    if header != PREFIX + json.dumps(envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii"):
        raise ValueError("Non-canonical signature envelope")
    if envelope["name"] != expected_name:
        raise ValueError("Addon name mismatch")
    meta = payload(expected_name, envelope["version"], source)
    if envelope["sha256"] != meta["sha256"]:
        raise ValueError("Hash mismatch")
    signature = base64.b64decode(envelope["signature"], validate=True)
    if base64.b64encode(signature).decode("ascii") != envelope["signature"]:
        raise ValueError("Non-canonical signature")
    Ed25519PublicKey.from_public_bytes(public_key_bytes).verify(signature, canonical(meta))
    return meta, source

