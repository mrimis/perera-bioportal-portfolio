from __future__ import annotations

from django.conf import settings
from django.core import signing

EMAIL_CONFIRM_SALT = "accounts.email-confirm"
PASSWORD_RESET_SALT = "accounts.password-reset"


def make_signed_token(user_id: int, salt: str) -> str:
    return signing.dumps({"uid": user_id}, salt=salt)


def read_signed_token(token: str, salt: str, max_age_seconds: int) -> int:
    payload = signing.loads(token, salt=salt, max_age=max_age_seconds)
    return int(payload["uid"])


def confirmation_url(token: str) -> str:
    return f"{settings.FRONTEND_URL}/auth/confirm-email?token={token}"


def password_reset_url(token: str) -> str:
    return f"{settings.FRONTEND_URL}/auth/reset-password?token={token}"
