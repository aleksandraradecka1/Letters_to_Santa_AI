"""Run the Letters to Santa AI Streamlit entry script."""

import logging

import streamlit as st

from letters_to_santa_ai.bootstrap import ApplicationBootstrapper, ApplicationContext

LOGGER = logging.getLogger(__name__)


@st.cache_resource
def _load_application_context() -> ApplicationContext:
    """Create the application context once per process."""
    return ApplicationBootstrapper().bootstrap()


def main() -> None:
    """Start the application and initialize runtime settings once."""
    _load_application_context()


if __name__ == "__main__":
    main()
