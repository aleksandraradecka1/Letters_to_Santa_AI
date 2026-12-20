"""Test application bootstrap and package foundation."""

import logging
import sys
from pathlib import Path

from letters_to_santa_ai.bootstrap import ApplicationBootstrapper

ROOT = Path(__file__).resolve().parents[1]


def test_bootstrapper_loads_config_logging_and_secrets() -> None:
    """Load configuration, install logging, and resolve secrets."""
    root = logging.getLogger()
    original_handlers = list(root.handlers)
    original_level = root.level
    try:
        context = ApplicationBootstrapper().bootstrap()
        assert context.config.model.tiers
        assert context.secrets is not None
        assert len(root.handlers) == 1
    finally:
        root.handlers = original_handlers
        root.setLevel(original_level)


def test_deployed_path_does_not_import_heavy_geo_packages() -> None:
    """Avoid importing osmnx and geopandas in the deployed application code."""
    ApplicationBootstrapper().bootstrap()
    assert "osmnx" not in sys.modules
    assert "geopandas" not in sys.modules
    for source_path in list((ROOT / "src").rglob("*.py")) + [ROOT / "app.py"]:
        source = source_path.read_text(encoding="utf-8")
        assert "import osmnx" not in source
        assert "import geopandas" not in source


def test_modules_use_logging_not_print() -> None:
    """Use module loggers and never print from application code."""
    for source_path in list((ROOT / "src").rglob("*.py")) + [ROOT / "app.py"]:
        source = source_path.read_text(encoding="utf-8")
        assert "logging.getLogger(__name__)" in source
        assert "print(" not in source


def test_required_packages_exist() -> None:
    """Provide the services, workflow, and clients subpackages."""
    import letters_to_santa_ai.clients
    import letters_to_santa_ai.services
    import letters_to_santa_ai.workflow

    assert letters_to_santa_ai.clients
    assert letters_to_santa_ai.services
    assert letters_to_santa_ai.workflow
