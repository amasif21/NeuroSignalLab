"""Console logging configured only by the executable entry point."""

from logging.config import dictConfig


def configure_logging(level: str) -> None:
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "console": {
                    "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "stream": "ext://sys.stderr",
                    "formatter": "console",
                }
            },
            "loggers": {
                name: {"handlers": ["console"], "level": level, "propagate": False}
                for name in ("neurosignal_lab", "uvicorn")
            },
        }
    )
