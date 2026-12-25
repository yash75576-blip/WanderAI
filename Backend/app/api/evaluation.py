import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.models.user import User
from app.recommender.evaluate import REPORT

router = APIRouter()


@router.get("")
def read_evaluation(current_user: Annotated[User, Depends(get_current_user)]) -> dict[str, Any]:
    """The saved output of `python -m app.recommender.evaluate`."""
    if not REPORT.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Run the evaluation first")
    return json.loads(REPORT.read_text(encoding="utf-8"))
