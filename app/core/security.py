from datetime import datetime, timedelta, timezone
from secrets import compare_digest
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer

from app.core.config import Settings


ISSUER = "registro-verificaciones"
AUDIENCE = "registro-verificaciones-api"
oauth2 = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)
Token = Annotated[str | None, Depends(oauth2)]


def authentication_error() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Credenciales ausentes, inválidas o vencidas",
        headers={"WWW-Authenticate": "Bearer"},
    )


def authenticate(settings: Settings, username: str, password: str) -> None:
    candidate = password.encode()
    password_hash = settings.admin_password_hash.get_secret_value().encode()
    matches_user = compare_digest(username.encode(), settings.admin_username.encode())
    matches_password = len(candidate) <= 72 and bcrypt.checkpw(candidate, password_hash)
    if not (matches_user and matches_password):
        raise authentication_error()


def create_access_token(settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "sub": settings.admin_username,
        "iat": now,
        "exp": now + timedelta(minutes=settings.token_minutes),
        "iss": ISSUER,
        "aud": AUDIENCE,
    }
    return jwt.encode(claims, settings.secret_key.get_secret_value(), algorithm="HS256")


def get_current_user(request: Request, token: Token) -> str:
    if token is None:
        raise authentication_error()
    settings: Settings = request.app.state.settings
    try:
        claims = jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.InvalidTokenError as exc:
        raise authentication_error() from exc
    if claims["sub"] != settings.admin_username:
        raise authentication_error()
    return claims["sub"]
