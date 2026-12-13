"""Test the application entry point."""

from letters_to_santa_ai.main import main


def test_main_runs() -> None:
    """Run the entry point without raising."""
    main()
