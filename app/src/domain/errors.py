"""Domain-level error types."""


class DomainError(Exception):
    """Base type for domain-level exceptions."""


class InvalidStudyMaterialError(DomainError):
    """Raised when study material or dialogue turn invariants are violated."""
