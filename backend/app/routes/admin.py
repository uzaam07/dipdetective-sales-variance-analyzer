from datetime import timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.auth.dependencies import require_admin
from app.database import get_db
from app.errors import AppError
from app.models import Analysis, AuditLog, Upload, User, iso, utcnow
from app.ratelimit import hit

router = APIRouter(prefix="/api/admin", tags=["admin"])


def admin(request: Request, user: User = Depends(require_admin)) -> User:
    hit("admin", str(user.id), 120, 60)
    return user


@router.get("/overview")
def overview(user: User = Depends(admin), db: Session = Depends(get_db)):
    count = lambda col, *where: db.scalar(select(func.count(col)).where(*where)) or 0  # noqa: E731
    week = utcnow() - timedelta(days=7)
    return {
        "users": count(User.id),
        "active_users": count(User.id, User.is_active.is_(True)),
        "admins": count(User.id, User.is_admin.is_(True)),
        "signups_last_7_days": count(User.id, User.created_at >= week),
        "analyses": count(Analysis.id),
        "waiting_uploads": count(Upload.id),
    }


@router.get("/users")
def users(user: User = Depends(admin), db: Session = Depends(get_db)):
    made = select(Analysis.user_id, func.count(Analysis.id).label("n")).group_by(Analysis.user_id).subquery()
    rows = db.execute(
        select(User.id, User.email, User.created_at, User.is_admin, User.is_active, func.coalesce(made.c.n, 0))
        .outerjoin(made, made.c.user_id == User.id)
        .order_by(User.id)
        .limit(500)
    ).all()
    return {"items": [
        {"id": r[0], "email": r[1], "created_at": iso(r[2]), "is_admin": bool(r[3]), "is_active": bool(r[4]), "analyses": r[5]}
        for r in rows
    ]}


def _target(db: Session, actor: User, user_id: int) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise AppError(404, "not_found", "That user does not exist.")
    if target.id == actor.id:
        raise AppError(409, "not_allowed", "You cannot change your own account here.")
    if target.is_admin:
        raise AppError(409, "not_allowed", "Admin accounts are changed from the command line.")
    return target


@router.post("/users/{user_id}/deactivate")
def deactivate(user_id: int, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    target = _target(db, user, user_id)
    target.is_active = False
    target.token_version += 1  # signs them out everywhere right now
    audit.record(db, request, "admin_deactivate", user.id, target.email)
    db.commit()
    return {"id": target.id, "is_active": False}


@router.post("/users/{user_id}/activate")
def activate(user_id: int, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    target = _target(db, user, user_id)
    target.is_active = True
    audit.record(db, request, "admin_activate", user.id, target.email)
    db.commit()
    return {"id": target.id, "is_active": True}


@router.get("/audit")
def audit_log(limit: int = Query(100, ge=1, le=500), user: User = Depends(admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
    return {"items": [
        {"id": r.id, "at": iso(r.at), "actor_id": r.actor_id, "action": r.action, "target": r.target, "ip": r.ip}
        for r in rows
    ]}
