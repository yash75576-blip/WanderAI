import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.recommender.evaluate import REPORT
from app.recommender.learning import CHECK
from app.recommender.learning import status as learning_status

router = APIRouter()


@router.get("")
def read_evaluation(
    current_user: Annotated[User, Depends(get_current_user)], db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    """The saved output of `python -m app.recommender.evaluate`, and how learning from visitors is going."""
    if not REPORT.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Run the evaluation first")
    simulated = json.loads(CHECK.read_text(encoding="utf-8")) if CHECK.is_file() else []
    return {**json.loads(REPORT.read_text(encoding="utf-8")), "learning": {**learning_status(db), "simulated": simulated}}
