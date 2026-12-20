"""Test typed configuration loading and validation."""

from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from letters_to_santa_ai.config import ConfigError, ConfigLoader


def _write_mutated_config(
    tmp_path: Path, mutator: Callable[[dict[str, object]], None]
) -> Path:
    """Write a temporary config produced by a mutation callback."""
    source = Path(__file__).resolve().parents[1] / "config.yaml"
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    mutator(data)
    target = tmp_path / "config.yaml"
    target.write_text(yaml.safe_dump(data), encoding="utf-8")
    return target


def test_loads_repository_config() -> None:
    """Load the repository configuration into typed dataclasses."""
    config = ConfigLoader().load()
    assert config.model.tiers == (
        "openai/gpt-6-luna",
        "google/gemini-3.5-flash",
        "openai/gpt-6.2-sol",
    )
    assert config.model.max_completion_tokens == 1500
    assert config.model.prompt_tokens_max == 20000
    assert config.model.cap_per_letter_usd == 0.11
    assert config.model.reasoning_effort == "low"
    assert config.model.base_url == "https://openrouter.ai/api/v1"
    assert "Santa" in config.model.system_prompt
    assert "geocoding_address" in config.model.system_prompt
    assert "building number" in config.model.system_prompt
    assert "apartment" in config.model.system_prompt
    assert "character-for-character" in config.model.system_prompt
    assert "as the letter writes them" not in config.model.system_prompt
    assert config.model.unusable_finish_reasons == ("length", "content_filter")
    assert config.model.provider.require_parameters is True
    assert config.model.provider.sort == "price"
    assert len(config.model.provider.max_price) == len(config.model.tiers)
    assert config.model.provider.max_price[0].prompt == 0.10
    assert config.model.provider.max_price[0].completion == 0.50
    assert config.model.provider.max_price[0].request == 0
    assert config.safety.max_letters_per_submission == 10
    assert config.safety.max_toys_per_letter == 5
    assert config.safety.max_distinct_searches_per_submission == 20
    assert config.safety.max_text_characters_per_letter == 4000
    assert config.safety.max_image_bytes == 10000000
    assert config.safety.max_image_pixels == 25000000
    assert config.safety.max_image_side == 1568
    assert config.safety.image_formats == {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "WEBP": "image/webp",
    }
    assert config.safety.max_images_per_letter == 1
    assert config.safety.image_jpeg_quality == 85
    assert config.safety.image_webp_quality == 85
    assert config.safety.llm_timeout_seconds == 60.0
    assert config.safety.channel3_timeout_seconds == 15.0
    assert config.safety.channel3_max_retries == 1
    assert config.safety.nominatim_timeout_seconds == 10.0
    assert config.safety.nominatim_max_retries == 1
    assert config.safety.osrm_timeout_seconds == 10.0
    assert config.safety.osrm_max_retries == 1
    assert config.safety.image_download_timeout_seconds == 30.0
    assert config.safety.max_llm_retries == 2
    assert config.safety.retry_backoff_seconds == (1.0, 2.0)
    assert config.safety.retry_jitter_seconds == 0.5
    assert config.safety.max_retry_wait_seconds == 30.0
    assert config.safety.retryable_status_codes == (429,)
    assert config.safety.retryable_status_min == 500
    assert config.safety.retryable_status_max == 599
    assert config.safety.openrouter_monthly_limit_usd == 20.0
    assert config.safety.breaker.live_letters_per_hour == 300
    assert config.safety.breaker.spend_usd_per_day == 5.0
    assert config.safety.breaker.distinct_searches_per_day == 2000
    assert config.safety.breaker.letter_window_seconds == 3600
    assert config.safety.breaker.spend_window_seconds == 86400
    assert config.safety.breaker.search_window_seconds == 86400
    assert config.safety.sleigh_mode_distance_km == 50.0
    assert config.safety.tier_worst_case_usd == (0.00325, 0.0435, 0.055)
    assert config.paths.config_file == Path(__file__).resolve().parents[1] / "config.yaml"
    assert config.paths.demos_dir == Path(__file__).resolve().parents[1] / "demos"
    assert config.demos.manifest_file == "manifest.json"
    assert config.demos.letters_dir == "letters"
    assert config.demos.extraction_dir == "extraction"
    assert config.demos.products_file == "products.json"
    assert config.demos.geocodes_file == "geocodes.json"
    assert config.demos.route_file == "route.json"
    assert config.demos.images_dir == "images"
    assert config.demos.letter_suffix == ".txt"
    assert config.demos.extraction_suffix == ".json"
    assert config.demos.image_name_characters == 24
    assert config.demos.snapshot_model == "demo"
    assert config.demos.json_indent == 2
    assert config.demos.snapshot_spent_usd == 0.0
    assert config.routing.default_base.name == "Rovaniemi, Finland"
    assert config.routing.default_base.latitude == 66.5039
    assert config.routing.default_base.longitude == 25.7294
    assert config.routing.earth_radius_km == 6371.0088
    assert config.routing.sleigh_arc_vertices == 32
    assert config.services.openrouter.endpoint == "https://openrouter.ai/api/v1"
    assert config.services.openrouter.retry_after_header == "Retry-After"
    assert config.services.channel3.endpoint == "https://api.trychannel3.com/v1/search"
    assert config.services.channel3.auth_header == "x-api-key"
    assert config.services.nominatim.requests_per_second == 1.0
    assert config.services.nominatim.user_agent
    assert config.services.osrm.profile == "driving"
    assert config.services.map.tile_provider == "OpenStreetMap"
    assert config.services.secrets.openrouter_api_key == "OPENROUTER_API_KEY"
    assert config.services.secrets.channel3_token == "CHANNEL3_TOKEN"
    assert config.notices.letter_too_long == (
        "This letter is too long — please shorten it to {max_characters} "
        "characters or fewer."
    )
    assert config.notices.image_rejected == (
        "This image couldn't be used: {reason}. Please upload one PNG, JPEG, "
        "or WebP image up to 10 MB and 25 megapixels — a regular phone photo "
        "works fine."
    )
    assert config.notices.image_reasons == {
        "unsupported_format": "unsupported format",
        "file_too_large": "file too large",
        "image_too_large": "image too large",
        "unreadable": "couldn't be read",
    }
    assert config.notices.too_many_images == (
        "Only one image can go with each letter — please upload one PNG, JPEG, "
        "or WebP image up to 10 MB and 25 megapixels."
    )
    assert config.notices.extraction_failed == (
        "Santa's elves couldn't read this letter right now. Please try a demo "
        "letter or try again in a moment."
    )
    assert config.notices.emotional_wish == (
        "Good luck! Santa Claus will know where you are, no worries, he will "
        "use his magic."
    )
    assert config.notices.base_not_found == (
        "Santa couldn't find that base — he'll start from his home in Rovaniemi!"
    )
    assert config.notices.sleigh_fallback == (
        "Santa will come by sleigh for this delivery!"
    )
    assert config.notices.too_many_letters == (
        "Santa can handle 10 letters at a time — the rest were set aside, "
        "please submit them again."
    )
    assert config.notices.resting == (
        "Santa's elves are resting right now — please try a Demo Letter, "
        "and come back soon for live letters"
    )
    assert config.notices.no_address == (
        "Santa Claus will know where you are, no worries, he will use his magic."
    )
    assert config.notices.catalogue_unavailable == (
        "Santa's toy catalogue is unavailable right now"
    )
    assert config.notices.demo_unavailable == (
        "This demo letter is unavailable right now — please try another"
    )
    assert config.logging.level == "INFO"
    assert config.logging.format
    assert config.logging.quiet_loggers == {
        "httpx": "WARNING",
        "httpcore": "WARNING",
        "urllib3": "WARNING",
        "PIL": "WARNING",
    }
    assert config.ui.title == "Letters to Santa AI"
    assert config.ui.tagline == "Share your wishes with Santa!"
    assert config.ui.hero_subtitle
    assert config.ui.privacy_notice.startswith("Please don't include real names")
    assert config.ui.commission_note == (
        "Channel 3 enables a commission from the items bought using the "
        "provided links."
    )
    assert [choice.id for choice in config.ui.demo_choices] == [
        "sleigh-batch",
        "car-batch",
        "no-address",
        "heart",
        "car-single",
    ]
    assert config.ui.reading_step_delay_seconds == 0.65
    assert len(config.ui.reading_steps) == 5


