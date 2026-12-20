"""Load and validate the application configuration."""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import yaml
from yaml import YAMLError

LOGGER = logging.getLogger(__name__)


class ConfigError(ValueError):
    """Signal that the configuration file is missing or invalid."""


@dataclass(frozen=True)
class ProviderPriceConfig:
    """Hold the per-million-token price ceiling for one model tier."""

    prompt: float
    completion: float
    request: float


@dataclass(frozen=True)
class ModelProviderConfig:
    """Hold OpenRouter provider routing settings."""

    require_parameters: bool
    sort: str
    max_price: tuple[ProviderPriceConfig, ...]


@dataclass(frozen=True)
class ModelConfig:
    """Hold the extraction model ladder and shared model settings."""

    base_url: str
    tiers: tuple[str, ...]
    max_completion_tokens: int
    prompt_tokens_max: int
    cap_per_letter_usd: float
    reasoning_effort: str
    system_prompt: str
    unusable_finish_reasons: tuple[str, ...]
    provider: ModelProviderConfig


@dataclass(frozen=True)
class BreakerConfig:
    """Hold process-wide circuit breaker thresholds."""

    live_letters_per_hour: int
    spend_usd_per_day: float
    distinct_searches_per_day: int
    letter_window_seconds: int
    spend_window_seconds: int
    search_window_seconds: int


@dataclass(frozen=True)
class SafetyConfig:
    """Hold input limits, timeouts, and cost guardrails."""

    max_letters_per_submission: int
    max_toys_per_letter: int
    max_distinct_searches_per_submission: int
    max_text_characters_per_letter: int
    max_image_bytes: int
    max_image_pixels: int
    max_image_side: int
    image_formats: dict[str, str]
    max_images_per_letter: int
    image_jpeg_quality: int
    image_webp_quality: int
    llm_timeout_seconds: float
    channel3_timeout_seconds: float
    channel3_max_retries: int
    nominatim_timeout_seconds: float
    nominatim_max_retries: int
    osrm_timeout_seconds: float
    osrm_max_retries: int
    image_download_timeout_seconds: float
    max_llm_retries: int
    retry_backoff_seconds: tuple[float, ...]
    retry_jitter_seconds: float
    max_retry_wait_seconds: float
    retryable_status_codes: tuple[int, ...]
    retryable_status_min: int
    retryable_status_max: int
    openrouter_monthly_limit_usd: float
    breaker: BreakerConfig
    sleigh_mode_distance_km: float
    tier_worst_case_usd: tuple[float, ...]


@dataclass(frozen=True)
class PathsConfig:
    """Store resolved locations of repository files and folders."""

    config_file: Path
    demos_dir: Path


@dataclass(frozen=True)
class DemosConfig:
    """Hold the committed demo artifact file names, suffixes and settings."""

    manifest_file: str
    letters_dir: str
    extraction_dir: str
    products_file: str
    geocodes_file: str
    route_file: str
    images_dir: str
    letter_suffix: str
    extraction_suffix: str
    image_name_characters: int
    snapshot_model: str
    json_indent: int
    snapshot_spent_usd: float


@dataclass(frozen=True)
class OpenRouterServiceConfig:
    """Hold OpenRouter endpoint settings."""

    endpoint: str
    retry_after_header: str


@dataclass(frozen=True)
class Channel3ServiceConfig:
    """Hold Channel3 search endpoint and authentication header settings."""

    endpoint: str
    auth_header: str


@dataclass(frozen=True)
class NominatimServiceConfig:
    """Hold Nominatim endpoint and usage policy settings."""

    endpoint: str
    requests_per_second: float
    user_agent: str


@dataclass(frozen=True)
class OsrmServiceConfig:
    """Hold OSRM endpoint and routing profile settings."""

    endpoint: str
    profile: str


@dataclass(frozen=True)
class MapServiceConfig:
    """Hold background map tile provider settings."""

    tile_provider: str
    tiles_url: str
    attribution: str


@dataclass(frozen=True)
class SecretsConfig:
    """Hold environment and secret names for external services."""

    openrouter_api_key: str
    channel3_token: str


@dataclass(frozen=True)
class ServicesConfig:
    """Hold external service endpoints and secret names."""

    openrouter: OpenRouterServiceConfig
    channel3: Channel3ServiceConfig
    nominatim: NominatimServiceConfig
    osrm: OsrmServiceConfig
    map: MapServiceConfig
    secrets: SecretsConfig


@dataclass(frozen=True)
class BaseOfOperationsConfig:
    """Hold the default Base of Operations name and coordinates."""

    name: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class RoutingConfig:
    """Hold the default starting point and geometry settings for Santa's route."""

    default_base: BaseOfOperationsConfig
    earth_radius_km: float
    sleigh_arc_vertices: int


@dataclass(frozen=True)
class LoggingConfig:
    """Hold the logging level, message format and quieted third-party loggers."""

    level: str
    format: str
    quiet_loggers: dict[str, str]


@dataclass(frozen=True)
class NoticesConfig:
    """Hold the visitor-facing notices about letter input rules."""

    letter_too_long: str
    image_rejected: str
    image_reasons: dict[str, str]
    too_many_images: str
    extraction_failed: str
    emotional_wish: str
    base_not_found: str
    sleigh_fallback: str
    too_many_letters: str
    resting: str
    no_address: str
    catalogue_unavailable: str
    demo_unavailable: str


@dataclass(frozen=True)
class DemoChoiceConfig:
    """Hold one demo picker choice as a theme name, its demo id and its multi-child flag."""

    id: str
    name: str
    with_friends: bool


