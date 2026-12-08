"""Explicit result objects for security-sensitive operations (ARCH-09).

Cerberus never signals a security operation's outcome with a bare boolean or by
raising for expected failures. Expected failures are values; unexpected programmer
errors still raise.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast


@dataclass(frozen=True, slots=True)
class OperationError:
    """A machine-readable failure attached to an :class:`OperationResult`."""

    code: str
    message: str
    detail: str | None = None
    retryable: bool = False

    def __post_init__(self) -> None:
        if not self.code or not self.code.strip():
            raise ValueError("code must be a non-empty string")
        if not self.message or not self.message.strip():
            raise ValueError("message must be a non-empty string")


class OperationCancelled(Exception):
    """Raised when a caller's cancellation token aborts an operation."""


class OperationFailure(Exception):
    """Raised by :meth:`OperationResult.unwrap` when the result is a failure."""

    def __init__(self, error: OperationError) -> None:
        self.error = error
        super().__init__(f"[{error.code}] {error.message}")


@dataclass(frozen=True, slots=True)
class OperationResult[T]:
    """Success carries a value; failure carries an :class:`OperationError`.

    A successful operation may legitimately carry ``None`` (for example an update
    that produces no value). Therefore ``ok`` is defined as "no error", and setting
    both a value and an error is rejected at construction time.
    """

    value: T | None = None
    error: OperationError | None = None

    def __post_init__(self) -> None:
        if self.error is not None and self.value is not None:
            raise ValueError("an OperationResult cannot carry both value and error")

    @property
    def ok(self) -> bool:
        return self.error is None

    @classmethod
    def success(cls, value: T | None = None) -> OperationResult[T]:
        return cls(value=value)

    @classmethod
    def failure(
        cls,
        code: str,
        message: str,
        *,
        detail: str | None = None,
        retryable: bool = False,
    ) -> OperationResult[T]:
        return cls(
            error=OperationError(
                code=code,
                message=message,
                detail=detail,
                retryable=retryable,
            )
        )

    def unwrap(self) -> T:
        if self.error is not None:
            raise OperationFailure(self.error)
        return cast(T, self.value)
