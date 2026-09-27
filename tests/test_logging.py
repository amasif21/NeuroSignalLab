import subprocess
import sys


def test_logging_setup_is_repeatable_and_respects_level():
    # Isolate logger configuration from pytest's own capture handlers.
    probe = """
import logging
from neurosignal_lab.logging_config import configure_logging
configure_logging('WARNING')
configure_logging('WARNING')
logger = logging.getLogger('neurosignal_lab.api')
logger.info('hidden-information')
logger.warning('one-warning')
logging.getLogger('uvicorn.error').error('server-error')
"""
    result = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert "hidden-information" not in result.stderr
    assert result.stderr.count("one-warning") == 1
    assert "WARNING neurosignal_lab.api" in result.stderr
    assert "ERROR uvicorn.error server-error" in result.stderr
