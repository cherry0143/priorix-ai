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
