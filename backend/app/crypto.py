import base64
import hashlib

from cryptography.fernet import Fernet

from .config import SECRET_KEY

_fernet = Fernet(
    base64.urlsafe_b64encode(hashlib.sha256(b"camera-passwords:" + SECRET_KEY.encode()).digest())
)


def encrypt(text: str) -> str:
    return _fernet.encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet.decrypt(token.encode()).decode()
