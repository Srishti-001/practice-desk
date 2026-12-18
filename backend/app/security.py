from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
import uuid


PASSWORD_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived_key = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "$".join(
        (
            "pbkdf2_sha256",
            str(PASSWORD_ITERATIONS),
            base64.urlsafe_b64encode(salt).decode("ascii"),
            base64.urlsafe_b64encode(derived_key).decode("ascii"),
        )
    )


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations_text, salt_text, expected_text = password_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        if iterations < 1:
            return False
        salt = base64.urlsafe_b64decode(salt_text)
        expected = base64.urlsafe_b64decode(expected_text)
    except (ValueError, TypeError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(actual, expected)


def hash_invitation_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    user_id: uuid.UUID,
    secret_key: str,
    ttl_seconds: int,
    *,
    now: int | None = None,
) -> str:
    expires_at = (int(time.time()) if now is None else now) + ttl_seconds
    payload = f"{user_id}.{expires_at}".encode("ascii")
    encoded_payload = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    signature = hmac.new(
        secret_key.encode("utf-8"), encoded_payload.encode("ascii"), hashlib.sha256
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
    return f"{encoded_payload}.{encoded_signature}"


def read_access_token(
    token: str,
    secret_key: str,
    *,
    now: int | None = None,
) -> uuid.UUID | None:
    try:
        encoded_payload, encoded_signature = token.split(".")
        payload_bytes = encoded_payload.encode("ascii")
        signature = _decode_urlsafe(encoded_signature)
        expected_signature = hmac.new(
            secret_key.encode("utf-8"), payload_bytes, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(signature, expected_signature):
            return None

        payload = _decode_urlsafe(encoded_payload).decode("ascii")
        user_id_text, expires_at_text = payload.rsplit(".", 1)
        expires_at = int(expires_at_text)
        current_time = int(time.time()) if now is None else now
        if expires_at <= current_time:
            return None
        return uuid.UUID(user_id_text)
    except (ValueError, UnicodeDecodeError):
        return None


def _decode_urlsafe(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)
