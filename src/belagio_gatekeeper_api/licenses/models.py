"""License persistence model."""

from calendar import monthrange
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from belagio_gatekeeper_api.database import Base, UTCDateTime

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
    device_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    issued_at: Mapped[datetime] = mapped_column(UTCDateTime(), server_default=func.now())
    redeemed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    canceled_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    app: Mapped["App"] = relationship(back_populates="licenses")

    @property
    def state(self) -> LicenseState:
        if self.canceled_at is not None:
            return LicenseState.CANCELED
        if self.redeemed_at is not None:
            return LicenseState.ACTIVE
        return LicenseState.ISSUED

    @property
    def expires_at(self) -> datetime | None:
        """Derive expiration from redemption time and the selected calendar-month term."""
        if self.redeemed_at is None or self.term == LicenseTerm.LIFETIME:
            return None

        months = {
            LicenseTerm.ONE_MONTH: 1,
            LicenseTerm.THREE_MONTHS: 3,
            LicenseTerm.SIX_MONTHS: 6,
            LicenseTerm.TWELVE_MONTHS: 12,
        }[self.term]
        month_index = self.redeemed_at.month - 1 + months
        year = self.redeemed_at.year + month_index // 12
        month = month_index % 12 + 1
        day = min(self.redeemed_at.day, monthrange(year, month)[1])
        return self.redeemed_at.replace(year=year, month=month, day=day)