def test_ui_reading_steps_need_two(tmp_path: Path) -> None:
    """Raise a config error when the reading plan lists fewer than two steps."""
    def shorten_steps(data: dict[str, object]) -> None:
        """Reduce the reading steps to a single entry."""
        data["UI"]["reading_steps"] = ["Opening the envelope"]

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, shorten_steps))


def test_missing_config_file_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when the config file does not exist."""
    with pytest.raises(ConfigError):
        ConfigLoader().load(tmp_path / "missing.yaml")


def test_missing_section_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when a required section is missing."""
    def remove_safety(data: dict[str, object]) -> None:
        """Remove the SAFETY section."""
        del data["SAFETY"]

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, remove_safety))


def test_missing_key_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when a required key is missing."""
    def remove_key(data: dict[str, object]) -> None:
        """Remove a required model setting."""
        del data["MODEL"]["cap_per_letter_usd"]

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, remove_key))


def test_invalid_value_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when a value has the wrong type."""
    def invalidate(data: dict[str, object]) -> None:
        """Set a text value where an integer is required."""
        data["SAFETY"]["max_letters_per_submission"] = "ten"

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, invalidate))


def test_invalid_logging_level_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error for an unknown logging level."""
    def invalidate_level(data: dict[str, object]) -> None:
        """Set an unknown logging level."""
        data["LOGGING"]["level"] = "LOUD"

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, invalidate_level))


def test_invalid_quiet_logger_level_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error for an unknown third-party logging level."""
    def invalidate_quiet_level(data: dict[str, object]) -> None:
        """Set an unknown level for a quieted logger."""
        data["LOGGING"]["quiet_loggers"]["httpx"] = "LOUD"

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, invalidate_quiet_level))


