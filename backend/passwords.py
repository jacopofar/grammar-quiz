import hmac
from hashlib import sha256

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Deliberately lighter than argon2-cffi's 64 MiB default so concurrent
# logins stay affordable in small containers while retaining Argon2id.
_password_hasher = PasswordHasher(
    memory_cost=19456,  # 19 MiB
    time_cost=2,
    parallelism=1,
)


def hash_password(password: str) -> str:
    """Return a self-describing Argon2id hash for a new password."""
    return _password_hasher.hash(password)


def verify_password(
    password: str,
    password_hash: str,
    password_salt: str,
) -> tuple[bool, str | None]:
    """Verify a password and return an upgraded hash when needed.

    Returns ``(valid, replacement_hash)``. ``replacement_hash`` is set when
    an old SHA-256 hash was verified or when Argon2 parameters changed.
    """
    if password_hash.startswith('$argon2'):
        try:
            _password_hasher.verify(password_hash, password)
        except (InvalidHashError, VerificationError):
            return False, None
        if _password_hasher.check_needs_rehash(password_hash):
            return True, _password_hasher.hash(password)
        return True, None

    legacy_hash = sha256((password + password_salt).encode('utf-8')).hexdigest()
    if hmac.compare_digest(legacy_hash, password_hash):
        return True, _password_hasher.hash(password)
    return False, None
