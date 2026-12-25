from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.tokens import read_token
from app.database import get_db
from app.errors import AppError
from app.models import RevokedToken, User

_bearer = HTTPBearer(auto_error=False)


def get_session(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> tuple[User, dict]:
    """The signed-in user and their token claims. The database is asked every time, so
    deactivating an account or changing a password takes effect at once."""
    if creds is None:
        raise AppError(401, "not_authenticated", "Please sign in to continue.")
    claims = read_token(creds.credentials)
    if db.get(RevokedToken, claims["jti"]) is not None:
        raise AppError(401, "token_revoked", "You signed out. Please sign in again.")
    user = db.get(User, claims["user_id"])
    if user is None or not user.is_active:
        raise AppError(401, "token_invalid", "Please sign in again.")
    if claims["ver"] != user.token_version:
        raise AppError(401, "token_revoked", "Your password or sign-in changed. Please sign in again.")
    return user, claims


def get_current_user(session: tuple[User, dict] = Depends(get_session)) -> User:
    return session[0]


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Admin routes. The role is read from the database on every request, never from the token."""
    if not user.is_admin:
        raise AppError(403, "forbidden", "You do not have access to that.")
    return user