def test_mismatched_tier_lengths_fail_loudly(tmp_path: Path) -> None:
    """Raise a config error when tier names and worst-case costs differ."""
    def shorten_tiers(data: dict[str, object]) -> None:
        """Remove one model tier name."""
        data["MODEL"]["tiers"] = ["openai/gpt-6-luna"]

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, shorten_tiers))


def test_mismatched_provider_price_lengths_fail_loudly(tmp_path: Path) -> None:
    """Raise a config error when provider price ceilings miss a tier."""
    def shorten_prices(data: dict[str, object]) -> None:
        """Remove one provider price ceiling."""
        data["MODEL"]["provider"]["max_price"] = [
            {"prompt": 0.1, "completion": 0.5, "request": 0}
        ]

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, shorten_prices))


def test_unknown_key_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when an unknown key is present."""
    def add_unknown(data: dict[str, object]) -> None:
        """Add an unexpected model key."""
        data["MODEL"]["unexpected"] = 1

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, add_unknown))


def test_malformed_yaml_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when yaml cannot be parsed."""
    target = tmp_path / "config.yaml"
    target.write_text("MODEL: [unclosed", encoding="utf-8")
    with pytest.raises(ConfigError):
        ConfigLoader().load(target)


def test_message_without_placeholder_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when a message template loses its placeholder."""
    def drop_placeholder(data: dict[str, object]) -> None:
        """Remove the character limit placeholder from the notice."""
        data["NOTICES"]["letter_too_long"] = "This letter is too long."

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, drop_placeholder))


def test_invalid_image_quality_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when an image quality leaves the allowed range."""
    def invalidate_quality(data: dict[str, object]) -> None:
        """Set an out-of-range JPEG quality."""
        data["SAFETY"]["image_jpeg_quality"] = 500

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, invalidate_quality))


def test_invalid_base_latitude_fails_loudly(tmp_path: Path) -> None:
    """Raise a config error when the default base latitude is out of range."""
    def invalidate_latitude(data: dict[str, object]) -> None:
        """Set a latitude beyond the poles."""
        data["ROUTING"]["default_base"]["latitude"] = 91.0

    with pytest.raises(ConfigError):
        ConfigLoader().load(_write_mutated_config(tmp_path, invalidate_latitude))
