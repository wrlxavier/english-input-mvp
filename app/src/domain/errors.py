"""Domain-level error types."""


class DomainError(Exception):
    """Base type for domain-level exceptions."""


class InvalidSessionIdError(DomainError):
    """Raised when a session identifier violates format or safety rules."""

    def __init__(self, value: str, reason: str = "invalid format") -> None:
        """Initialize the error with the offending value and reason."""
        self.value = value
        self.reason = reason
        super().__init__(f"Invalid session id '{value}': {reason}.")


class InvalidShadowingScoreError(DomainError):
    """Raised when a shadowing score falls outside the valid 0-100 range."""

    def __init__(self, value: object) -> None:
        """Initialize the error with the invalid shadowing percentage."""
        self.value = value
        super().__init__(
            f"Invalid shadowing score '{value}': must be a finite number "
            "between 0 and 100."
        )


class DuplicateSessionError(DomainError):
    """Raised when attempting to create or import an existing session."""

    def __init__(self, session_id: str) -> None:
        """Initialize the error with the duplicate session identifier."""
        self.session_id = session_id
        super().__init__(f"Session '{session_id}' already exists.")


class SessionNotFoundError(DomainError):
    """Raised when a requested study session does not exist."""

    def __init__(self, session_id: str) -> None:
        """Initialize the error with the missing session identifier."""
        self.session_id = session_id
        super().__init__(f"Session '{session_id}' was not found.")


class InvalidAudioExtensionError(DomainError):
    """Raised when an uploaded audio file uses an unsupported extension."""

    def __init__(self, extension: str, allowed: tuple[str, ...]) -> None:
        """Initialize the error with the rejected extension and allowed set."""
        self.extension = extension
        self.allowed = allowed
        allowed_list = ", ".join(allowed)
        super().__init__(
            f"Unsupported audio extension '{extension}'. Allowed: {allowed_list}."
        )
