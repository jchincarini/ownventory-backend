"""Custom exception classes for the application."""

from fastapi import HTTPException, status


class OwnventoryException(HTTPException):
    """Base exception for Ownventory application."""

    def __init__(self, status_code: int, detail: str, headers: dict | None = None):
        super().__init__(status_code=status_code, detail=detail, headers=headers)


class NotFoundError(OwnventoryException):
    """Resource not found exception."""

    def __init__(self, resource: str, identifier: str | None = None):
        message = f"{resource} not found"
        if identifier:
            message += f": {identifier}"
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail=message)


class ValidationError(OwnventoryException):
    """Validation error exception."""

    def __init__(self, detail: str):
        super().__init__(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


class FeatureNotAvailableError(OwnventoryException):
    """Feature not available for user's plan."""

    def __init__(self, feature_code: str, message: str | None = None):
        detail = message or f"Feature '{feature_code}' is not available for your plan"
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            headers={"X-Feature-Code": feature_code, "X-Upgrade-URL": "/pricing"},
        )
        self.feature_code = feature_code


class LimitReachedError(OwnventoryException):
    """User has reached the limit for a feature."""

    def __init__(
        self,
        feature_code: str,
        current_usage: int,
        limit: int | str,
        message: str | None = None,
    ):
        detail = (
            message
            or f"Limit reached for '{feature_code}': {current_usage}/{limit} used"
        )
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            headers={
                "X-Feature-Code": feature_code,
                "X-Current-Usage": str(current_usage),
                "X-Limit": str(limit),
                "X-Upgrade-URL": "/pricing",
            },
        )
        self.feature_code = feature_code
        self.current_usage = current_usage
        self.limit = limit


class UnauthorizedError(OwnventoryException):
    """Unauthorized access exception."""

    def __init__(self, detail: str = "Not authenticated"):
        super().__init__(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


class ForbiddenError(OwnventoryException):
    """Forbidden access exception."""

    def __init__(self, detail: str = "Access forbidden"):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


class ConflictError(OwnventoryException):
    """Resource conflict exception."""

    def __init__(self, detail: str):
        super().__init__(status_code=status.HTTP_409_CONFLICT, detail=detail)
