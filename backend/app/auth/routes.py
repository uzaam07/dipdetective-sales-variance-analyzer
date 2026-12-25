import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import get_current_user, get_session
from app.auth.hashing import burn_time, hash_password, needs_rehash, verify_password
from app.auth.tokens import create_access_token
from app.config import settings
from app.database import get_db
from app.errors import AppError
from app.models import Analysis, AuditLog, Preference, RevokedToken, Upload, User, iso, utcnow
from app.ratelimit import hit, limit
from app.schemas import AccountDeleteIn, LoginIn, PasswordChangeIn, RegisterIn

router = APIRouter(prefix="/api/auth", tags=["auth"])

BAD_LOGIN = "The email or password is not right. Check both and try again."


def _public(user: User) -> dict:
    return {"id": user.id, "email": user.email, "is_admin": bool(user.is_admin)}


def _session(user: User) -> dict:
    return {
        "access_token": create_access_token(user.id, user.token_version),
        "token_type": "bearer",
        "expires_in": settings.access_token_minutes * 60,
        "user": _public(user),
    }


@router.post("/register", status_code=201, dependencies=[Depends(limit("register"))])
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    taken = AppError(409, "email_taken", "An account with this email already exists. Try signing in.")
    if db.scalar(select(User).where(User.email == body.email)):
        raise taken
    user = User(email=body.email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.flush()
        audit.record(db, request, "register", user.id, user.email)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise taken from None
    return _session(user)


@router.post("/login", dependencies=[Depends(limit("login"))])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    hit("login-email", body.email)  # slows down guessing against one account from many addresses
    user = db.scalar(select(User).where(User.email == body.email))
    now = utcnow()
    if user is not None and user.locked_until is not None and user.locked_until > now:
        audit.record(db, request, "login_blocked", user.id, user.email)
        db.commit()
        raise AppError(429, "account_locked", f"Too many wrong passwords. Try again in {settings.lockout_minutes} minutes.")

    ok = False
    if user is None:
        burn_time()
    else:
        ok = verify_password(body.password, user.password_hash) and user.is_active
    if not ok:
        if user is not None:
            user.failed_logins += 1
            if user.failed_logins >= settings.login_max_failures:
                user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
                user.failed_logins = 0
                audit.record(db, request, "lockout", user.id, user.email)
            audit.record(db, request, "login_failed", user.id, user.email)
        else:
            audit.record(db, request, "login_failed", None, body.email)
        db.commit()
        raise AppError(401, "invalid_credentials", BAD_LOGIN)

    user.failed_logins, user.locked_until = 0, None
    if needs_rehash(user.password_hash):  # quietly upgrade old, weaker hashes
        user.password_hash = hash_password(body.password)
    audit.record(db, request, "login_ok", user.id, user.email)
    db.commit()
    return _session(user)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _public(user)


@router.post("/logout")
def logout(request: Request, session: tuple[User, dict] = Depends(get_session), db: Session = Depends(get_db)):
    """Stop this token working before it expires."""
    user, claims = session
    expires = datetime.fromtimestamp(claims["exp"], tz=timezone.utc).replace(tzinfo=None)
    db.merge(RevokedToken(jti=claims["jti"], expires_at=expires))
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < utcnow()))
    audit.record(db, request, "logout", user.id)
    db.commit()
    return {"signed_out": True}


@router.post("/logout-all")
def logout_all(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Every token this person has, on every device, stops working."""
    user.token_version += 1
    audit.record(db, request, "logout_all", user.id)
    db.commit()
    return {"signed_out_everywhere": True}


@router.post("/password")
def change_password(body: PasswordChangeIn, request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    hit("password", str(user.id), 5, 900)
    if not verify_password(body.current_password, user.password_hash):
        audit.record(db, request, "password_failed", user.id)
        db.commit()
        raise AppError(400, "wrong_password", "The current password is not right.")
    if verify_password(body.new_password, user.password_hash):
        raise AppError(422, "validation_error", "Choose a password you have not used just now.")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1  # every older sign-in stops working
    audit.record(db, request, "password_changed", user.id)
    db.commit()
    return _session(user)  # this device gets a fresh token and stays signed in


@router.get("/export")
def export_data(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everything kept about this person, as one file. It never holds the password, tokens or anyone else's data."""
    hit("export", str(user.id), 5, 3600)
    pref = db.get(Preference, user.id)
    analyses = db.scalars(select(Analysis).where(Analysis.user_id == user.id).order_by(Analysis.id)).all()
    record = db.scalars(select(AuditLog).where(AuditLog.actor_id == user.id).order_by(AuditLog.id.desc()).limit(200)).all()
    body = {
        "exported_at": iso(utcnow()),
        "account": {"email": user.email, "created_at": iso(user.created_at)},
        "settings": json.loads(pref.data) if pref else {},
        "analyses": [{"id": a.id, "title": a.title, "created_at": iso(a.created_at), "result": json.loads(a.result_json)} for a in analyses],
        "sign_in_record": [{"at": iso(r.at), "action": r.action, "address": r.ip} for r in record],
    }
    audit.record(db, request, "data_exported", user.id)
    db.commit()
    return Response(
        json.dumps(body, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="dipdetective-my-data.json"'},
    )


@router.post("/delete-account")
def delete_account(body: AccountDeleteIn, request: Request, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """Remove the account and everything saved under it. The password is asked for again, even though the person is signed in."""
    hit("account-delete", str(user.id), 5, 900)
    if not verify_password(body.password, user.password_hash):
        audit.record(db, request, "delete_failed", user.id)
        db.commit()
        raise AppError(400, "wrong_password", "The password is not right.")
    if user.is_admin:
        raise AppError(409, "not_allowed", "An admin account cannot be deleted here. Remove the admin role from the command line first.")
    uid, email = user.id, user.email
    for model in (Analysis, Upload, Preference):
        db.execute(delete(model).where(model.user_id == uid))
    # Sign-in records stay for their usual 180 days, but no longer say whose they were.
    db.execute(update(AuditLog).where(or_(AuditLog.actor_id == uid, AuditLog.target == email)).values(actor_id=None, target=""))
    db.delete(user)  # every token this person held stops working with it: the account it names is gone
    audit.record(db, request, "account_deleted", None)
    db.commit()
    return {"deleted": True}
