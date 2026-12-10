import os

import jwt
from fastapi import HTTPException

SECRET_KEY = os.getenv("JWT_SECRET", "dev-secret-change-me-in-production-0123456789")
ALGORITHM = "HS256"


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")