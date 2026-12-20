"""Test domain schemas and recorded external-service fixtures."""

import json
import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from letters_to_santa_ai.schemas import (
    Channel3SearchResponse,
    ExtractionResult,
    GeoCoord,
    LetterImage,
    LetterState,
    Offer,
    Price,
    ProductMatch,
    ToyExtraction,
)

LOGGER = logging.getLogger(__name__)
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(name: str) -> dict[str, object]:
    """Load a JSON fixture from the test fixture directory."""
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def _make_offer(
    availability: str | None = "InStock",
    url: str = "https://buy.trychannel3.com/c50567ef-3203-575a-8bd7-53867d8977ef",
) -> Offer:
    """Build an offer for testing with optional availability overrides."""
    fields: dict[str, object] = {
        "url": url,
        "domain": "plantoys.com",
        "price": Price(price=14.99, currency="USD"),
    }
    if availability is not None:
        fields["availability"] = availability
    return Offer.model_validate(fields)


def test_toy_extraction_defaults_quantity_to_none() -> None:
    """Default the optional quantity to none."""
    toy = ToyExtraction(name="a red fire truck")
    assert toy.name == "a red fire truck"
    assert toy.quantity is None


def test_toy_extraction_keeps_quantity_and_rejects_text() -> None:
    """Accept an integer quantity and reject non-numeric text."""
    toy = ToyExtraction(name="teddy bears", quantity=5)
    assert toy.quantity == 5
    with pytest.raises(ValidationError):
        ToyExtraction(name="teddy bears", quantity="five")


def test_geo_coord_requires_numeric_coordinates() -> None:
    """Store numeric coordinates and reject non-numeric values."""
    coord = GeoCoord(latitude=66.5039, longitude=25.7294)
    assert coord.latitude == 66.5039
    assert coord.longitude == 25.7294
    with pytest.raises(ValidationError):
        GeoCoord(latitude="north", longitude=25.7294)


def test_letter_state_defaults_follow_spec() -> None:
    """Apply the specified defaults to a new letter state."""
    state = LetterState(raw_input="Dear Santa")
    assert state.raw_input == "Dear Santa"
    assert state.image is None
    assert state.is_letter_to_santa is False
    assert state.toys == []
    assert state.address is None
    assert state.child_name == "Santa's Fun"
    assert state.rejection_message is None
    assert state.product_matches == []
    assert state.geocoded_address is None
    assert state.route_geometry is None
    assert state.ui_progress == ""


def test_letter_state_accepts_populated_values() -> None:
    """Keep populated letter state values and nested models."""
    state = LetterState(
        raw_input="Dear Santa, I am Joonas.",
        is_letter_to_santa=True,
        toys=[ToyExtraction(name="teddy bear", quantity=2)],
        address="Rovaniemi, Finland",
        child_name="Joonas",
        rejection_message="No toys this time",
        geocoded_address=GeoCoord(latitude=66.5039, longitude=25.7294),
        route_geometry={"type": "LineString", "coordinates": [[25.7294, 66.5039]]},
        ui_progress="reading",
    )
    assert state.toys == [ToyExtraction(name="teddy bear", quantity=2)]
    assert state.geocoded_address == GeoCoord(latitude=66.5039, longitude=25.7294)
    assert state.route_geometry == {
        "type": "LineString",
        "coordinates": [[25.7294, 66.5039]],
    }
    assert state.ui_progress == "reading"


def test_letter_state_rejects_invalid_field_types() -> None:
    """Reject invalid state field types and missing raw input."""
    with pytest.raises(ValidationError):
        LetterState(raw_input="Dear Santa", is_letter_to_santa="maybe")
    with pytest.raises(ValidationError):
        LetterState(raw_input="Dear Santa", toys=["teddy bear"])
    with pytest.raises(ValidationError):
        LetterState()


def test_letter_image_holds_processed_bytes_and_dimensions() -> None:
    """Keep processed image bytes, media type, format, and dimensions."""
    image = LetterImage(
        data=b"\x89PNG",
        media_type="image/png",
        format="PNG",
        width=1200,
        height=800,
    )
    assert image.data == b"\x89PNG"
    assert image.media_type == "image/png"
    assert image.format == "PNG"
    assert image.width == 1200
    assert image.height == 800


def test_letter_image_rejects_unknown_format_and_text_bytes() -> None:
    """Reject formats outside the accepted set and non-byte image data."""
    with pytest.raises(ValidationError):
        LetterImage(
            data=b"\x89PNG",
            media_type="image/gif",
            format="GIF",
            width=10,
            height=10,
        )
    with pytest.raises(ValidationError):
        LetterImage(
            data="not bytes",
            media_type="image/png",
            format="PNG",
            width=10,
            height=10,
        )


def test_extraction_result_validates_structured_extraction_fixture() -> None:
    """Validate a structured extraction fixture matching the OpenRouter shape."""
    payload = _load_fixture("openrouter_extraction.json")
    result = ExtractionResult.model_validate(payload)
    assert result.is_letter_to_santa is True
    assert result.child_name == "Joonas"
    assert result.address == "Kluuvisi, Rovaniemi, Finland"
    assert result.geocoding_address == "Kluuvisi, Rovaniemi, Finland"
    assert result.toys == [ToyExtraction(name="a storybook to read before bed")]


