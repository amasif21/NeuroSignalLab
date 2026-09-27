"""Supported local server launcher."""

import sys

from neurosignal_lab.config import ConfigurationError, Settings
from neurosignal_lab.logging_config import configure_logging


def main() -> None:
    try:
        settings = Settings.from_env()
    except ConfigurationError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        raise SystemExit(2) from None

    configure_logging(settings.log_level)
    # Import the web layer only at this composition boundary.
    import uvicorn
    from neurosignal_lab.api.app import create_app

    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=settings.port,
        workers=1,
        log_config=None,
        access_log=False,
        proxy_headers=False,
        server_header=False,
    )
