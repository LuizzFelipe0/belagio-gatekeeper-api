"""License persistence model."""

from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Uuid, func
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from belagio_gatekeeper_api.database import Base

if TYPE_CHECKING:
    from belagio_gatekeeper_api.apps.models import App


class LicenseTerm(StrEnum):
    ONE_MONTH = "1_month"
    THREE_MONTHS = "3_months"
    SIX_MONTHS = "6_months"
    TWELVE_MONTHS = "12_months"
    LIFETIME = "lifetime"


class LicenseState(StrEnum):
    ISSUED = "issued"
    ACTIVE = "active"
    CANCELED = "canceled"


class License(Base):
    __tablename__ = "licenses"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    app_id: Mapped[UUID] = mapped_column(ForeignKey("apps.id", ondelete="RESTRICT"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    code_hint: Mapped[str] = mapped_column(String(8))
    term: Mapped[LicenseTerm] = mapped_column(
        SqlEnum(
            LicenseTerm,
            native_enum=False,
            values_callable=lambda enum_type: [item.value for item in enum_type],
        )
    )
    state: Mapped[LicenseState] = mapped_column(
        SqlEnum(
            LicenseState,
            native_enum=False,
            values_callable=lambda enum_type: [item.value for item in enum_type],
        ),
        default=LicenseState.ISSUED,
    )
    device_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    replacement_for_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("licenses.id", ondelete="SET NULL"), nullable=True
    )
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    canceled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    app: Mapped["App"] = relationship(back_populates="licenses")
