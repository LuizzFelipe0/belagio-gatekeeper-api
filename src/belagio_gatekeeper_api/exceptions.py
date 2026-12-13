"""Domain exceptions translated to HTTP responses by the API layer."""


class GatekeeperError(Exception):
    """Base exception for expected business-rule failures."""


class ResourceNotFoundError(GatekeeperError):
    """Requested app or license does not exist."""


class ConflictError(GatekeeperError):
    """Requested operation conflicts with the current resource state."""


class InvalidLicenseError(GatekeeperError):
    """License cannot be redeemed or validated."""
