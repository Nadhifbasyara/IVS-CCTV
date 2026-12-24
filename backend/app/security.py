import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


# Dibandingkan ketika username tidak ada, supaya lama jawabannya sama.
DUMMY_HASH = hash_password(secrets.token_hex())


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> tuple[str, str]:
    """Token untuk pengguna, dan hash-nya untuk disimpan."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)
