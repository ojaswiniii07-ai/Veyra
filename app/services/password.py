"""
Veyra Platform - Secure Password Hashing Service
Uses bcrypt via hashlib for password storage.
Falls back to PBKDF2-HMAC-SHA256 (stdlib) when bcrypt is unavailable.

NEVER stores plaintext passwords. NEVER logs password hashes.
"""
import hashlib
import hmac
import os
import secrets
from typing import Tuple

# Try to use bcrypt if available; fall back to PBKDF2
try:
    import bcrypt
    _HAS_BCRYPT = True
except ImportError:
    _HAS_BCRYPT = False


# PBKDF2 Configuration (NIST SP 800-132 compliant)
_PBKDF2_ITERATIONS = 600_000  # OWASP 2024 recommendation for HMAC-SHA256
_PBKDF2_HASH_NAME = "sha256"
_PBKDF2_DK_LEN = 32  # 256-bit derived key
_SALT_LENGTH = 32  # 256-bit salt


def hash_password(plaintext: str) -> str:
    """
    Hash a plaintext password using bcrypt (preferred) or PBKDF2-HMAC-SHA256.
    Returns a string suitable for storage in users.password_hash.
    
    Format:
        bcrypt:   $2b$12$... (standard bcrypt encoding)
        pbkdf2:   pbkdf2:sha256:600000:<hex_salt>:<hex_dk>
    """
    if not plaintext or len(plaintext) < 8:
        raise ValueError("Password must be at least 8 characters long.")

    if _HAS_BCRYPT:
        salt = bcrypt.gensalt(rounds=12)
        hashed = bcrypt.hashpw(plaintext.encode("utf-8"), salt)
        return hashed.decode("utf-8")
    else:
        salt = os.urandom(_SALT_LENGTH)
        dk = hashlib.pbkdf2_hmac(
            _PBKDF2_HASH_NAME,
            plaintext.encode("utf-8"),
            salt,
            _PBKDF2_ITERATIONS,
            dklen=_PBKDF2_DK_LEN
        )
        return f"pbkdf2:{_PBKDF2_HASH_NAME}:{_PBKDF2_ITERATIONS}:{salt.hex()}:{dk.hex()}"


def verify_password(plaintext: str, stored_hash: str) -> bool:
    """
    Verify a plaintext password against a stored hash.
    Supports both bcrypt and PBKDF2 formats.
    Uses constant-time comparison to prevent timing attacks.
    """
    if not plaintext or not stored_hash:
        return False

    if stored_hash.startswith("$2b$") or stored_hash.startswith("$2a$"):
        if not _HAS_BCRYPT:
            raise RuntimeError(
                "Password was hashed with bcrypt but bcrypt library is not installed."
            )
        return bcrypt.checkpw(
            plaintext.encode("utf-8"),
            stored_hash.encode("utf-8")
        )

    elif stored_hash.startswith("pbkdf2:"):
        parts = stored_hash.split(":")
        if len(parts) != 5:
            return False
        _, hash_name, iterations_str, salt_hex, dk_hex = parts
        salt = bytes.fromhex(salt_hex)
        expected_dk = bytes.fromhex(dk_hex)
        actual_dk = hashlib.pbkdf2_hmac(
            hash_name,
            plaintext.encode("utf-8"),
            salt,
            int(iterations_str),
            dklen=len(expected_dk)
        )
        return hmac.compare_digest(actual_dk, expected_dk)

    elif stored_hash.startswith("mock_hash"):
        # Development/test placeholder hashes - always fail in production
        return False

    else:
        return False


def generate_secure_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure random token."""
    return secrets.token_urlsafe(nbytes)


def needs_rehash(stored_hash: str) -> bool:
    """
    Check if a stored hash needs to be upgraded (e.g. from PBKDF2 to bcrypt
    or from outdated iteration count).
    """
    if stored_hash.startswith("mock_hash"):
        return True

    if _HAS_BCRYPT and stored_hash.startswith("pbkdf2:"):
        return True  # Upgrade from PBKDF2 to bcrypt

    if stored_hash.startswith("pbkdf2:"):
        parts = stored_hash.split(":")
        if len(parts) == 5:
            current_iterations = int(parts[2])
            if current_iterations < _PBKDF2_ITERATIONS:
                return True

    return False
