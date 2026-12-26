import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import updates


class TestUpdates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = Ed25519PrivateKey.generate()
        ctx = patch.multiple(updates, ROOT=self.root, CURRENT=self.root / "current.json",
                             PUBLIC=self.key.public_key().public_bytes_raw(), VERSION="1.8.0")
        ctx.start()
        self.addCleanup(ctx.stop)

    def manifest(self, data, v="1.10.0"):
        digest = hashlib.sha256(data).hexdigest()
        sig = self.key.sign(f"PCGuardian/{v}/{digest}".encode()).hex()
        return json.dumps(dict(version=v, sha256=digest, signature=sig)).encode()

    def test_tampering(self):
        with self.assertRaises(InvalidSignature):
            updates.verify(self.manifest(b"").replace(b"1.10", b"1.11"))
        with patch("updates.fetch", side_effect=[self.manifest(b""), b"bad"]):
            with self.assertRaises(ValueError):
                updates.check()
        self.assertFalse(updates.CURRENT.exists())

    def test_downgrade(self):
        with patch("updates.fetch", return_value=self.manifest(b"", "1.7.0")) as fetch:
            self.assertEqual(updates.check(), "Güncel")
            fetch.assert_called_once()

    def test_stage(self):
        stream = io.BytesIO()
        with ZipFile(stream, "w") as z:
            for name in updates.FILES:
                z.writestr("PC Guardian/" + name, b"test")
            z.writestr("PC Guardian/_internal/config.json", '{"version":"1.10.0"}')
        data = stream.getvalue()
        with patch("updates.fetch", side_effect=[self.manifest(data), data]), patch("subprocess.run") as run:
            self.assertIn("1.10.0", updates.check())
            self.assertEqual(run.call_count, 2)
            self.assertTrue(updates.installed(self.root / "1.10.0"))
            self.assertEqual(updates.verify(updates.CURRENT.read_bytes())[0], "1.10.0")


    def test_english(self):
        import language
        with patch.object(language, "EN", True):
            self.assertEqual(language.tr("Oyun", "Gaming"), "Gaming")
            with patch("updates.fetch", return_value=self.manifest(b"", "1.8.0")):
                self.assertEqual(updates.check(), "Up to date")
