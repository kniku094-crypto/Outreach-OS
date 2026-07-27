"""Custom exceptions used across Outreach OS."""


class OutreachOSError(Exception):
    """Base exception for application errors."""


class ConfigurationError(OutreachOSError):
    """Raised when configuration is missing or invalid."""


class DatabaseError(OutreachOSError):
    """Raised when database operations fail."""


class ValidationError(OutreachOSError):
    """Raised when user input or imported data is invalid."""
