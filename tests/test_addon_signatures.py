import unittest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from kitdev.core.addon_signatures import sign, verify

class SignatureTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.public = self.key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.source = b"print('hello')\n"
        self.signed = sign(self.source, "example", "1.0.0", self.key)

    def test_roundtrip(self):
        meta, source = verify(self.signed, "example", self.public)
        self.assertEqual(source, self.source)
        self.assertEqual(meta["version"], "1.0.0")

    def test_noncanonical_header(self):
        with self.assertRaises(ValueError):
            verify(self.signed.replace(b"{", b"{ ", 1), "example", self.public)

    def test_tampered_source(self):
        with self.assertRaises(ValueError):
            verify(self.signed + b"# changed", "example", self.public)

    def test_wrong_name(self):
        with self.assertRaises(ValueError):
            verify(self.signed, "other", self.public)

    def test_unsigned(self):
        with self.assertRaises(ValueError):
            verify(self.source, "example", self.public)

    def test_wrong_key(self):
        from cryptography.exceptions import InvalidSignature
        other = Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        with self.assertRaises(InvalidSignature):
            verify(self.signed, "example", other)

    def test_tampered_version(self):
        from cryptography.exceptions import InvalidSignature
        with self.assertRaises(InvalidSignature):
            verify(self.signed.replace(b'"1.0.0"', b'"2.0.0"', 1), "example", self.public)

if __name__ == "__main__":
    unittest.main()

