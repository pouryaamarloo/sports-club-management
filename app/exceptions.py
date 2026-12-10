"""Custom exceptions for the Sports Club Management System."""

from __future__ import annotations


class ClubError(Exception):
    """Base class for every expected (domain) error in the application."""


class ValidationError(ClubError):
    """Raised when user input or an operation's parameters are invalid."""


class AuthenticationError(ClubError):
    """Raised when login credentials are wrong or the account is inactive."""


class PermissionDeniedError(ClubError):
    """Raised when a user tries to access a resource that is not theirs."""


class NotFoundError(ClubError):
    """Raised when a requested entity does not exist."""


class DuplicateError(ClubError):
    """Raised when a unique value (e.g. username) already exists."""


class InsufficientBalanceError(ClubError):
    """Raised when the wallet balance cannot cover a payment."""


class StorageError(ClubError):
    """Raised when reading or writing a data file fails."""


class BackSignal(ClubError):
    """Internal signal used by the UI to go back to the previous menu.

    It is not an error for the user; it only controls menu navigation.
    """
