import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models import Preference, User, utcnow
from app.schemas import PreferencesIn

router = APIRouter(prefix="/api/preferences", tags=["preferences"])

DEFAULTS = {"theme": "system", "currency": "INR", "period": "month"}


def _stored(db: Session, user: User) -> dict:
    row = db.get(Preference, user.id)
    try:
        return json.loads(row.data) if row else {}
    except ValueError:
        return {}


@router.get("")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {**DEFAULTS, **_stored(db, user)}


@router.put("")
def save_preferences(body: PreferencesIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stored = _stored(db, user)
    stored.update(body.model_dump(exclude_none=True))
    db.merge(Preference(user_id=user.id, data=json.dumps(stored), updated_at=utcnow()))
    db.commit()
    return {**DEFAULTS, **stored}
