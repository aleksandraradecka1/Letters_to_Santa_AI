"""Load service secrets from the local environment or Streamlit Secrets."""

import logging
import os
from dataclasses import dataclass

from dotenv import load_dotenv

from letters_to_santa_ai.config import SecretsConfig

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Secrets:
    """Hold resolved external-service secrets, absent when not configured."""

    openrouter_api_key: str | None
    channel3_token: str | None

    @property
    def has_openrouter_api_key(self) -> bool:
        """Report whether the OpenRouter key is available."""
        return self.openrouter_api_key is not None

    @property
    def has_channel3_token(self) -> bool:
        """Report whether the Channel3 token is available."""
        return self.channel3_token is not None


class SecretsLoader:
    """Read secrets without failing when a key is missing."""

    def load(self, names: SecretsConfig) -> Secrets:
        """Load local .env values, environment variables, and Streamlit Secrets."""
        self._load_local_env()
        openrouter_api_key = self._read_secret(names.openrouter_api_key)
        channel3_token = self._read_secret(names.channel3_token)
        if openrouter_api_key is None:
            LOGGER.warning(
                "The OpenRouter key is missing; live letter reading is unavailable."
            )
        if channel3_token is None:
            LOGGER.warning(
                "The Channel 3 token is missing; live product search is unavailable."
            )
        return Secrets(
            openrouter_api_key=openrouter_api_key,
            channel3_token=channel3_token,
        )

    def _load_local_env(self) -> None:
        """Load local .env values when a local environment file exists."""
        load_dotenv()

    def _read_secret(self, name: str) -> str | None:
        """Read a secret from environment variables or Streamlit Secrets."""
        environment_value = os.environ.get(name)
        if environment_value:
            return environment_value
        return self._read_streamlit_secret(name)

    def _read_streamlit_secret(self, name: str) -> str | None:
        """Read a root-level Streamlit secret when running inside Streamlit."""
        try:
            import streamlit as st
            from streamlit.errors import StreamlitSecretNotFoundError
        except ImportError:
            return None
        try:
            value = st.secrets.get(name)
        except StreamlitSecretNotFoundError:
            return None
        except Exception:
            LOGGER.exception(
                "Streamlit Secrets could not be read; continuing without them."
            )
            return None
        if isinstance(value, str) and value:
            return value
        return None
