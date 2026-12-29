"""Secure password hashing and verification utilities.

Uses bcrypt when installed (listed in requirements.txt), with a standard-library
PBKDF2-HMAC-SHA256 fallback only for environments where bcrypt is unavailable.
Never stores or compares plain-text passwords.
"""

import base64
import hashlib
import hmac
import secrets

try:
    import bcrypt  # type: ignore

    _HAS_BCRYPT = True
except ImportError:  # pragma: no cover
    _HAS_BCRYPT = False

_PBKDF2_PREFIX = "pbkdf2_sha256"
_PBKDF2_ITERATIONS = 310_000


def hash_password(plain_password: str) -> str:
    """Return a salted cryptographic hash of the provided password."""
    if not plain_password:
        raise ValueError("Password cannot be empty.")

    if _HAS_BCRYPT:
        salt = bcrypt.gensalt(rounds=12)
        return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")

    salt_bytes = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", plain_password.encode("utf-8"), salt_bytes, _PBKDF2_ITERATIONS
    )
    salt_b64 = base64.b64encode(salt_bytes).decode("ascii")
    hash_b64 = base64.b64encode(dk).decode("ascii")
    return f"{_PBKDF2_PREFIX}${_PBKDF2_ITERATIONS}${salt_b64}${hash_b64}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a password against a stored hash using constant-time comparison."""
    if not plain_password or not stored_hash:
        return False

    if stored_hash.startswith("$2"):
        if not _HAS_BCRYPT:
            return False
        try:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"), stored_hash.encode("utf-8")
            )
        except ValueError:
            return False

    if stored_hash.startswith(f"{_PBKDF2_PREFIX}$"):
        parts = stored_hash.split("$")
        if len(parts) != 4:
            return False
        _, iter_str, salt_b64, expected_b64 = parts
        try:
            iterations = int(iter_str)
            salt_bytes = base64.b64decode(salt_b64.encode("ascii"))
            expected = base64.b64decode(expected_b64.encode("ascii"))
        except (ValueError, TypeError):
            return False
        derived = hashlib.pbkdf2_hmac(
            "sha256", plain_password.encode("utf-8"), salt_bytes, iterations
        )
        return hmac.compare_digest(derived, expected)

    return False


def mask_contact(value: str, visible_tail: int = 3) -> str:
    """Mask private contact details when sharing consent has not been granted."""
    if not value:
        return "Hidden"
    if "@" in value:
        local, domain = value.split("@", 1)
        prefix = local[:2] if len(local) >= 2 else local[:1]
        return f"{prefix}***@{domain}"
    cleaned = value.strip()
    if len(cleaned) <= visible_tail:
        return "*" * len(cleaned)
    return "*" * (len(cleaned) - visible_tail) + cleaned[-visible_tail:]
