from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, created_at_col, uuid_pk


class SupportRequest(Base):
    __tablename__ = "support_requests"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    category: Mapped[str] = mapped_column(String(24))
    subject: Mapped[str] = mapped_column(String(120))
    message: Mapped[str] = mapped_column(String(4000))
    contact_email: Mapped[str | None] = mapped_column(String(320))
    app_version: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(12), default="open", server_default="open")
    created_at: Mapped[datetime] = created_at_col()
    __table_args__ = (
        CheckConstraint(
            "category in ('account','billing','maps','crowds','content','privacy','creator','other')", name="category"
        ),
        CheckConstraint("status in ('open','in_progress','closed')", name="status"),
    )
