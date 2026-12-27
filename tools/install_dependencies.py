"""Install the signed dependency lock without relaxing pins or hashes.

Termux may supply cryptography through its authenticated native package repository.
Only that native package and its native CFFI dependencies may be excluded from the
PyPI lock, and only if imported from the base interpreter's site-packages.
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MIN_PYTHON = (3, 11)
NATIVE_CRYPTO_MIN = (51, 0, 1)


def native_crypto_ready():
    try:
        import cryptography
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        location = Path(cryptography.__file__).resolve()
        base = Path(sys.base_prefix).resolve()
        # A virtualenv is usually inside HOME, not inside the Termux system prefix.
        if not location.is_relative_to(base) or (
            sys.prefix != sys.base_prefix and location.is_relative_to(Path(sys.prefix).resolve())
        ):
            return False
        version = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", cryptography.__version__)
        if not version or tuple(map(int, version.groups())) < NATIVE_CRYPTO_MIN:
            return False
        key = Ed25519PrivateKey.generate()
        key.public_key().verify(key.sign(b"KitDev"), b"KitDev")
        aes = AESGCM(AESGCM.generate_key(bit_length=256))
        nonce = bytes(12)  # fresh ephemeral key: used exactly once
        return aes.decrypt(nonce, aes.encrypt(nonce, b"KitDev", None), None) == b"KitDev"
    except Exception:
        return False


def filtered_lock(source, *, fast=True, native=False):
    """Keep each remaining package's exact version and original distribution hashes."""
    lines = []
    for line in source.splitlines():
        name = re.match(r"([A-Za-z0-9_.-]+)", line)
        name = name.group(1).lower() if name else ""
        if not fast and name in {"tgcrypto", "uvloop"}:
            continue
        if native and name in {"cryptography", "cffi", "pycparser"}:
            continue
        if not fast:
            line = re.sub(r"^kurigram\[fast\]", "kurigram", line, flags=re.I)
        lines.append(line)
    return "\n".join(lines) + "\n"


def install(termux=False):
    if sys.version_info < MIN_PYTHON:
        print("KitDev requires Python 3.11+; migrate the virtual environment first.", file=sys.stderr)
        return 1
    lock = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    native = termux and native_crypto_ready()
    if native:
        print("Termux: using authenticated system cryptography (minimum 51.0.1); not a PyPI hash-pinned package.")
    with tempfile.TemporaryDirectory(prefix="kitdev-deps-") as tmp:
        requirements = Path(tmp) / "requirements.txt"
        for fast in (True, False):
            requirements.write_text(filtered_lock(lock, fast=fast, native=native), encoding="utf-8")
            code = subprocess.call([sys.executable, "-m", "pip", "--isolated", "install",
                                    "--require-hashes", "--disable-pip-version-check", "-r", str(requirements)])
            if code == 0:
                return subprocess.call([sys.executable, "-m", "pip", "check"])
            if fast:
                print("Optional acceleration failed; retrying with unchanged core pins and hashes.")
    return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--termux", action="store_true")
    args = parser.parse_args()
    sys.exit(install(args.termux))
