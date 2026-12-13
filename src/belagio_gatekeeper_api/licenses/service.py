"""Business rules for issuing, redeeming, and validating licenses."""

import hashlib
import secrets
from calendar import monthrange
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from sqlalchemy.orm import Session

from belagio_gatekeeper_api.apps.models import App
from belagio_gatekeeper_api.apps.repository import AppRepository
from belagio_gatekeeper_api.core.config import get_settings
from belagio_gatekeeper_api.exceptions import (
    ConflictError,
    InvalidLicenseError,
    ResourceNotFoundError,
)
from belagio_gatekeeper_api.licenses.models import License, LicenseState, LicenseTerm
from belagio_gatekeeper_api.licenses.repository import LicenseRepository
from belagio_gatekeeper_api.licenses.schemas import (
    LicenseEntitlement,
    LicenseIssue,
    ValidationReason,
)

_MONTHS_BY_TERM = {
    LicenseTerm.ONE_MONTH: 1,
    LicenseTerm.THREE_MONTHS: 3,
    LicenseTerm.SIX_MONTHS: 6,
    LicenseTerm.TWELVE_MONTHS: 12,
}
_OFFLINE_GRACE = timedelta(days=14)
_REFRESH_INTERVAL = timedelta(days=7)


def _normalized_code(code: str) -> str:
    return "".join(code.upper().split())


def _code_hash(code: str) -> str:
    return hashlib.sha256(_normalized_code(code).encode("utf-8")).hexdigest()


def _device_hash(device_id: str) -> str:
    return hashlib.sha256(device_id.strip().encode("utf-8")).hexdigest()


def _generate_code() -> str:
    raw = secrets.token_hex(16).upper()
    return "BGK-" + "-".join(raw[index : index + 4] for index in range(0, len(raw), 4))


def _add_calendar_months(value: datetime, months: int) -> datetime:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


class LicenseService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = LicenseRepository(session)
        self.apps = AppRepository(session)

    def list_licenses(self, app_id: UUID | None = None) -> list[License]:
        return self.repository.list(app_id)

    def issue(self, data: LicenseIssue) -> tuple[License, str]:
        app = self.apps.get(data.app_id)
        if app is None:
            raise ResourceNotFoundError("App not found")
        if not app.is_active:
            raise ConflictError("Cannot issue a license for an inactive app")
        if (
            data.replacement_for_id is not None
            and self.repository.get(data.replacement_for_id) is None
        ):
            raise ResourceNotFoundError("License being replaced was not found")

        code = _generate_code()
        license = License(
            app_id=data.app_id,
            code_hash=_code_hash(code),
            code_hint=code[-4:],
            term=data.term,
            notes=data.notes,
            replacement_for_id=data.replacement_for_id,
        )
        self.repository.add(license)
        self.session.commit()
        self.session.refresh(license)
        return license, code

    def cancel(self, license_id: UUID, reason: str) -> License:
        license = self._get_license(license_id)
        if license.state == LicenseState.CANCELED:
            raise ConflictError("License is already canceled")
        license.state = LicenseState.CANCELED
        license.canceled_at = datetime.now(UTC)
        license.cancellation_reason = reason
        self.session.commit()
        self.session.refresh(license)
        return license

    def redeem(self, code: str, app_slug: str, device_id: str) -> LicenseEntitlement:
        license = self.repository.get_by_code_hash(_code_hash(code), lock=True)
        if license is None:
            raise InvalidLicenseError("License code is invalid")
        app = self.apps.get_by_slug(app_slug)
        if app is None or not app.is_active or license.app_id != app.id:
            raise InvalidLicenseError("License code is not valid for this app")
        if license.state == LicenseState.CANCELED:
            raise InvalidLicenseError("License has been canceled")

        fingerprint = _device_hash(device_id)
        now = datetime.now(UTC)
        if license.state == LicenseState.ISSUED:
            license.state = LicenseState.ACTIVE
            license.device_hash = fingerprint
            license.redeemed_at = now
            months = _MONTHS_BY_TERM.get(license.term)
            license.expires_at = _add_calendar_months(now, months) if months is not None else None
            self.session.commit()
            self.session.refresh(license)
        elif license.device_hash != fingerprint:
            raise ConflictError("License has already been redeemed on another device")

        return self._entitlement(license, app, fingerprint, now)

    def validate(self, code: str, app_slug: str, device_id: str) -> LicenseEntitlement:
        now = datetime.now(UTC)
        license = self.repository.get_by_code_hash(_code_hash(code))
        if license is None:
            return self._invalid(ValidationReason.INVALID_CODE, now)
        app = self.apps.get_by_slug(app_slug)
        if app is None or license.app_id != app.id:
            return self._invalid(ValidationReason.WRONG_APP, now)
        if license.state == LicenseState.CANCELED:
            return self._invalid(ValidationReason.CANCELED, now, license)
        if license.state != LicenseState.ACTIVE:
            return self._invalid(ValidationReason.INVALID_CODE, now, license)
        fingerprint = _device_hash(device_id)
        if license.device_hash != fingerprint:
            return self._invalid(ValidationReason.WRONG_DEVICE, now, license)
        if license.expires_at is not None and now >= license.expires_at:
            return self._invalid(ValidationReason.EXPIRED, now, license)
        if not app.is_active:
            return self._invalid(ValidationReason.CANCELED, now, license)
        return self._entitlement(license, app, fingerprint, now)

    def _entitlement(
        self, license: License, app: App, fingerprint: str, now: datetime
    ) -> LicenseEntitlement:
        if license.expires_at is not None and now >= license.expires_at:
            return self._invalid(ValidationReason.EXPIRED, now, license)
        offline_until = now + _OFFLINE_GRACE
        if license.expires_at is not None:
            offline_until = min(offline_until, license.expires_at)
        token = jwt.encode(
            {
                "sub": str(license.id),
                "app": app.slug,
                "device": fingerprint,
                "term": license.term.value,
                "license_expires_at": (
                    license.expires_at.isoformat() if license.expires_at is not None else None
                ),
                "offline_until": offline_until.isoformat(),
                "iat": now,
                "exp": offline_until,
            },
            get_settings().license_signing_private_key.replace("\\n", "\n"),
            algorithm="EdDSA",
        )
        return LicenseEntitlement(
            valid=True,
            reason=ValidationReason.VALID,
            license_id=license.id,
            term=license.term,
            expires_at=license.expires_at,
            checked_at=now,
            refresh_after=now + _REFRESH_INTERVAL,
            offline_until=offline_until,
            offline_token=token,
        )

    @staticmethod
    def _invalid(
        reason: ValidationReason, now: datetime, license: License | None = None
    ) -> LicenseEntitlement:
        return LicenseEntitlement(
            valid=False,
            reason=reason,
            license_id=license.id if license else None,
            term=license.term if license else None,
            expires_at=license.expires_at if license else None,
            checked_at=now,
        )

    def _get_license(self, license_id: UUID) -> License:
        license = self.repository.get(license_id)
        if license is None:
            raise ResourceNotFoundError("License not found")
        return license
