"""Validate and normalise one letter image before extraction."""

import logging
from enum import StrEnum
from io import BytesIO
from typing import cast

from PIL import Image, ImageOps, UnidentifiedImageError

from letters_to_santa_ai.config import SafetyConfig
from letters_to_santa_ai.schemas import LetterImage, LetterImageFormat

LOGGER = logging.getLogger(__name__)


class ImageRejectionReason(StrEnum):
    """Name why one letter image could not be used."""

    UNSUPPORTED_FORMAT = "unsupported_format"
    FILE_TOO_LARGE = "file_too_large"
    IMAGE_TOO_LARGE = "image_too_large"
    UNREADABLE = "unreadable"


class LetterImageRejected(Exception):
    """Signal that one letter image broke an input rule."""

    def __init__(self, reason: ImageRejectionReason) -> None:
        """Remember the reason the image was rejected."""
        super().__init__(reason.value)
        self.reason = reason


class LetterImageProcessor:
    """Turn an uploaded image into a small, metadata-free letter image."""

    def __init__(self, safety: SafetyConfig) -> None:
        """Keep the limits and output settings for letter images."""
        self._safety = safety

    def process(self, data: bytes) -> LetterImage:
        """Validate, downscale, and re-encode one image without metadata."""
        if len(data) > self._safety.max_image_bytes:
            raise LetterImageRejected(ImageRejectionReason.FILE_TOO_LARGE)
        image_format, opened = self._open(data)
        prepared = self._normalise(opened, image_format)
        LOGGER.debug(
            "Prepared a letter image (%s, %dx%d).",
            prepared.format,
            prepared.width,
            prepared.height,
        )
        return prepared

    def _open(self, data: bytes) -> tuple[LetterImageFormat, Image.Image]:
        """Read the image header and check its format and pixel count."""
        try:
            opened = Image.open(BytesIO(data))
        except Image.DecompressionBombError as error:
            raise LetterImageRejected(
                ImageRejectionReason.IMAGE_TOO_LARGE
            ) from error
        except (UnidentifiedImageError, OSError, ValueError) as error:
            raise LetterImageRejected(ImageRejectionReason.UNREADABLE) from error
        if opened.format not in self._safety.image_formats:
            opened.close()
            raise LetterImageRejected(ImageRejectionReason.UNSUPPORTED_FORMAT)
        width, height = opened.size
        if width * height > self._safety.max_image_pixels:
            opened.close()
            raise LetterImageRejected(ImageRejectionReason.IMAGE_TOO_LARGE)
        return cast(LetterImageFormat, opened.format), opened

    def _normalise(
        self, opened: Image.Image, image_format: LetterImageFormat
    ) -> LetterImage:
        """Decode the image and re-encode it without metadata."""
        try:
            opened.load()
            image = ImageOps.exif_transpose(opened)
            image.thumbnail(
                (self._safety.max_image_side, self._safety.max_image_side),
                Image.Resampling.LANCZOS,
            )
            prepared, save_options = self._prepare_for_encoding(
                image, image_format
            )
            prepared.info.clear()
            buffer = BytesIO()
            prepared.save(buffer, format=image_format, **save_options)
        except (OSError, ValueError) as error:
            raise LetterImageRejected(ImageRejectionReason.UNREADABLE) from error
        finally:
            opened.close()
        return LetterImage(
            data=buffer.getvalue(),
            media_type=self._safety.image_formats[image_format],
            format=image_format,
            width=prepared.width,
            height=prepared.height,
        )

    def _prepare_for_encoding(
        self, image: Image.Image, image_format: LetterImageFormat
    ) -> tuple[Image.Image, dict[str, object]]:
        """Convert the image mode and choose encoder settings for its format."""
        if image_format == "JPEG":
            converted = image if image.mode in {"RGB", "L"} else image.convert("RGB")
            return converted, {"quality": self._safety.image_jpeg_quality}
        if image_format == "WEBP":
            options: dict[str, object] = {
                "quality": self._safety.image_webp_quality
            }
            if image.mode in {"RGB", "RGBA"}:
                return image, options
            has_alpha = "A" in image.mode or "transparency" in image.info
            return image.convert("RGBA" if has_alpha else "RGB"), options
        return image, {}
