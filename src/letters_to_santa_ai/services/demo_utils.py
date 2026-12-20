"""Share the demo artifact naming and image-collection rules."""

import hashlib
import logging
from pathlib import Path

from letters_to_santa_ai.schemas import ProductMatch

LOGGER = logging.getLogger(__name__)


def letter_files(letters_dir: Path, suffix: str) -> list[Path]:
    """Return a demo's letter files in name order."""
    return sorted(path for path in letters_dir.glob(f"*{suffix}") if path.is_file())


def image_file_stem(remote_url: str, characters: int) -> str:
    """Hash a remote image URL into a stable file-name stem."""
    digest = hashlib.sha256(remote_url.encode("utf-8")).hexdigest()
    return digest[:characters]


def product_image_urls(product: ProductMatch) -> tuple[str, ...]:
    """Collect the distinct cacheable image URLs of one product."""
    urls: list[str] = []
    for image in product.images or []:
        urls.append(image.url)
        if image.cleaned_url:
            urls.append(image.cleaned_url)
    if product.sticker_url:
        urls.append(product.sticker_url)
    return tuple(dict.fromkeys(urls))
