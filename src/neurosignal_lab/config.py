"""Operational settings only; no scientific parameters or framework imports."""

from collections.abc import Mapping
from dataclasses import dataclass
import os


class ConfigurationError(ValueError):
    """An operational setting is invalid; its message is safe for the console."""


@dataclass(frozen=True)
class Settings:
    port: int = 8000
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise ConfigurationError("NEUROSIGNAL_PORT must be an integer from 1 to 65535.")
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ConfigurationError(
                "NEUROSIGNAL_LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR, or CRITICAL."
            )

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Settings":
        """Read settings at startup, never at module import. No .env auto-loading."""
        values = os.environ if environ is None else environ
        try:
            port = int(values.get("NEUROSIGNAL_PORT", "8000"))
        except ValueError:
            raise ConfigurationError(
                "NEUROSIGNAL_PORT must be an integer from 1 to 65535."
            ) from None
        return cls(
            port=port,
            log_level=values.get("NEUROSIGNAL_LOG_LEVEL", "INFO").strip().upper(),
        )
