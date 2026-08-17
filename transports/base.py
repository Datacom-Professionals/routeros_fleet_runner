"""Abstract transport contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


class TransportError(RuntimeError):
    """Sanitized transport failure safe to persist."""

    def __init__(self, message: str, *, timed_out: bool = False) -> None:
        super().__init__(message)
        self.timed_out = timed_out


@dataclass(frozen=True)
class ExecutionResult:
    """Captured terminal session."""

    output: str
    stderr: str
    success: bool
    error: str | None = None


class RouterTransport(ABC):
    """Protocol-independent router command transport."""

    @abstractmethod
    def connect(self) -> None:
        """Open and authenticate a connection."""

    @abstractmethod
    def execute(self, script: str) -> ExecutionResult:
        """Execute a script without rewriting its content."""

    @abstractmethod
    def disconnect(self) -> None:
        """Close all transport resources."""

    def __enter__(self) -> "RouterTransport":
        self.connect()
        return self

    def __exit__(self, *_args: object) -> None:
        self.disconnect()
