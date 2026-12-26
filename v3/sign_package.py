"""Publisher-only tool. Pass a tested release ZIP and a private key outside the repo."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import re
source = Path(__file__).resolve().parent / "src-tauri"
VERSION = json.loads((source / "config.json").read_text("utf8"))["version"]
PUBLIC = bytes.fromhex(re.search(r'const KEY: &str = "([a-f0-9]{64})"', (source / "src/update.rs").read_text("utf8"))[1])

if __name__ == "__main__":
    archive, private = map(Path, sys.argv[1:])
    key = Ed25519PrivateKey.from_private_bytes(private.read_bytes())
    if key.public_key().public_bytes_raw() != PUBLIC:
        raise ValueError("Unexpected signing key")
    if archive.name != f"PCGuardian-{VERSION}.zip":
        raise ValueError("Unexpected archive name")
    with ZipFile(archive) as z:
        if json.loads(z.read("PC Guardian/_internal/config.json"))["version"] != VERSION:
            raise ValueError("Wrong version")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    signature = key.sign(f"PCGuardian/{VERSION}/{digest}".encode()).hex()
    archive.with_name("latest.json").write_text(json.dumps(
        dict(version=VERSION, sha256=digest, signature=signature), indent=2) + "\n", "utf8")
