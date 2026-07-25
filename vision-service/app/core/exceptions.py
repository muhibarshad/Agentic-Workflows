class AppException(Exception):
    """
    Base exception for the entire vision-service.
    Har custom exception isi se inherit karega, taake middleware mein
    ek hi jagah 'except AppException' likh ke sab handle ho sakein.

    (Main `app/` service ke AppException jaisa hi contract — dono
    services ek jaisa {"error": "..."} JSON return karti hain.)
    """

    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class AuthError(AppException):
    """
    Missing ya galat X-API-Key ke liye. Vision-service internal
    microservice hai — shared-secret header se authenticate hoti hai.
    """

    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, status_code=401)


class ValidationError(AppException):
    """
    Business-logic level validation fail (Pydantic ke ilawa).
    Example: image dimension safety cap se zyada, ya corrupt base64.
    """

    def __init__(self, message: str = "Validation failed"):
        super().__init__(message, status_code=422)


class UnsupportedMediaError(AppException):
    """
    Jab uploaded file ka MIME type allowed image types mein na ho
    (e.g. koi PDF ya video bhej de). 415 = Unsupported Media Type.
    """

    def __init__(self, message: str = "Unsupported media type"):
        super().__init__(message, status_code=415)


class ExternalServiceError(AppException):
    """
    Jab OpenAI (ya koi aur upstream vision provider) fail ho jaye.
    502 = Bad Gateway — humari fault nahi, upstream ki hai.
    """

    def __init__(self, message: str = "External service error"):
        super().__init__(message, status_code=502)
