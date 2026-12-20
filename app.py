"""Run the Letters to Santa AI Streamlit entry script."""

import logging

import streamlit as st

from letters_to_santa_ai.bootstrap import (
    ApplicationBootstrapper,
    ApplicationContext,
)
from letters_to_santa_ai.ui.presenter import UiPresenter
from letters_to_santa_ai.ui.runtime import ServiceFactory, UiServices
from letters_to_santa_ai.ui.streamlit_app import SantaApp

LOGGER = logging.getLogger(__name__)


@st.cache_resource
def _load_application_context() -> ApplicationContext:
    """Create the application context once per process."""
    return ApplicationBootstrapper().bootstrap()


@st.cache_resource
def _load_services() -> UiServices:
    """Create the letter service and the demo catalogue once per process."""
    return ServiceFactory(_load_application_context()).build()


def main() -> None:
    """Start the application and render the visitor flow."""
    context = _load_application_context()
    SantaApp(_load_services(), UiPresenter(context.config)).run()


if __name__ == "__main__":
    main()
