from cryptography.fernet import Fernet
from typing import Optional
from app.core.config import settings


def get_encryption_key() -> bytes:
    """Get encryption key from settings."""
    return settings.ENCRYPTION_KEY.encode() if isinstance(settings.ENCRYPTION_KEY, str) else settings.ENCRYPTION_KEY


def encrypt_token(token: str) -> str:
    """Encrypt a token using Fernet encryption."""
    fernet = Fernet(get_encryption_key())
    encrypted = fernet.encrypt(token.encode())
    return encrypted.decode()


def decrypt_token(encrypted_token: str) -> str:
    """Decrypt a token using Fernet encryption."""
    fernet = Fernet(get_encryption_key())
    decrypted = fernet.decrypt(encrypted_token.encode())
    return decrypted.decode()
