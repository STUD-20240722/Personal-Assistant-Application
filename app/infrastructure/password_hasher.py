"""Cryptographically secure one-way password hashing using the Python standard library."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from app.repositories.ports import PasswordHasherPort


class PBKDF2PasswordHasher(PasswordHasherPort):
    """Salted PBKDF2-HMAC-SHA256 password hasher.

    The stored value contains algorithm, iterations, salt and digest; it never contains
    the user's raw password. Keep this behind the port so the algorithm can be upgraded.
    """

    ALGORITHM = "pbkdf2_sha256"
    ITERATIONS = 600_000
    SALT_BYTES = 16

    def hash(self, raw_password: str) -> str:
        salt = secrets.token_bytes(self.SALT_BYTES)
        digest = hashlib.pbkdf2_hmac(
            "sha256", raw_password.encode("utf-8"), salt, self.ITERATIONS
        )
        salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii")
        digest_b64 = base64.urlsafe_b64encode(digest).decode("ascii")
        return f"{self.ALGORITHM}${self.ITERATIONS}${salt_b64}${digest_b64}"

    def verify(self, raw_password: str, password_hash: str) -> bool:
        try:
            algorithm, iterations_text, salt_b64, expected_b64 = password_hash.split("$", 3)
            if algorithm != self.ALGORITHM:
                return False
            iterations = int(iterations_text)
            if iterations < 100_000 or iterations > 5_000_000:
                return False
            salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
            expected = base64.urlsafe_b64decode(expected_b64.encode("ascii"))
            actual = hashlib.pbkdf2_hmac(
                "sha256", raw_password.encode("utf-8"), salt, iterations
            )
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError, UnicodeError):
            return False
