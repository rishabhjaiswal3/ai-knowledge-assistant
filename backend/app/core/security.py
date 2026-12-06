import uuid
from datetime import datetime, timedelta

import jwt
from pwdlib import PasswordHash


from app.core.config import settings

ALGORITHM = "HS256"
ADMIN_TOKEN_TYPE = "admin"

_password_hash = PasswordHash.recommended() # argon2id

def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return _password_hash.hash(password)

def verify_password(password: str, hashed_password: str) -> bool:
    """Verify a password against a hashed password."""
    return _password_hash.verify(password, hashed_password)



def create_access_token(user_id: uuid.UUID, org_id: uuid.UUID) -> str:

    expires_at = datetime.utcnow() + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": str(user_id),
        "org_id": str(org_id),
        "type": ADMIN_TOKEN_TYPE,
        "exp": expires_at,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Return the token payload. Raises jwt.PyJWTError if fake, expired or the wrong type."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    if payload.get("type") != ADMIN_TOKEN_TYPE:
        raise jwt.InvalidTokenError("Wrong token type")
    return payload