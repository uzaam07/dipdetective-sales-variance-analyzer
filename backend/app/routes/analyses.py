import hashlib
import json

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.engine import analyze, clean, parse_csv
from app.errors import AppError
from app.exporting import to_csv, to_pdf
from app.config import settings
from app.models import Analysis, Upload, User, iso
from app.ratelimit import hit
from app.schemas import AnalysisIn, ColumnMapping, PeriodIn

router = APIRouter(prefix="/api/analyses", tags=["analyses"])


def create_analysis(db: Session, user: User, raw: bytes, filename: str, mapping: ColumnMapping,
                    period: PeriodIn, currency: str, upload_id: str | None = None) -> Analysis:
    """Shared by the upload flow and the sample button.
    When `upload_id` is given, the upload is claimed and deleted in the same transaction, so a
    double tap cannot make two analyses from one upload."""
    hit("analyse", str(user.id), 60, 3600)
    saved = db.scalar(select(func.count()).select_from(Analysis).where(Analysis.user_id == user.id))
    if saved >= settings.max_saved_analyses:
        raise AppError(409, "too_many_analyses", f"You have {saved} saved analyses. Delete some old ones to add more.")
    df, parse_warnings = parse_csv(raw)
    tidy, warnings, stats = clean(df, mapping.model_dump())
    result = analyze(tidy, period.preset, period.model_dump(exclude={"preset"}), currency)
    result["warnings"] = parse_warnings + warnings
    result["data"] = stats
    row = Analysis(
        user_id=user.id,
        title=f"{filename}, {result['periods']['current']['label']}"[:300],
        currency=currency,
        direction=result["direction"],
        total_change=result["totals"]["total_change"],
        pct_change=result["totals"]["pct_change"],
        result_json=json.dumps(result, allow_nan=False),
    )
    db.add(row)
    if upload_id is not None:
        claimed = db.execute(delete(Upload).where(Upload.id == upload_id, Upload.user_id == user.id))
        if claimed.rowcount == 0:
            db.rollback()
            raise AppError(409, "duplicate_request", "This upload was already analysed. Open it from your history.")
    db.commit()
    return row


def full(row: Analysis) -> dict:
    return {"id": row.id, "title": row.title, "created_at": iso(row.created_at), **json.loads(row.result_json)}


def owned(db: Session, user: User, analysis_id: int) -> Analysis:
    row = db.scalar(select(Analysis).where(Analysis.id == analysis_id, Analysis.user_id == user.id))
    if row is None:
        raise AppError(404, "not_found", "That analysis does not exist.")
    return row


@router.post("", status_code=201)
def run_analysis(body: AnalysisIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    up = db.scalar(select(Upload).where(Upload.id == body.upload_id, Upload.user_id == user.id))
    if up is None:
        raise AppError(404, "upload_not_found", "This upload has expired. Upload the file again.")
    row = create_analysis(db, user, up.data, up.filename, body.mapping, body.period, body.currency, up.id)
    return full(row)  # the original file is not kept


@router.get("")
def list_analyses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Analysis.id, Analysis.title, Analysis.currency, Analysis.direction,
               Analysis.total_change, Analysis.pct_change, Analysis.created_at)
        .where(Analysis.user_id == user.id)
        .order_by(Analysis.created_at.desc(), Analysis.id.desc())
        .limit(settings.max_saved_analyses)  # the most a person can have, so none is ever out of reach
    ).all()
    return {"items": [
        {"id": r.id, "title": r.title, "currency": r.currency, "direction": r.direction,
         "total_change": r.total_change, "pct_change": r.pct_change, "created_at": iso(r.created_at)}
        for r in rows
    ]}


@router.get("/{analysis_id}")
def get_analysis(analysis_id: int, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A saved analysis never changes, so the browser may keep it and just ask 'still the same?'."""
    row = owned(db, user, analysis_id)
    etag = '"' + hashlib.sha256(f"{row.id}:{row.created_at.isoformat()}".encode()).hexdigest()[:20] + '"'
    headers = {"ETag": etag, "Cache-Control": "private, max-age=0, must-revalidate", "Vary": "Authorization"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return JSONResponse(full(row), headers=headers)


@router.delete("/{analysis_id}")
def delete_analysis(analysis_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, user, analysis_id))
    db.commit()
    return {"deleted": True}


@router.get("/{analysis_id}/export")
def export_analysis(
    analysis_id: int,
    fmt: str = Query("csv", alias="format", pattern="^(csv|pdf)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = owned(db, user, analysis_id)
    result = json.loads(row.result_json)
    if fmt == "pdf":
        content, media = to_pdf(row.title, result), "application/pdf"
    else:
        content, media = to_csv(row.title, result), "text/csv; charset=utf-8"
    disposition = f'attachment; filename="dipdetective-analysis-{row.id}.{fmt}"'
    return Response(content=content, media_type=media, headers={"Content-Disposition": disposition})
