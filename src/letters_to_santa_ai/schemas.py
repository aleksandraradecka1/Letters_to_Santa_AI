"""Define the Pydantic domain schemas shared across the application."""

import logging
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

LOGGER = logging.getLogger(__name__)

CurrencyCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Channel3BuyUrl = Annotated[
    str, StringConstraints(pattern=r"^https://(?:www\.)?buy\.trychannel3\.com/")
]
OfferAvailability = Literal["InStock", "OutOfStock"]
OfferCondition = Literal["new", "used"]
LetterImageFormat = Literal["PNG", "JPEG", "WEBP"]
ProductGender = Literal["male", "female"]
ProductAge = Literal["newborn", "infant", "toddler", "kids", "adult"]
ImageShotType = Literal[
    "hero",
    "lifestyle",
    "on_model",
    "detail",
    "scale_reference",
    "angle_view",
    "flat_lay",
    "in_use",
    "packaging",
    "size_chart",
    "product_information",
    "merchant_information",
]


class DomainModel(BaseModel):
    """Configure strict type validation for all domain schemas."""

    model_config = ConfigDict(strict=True)


class ToyExtraction(DomainModel):
    """Represent one toy wish extracted from a letter."""

    name: str
    quantity: int | None = None


class GeoCoord(DomainModel):
    """Represent a latitude and longitude pair."""

    latitude: float
    longitude: float


class LetterImage(DomainModel):
    """Represent a validated letter image ready for extraction."""

    data: bytes
    media_type: str
    format: LetterImageFormat
    width: int
    height: int


class LetterDraft(DomainModel):
    """Hold one letter exactly as the visitor entered it."""

    text: str = ""
    images: tuple[bytes, ...] = ()


class Price(DomainModel):
    """Represent a product price in a currency."""

    price: float
    compare_at_price: float | None = None
    currency: CurrencyCode


class Money(DomainModel):
    """Represent a monetary amount in a currency."""

    amount: float
    currency: CurrencyCode


class ShippingOption(DomainModel):
    """Represent one shipping option offered by a merchant."""

    name: str | None = None
    cost: Money | None = None
    free_minimum: Money | None = None
    delivery_days_max: int | None = None
    delivery_days_min: int | None = None


class ShippingPolicy(DomainModel):
    """Represent a merchant shipping policy for an offer."""

    free_shipping_minimum: Money | None = None
    shipping_cost: Money | None = None
    delivery_days_max: int | None = None
    fastest_delivery_days: int | None = None
    options: list[ShippingOption] = Field(default_factory=list)


class ReturnOption(DomainModel):
    """Represent one return option offered by a merchant."""

    window_days: int | None = None
    free: bool | None = None
    return_fee: Money | None = None
    restocking_fee_percent: float | None = None
    restocking_fee_amount: Money | None = None
    refund_types: list[str] = Field(default_factory=list)
    return_methods: list[str] = Field(default_factory=list)


class ReturnPolicy(DomainModel):
    """Represent a merchant return policy for an offer."""

    accepted: bool | None = None
    window_days: int | None = None
    window_unlimited: bool | None = None
    free: bool | None = None
    return_fee: Money | None = None
    restocking_fee: bool | None = None
    refund_types: list[str] = Field(default_factory=list)
    return_methods: list[str] = Field(default_factory=list)
    options: list[ReturnOption] = Field(default_factory=list)


class Offer(DomainModel):
    """Represent a purchasable offer from a merchant."""

    url: Channel3BuyUrl
    domain: str
    price: Price
    availability: OfferAvailability
    condition: OfferCondition | None = None
    max_commission_rate: float | None = None
    shipping_policy: ShippingPolicy | None = None
    return_policy: ReturnPolicy | None = None


class ProductBrand(DomainModel):
    """Represent a brand associated with a product."""

    id: str
    name: str


class ProductImage(DomainModel):
    """Represent one image associated with a product."""

    url: str
    cleaned_url: str | None = None
    is_main_image: bool | None = None
    shot_type: ImageShotType | None = None
    alt_text: str | None = None


class CategoryPathEntry(DomainModel):
    """Represent one category entry in a category path."""

    slug: str
    title: str


class ProductCategory(DomainModel):
    """Represent the category summary of a product."""

    slug: str
    title: str
    path: list[CategoryPathEntry] = Field(default_factory=list)
    has_children: bool = False


class ProductColor(DomainModel):
    """Represent one dominant color of a product."""

    hex: str
    percentage: float


class ProductRatings(DomainModel):
    """Represent the cross-merchant rating rollup of a product."""

    value: float
    count: int
    source_count: int


class VariantOptionValue(DomainModel):
    """Represent one selectable value of a product variant option."""

    label: str
    exists: bool
    available: OfferAvailability | None = None
    thumbnail_url: str | None = None
    product_id: str | None = None


class VariantOption(DomainModel):
    """Represent one variant option group of a product."""

    name: str
    values: list[VariantOptionValue]


class SelectedVariantOption(DomainModel):
    """Represent the selected value of a product variant option."""

    name: str
    label: str


class ProductVariants(DomainModel):
    """Represent the variant options of a product."""

    options: list[VariantOption] = Field(default_factory=list)
    selected: list[SelectedVariantOption] = Field(default_factory=list)


class ProductMatch(DomainModel):
    """Represent a product matched to a toy wish."""

    id: str
    title: str
    description: str | None = None
    brands: list[ProductBrand] | None = None
    images: list[ProductImage] | None = None
    category: ProductCategory | None = None
    gender: ProductGender | None = None
    age: ProductAge | None = None
    materials: list[str] | None = None
    key_features: list[str] | None = None
    colors: list[ProductColor] | None = None
    sticker_url: str | None = None
    offers: list[Offer] | None = None
    variants: ProductVariants | None = None
    structured_attributes: dict[str, list[str]] | None = None
    ratings: ProductRatings | None = None


class Channel3SearchResponse(DomainModel):
    """Represent the response envelope of a Channel3 product search."""

    products: list[ProductMatch]
    next_page_token: str | None = None


class LetterState(DomainModel):
    """Represent the workflow state of one letter."""

    raw_input: str
    image: LetterImage | None = None
    is_letter_to_santa: bool = False
    toys: list[ToyExtraction] = Field(default_factory=list)
    address: str | None = None
    geocoding_address: str | None = None
    child_name: str = "Santa's Fun"
    rejection_message: str | None = None
    product_matches: list[ProductMatch] = Field(default_factory=list)
    geocoded_address: GeoCoord | None = None
    route_geometry: dict[str, object] | None = None
    ui_progress: str = ""

    @property
    def geocodable_address(self) -> str | None:
        """Return the address to send to the geocoder."""
        return self.geocoding_address or self.address


class ExtractionResult(DomainModel):
    """Represent the structured output extracted from one letter."""

    is_letter_to_santa: bool
    child_name: str
    toys: list[ToyExtraction]
    address: str | None
    geocoding_address: str | None = None

    @property
    def geocodable_address(self) -> str | None:
        """Return the address to send to the geocoder."""
        return self.geocoding_address or self.address
