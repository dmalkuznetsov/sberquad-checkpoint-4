import os
from datetime import datetime, timedelta, timezone
from secrets import compare_digest

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from schemas import Login, Token

ADMIN = os.environ["ADMIN_USER"]
PASSWORD = os.environ["ADMIN_PASSWORD"]
SECRET = os.environ["JWT_SECRET"]
if not ADMIN or not PASSWORD or len(SECRET) < 32:
    raise ValueError("Проверьте логин, пароль и JWT_SECRET (минимум 32 символа) в .env")

bearer = HTTPBearer(
    auto_error=False, bearerFormat="JWT",
    description="Скопируйте access_token из POST /token. Вставьте только сам токен.",
)


def issue_token(data: Login):
    valid_password = compare_digest(data.password.encode(), PASSWORD.encode())
    if data.username != ADMIN or not valid_password:
        raise HTTPException(401, "Неверный логин или пароль")
    expires = datetime.now(timezone.utc) + timedelta(minutes=30)
    token = jwt.encode({"sub": ADMIN, "exp": expires}, SECRET, algorithm="HS256")
    return Token(access_token=token)


def require_admin(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    error = HTTPException(401, "Нужен действующий токен", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise error
    try:
        payload = jwt.decode(
            credentials.credentials, SECRET, algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        raise error
    if payload["sub"] != ADMIN:
        raise HTTPException(403, "Требуются права администратора")
    return ADMIN
