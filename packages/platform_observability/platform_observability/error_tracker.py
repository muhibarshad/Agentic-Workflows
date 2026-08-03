from abc import ABC, abstractmethod


class BaseErrorTracker(ABC):
    """
    Abstract interface for error tracking.
    Rest of each service depends on this contract, not on Sentry directly.
    """

    @abstractmethod
    def capture_exception(self, error: Exception) -> None:
        """Capture an unhandled exception with full stack trace."""
        pass

    @abstractmethod
    def capture_message(self, message: str, level: str = "info") -> None:
        """Capture a custom message (warning, info, etc.)."""
        pass
