from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Integer, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.user import utc_now


class LearnedModel(Base):
    """One retraining of the suggestion model on visitors' choices, accepted or not. Kept here because the server's disk is temporary."""

    __tablename__ = "learned_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    report: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    weights: Mapped[bytes | None] = mapped_column(LargeBinary)  # only for the newest accepted model
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
