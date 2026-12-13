"""Tests for derived license lifecycle fields."""

import unittest
from datetime import UTC, datetime

from belagio_gatekeeper_api.apps.models import App  # noqa: F401
from belagio_gatekeeper_api.licenses.models import License, LicenseState, LicenseTerm


class LicensePropertiesTests(unittest.TestCase):
    def test_unredeemed_license_is_issued_without_expiration(self) -> None:
        license_record = License(term=LicenseTerm.ONE_MONTH)

        self.assertEqual(license_record.state, LicenseState.ISSUED)
        self.assertIsNone(license_record.expires_at)

    def test_redeemed_license_expiration_uses_calendar_month_and_clamps_month_end(self) -> None:
        license_record = License(
            term=LicenseTerm.ONE_MONTH,
            redeemed_at=datetime(2026, 1, 31, 12, 0, tzinfo=UTC),
        )

        self.assertEqual(license_record.state, LicenseState.ACTIVE)
        self.assertEqual(license_record.expires_at, datetime(2026, 2, 28, 12, 0, tzinfo=UTC))

    def test_leap_year_month_end_is_preserved_when_possible(self) -> None:
        license_record = License(
            term=LicenseTerm.ONE_MONTH,
            redeemed_at=datetime(2024, 1, 31, 12, 0, tzinfo=UTC),
        )

        self.assertEqual(license_record.expires_at, datetime(2024, 2, 29, 12, 0, tzinfo=UTC))

    def test_lifetime_license_does_not_expire(self) -> None:
        license_record = License(
            term=LicenseTerm.LIFETIME,
            redeemed_at=datetime(2026, 1, 31, 12, 0, tzinfo=UTC),
        )

        self.assertIsNone(license_record.expires_at)

    def test_canceled_license_state_takes_precedence_over_redemption(self) -> None:
        license_record = License(
            term=LicenseTerm.THREE_MONTHS,
            redeemed_at=datetime(2026, 1, 1, tzinfo=UTC),
            canceled_at=datetime(2026, 1, 2, tzinfo=UTC),
        )

        self.assertEqual(license_record.state, LicenseState.CANCELED)


if __name__ == "__main__":
    unittest.main()
