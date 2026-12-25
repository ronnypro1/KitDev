"""Offline signing tool. Run from repository root: python -m tools.sign_addon."""
import argparse
import os
from pathlib import Path
from getpass import getpass
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from kitdev.core.addon_signatures import sign, verify

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("keygen")
    gen.add_argument("key", type=Path)
    sg = sub.add_parser("sign")
    sg.add_argument("source", type=Path)
    sg.add_argument("--key", type=Path, required=True)
    sg.add_argument("--version", required=True)
    sg.add_argument("--output", type=Path, required=True)
    check = sub.add_parser("verify")
    check.add_argument("source", type=Path)
    check.add_argument("--public-key", required=True, help="64 hexadecimal characters (Ed25519 public key)")
    args = parser.parse_args()
    if args.command == "keygen":
        password = getpass("Private key password: ").encode()
        if len(password) < 12 or password != getpass("Repeat password: ").encode():
            parser.error("Passwords must match and contain at least 12 characters")
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.BestAvailableEncryption(password))
        fd = os.open(args.key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(pem)
        print("Public key (hex):", key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex())
    elif args.command == "verify":
        if args.source.suffix != ".py":
            parser.error("Expected a .py file")
        try:
            name = args.source.stem.lower().replace("-", "_").replace(" ", "_")
            meta, source = verify(args.source.read_bytes(), name, bytes.fromhex(args.public_key))
            compile(source.decode("utf-8"), str(args.source), "exec")
        except Exception:
            parser.error("Signature, public key, source encoding or syntax is invalid")
        print(f"Verified: {meta['name']} {meta['version']} SHA-256 {meta['sha256']}")
    else:
        key = serialization.load_pem_private_key(args.key.read_bytes(), password=getpass("Private key password: ").encode())
        if not isinstance(key, Ed25519PrivateKey):
            parser.error("Expected Ed25519 key")
        if args.source.suffix != ".py" or args.output.name != args.source.name:
            parser.error("Output must retain original .py filename")
        name = args.source.stem.lower().replace("-", "_").replace(" ", "_")
        source = args.source.read_bytes()
        compile(source.decode("utf-8"), str(args.source), "exec")
        data = sign(source, name, args.version, key)
        verify(data, name, key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw))
        with args.output.open("xb") as stream:
            stream.write(data)
        print("Signed:", args.output)

if __name__ == "__main__":
    main()

