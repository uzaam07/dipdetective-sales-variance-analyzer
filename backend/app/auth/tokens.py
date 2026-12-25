import secrets
from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings
from app.errors import AppError

ALGORITHM = "HS256"  # the only algorithm accepted, so a token cannot pick a weaker one
ISSUER = "dipdetective"


def create_access_token(user_id: int, version: int) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "iss": ISSUER,
        "sub": str(user_id),
        "jti": secrets.token_hex(16),  # lets sign-out revoke this one token
        "ver": version,  # must match the account's current token_version
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)


def read_token(token: str) -> dict:
    """Return {"user_id", "jti", "ver", "exp"} or raise a 401.
    During a key change, tokens signed with a key in SECRET_KEY_PREVIOUS still verify."""
    if len(token) > 2048:
        raise AppError(401, "token_invalid", "Please sign in again.")
    for key in [settings.secret_key, *settings.secret_key_previous]:
        try:
            p = jwt.decode(
                token, key, algorithms=[ALGORITHM], issuer=ISSUER, leeway=5,
                options={"require": ["exp", "iat", "sub", "jti", "iss", "ver"]},
            )
            return {"user_id": int(p["sub"]), "jti": str(p["jti"]), "ver": int(p["ver"]), "exp": int(p["exp"])}
        except jwt.ExpiredSignatureError:
            raise AppError(401, "token_expired", "Your session has ended. Please sign in again.") from None
        except (jwt.InvalidTokenError, ValueError, TypeError):
            continue
    raise AppError(401, "token_invalid", "Please sign in again.")