@dataclass(frozen=True)
class UiConfig:
    """Hold the visitor-facing copy and styling of the Streamlit interface."""

    title: str
    tagline: str
    hero_subtitle: str
    santa_mark: str
    choice_single_label: str
    choice_single_detail: str
    choice_batch_label: str
    choice_batch_detail: str
    choice_demo_label: str
    choice_demo_detail: str
    compose_heading: str
    compose_batch_heading: str
    compose_hint_single: str
    compose_hint_batch: str
    tab_write: str
    tab_photo: str
    letter_placeholder: str
    from_label: str
    add_letter: str
    send_button: str
    photo_prompt: str
    photo_browse: str
    privacy_notice: str
    commission_note: str
    demo_heading: str
    demo_hint: str
    demo_friends_suffix: str
    demo_choices: tuple[DemoChoiceConfig, ...]
    reading_heading: str
    reading_steps: tuple[str, ...]
    reading_step_stopped: str
    reading_step_delay_seconds: float
    letter_heading: str
    letter_hint: str
    toy_cap_notice: str
    shopping_heading: str
    shopping_hint: str
    shelf_badge: str
    shelf_explanation: str
    route_heading: str
    route_base_prefix: str
    route_mode_sleigh: str
    route_mode_car: str
    route_note_sleigh: str
    route_note_car: str
    map_unavailable: str
    route_map_height: int
    route_map_width: int
    route_map_zoom_car: int
    route_map_zoom_sleigh: int
    route_map_path_weight: int
    route_map_path_opacity: float
    route_map_animation_delay: int
    route_map_car_color: str
    route_map_sleigh_color: str
    route_map_base_mark: str
    route_map_stop_mark: str
    route_map_stop_number_background: str
    route_map_stop_number_color: str
    route_map_stop_number_html: str
    base_heading: str
    base_input_label: str
    base_button: str
    base_hint: str
    disclosure: str
    view_toy: str
    finale_heading: str
    finale_copy: str
    stamp: str
    stamp_reason: str
    try_again: str
    start_over: str
    magic_heading: str
    magic_copy: str
    highlight_name_background: str
    highlight_address_background: str
    highlight_wish_background: str
    highlight_span_html: str
    wish_photo_html: str
    wish_photo_alt: str
    image_data_uri: str
    product_image_width: int
    landing_choice_css: str
    elf_svg: str
    theme_css: str


@dataclass(frozen=True)
class AppConfig:
    """Hold the complete typed application configuration."""

    model: ModelConfig
    safety: SafetyConfig
    paths: PathsConfig
    demos: DemosConfig
    services: ServicesConfig
    notices: NoticesConfig
    routing: RoutingConfig
    logging: LoggingConfig
    ui: UiConfig


