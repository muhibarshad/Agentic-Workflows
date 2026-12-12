class AppException(Exception):
    """
    Base exception for the entire application.
    Har custom exception isi se inherit karega, taake
    middleware mein ek hi jagah 'except AppException' likh ke
    sab handle ho sakein.
    """

    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class NotFoundError(AppException):
    """
    Jab koi resource (user, website, page) DB mein na mile.
    """

    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, status_code=404)


class AuthError(AppException):
    """
    Login fail, invalid token, ya wrong credentials ke liye.
    """

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, status_code=401)


class PermissionDeniedError(AppException):
    """
    User authenticated to hai, lekin us resource ka access nahi rakhta.
    Example: kisi aur ki website delete karne ki koshish.
    """

    def __init__(self, message: str = "Permission denied"):
        super().__init__(message, status_code=403)


class DuplicateError(AppException):
    """
    Jab unique constraint violate ho — jaise same email se dobara signup.
    """

    def __init__(self, message: str = "Resource already exists"):
        super().__init__(message, status_code=409)


class ValidationError(AppException):
    """
    Business-logic level validation fail (Pydantic ke ilawa).
    Example: crawl depth allowed range se zyada.
    """

    def __init__(self, message: str = "Validation failed"):
        super().__init__(message, status_code=422)


class ExternalServiceError(AppException):
    """
    Jab OpenAI, Qdrant, ya Crawl4AI jaisi external service fail ho jaye.
    """

    def __init__(self, message: str = "External service error"):
        super().__init__(message, status_code=502)


# =====================================================
# Phase 1: Multi-tenancy / Policy Exceptions
# =====================================================


class PolicyViolationError(AppException):
    """
    Jab koi agent action business policy ko violate kare.
    Example: discount limit se zyada discount approve karna.
    Phase 4+ mein policy engine isay raise karegi.
    """

    def __init__(self, message: str = "Action violates business policy"):
        super().__init__(message, status_code=403)


class ApprovalRequiredError(AppException):
    """
    Jab koi action human approval ke bagair execute nahi ho sakta.
    Is exception ka data mein approval_request_id hoga taake
    frontend user ko approval queue pe redirect kar sake.
    """

    def __init__(self, message: str = "Human approval required for this action"):
        super().__init__(message, status_code=428)



class RateLimitError(AppException):
    """Too many attempts (e.g. login brute-force protection)."""

    def __init__(self, message: str = "Too many requests"):
        super().__init__(message, status_code=429)


class ConflictError(AppException):
    """State conflict — e.g. deciding an approval that is no longer pending."""

    def __init__(self, message: str = "Resource state conflict"):
        super().__init__(message, status_code=409)
