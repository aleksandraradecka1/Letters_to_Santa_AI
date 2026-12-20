"""Run the Letters to Santa AI Streamlit entry script."""

import logging

from letters_to_santa_ai.bootstrap import ApplicationBootstrapper

LOGGER = logging.getLogger(__name__)


def main() -> None:
    """Start the application and initialize runtime settings."""
    ApplicationBootstrapper().bootstrap()


if __name__ == "__main__":
    main()
