from pathlib import Path
from cryptography.fernet import Fernet
from app.config import settings, STORAGE_ROOT

_KEY_FILE = STORAGE_ROOT / "db" / ".fernet.key"


def _get_fernet() -> Fernet:
    key = (settings.TOKEN_ENCRYPTION_KEY or "").strip()
    if key:
        return Fernet(key.encode("utf-8"))
    if _KEY_FILE.exists():
        raw = _KEY_FILE.read_bytes().strip()
        return Fernet(raw)
    raw = Fernet.generate_key()
    _KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    _KEY_FILE.write_bytes(raw)
    return Fernet(raw)


def encrypt_secret(plaintext: str) -> str:
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