class ConfigLoader:
    """Load the YAML configuration into validated dataclasses."""

    def load(self, config_path: Path | None = None) -> AppConfig:
        """Load the configuration from a path or the repository default."""
        resolved_path = self._resolve_config_path(config_path)
        raw_config = self._read_yaml(resolved_path)
        root = self._expect_mapping(raw_config, "config")
        self._check_keys(
            root,
            (
                "MODEL",
                "SAFETY",
                "PATHS",
                "DEMOS",
                "SERVICES",
                "NOTICES",
                "ROUTING",
                "LOGGING",
                "UI",
            ),
            "config",
        )
        model = self._parse_model(
            self._expect_mapping(root["MODEL"], "MODEL")
        )
        safety = self._parse_safety(
            self._expect_mapping(root["SAFETY"], "SAFETY")
        )
        paths = self._parse_paths(
            self._expect_mapping(root["PATHS"], "PATHS"),
            resolved_path.parent,
        )
        demos = self._parse_demos(
            self._expect_mapping(root["DEMOS"], "DEMOS")
        )
        services = self._parse_services(
            self._expect_mapping(root["SERVICES"], "SERVICES")
        )
        notices = self._parse_notices(
            self._expect_mapping(root["NOTICES"], "NOTICES")
        )
        routing = self._parse_routing(
            self._expect_mapping(root["ROUTING"], "ROUTING")
        )
        logging_config = self._parse_logging(
            self._expect_mapping(root["LOGGING"], "LOGGING")
        )
        ui = self._parse_ui(self._expect_mapping(root["UI"], "UI"))
        if len(model.tiers) != len(safety.tier_worst_case_usd):
            raise ConfigError(
                "MODEL.tiers and SAFETY.tier_worst_case_usd must have matching lengths"
            )
        LOGGER.debug("Configuration loaded from %s", resolved_path)
        return AppConfig(
            model=model,
            safety=safety,
            paths=paths,
            demos=demos,
            services=services,
            notices=notices,
            routing=routing,
            logging=logging_config,
            ui=ui,
        )

    def _resolve_config_path(self, config_path: Path | None) -> Path:
        """Resolve the supplied config path or find the repository default."""
        if config_path is None:
            candidate = Path(__file__).resolve().parents[2] / "config.yaml"
        else:
            candidate = Path(config_path).expanduser()
        resolved = candidate.resolve()
        if not resolved.is_file():
            raise ConfigError(f"Configuration file not found: {resolved}")
        return resolved

    def _read_yaml(self, path: Path) -> object:
        """Read and parse the YAML file, reporting failures as config errors."""
        try:
            content = path.read_text(encoding="utf-8")
        except OSError as error:
            raise ConfigError(f"Could not read configuration: {path}") from error
        try:
            return yaml.safe_load(content)
        except YAMLError as error:
            raise ConfigError(f"Could not parse configuration YAML: {path}") from error

    def _parse_model(self, section: dict[str, object]) -> ModelConfig:
        """Validate and build the MODEL section."""
        self._check_keys(
            section,
            (
                "base_url",
                "tiers",
                "max_completion_tokens",
                "prompt_tokens_max",
                "cap_per_letter_usd",
                "reasoning_effort",
                "system_prompt",
                "unusable_finish_reasons",
                "provider",
            ),
            "MODEL",
        )
        tiers = self._expect_string_tuple(section["tiers"], "MODEL.tiers")
        if not tiers:
            raise ConfigError("MODEL.tiers must not be empty")
        unusable_finish_reasons = self._expect_string_tuple(
            section["unusable_finish_reasons"],
            "MODEL.unusable_finish_reasons",
        )
        if not unusable_finish_reasons:
            raise ConfigError("MODEL.unusable_finish_reasons must not be empty")
        provider_section = self._expect_mapping(
            section["provider"], "MODEL.provider"
        )
        self._check_keys(
            provider_section,
            ("require_parameters", "sort", "max_price"),
            "MODEL.provider",
        )
        price_items = self._expect_sequence(
            provider_section["max_price"], "MODEL.provider.max_price"
        )
        max_price = tuple(
            self._parse_provider_price(item, f"MODEL.provider.max_price[{index}]")
            for index, item in enumerate(price_items)
        )
        if len(max_price) != len(tiers):
            raise ConfigError("MODEL.provider.max_price must match MODEL.tiers")
        provider = ModelProviderConfig(
            require_parameters=self._expect_bool(
                provider_section["require_parameters"],
                "MODEL.provider.require_parameters",
            ),
            sort=self._expect_non_empty_str(
                provider_section["sort"], "MODEL.provider.sort"
            ),
            max_price=max_price,
        )
        return ModelConfig(
            base_url=self._expect_non_empty_str(
                section["base_url"], "MODEL.base_url"
            ),
            tiers=tiers,
            max_completion_tokens=self._expect_positive_int(
                section["max_completion_tokens"], "MODEL.max_completion_tokens"
            ),
            prompt_tokens_max=self._expect_positive_int(
                section["prompt_tokens_max"], "MODEL.prompt_tokens_max"
            ),
            cap_per_letter_usd=self._expect_positive_number(
                section["cap_per_letter_usd"], "MODEL.cap_per_letter_usd"
            ),
            reasoning_effort=self._expect_non_empty_str(
                section["reasoning_effort"], "MODEL.reasoning_effort"
            ),
            system_prompt=self._expect_non_empty_str(
                section["system_prompt"], "MODEL.system_prompt"
            ),
            unusable_finish_reasons=unusable_finish_reasons,
            provider=provider,
        )

    def _parse_provider_price(
        self, value: object, context: str
    ) -> ProviderPriceConfig:
        """Validate and build one tier's provider price ceiling."""
        section = self._expect_mapping(value, context)
        self._check_keys(section, ("prompt", "completion", "request"), context)
        return ProviderPriceConfig(
            prompt=self._expect_non_negative_number(
                section["prompt"], f"{context}.prompt"
            ),
            completion=self._expect_non_negative_number(
                section["completion"], f"{context}.completion"
            ),
            request=self._expect_non_negative_number(
                section["request"], f"{context}.request"
            ),
        )

    def _parse_safety(self, section: dict[str, object]) -> SafetyConfig:
        """Validate and build the SAFETY section."""
        self._check_keys(
            section,
            (
                "max_letters_per_submission",
                "max_toys_per_letter",
                "max_distinct_searches_per_submission",
                "max_text_characters_per_letter",
                "max_image_bytes",
                "max_image_pixels",
                "max_image_side",
                "image_formats",
                "max_images_per_letter",
                "image_jpeg_quality",
                "image_webp_quality",
                "llm_timeout_seconds",
                "channel3_timeout_seconds",
                "channel3_max_retries",
                "nominatim_timeout_seconds",
                "nominatim_max_retries",
                "osrm_timeout_seconds",
                "osrm_max_retries",
                "image_download_timeout_seconds",
                "max_llm_retries",
                "retry_backoff_seconds",
                "retry_jitter_seconds",
                "max_retry_wait_seconds",
                "retryable_status_codes",
                "retryable_status_min",
                "retryable_status_max",
                "openrouter_monthly_limit_usd",
                "breaker",
                "sleigh_mode_distance_km",
                "tier_worst_case_usd",
            ),
            "SAFETY",
        )
        breaker_section = self._expect_mapping(
            section["breaker"], "SAFETY.breaker"
        )
        self._check_keys(
            breaker_section,
            (
                "live_letters_per_hour",
                "spend_usd_per_day",
                "distinct_searches_per_day",
                "letter_window_seconds",
                "spend_window_seconds",
                "search_window_seconds",
            ),
            "SAFETY.breaker",
        )
        breaker = BreakerConfig(
            live_letters_per_hour=self._expect_positive_int(
                breaker_section["live_letters_per_hour"],
                "SAFETY.breaker.live_letters_per_hour",
            ),
            spend_usd_per_day=self._expect_positive_number(
                breaker_section["spend_usd_per_day"],
                "SAFETY.breaker.spend_usd_per_day",
            ),
            distinct_searches_per_day=self._expect_positive_int(
                breaker_section["distinct_searches_per_day"],
                "SAFETY.breaker.distinct_searches_per_day",
            ),
            letter_window_seconds=self._expect_positive_int(
                breaker_section["letter_window_seconds"],
                "SAFETY.breaker.letter_window_seconds",
            ),
            spend_window_seconds=self._expect_positive_int(
                breaker_section["spend_window_seconds"],
                "SAFETY.breaker.spend_window_seconds",
            ),
            search_window_seconds=self._expect_positive_int(
                breaker_section["search_window_seconds"],
                "SAFETY.breaker.search_window_seconds",
            ),
        )
        backoff = self._expect_number_tuple(
            section["retry_backoff_seconds"], "SAFETY.retry_backoff_seconds"
        )
        if any(value < 0 for value in backoff):
            raise ConfigError("SAFETY.retry_backoff_seconds must not be negative")
        max_llm_retries = self._expect_non_negative_int(
            section["max_llm_retries"], "SAFETY.max_llm_retries"
        )
        if len(backoff) < max_llm_retries:
            raise ConfigError(
                "SAFETY.retry_backoff_seconds must cover SAFETY.max_llm_retries"
            )
        retryable_status_codes = self._expect_int_tuple(
            section["retryable_status_codes"],
            "SAFETY.retryable_status_codes",
        )
        retryable_status_min = self._expect_positive_int(
            section["retryable_status_min"], "SAFETY.retryable_status_min"
        )
        retryable_status_max = self._expect_positive_int(
            section["retryable_status_max"], "SAFETY.retryable_status_max"
        )
        if retryable_status_min > retryable_status_max:
            raise ConfigError(
                "SAFETY.retryable_status_min must not exceed SAFETY.retryable_status_max"
            )
        tier_worst_case = self._expect_number_tuple(
            section["tier_worst_case_usd"], "SAFETY.tier_worst_case_usd"
        )
        if any(value <= 0 for value in tier_worst_case):
            raise ConfigError("SAFETY.tier_worst_case_usd must be positive")
        image_formats_section = self._expect_mapping(
            section["image_formats"], "SAFETY.image_formats"
        )
        if not image_formats_section:
            raise ConfigError("SAFETY.image_formats must not be empty")
        image_formats = {
            key: self._expect_non_empty_str(
                value, f"SAFETY.image_formats.{key}"
            )
            for key, value in image_formats_section.items()
        }
        return SafetyConfig(
            max_letters_per_submission=self._expect_positive_int(
                section["max_letters_per_submission"],
                "SAFETY.max_letters_per_submission",
            ),
            max_toys_per_letter=self._expect_positive_int(
                section["max_toys_per_letter"], "SAFETY.max_toys_per_letter"
            ),
            max_distinct_searches_per_submission=self._expect_positive_int(
                section["max_distinct_searches_per_submission"],
                "SAFETY.max_distinct_searches_per_submission",
            ),
            max_text_characters_per_letter=self._expect_positive_int(
                section["max_text_characters_per_letter"],
                "SAFETY.max_text_characters_per_letter",
            ),
            max_image_bytes=self._expect_positive_int(
                section["max_image_bytes"], "SAFETY.max_image_bytes"
            ),
            max_image_pixels=self._expect_positive_int(
                section["max_image_pixels"], "SAFETY.max_image_pixels"
            ),
            max_image_side=self._expect_positive_int(
                section["max_image_side"], "SAFETY.max_image_side"
            ),
            image_formats=image_formats,
            max_images_per_letter=self._expect_positive_int(
                section["max_images_per_letter"],
                "SAFETY.max_images_per_letter",
            ),
            image_jpeg_quality=self._expect_quality(
                section["image_jpeg_quality"], "SAFETY.image_jpeg_quality"
            ),
            image_webp_quality=self._expect_quality(
                section["image_webp_quality"], "SAFETY.image_webp_quality"
            ),
            llm_timeout_seconds=self._expect_positive_number(
                section["llm_timeout_seconds"], "SAFETY.llm_timeout_seconds"
            ),
            channel3_timeout_seconds=self._expect_positive_number(
                section["channel3_timeout_seconds"],
                "SAFETY.channel3_timeout_seconds",
            ),
            channel3_max_retries=self._expect_non_negative_int(
                section["channel3_max_retries"],
                "SAFETY.channel3_max_retries",
            ),
            nominatim_timeout_seconds=self._expect_positive_number(
                section["nominatim_timeout_seconds"],
                "SAFETY.nominatim_timeout_seconds",
            ),
            nominatim_max_retries=self._expect_non_negative_int(
                section["nominatim_max_retries"],
                "SAFETY.nominatim_max_retries",
            ),
            osrm_timeout_seconds=self._expect_positive_number(
                section["osrm_timeout_seconds"], "SAFETY.osrm_timeout_seconds"
            ),
            osrm_max_retries=self._expect_non_negative_int(
                section["osrm_max_retries"], "SAFETY.osrm_max_retries"
            ),
            image_download_timeout_seconds=self._expect_positive_number(
                section["image_download_timeout_seconds"],
                "SAFETY.image_download_timeout_seconds",
            ),
            max_llm_retries=max_llm_retries,
            retry_backoff_seconds=backoff,
            retry_jitter_seconds=self._expect_non_negative_number(
                section["retry_jitter_seconds"], "SAFETY.retry_jitter_seconds"
            ),
            max_retry_wait_seconds=self._expect_positive_number(
                section["max_retry_wait_seconds"], "SAFETY.max_retry_wait_seconds"
            ),
            retryable_status_codes=retryable_status_codes,
            retryable_status_min=retryable_status_min,
            retryable_status_max=retryable_status_max,
            openrouter_monthly_limit_usd=self._expect_positive_number(
                section["openrouter_monthly_limit_usd"],
                "SAFETY.openrouter_monthly_limit_usd",
            ),
            breaker=breaker,
            sleigh_mode_distance_km=self._expect_positive_number(
                section["sleigh_mode_distance_km"],
                "SAFETY.sleigh_mode_distance_km",
            ),
            tier_worst_case_usd=tier_worst_case,
        )

    def _parse_paths(
        self, section: dict[str, object], config_directory: Path
    ) -> PathsConfig:
        """Validate and resolve paths relative to the config file."""
        self._check_keys(section, ("config_file", "demos_dir"), "PATHS")
        config_file = self._resolve_relative_path(
            self._expect_non_empty_str(
                section["config_file"], "PATHS.config_file"
            ),
            config_directory,
        )
        demos_dir = self._resolve_relative_path(
            self._expect_non_empty_str(section["demos_dir"], "PATHS.demos_dir"),
            config_directory,
        )
        return PathsConfig(config_file=config_file, demos_dir=demos_dir)

    def _parse_demos(self, section: dict[str, object]) -> DemosConfig:
        """Validate and build the DEMOS section."""
        self._check_keys(
            section,
            (
                "manifest_file",
                "letters_dir",
                "extraction_dir",
                "products_file",
                "geocodes_file",
                "route_file",
                "images_dir",
                "letter_suffix",
                "extraction_suffix",
                "image_name_characters",
                "snapshot_model",
                "json_indent",
                "snapshot_spent_usd",
            ),
            "DEMOS",
        )
        return DemosConfig(
            manifest_file=self._expect_non_empty_str(
                section["manifest_file"], "DEMOS.manifest_file"
            ),
            letters_dir=self._expect_non_empty_str(
                section["letters_dir"], "DEMOS.letters_dir"
            ),
            extraction_dir=self._expect_non_empty_str(
                section["extraction_dir"], "DEMOS.extraction_dir"
            ),
            products_file=self._expect_non_empty_str(
                section["products_file"], "DEMOS.products_file"
            ),
            geocodes_file=self._expect_non_empty_str(
                section["geocodes_file"], "DEMOS.geocodes_file"
            ),
            route_file=self._expect_non_empty_str(
                section["route_file"], "DEMOS.route_file"
            ),
            images_dir=self._expect_non_empty_str(
                section["images_dir"], "DEMOS.images_dir"
            ),
            letter_suffix=self._expect_non_empty_str(
                section["letter_suffix"], "DEMOS.letter_suffix"
            ),
            extraction_suffix=self._expect_non_empty_str(
                section["extraction_suffix"], "DEMOS.extraction_suffix"
            ),
            image_name_characters=self._expect_positive_int(
                section["image_name_characters"], "DEMOS.image_name_characters"
            ),
            snapshot_model=self._expect_non_empty_str(
                section["snapshot_model"], "DEMOS.snapshot_model"
            ),
            json_indent=self._expect_positive_int(
                section["json_indent"], "DEMOS.json_indent"
            ),
            snapshot_spent_usd=self._expect_non_negative_number(
                section["snapshot_spent_usd"], "DEMOS.snapshot_spent_usd"
            ),
        )

    def _parse_services(self, section: dict[str, object]) -> ServicesConfig:
        """Validate and build the SERVICES section."""
        self._check_keys(
            section,
            (
                "openrouter",
                "channel3",
                "nominatim",
                "osrm",
                "map",
                "secrets",
            ),
            "SERVICES",
        )
        openrouter_section = self._expect_mapping(
            section["openrouter"], "SERVICES.openrouter"
        )
        self._check_keys(
            openrouter_section,
            ("endpoint", "retry_after_header"),
            "SERVICES.openrouter",
        )
        channel3_section = self._expect_mapping(
            section["channel3"], "SERVICES.channel3"
        )
        self._check_keys(
            channel3_section,
            ("endpoint", "auth_header"),
            "SERVICES.channel3",
        )
        nominatim_section = self._expect_mapping(
            section["nominatim"], "SERVICES.nominatim"
        )
        self._check_keys(
            nominatim_section,
            ("endpoint", "requests_per_second", "user_agent"),
            "SERVICES.nominatim",
        )
        osrm_section = self._expect_mapping(section["osrm"], "SERVICES.osrm")
        self._check_keys(
            osrm_section, ("endpoint", "profile"), "SERVICES.osrm"
        )
        map_section = self._expect_mapping(section["map"], "SERVICES.map")
        self._check_keys(
            map_section,
            ("tile_provider", "tiles_url", "attribution"),
            "SERVICES.map",
        )
        secrets_section = self._expect_mapping(
            section["secrets"], "SERVICES.secrets"
        )
        self._check_keys(
            secrets_section,
            ("openrouter_api_key", "channel3_token"),
            "SERVICES.secrets",
        )
        return ServicesConfig(
            openrouter=OpenRouterServiceConfig(
                endpoint=self._expect_non_empty_str(
                    openrouter_section["endpoint"],
                    "SERVICES.openrouter.endpoint",
                ),
                retry_after_header=self._expect_non_empty_str(
                    openrouter_section["retry_after_header"],
                    "SERVICES.openrouter.retry_after_header",
                ),
            ),
            channel3=Channel3ServiceConfig(
                endpoint=self._expect_non_empty_str(
                    channel3_section["endpoint"],
                    "SERVICES.channel3.endpoint",
                ),
                auth_header=self._expect_non_empty_str(
                    channel3_section["auth_header"],
                    "SERVICES.channel3.auth_header",
                ),
            ),
            nominatim=NominatimServiceConfig(
                endpoint=self._expect_non_empty_str(
                    nominatim_section["endpoint"],
                    "SERVICES.nominatim.endpoint",
                ),
                requests_per_second=self._expect_positive_number(
                    nominatim_section["requests_per_second"],
                    "SERVICES.nominatim.requests_per_second",
                ),
                user_agent=self._expect_non_empty_str(
                    nominatim_section["user_agent"],
                    "SERVICES.nominatim.user_agent",
                ),
            ),
            osrm=OsrmServiceConfig(
                endpoint=self._expect_non_empty_str(
                    osrm_section["endpoint"], "SERVICES.osrm.endpoint"
                ),
                profile=self._expect_non_empty_str(
                    osrm_section["profile"], "SERVICES.osrm.profile"
                ),
            ),
            map=MapServiceConfig(
                tile_provider=self._expect_non_empty_str(
                    map_section["tile_provider"],
                    "SERVICES.map.tile_provider",
                ),
                tiles_url=self._expect_non_empty_str(
                    map_section["tiles_url"], "SERVICES.map.tiles_url"
                ),
                attribution=self._expect_non_empty_str(
                    map_section["attribution"],
                    "SERVICES.map.attribution",
                ),
            ),
            secrets=SecretsConfig(
                openrouter_api_key=self._expect_non_empty_str(
                    secrets_section["openrouter_api_key"],
                    "SERVICES.secrets.openrouter_api_key",
                ),
                channel3_token=self._expect_non_empty_str(
                    secrets_section["channel3_token"],
                    "SERVICES.secrets.channel3_token",
                ),
            ),
        )

    def _parse_notices(self, section: dict[str, object]) -> NoticesConfig:
        """Validate and build the NOTICES section."""
        self._check_keys(
            section,
            (
                "letter_too_long",
                "image_rejected",
                "image_reasons",
                "too_many_images",
                "extraction_failed",
                "emotional_wish",
                "base_not_found",
                "sleigh_fallback",
                "too_many_letters",
                "resting",
                "no_address",
                "catalogue_unavailable",
                "demo_unavailable",
            ),
            "NOTICES",
        )
        reasons_section = self._expect_mapping(
            section["image_reasons"], "NOTICES.image_reasons"
        )
        self._check_keys(
            reasons_section,
            (
                "unsupported_format",
                "file_too_large",
                "image_too_large",
                "unreadable",
            ),
            "NOTICES.image_reasons",
        )
        image_reasons = {
            key: self._expect_non_empty_str(
                value, f"NOTICES.image_reasons.{key}"
            )
            for key, value in reasons_section.items()
        }
        letter_too_long = self._expect_non_empty_str(
            section["letter_too_long"], "NOTICES.letter_too_long"
        )
        image_rejected = self._expect_non_empty_str(
            section["image_rejected"], "NOTICES.image_rejected"
        )
        self._expect_placeholder(
            letter_too_long, "max_characters", "NOTICES.letter_too_long"
        )
        self._expect_placeholder(
            image_rejected, "reason", "NOTICES.image_rejected"
        )
        return NoticesConfig(
            letter_too_long=letter_too_long,
            image_rejected=image_rejected,
            image_reasons=image_reasons,
            too_many_images=self._expect_non_empty_str(
                section["too_many_images"], "NOTICES.too_many_images"
            ),
            extraction_failed=self._expect_non_empty_str(
                section["extraction_failed"], "NOTICES.extraction_failed"
            ),
            emotional_wish=self._expect_non_empty_str(
                section["emotional_wish"], "NOTICES.emotional_wish"
            ),
            base_not_found=self._expect_non_empty_str(
                section["base_not_found"], "NOTICES.base_not_found"
            ),
            sleigh_fallback=self._expect_non_empty_str(
                section["sleigh_fallback"], "NOTICES.sleigh_fallback"
            ),
            too_many_letters=self._expect_non_empty_str(
                section["too_many_letters"], "NOTICES.too_many_letters"
            ),
            resting=self._expect_non_empty_str(
                section["resting"], "NOTICES.resting"
            ),
            no_address=self._expect_non_empty_str(
                section["no_address"], "NOTICES.no_address"
            ),
            catalogue_unavailable=self._expect_non_empty_str(
                section["catalogue_unavailable"], "NOTICES.catalogue_unavailable"
            ),
            demo_unavailable=self._expect_non_empty_str(
                section["demo_unavailable"], "NOTICES.demo_unavailable"
            ),
        )

    def _parse_routing(self, section: dict[str, object]) -> RoutingConfig:
        """Validate and build the ROUTING section."""
        self._check_keys(
            section,
            ("default_base", "earth_radius_km", "sleigh_arc_vertices"),
            "ROUTING",
        )
        base_section = self._expect_mapping(
            section["default_base"], "ROUTING.default_base"
        )
        self._check_keys(
            base_section, ("name", "latitude", "longitude"), "ROUTING.default_base"
        )
        default_base = BaseOfOperationsConfig(
            name=self._expect_non_empty_str(
                base_section["name"], "ROUTING.default_base.name"
            ),
            latitude=self._expect_number_between(
                base_section["latitude"],
                "ROUTING.default_base.latitude",
                -90.0,
                90.0,
            ),
            longitude=self._expect_number_between(
                base_section["longitude"],
                "ROUTING.default_base.longitude",
                -180.0,
                180.0,
            ),
        )
        return RoutingConfig(
            default_base=default_base,
            earth_radius_km=self._expect_positive_number(
                section["earth_radius_km"], "ROUTING.earth_radius_km"
            ),
            sleigh_arc_vertices=self._expect_positive_int(
                section["sleigh_arc_vertices"], "ROUTING.sleigh_arc_vertices"
            ),
        )

    def _parse_logging(self, section: dict[str, object]) -> LoggingConfig:
        """Validate and build the LOGGING section."""
        self._check_keys(
            section, ("level", "format", "quiet_loggers"), "LOGGING"
        )
        level = self._expect_log_level(section["level"], "LOGGING.level")
        log_format = self._expect_non_empty_str(
            section["format"], "LOGGING.format"
        )
        try:
            logging.Formatter(log_format)
        except ValueError as error:
            raise ConfigError("LOGGING.format is not a valid format string") from error
        return LoggingConfig(
            level=level,
            format=log_format,
            quiet_loggers=self._expect_log_levels(
                section["quiet_loggers"], "LOGGING.quiet_loggers"
            ),
        )

    def _parse_ui(self, section: dict[str, object]) -> UiConfig:
        """Validate and build the UI section."""
        self._check_keys(
            section,
            (
                "title",
                "tagline",
                "hero_subtitle",
                "santa_mark",
                "choice_single_label",
                "choice_single_detail",
                "choice_batch_label",
                "choice_batch_detail",
                "choice_demo_label",
                "choice_demo_detail",
                "compose_heading",
                "compose_batch_heading",
                "compose_hint_single",
                "compose_hint_batch",
                "tab_write",
                "tab_photo",
                "letter_placeholder",
                "from_label",
                "add_letter",
                "send_button",
                "photo_prompt",
                "photo_browse",
                "privacy_notice",
                "commission_note",
                "demo_heading",
                "demo_hint",
                "demo_friends_suffix",
                "demo_choices",
                "reading_heading",
                "reading_steps",
                "reading_step_stopped",
                "reading_step_delay_seconds",
                "letter_heading",
                "letter_hint",
                "toy_cap_notice",
                "shopping_heading",
                "shopping_hint",
                "shelf_badge",
                "shelf_explanation",
                "route_heading",
                "route_base_prefix",
                "route_mode_sleigh",
                "route_mode_car",
                "route_note_sleigh",
                "route_note_car",
                "map_unavailable",
                "route_map_height",
                "route_map_width",
                "route_map_zoom_car",
                "route_map_zoom_sleigh",
                "route_map_path_weight",
                "route_map_path_opacity",
                "route_map_animation_delay",
                "route_map_car_color",
                "route_map_sleigh_color",
                "route_map_base_mark",
                "route_map_stop_mark",
                "route_map_stop_number_background",
                "route_map_stop_number_color",
                "route_map_stop_number_html",
                "base_heading",
                "base_input_label",
                "base_button",
                "base_hint",
                "disclosure",
                "view_toy",
                "finale_heading",
                "finale_copy",
                "stamp",
                "stamp_reason",
                "try_again",
                "start_over",
                "magic_heading",
                "magic_copy",
                "highlight_name_background",
                "highlight_address_background",
                "highlight_wish_background",
                "highlight_span_html",
                "wish_photo_html",
                "wish_photo_alt",
                "image_data_uri",
                "product_image_width",
                "landing_choice_css",
                "elf_svg",
                "theme_css",
            ),
            "UI",
        )
        reading_steps = self._expect_string_tuple(
            section["reading_steps"], "UI.reading_steps"
        )
        if len(reading_steps) < 2:
            raise ConfigError("UI.reading_steps must list at least two steps")
        return UiConfig(
            title=self._expect_non_empty_str(section["title"], "UI.title"),
            tagline=self._expect_non_empty_str(section["tagline"], "UI.tagline"),
            hero_subtitle=self._expect_non_empty_str(
                section["hero_subtitle"], "UI.hero_subtitle"
            ),
            santa_mark=self._expect_non_empty_str(
                section["santa_mark"], "UI.santa_mark"
            ),
            choice_single_label=self._expect_non_empty_str(
                section["choice_single_label"], "UI.choice_single_label"
            ),
            choice_single_detail=self._expect_non_empty_str(
                section["choice_single_detail"], "UI.choice_single_detail"
            ),
            choice_batch_label=self._expect_non_empty_str(
                section["choice_batch_label"], "UI.choice_batch_label"
            ),
            choice_batch_detail=self._expect_non_empty_str(
                section["choice_batch_detail"], "UI.choice_batch_detail"
            ),
            choice_demo_label=self._expect_non_empty_str(
                section["choice_demo_label"], "UI.choice_demo_label"
            ),
            choice_demo_detail=self._expect_non_empty_str(
                section["choice_demo_detail"], "UI.choice_demo_detail"
            ),
            compose_heading=self._expect_non_empty_str(
                section["compose_heading"], "UI.compose_heading"
            ),
            compose_batch_heading=self._expect_non_empty_str(
                section["compose_batch_heading"], "UI.compose_batch_heading"
            ),
            compose_hint_single=self._expect_non_empty_str(
                section["compose_hint_single"], "UI.compose_hint_single"
            ),
            compose_hint_batch=self._expect_non_empty_str(
                section["compose_hint_batch"], "UI.compose_hint_batch"
            ),
            tab_write=self._expect_non_empty_str(
                section["tab_write"], "UI.tab_write"
            ),
            tab_photo=self._expect_non_empty_str(
                section["tab_photo"], "UI.tab_photo"
            ),
            letter_placeholder=self._expect_non_empty_str(
                section["letter_placeholder"], "UI.letter_placeholder"
            ),
            from_label=self._expect_non_empty_str(
                section["from_label"], "UI.from_label"
            ),
            add_letter=self._expect_non_empty_str(
                section["add_letter"], "UI.add_letter"
            ),
            send_button=self._expect_non_empty_str(
                section["send_button"], "UI.send_button"
            ),
            photo_prompt=self._expect_non_empty_str(
                section["photo_prompt"], "UI.photo_prompt"
            ),
            photo_browse=self._expect_non_empty_str(
                section["photo_browse"], "UI.photo_browse"
            ),
            privacy_notice=self._expect_non_empty_str(
                section["privacy_notice"], "UI.privacy_notice"
            ),
            commission_note=self._expect_non_empty_str(
                section["commission_note"], "UI.commission_note"
            ),
            demo_heading=self._expect_non_empty_str(
                section["demo_heading"], "UI.demo_heading"
            ),
            demo_hint=self._expect_non_empty_str(
                section["demo_hint"], "UI.demo_hint"
            ),
            demo_friends_suffix=self._expect_non_empty_str(
                section["demo_friends_suffix"], "UI.demo_friends_suffix"
            ),
            demo_choices=self._expect_demo_choices(
                section["demo_choices"], "UI.demo_choices"
            ),
            reading_heading=self._expect_non_empty_str(
                section["reading_heading"], "UI.reading_heading"
            ),
            reading_steps=reading_steps,
            reading_step_stopped=self._expect_non_empty_str(
                section["reading_step_stopped"], "UI.reading_step_stopped"
            ),
            reading_step_delay_seconds=self._expect_non_negative_number(
                section["reading_step_delay_seconds"],
                "UI.reading_step_delay_seconds",
            ),
            letter_heading=self._expect_non_empty_str(
                section["letter_heading"], "UI.letter_heading"
            ),
            letter_hint=self._expect_non_empty_str(
                section["letter_hint"], "UI.letter_hint"
            ),
            toy_cap_notice=self._expect_non_empty_str(
                section["toy_cap_notice"], "UI.toy_cap_notice"
            ),
            shopping_heading=self._expect_non_empty_str(
                section["shopping_heading"], "UI.shopping_heading"
            ),
            shopping_hint=self._expect_non_empty_str(
                section["shopping_hint"], "UI.shopping_hint"
            ),
            shelf_badge=self._expect_non_empty_str(
                section["shelf_badge"], "UI.shelf_badge"
            ),
            shelf_explanation=self._expect_non_empty_str(
                section["shelf_explanation"], "UI.shelf_explanation"
            ),
            route_heading=self._expect_non_empty_str(
                section["route_heading"], "UI.route_heading"
            ),
            route_base_prefix=self._expect_non_empty_str(
                section["route_base_prefix"], "UI.route_base_prefix"
            ),
            route_mode_sleigh=self._expect_non_empty_str(
                section["route_mode_sleigh"], "UI.route_mode_sleigh"
            ),
            route_mode_car=self._expect_non_empty_str(
                section["route_mode_car"], "UI.route_mode_car"
            ),
            route_note_sleigh=self._expect_non_empty_str(
                section["route_note_sleigh"], "UI.route_note_sleigh"
            ),
            route_note_car=self._expect_non_empty_str(
                section["route_note_car"], "UI.route_note_car"
            ),
            map_unavailable=self._expect_non_empty_str(
                section["map_unavailable"], "UI.map_unavailable"
            ),
            route_map_height=self._expect_positive_int(
                section["route_map_height"], "UI.route_map_height"
            ),
            route_map_width=self._expect_positive_int(
                section["route_map_width"], "UI.route_map_width"
            ),
            route_map_zoom_car=self._expect_positive_int(
                section["route_map_zoom_car"], "UI.route_map_zoom_car"
            ),
            route_map_zoom_sleigh=self._expect_positive_int(
                section["route_map_zoom_sleigh"], "UI.route_map_zoom_sleigh"
            ),
            route_map_path_weight=self._expect_positive_int(
                section["route_map_path_weight"], "UI.route_map_path_weight"
            ),
            route_map_path_opacity=self._expect_number_between(
                section["route_map_path_opacity"], "UI.route_map_path_opacity", 0, 1
            ),
            route_map_animation_delay=self._expect_non_negative_int(
                section["route_map_animation_delay"], "UI.route_map_animation_delay"
            ),
            route_map_car_color=self._expect_non_empty_str(
                section["route_map_car_color"], "UI.route_map_car_color"
            ),
            route_map_sleigh_color=self._expect_non_empty_str(
                section["route_map_sleigh_color"], "UI.route_map_sleigh_color"
            ),
            route_map_base_mark=self._expect_non_empty_str(
                section["route_map_base_mark"], "UI.route_map_base_mark"
            ),
            route_map_stop_mark=self._expect_non_empty_str(
                section["route_map_stop_mark"], "UI.route_map_stop_mark"
            ),
            route_map_stop_number_background=self._expect_non_empty_str(
                section["route_map_stop_number_background"],
                "UI.route_map_stop_number_background",
            ),
            route_map_stop_number_color=self._expect_non_empty_str(
                section["route_map_stop_number_color"],
                "UI.route_map_stop_number_color",
            ),
            route_map_stop_number_html=self._expect_non_empty_str(
                section["route_map_stop_number_html"],
                "UI.route_map_stop_number_html",
            ),
            base_heading=self._expect_non_empty_str(
                section["base_heading"], "UI.base_heading"
            ),
            base_input_label=self._expect_non_empty_str(
                section["base_input_label"], "UI.base_input_label"
            ),
            base_button=self._expect_non_empty_str(
                section["base_button"], "UI.base_button"
            ),
            base_hint=self._expect_non_empty_str(
                section["base_hint"], "UI.base_hint"
            ),
            disclosure=self._expect_non_empty_str(
                section["disclosure"], "UI.disclosure"
            ),
            view_toy=self._expect_non_empty_str(
                section["view_toy"], "UI.view_toy"
            ),
            finale_heading=self._expect_non_empty_str(
                section["finale_heading"], "UI.finale_heading"
            ),
            finale_copy=self._expect_non_empty_str(
                section["finale_copy"], "UI.finale_copy"
            ),
            stamp=self._expect_non_empty_str(section["stamp"], "UI.stamp"),
            stamp_reason=self._expect_non_empty_str(
                section["stamp_reason"], "UI.stamp_reason"
            ),
            try_again=self._expect_non_empty_str(
                section["try_again"], "UI.try_again"
            ),
            start_over=self._expect_non_empty_str(
                section["start_over"], "UI.start_over"
            ),
            magic_heading=self._expect_non_empty_str(
                section["magic_heading"], "UI.magic_heading"
            ),
            magic_copy=self._expect_non_empty_str(
                section["magic_copy"], "UI.magic_copy"
            ),
            highlight_name_background=self._expect_non_empty_str(
                section["highlight_name_background"], "UI.highlight_name_background"
            ),
            highlight_address_background=self._expect_non_empty_str(
                section["highlight_address_background"],
                "UI.highlight_address_background",
            ),
            highlight_wish_background=self._expect_non_empty_str(
                section["highlight_wish_background"], "UI.highlight_wish_background"
            ),
            highlight_span_html=self._expect_non_empty_str(
                section["highlight_span_html"], "UI.highlight_span_html"
            ),
            wish_photo_html=self._expect_non_empty_str(
                section["wish_photo_html"], "UI.wish_photo_html"
            ),
            wish_photo_alt=self._expect_non_empty_str(
                section["wish_photo_alt"], "UI.wish_photo_alt"
            ),
            image_data_uri=self._expect_non_empty_str(
                section["image_data_uri"], "UI.image_data_uri"
            ),
            product_image_width=self._expect_positive_int(
                section["product_image_width"], "UI.product_image_width"
            ),
            landing_choice_css=self._expect_non_empty_str(
                section["landing_choice_css"], "UI.landing_choice_css"
            ),
            elf_svg=self._expect_non_empty_str(
                section["elf_svg"], "UI.elf_svg"
            ),
            theme_css=self._expect_non_empty_str(
                section["theme_css"], "UI.theme_css"
            ),
        )

    def _expect_demo_choices(
        self, value: object, context: str
    ) -> tuple[DemoChoiceConfig, ...]:
        """Require demo picker choices with an id, a theme name and a friends flag."""
        items = self._expect_sequence(value, context)
        choices: list[DemoChoiceConfig] = []
        for index, item in enumerate(items):
            entry_context = f"{context}[{index}]"
            entry = self._expect_mapping(item, entry_context)
            self._check_keys(
                entry, ("id", "name", "with_friends"), entry_context
            )
            choices.append(
                DemoChoiceConfig(
                    id=self._expect_non_empty_str(
                        entry["id"], f"{entry_context}.id"
                    ),
                    name=self._expect_non_empty_str(
                        entry["name"], f"{entry_context}.name"
                    ),
                    with_friends=self._expect_bool(
                        entry["with_friends"], f"{entry_context}.with_friends"
                    ),
                )
            )
        return tuple(choices)

    def _expect_log_level(self, value: object, context: str) -> str:
        """Require a valid logging level name."""
        level = self._expect_non_empty_str(value, context).upper()
        if level not in logging.getLevelNamesMapping():
            raise ConfigError(f"{context} is not a valid level: {level}")
        return level

    def _expect_log_levels(self, value: object, context: str) -> dict[str, str]:
        """Require a mapping of logger names to valid logging levels."""
        mapping = self._expect_mapping(value, context)
        return {
            name: self._expect_log_level(level, f"{context}.{name}")
            for name, level in mapping.items()
        }

    def _expect_mapping(self, value: object, context: str) -> dict[str, object]:
        """Require a string-keyed mapping and return it as a plain dict."""
        if not isinstance(value, Mapping):
            raise ConfigError(f"{context} must be a mapping")
        result: dict[str, object] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise ConfigError(f"{context} keys must be strings")
            result[key] = item
        return result

    def _check_keys(
        self,
        mapping: dict[str, object],
        required: tuple[str, ...],
        context: str,
    ) -> None:
        """Require exactly the listed keys in a config mapping."""
        missing = [key for key in required if key not in mapping]
        if missing:
            raise ConfigError(
                f"{context} is missing required keys: {', '.join(missing)}"
            )
        unknown = [key for key in mapping if key not in required]
        if unknown:
            raise ConfigError(
                f"{context} has unknown keys: {', '.join(unknown)}"
            )

    def _expect_non_empty_str(self, value: object, context: str) -> str:
        """Require a non-empty string value."""
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(f"{context} must be a non-empty string")
        return value

    def _expect_bool(self, value: object, context: str) -> bool:
        """Require a boolean value."""
        if not isinstance(value, bool):
            raise ConfigError(f"{context} must be a boolean")
        return value

    def _expect_sequence(self, value: object, context: str) -> Sequence[object]:
        """Require a non-string sequence value."""
        if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
            raise ConfigError(f"{context} must be a list")
        return cast(Sequence[object], value)

    def _expect_string_tuple(
        self, value: object, context: str
    ) -> tuple[str, ...]:
        """Require a sequence of non-empty strings."""
        items = self._expect_sequence(value, context)
        return tuple(
            self._expect_non_empty_str(item, f"{context}[{index}]")
            for index, item in enumerate(items)
        )

    def _expect_positive_int(self, value: object, context: str) -> int:
        """Require a positive integer value."""
        return self._expect_int(value, context, 1)

    def _expect_non_negative_int(self, value: object, context: str) -> int:
        """Require a non-negative integer value."""
        return self._expect_int(value, context, 0)

    def _expect_int(self, value: object, context: str, minimum: int) -> int:
        """Require an integer at or above a minimum."""
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ConfigError(f"{context} must be an integer of at least {minimum}")
        return value

    def _expect_int_tuple(
        self, value: object, context: str
    ) -> tuple[int, ...]:
        """Require a sequence of positive integers."""
        items = self._expect_sequence(value, context)
        return tuple(
            self._expect_positive_int(item, f"{context}[{index}]")
            for index, item in enumerate(items)
        )

    def _expect_positive_number(self, value: object, context: str) -> float:
        """Require a positive number value."""
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or value <= 0
        ):
            raise ConfigError(f"{context} must be a positive number")
        return float(value)

    def _expect_non_negative_number(self, value: object, context: str) -> float:
        """Require a number value at or above zero."""
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or value < 0
        ):
            raise ConfigError(f"{context} must be a non-negative number")
        return float(value)

    def _expect_number_between(
        self, value: object, context: str, minimum: float, maximum: float
    ) -> float:
        """Require a number value within an inclusive range."""
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not minimum <= value <= maximum
        ):
            raise ConfigError(
                f"{context} must be a number between {minimum} and {maximum}"
            )
        return float(value)

    def _expect_quality(self, value: object, context: str) -> int:
        """Require an image quality integer between one and one hundred."""
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 1 <= value <= 100
        ):
            raise ConfigError(f"{context} must be an integer between 1 and 100")
        return value

    def _expect_placeholder(
        self, template: str, placeholder: str, context: str
    ) -> None:
        """Require a named placeholder inside a message template."""
        marker = "{" + placeholder + "}"
        if marker not in template:
            raise ConfigError(
                f"{context} must contain the {placeholder} placeholder"
            )

    def _expect_number_tuple(
        self, value: object, context: str
    ) -> tuple[float, ...]:
        """Require a sequence of numbers."""
        items = self._expect_sequence(value, context)
        result: list[float] = []
        for index, item in enumerate(items):
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                raise ConfigError(f"{context}[{index}] must be a number")
            result.append(float(item))
        return tuple(result)

    def _resolve_relative_path(self, value: str, base_directory: Path) -> Path:
        """Resolve a config path relative to the config file directory."""
        candidate = Path(value).expanduser()
        if not candidate.is_absolute():
            candidate = base_directory / candidate
        return candidate.resolve()
