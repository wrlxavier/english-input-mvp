"""Application-level errors for external port orchestration."""


class ApplicationError(Exception):
    """Base exception for application-layer orchestration failures."""


class AudioConfigurationError(ApplicationError):
    """Raised when audio synthesis credentials or voice slots are misconfigured."""


class AudioSynthesisError(ApplicationError):
    """Raised when upstream TTS synthesis or audio assembly fails."""
