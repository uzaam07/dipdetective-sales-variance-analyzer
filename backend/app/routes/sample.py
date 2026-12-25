from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.config import settings
from app.database import get_db
from app.errors import AppError
from app.models import User
from app.routes.analyses import create_analysis, full
from app.schemas import ColumnMapping, SampleIn

router = APIRouter(prefix="/api/sample", tags=["sample"])

SAMPLE_MAPPING = ColumnMapping(date="Date", product="Product", region="Region", quantity="Quantity", revenue="Revenue")


@router.post("", status_code=201)
def use_sample(body: SampleIn | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    body = body or SampleIn()
    try:
        raw = settings.sample_csv.read_bytes()
    except OSError:
        raise AppError(500, "sample_missing", "The sample data file is missing on the server.") from None
    return full(create_analysis(db, user, raw, "sales_sample.csv", SAMPLE_MAPPING, body.period, body.currency))
