import pytest

from neurosignal_lab.config import ConfigurationError, Settings


def test_defaults_are_independent_of_process_environment(monkeypatch):
    monkeypatch.setenv("NEUROSIGNAL_PORT", "9000")
    assert Settings.from_env({}) == Settings(port=8000, log_level="INFO")


def test_environment_is_read_on_each_call(monkeypatch):
    monkeypatch.setenv("NEUROSIGNAL_PORT", "8123")
    monkeypatch.setenv("NEUROSIGNAL_LOG_LEVEL", " debug ")
    assert Settings.from_env() == Settings(port=8123, log_level="DEBUG")
    monkeypatch.setenv("NEUROSIGNAL_PORT", "8124")
    assert Settings.from_env().port == 8124


@pytest.mark.parametrize("value", ["", "secret-value", "8000.5", "0", "-1", "65536"])
def test_invalid_port_is_rejected_without_echoing_input(value):
    with pytest.raises(ConfigurationError, match="NEUROSIGNAL_PORT") as caught:
        Settings.from_env({"NEUROSIGNAL_PORT": value})
    assert "secret-value" not in str(caught.value)


@pytest.mark.parametrize("value", ["", "TRACE", "private-value"])
def test_invalid_log_level_is_rejected(value):
    with pytest.raises(ConfigurationError, match="NEUROSIGNAL_LOG_LEVEL"):
        Settings.from_env({"NEUROSIGNAL_LOG_LEVEL": value})


@pytest.mark.parametrize("port", [1, 65535])
def test_valid_port_boundaries(port):
    assert Settings.from_env({"NEUROSIGNAL_PORT": str(port)}).port == port


@pytest.mark.parametrize("port", [True, 8000.0, "8000", 0])
def test_direct_construction_cannot_bypass_validation(port):
    with pytest.raises(ConfigurationError):
        Settings(port=port)


def test_settings_are_immutable():
    from dataclasses import FrozenInstanceError

    settings = Settings()
    with pytest.raises(FrozenInstanceError):
        settings.port = 9000


def test_workspace_and_budgets(tmp_path):
    settings = Settings.from_env({"NEUROSIGNAL_WORKSPACE": str(tmp_path),
                                  "NEUROSIGNAL_MAX_FILE_BYTES": "100000",
                                  "NEUROSIGNAL_MAX_DECODED_BYTES": "200000"})
    assert settings.workspace == tmp_path
    assert settings.max_file_bytes == 100000
    assert settings.max_decoded_bytes == 200000


@pytest.mark.parametrize(("name", "value"), [
    ("NEUROSIGNAL_WORKSPACE", " "), ("NEUROSIGNAL_MAX_FILE_BYTES", "0"),
    ("NEUROSIGNAL_MAX_FILE_BYTES", "private"), ("NEUROSIGNAL_MAX_DECODED_BYTES", "-1"),
])
def test_invalid_phase2_settings(name, value):
    with pytest.raises(ConfigurationError):
        Settings.from_env({name: value})
