"""Domain exceptions mapped to structured API error responses."""
from __future__ import annotations


class PriorixError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, details: dict | list | None = None):
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(PriorixError):
    status_code = 404
    code = "not_found"


class NotSignedInError(PriorixError):
    status_code = 401
    code = "not_signed_in"


class InvalidCredentialsError(PriorixError):
    status_code = 401
    code = "invalid_credentials"


class ConfirmIdentityError(PriorixError):
    status_code = 403
    code = "confirm_identity"


class ForbiddenError(PriorixError):
    status_code = 403
    code = "forbidden"


class TooManyAttemptsError(PriorixError):
    status_code = 429
    code = "too_many_attempts"


class ConflictError(PriorixError):
    status_code = 409
    code = "conflict"


class InvalidInputError(PriorixError):
    status_code = 422
    code = "invalid_input"


class PayloadTooLargeError(PriorixError):
    status_code = 413
    code = "payload_too_large"


class UnavailableError(PriorixError):
    """A model, metric or dependency needed for the request is not available."""

    status_code = 503
    code = "service_unavailable"


class ArtifactError(PriorixError):
    status_code = 503
    code = "model_artifact_invalid"
