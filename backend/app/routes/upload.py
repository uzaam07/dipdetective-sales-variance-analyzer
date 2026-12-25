import re
from datetime import timedelta

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.config import settings
from app.database import get_db
from app.engine import detect_columns, parse_csv
from app.errors import AppError
from app.models import Upload, User, utcnow
from app.ratelimit import hit

router = APIRouter(prefix="/api/uploads", tags=["uploads"])


@router.post("", status_code=201)
def upload_csv(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    hit("upload", str(user.id), 30, 3600)
    name = re.sub(r"[^\w .()-]", "_", (file.filename or "").replace("\\", "/").split("/")[-1]).strip()[:120]
    if not name.lower().endswith(".csv"):
        raise AppError(415, "wrong_file_type", "Only .csv files can be uploaded. Export your sales as CSV and try again.")
    data = file.file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        mb = settings.max_upload_bytes // (1024 * 1024)
        raise AppError(413, "file_too_large", f"The file is larger than {mb} MB. Remove old rows or split it and try again.")
    df, notes = parse_csv(data)

    db.execute(delete(Upload).where(Upload.created_at < utcnow() - timedelta(hours=2)))  # stale files
    mine = db.scalars(select(Upload.id).where(Upload.user_id == user.id).order_by(Upload.created_at)).all()
    if len(mine) >= settings.max_stored_uploads:  # keep the newest few, so nobody can fill the database
        db.execute(delete(Upload).where(Upload.id.in_(mine[: len(mine) - settings.max_stored_uploads + 1])))
    row = Upload(user_id=user.id, filename=name[:255], data=data)
    db.add(row)
    db.commit()
    preview = [{c: str(v)[:80] for c, v in r.items()} for r in df.head(5).to_dict("records")]
    return {
        "upload_id": row.id,
        "filename": row.filename,
        "row_count": int(len(df)),
        "columns": [str(c) for c in df.columns],
        "detected": detect_columns(df),
        "preview": preview,
        "warnings": notes,
    }
