"""Operational settings only; no scientific parameters or framework imports."""

from collections.abc import Mapping
from dataclasses import dataclass
import os
from pathlib import Path


class ConfigurationError(ValueError):
    """An operational setting is invalid; its message is safe for the console."""


@dataclass(frozen=True)
class Settings:
    port: int = 8000
    log_level: str = "INFO"
    workspace: Path = Path("workspace")
    max_file_bytes: int = 16 * 1024 * 1024
    max_decoded_bytes: int = 128 * 1024 * 1024

    def __post_init__(self) -> None:
        if not isinstance(self.workspace, Path):
            raise ConfigurationError("Workspace must be a pathlib.Path.")
        for value in (self.max_file_bytes, self.max_decoded_bytes):
            if type(value) is not int or value <= 0:
                raise ConfigurationError("Resource budgets must be positive integer byte counts.")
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
            file_bytes = int(values.get("NEUROSIGNAL_MAX_FILE_BYTES", str(16 * 1024 * 1024)))
            decoded_bytes = int(values.get("NEUROSIGNAL_MAX_DECODED_BYTES", str(128 * 1024 * 1024)))
        except ValueError:
            raise ConfigurationError(
                "NEUROSIGNAL_PORT and resource budgets must be integers."
            ) from None
        workspace = values.get("NEUROSIGNAL_WORKSPACE", "workspace")
        if not workspace.strip():
            raise ConfigurationError("NEUROSIGNAL_WORKSPACE must not be empty.")
        return cls(
            port=port,
            log_level=values.get("NEUROSIGNAL_LOG_LEVEL", "INFO").strip().upper(),
            workspace=Path(workspace).expanduser(),
            max_file_bytes=file_bytes,
            max_decoded_bytes=decoded_bytes,
        )
