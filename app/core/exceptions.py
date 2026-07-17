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
