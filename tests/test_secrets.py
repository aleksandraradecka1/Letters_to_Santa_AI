"""Test local and Streamlit secret loading."""

import sys
from types import SimpleNamespace

import pytest

import letters_to_santa_ai.secrets as secrets_module
from letters_to_santa_ai.config import SecretsConfig
from letters_to_santa_ai.secrets import Secrets, SecretsLoader

NAMES = SecretsConfig(
    openrouter_api_key="OPENROUTER_API_KEY",
    channel3_token="CHANNEL3_TOKEN",
)


@pytest.fixture
def disable_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent tests from reading the repository .env file."""
    monkeypatch.setattr(secrets_module, "load_dotenv", lambda: False)
    monkeypatch.delenv(NAMES.openrouter_api_key, raising=False)
    monkeypatch.delenv(NAMES.channel3_token, raising=False)


def test_loads_secrets_from_environment(
    disable_dotenv: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read configured secret names from environment variables."""
    monkeypatch.setenv(NAMES.openrouter_api_key, "openrouter-value")
    monkeypatch.setenv(NAMES.channel3_token, "channel3-value")
    secrets = SecretsLoader().load(NAMES)
    assert secrets.openrouter_api_key == "openrouter-value"
    assert secrets.channel3_token == "channel3-value"
    assert secrets.has_openrouter_api_key
    assert secrets.has_channel3_token


def test_missing_secrets_are_none(
    disable_dotenv: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Return absent secrets without failing."""
    monkeypatch.setitem(
        sys.modules, "streamlit", SimpleNamespace(secrets={})
    )
    secrets = SecretsLoader().load(NAMES)
    assert secrets == Secrets(openrouter_api_key=None, channel3_token=None)
    assert not secrets.has_openrouter_api_key
    assert not secrets.has_channel3_token


def test_loads_secrets_from_streamlit_secrets(
    disable_dotenv: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fall back to root-level Streamlit Secrets when env vars are absent."""
    fake_streamlit = SimpleNamespace(
        secrets={
            NAMES.openrouter_api_key: "streamlit-openrouter",
            NAMES.channel3_token: "streamlit-channel3",
        }
    )
    monkeypatch.setitem(sys.modules, "streamlit", fake_streamlit)
    secrets = SecretsLoader().load(NAMES)
    assert secrets.openrouter_api_key == "streamlit-openrouter"
    assert secrets.channel3_token == "streamlit-channel3"


def test_calls_local_env_loader(
    disable_dotenv: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Invoke python-dotenv once before reading environment values."""
    calls: list[bool] = []

    def fake_load_dotenv() -> bool:
        """Record that dotenv loading was requested."""
        calls.append(True)
        return True

    monkeypatch.setattr(secrets_module, "load_dotenv", fake_load_dotenv)
    monkeypatch.setitem(sys.modules, "streamlit", SimpleNamespace(secrets={}))
    SecretsLoader().load(NAMES)
    assert calls == [True]
