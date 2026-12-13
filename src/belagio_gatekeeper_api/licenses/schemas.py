"""API contracts for license operations."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from belagio_gatekeeper_api.licenses.models import LicenseState, LicenseTerm


class LicenseIssue(BaseModel):
    app_id: UUID
    term: LicenseTerm
    notes: str | None = Field(default=None, max_length=500)
    replacement_for_id: UUID | None = None


class LicenseCancel(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class LicenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    app_id: UUID
    term: LicenseTerm
    state: LicenseState
    code_hint: str
    notes: str | None
    issued_at: datetime
    redeemed_at: datetime | None
    expires_at: datetime | None
    canceled_at: datetime | None
    cancellation_reason: str | None


class LicenseIssued(LicenseRead):
    code: str


class LicenseRedemption(BaseModel):
    code: str = Field(min_length=12, max_length=100)
    app_slug: str = Field(min_length=2, max_length=80)
    device_id: str = Field(min_length=8, max_length=200)


class LicenseValidation(BaseModel):
    code: str = Field(min_length=12, max_length=100)
    app_slug: str = Field(min_length=2, max_length=80)
    device_id: str = Field(min_length=8, max_length=200)


class ValidationReason(StrEnum):
    VALID = "valid"
    INVALID_CODE = "invalid_code"
    WRONG_APP = "wrong_app"
    WRONG_DEVICE = "wrong_device"
    CANCELED = "canceled"
    EXPIRED = "expired"


class LicenseEntitlement(BaseModel):
    valid: bool
    reason: ValidationReason
    license_id: UUID | None = None
    term: LicenseTerm | None = None
    expires_at: datetime | None = None
    checked_at: datetime
    refresh_after: datetime | None = None
    offline_until: datetime | None = None
    offline_token: str | None = None
