from __future__ import annotations

import hashlib
import hmac
import secrets
from cryptography.fernet import Fernet, InvalidToken


def generate_secure_payload(prefix: str = "viva") -> str:
    return f"{prefix}_{secrets.token_hex(12)}"


def generate_public_order_id() -> str:
    return f"VV-{secrets.token_hex(4).upper()}"


def constant_time_compare(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def hash_identifier(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


class OptionalEncryptor:
    def __init__(self, fernet_key: str | None) -> None:
        self._fernet = Fernet(fernet_key.encode("utf-8")) if fernet_key else None

    def encrypt(self, plaintext: str) -> str:
        if not self._fernet:
            return plaintext
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        if not self._fernet:
            return ciphertext
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken:
            return ciphertext
