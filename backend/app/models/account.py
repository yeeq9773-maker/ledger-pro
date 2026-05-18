import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Boolean, DateTime, Enum as SAEnum, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(
        SAEnum("ASSET", "LIABILITY", "EQUITY", "REVENUE", "EXPENSE",
               name="account_type", create_constraint=True),
        nullable=False,
    )
    cash_flow_category: Mapped[str | None] = mapped_column(
        SAEnum("OPERATING", "INVESTING", "FINANCING",
               name="cash_flow_cat", create_constraint=True),
        nullable=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    lines: Mapped[list["JournalEntryLine"]] = relationship(back_populates="account")
