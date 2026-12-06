"""The admin session cookie. HTTP-only, so JavaScript can never read the token."""

from fastapi import Response

from app.core.config import settings

ACCESS_COOKIE = "access_token"


def set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE,
        value=token,
        max_age=settings.jwt_expire_minutes * 60,
        httponly=True,  # not readable by JavaScript (XSS can't steal it)
        secure=settings.cookie_secure,  # HTTPS only in production
        samesite=settings.cookie_samesite,  # "lax" blocks cross-site POSTs (CSRF)
        path="/",
    )


def clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(
        key=ACCESS_COOKIE,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
