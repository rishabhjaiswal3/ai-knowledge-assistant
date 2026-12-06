


class AppError(Exception):
    """Base class for application-specific exceptions."""
    status_code: int = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

class AuthenticationError(AppError):
    """Exception raised for authentication errors."""
    status_code: int = 401

class PermissionDeniedError(AppError):
    """Exception raised for permission denied errors."""
    status_code: int = 403

class NotFoundError(AppError):
    """Exception raised for not found errors."""
    status_code: int = 404

class ConflictError(AppError):
    """Exception raised for conflict errors."""
    status_code: int = 409

class RateLimitExceededError(AppError):
    """Exception raised for rate limit exceeded errors."""
    status_code: int = 429



class InvalidFileError(AppError):
    """The uploaded file is not acceptable (not a PDF, corrupt, too many pages...)."""
    status_code: int = 400


class FileTooLargeError(AppError):
    """The uploaded file is bigger than the allowed size."""
    status_code: int = 413



class ServiceUnavailableError(AppError):
    """A dependency (Bedrock, ...) failed. Safe, generic message for the user."""
    status_code: int = 503