def test_extraction_result_allows_null_address() -> None:
    """Allow an extraction without an address."""
    result = ExtractionResult(
        is_letter_to_santa=True,
        child_name="Santa's Fun",
        toys=[ToyExtraction(name="a big teddy bear")],
        address=None,
    )
    assert result.address is None
    assert result.geocoding_address is None


def test_extraction_result_defaults_a_missing_geocoding_address() -> None:
    """Fall back to no geocoding address when the model omits the field."""
    result = ExtractionResult(
        is_letter_to_santa=True,
        child_name="Santa's Fun",
        toys=[ToyExtraction(name="a big teddy bear")],
        address="Kluuvisi, Rovaniemi, Finland",
    )
    assert result.geocoding_address is None


def test_extraction_result_prefers_the_geocoding_address() -> None:
    """Hand the geocoder the map-search address when the model returns one."""
    result = ExtractionResult(
        is_letter_to_santa=True,
        child_name="Joonas",
        toys=[],
        address="I live at Rovakatu 1 in Rovaniemi, Finland",
        geocoding_address="Rovakatu 1, Rovaniemi, Finland",
    )
    assert result.geocodable_address == "Rovakatu 1, Rovaniemi, Finland"


def test_extraction_result_falls_back_to_the_verbatim_address() -> None:
    """Hand the geocoder the verbatim address when the model omits the new field."""
    result = ExtractionResult(
        is_letter_to_santa=True,
        child_name="Joonas",
        toys=[],
        address="Kluuvisi, Rovaniemi, Finland",
    )
    assert result.geocodable_address == "Kluuvisi, Rovaniemi, Finland"


def test_extraction_result_rejects_invalid_field_types() -> None:
    """Reject invalid extraction field types and missing fields."""
    with pytest.raises(ValidationError):
        ExtractionResult(
            is_letter_to_santa="yes",
            child_name="Joonas",
            toys=[],
            address=None,
        )
    with pytest.raises(ValidationError):
        ExtractionResult(
            is_letter_to_santa=True,
            child_name="Joonas",
            toys=[{"quantity": 1}],
            address=None,
        )
    with pytest.raises(ValidationError):
        ExtractionResult(
            is_letter_to_santa=True,
            child_name="Joonas",
            toys=[],
        )


def test_price_validates_amounts_and_iso_currency() -> None:
    """Validate price amounts and a three-letter uppercase currency code."""
    price = Price(price=14.99, compare_at_price=19.99, currency="USD")
    assert price.price == 14.99
    assert price.compare_at_price == 19.99
    assert price.currency == "USD"
    with pytest.raises(ValidationError):
        Price(price="free", currency="USD")
    with pytest.raises(ValidationError):
        Price(price=14.99, currency="usd")
    with pytest.raises(ValidationError):
        Price(price=14.99, currency="US")


def test_price_allows_missing_compare_at_price() -> None:
    """Default compare-at price to none when absent."""
    price = Price(price=14.99, currency="USD")
    assert price.compare_at_price is None


def test_offer_validates_required_fields_and_defaults() -> None:
    """Validate offer fields, defaults, availability, and buy-link host."""
    offer = _make_offer()
    assert offer.condition is None
    assert offer.max_commission_rate is None
    assert offer.shipping_policy is None
    assert offer.return_policy is None
    with pytest.raises(ValidationError):
        _make_offer(availability="SoldOut")
    with pytest.raises(ValidationError):
        _make_offer(availability=None)
    with pytest.raises(ValidationError):
        _make_offer(url="https://retailer.example/product")


def test_channel3_search_response_validates_recorded_fixture() -> None:
    """Validate a recorded Channel3 search response."""
    payload = _load_fixture("channel3_search_fire_truck.json")
    response = Channel3SearchResponse.model_validate(payload)
    assert len(response.products) == 5
    first_product = response.products[0]
    assert first_product.id == "3IR50yQ"
    assert first_product.title == "Fire Truck"
    assert first_product.brands[0].name == "Plan Toys"
    assert first_product.offers[0].price.currency == "USD"
    assert first_product.offers[0].availability == "InStock"
    assert first_product.offers[0].condition == "new"
    assert first_product.offers[0].shipping_policy is not None
    assert first_product.offers[0].return_policy is not None
    assert response.next_page_token is not None


def test_channel3_search_response_allows_empty_results() -> None:
    """Allow a search envelope with no products and no next page token."""
    response = Channel3SearchResponse(products=[])
    assert response.products == []
    assert response.next_page_token is None


def test_product_match_requires_id_and_title() -> None:
    """Require a product id and title while defaulting optional fields."""
    product = ProductMatch(id="3IR50yQ", title="Fire Truck")
    assert product.description is None
    assert product.offers is None
    assert product.gender is None
    assert product.age is None
    with pytest.raises(ValidationError):
        ProductMatch(id="3IR50yQ")
    with pytest.raises(ValidationError):
        ProductMatch(title="Fire Truck")


def test_product_match_rejects_invalid_enum_values() -> None:
    """Reject unsupported gender and age values."""
    with pytest.raises(ValidationError):
        ProductMatch(id="3IR50yQ", title="Fire Truck", gender="unisex")
    with pytest.raises(ValidationError):
        ProductMatch(id="3IR50yQ", title="Fire Truck", age="teenager")
