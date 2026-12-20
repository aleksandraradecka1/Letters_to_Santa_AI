"""Validate and normalise one letter image before extraction."""

import logging
from enum import StrEnum
from io import BytesIO
from typing import cast

from PIL import Image, ImageOps, UnidentifiedImageError

from letters_to_santa_ai.config import SafetyConfig
from letters_to_santa_ai.schemas import LetterImage, LetterImageFormat

LOGGER = logging.getLogger(__name__)


class ImageRejection(StrEnum):
    """Name why one letter image could not be used."""

    UNSUPPORTED_FORMAT = "unsupported_format"
    FILE_TOO_LARGE = "file_too_large"
    IMAGE_TOO_LARGE = "image_too_large"
    UNREADABLE = "unreadable"


class LetterImageRejected(Exception):
    """Signal that one letter image broke an input rule."""

    def __init__(self, reason: ImageRejection) -> None:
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
            raise LetterImageRejected(ImageRejection.FILE_TOO_LARGE)
        image_format, opened = self._open(data)
        return self._normalise(opened, image_format)

    def _open(self, data: bytes) -> tuple[LetterImageFormat, Image.Image]:
        """Read the image header and check its format and pixel count."""
        try:
            opened = Image.open(BytesIO(data))
        except Image.DecompressionBombError as error:
            raise LetterImageRejected(ImageRejection.IMAGE_TOO_LARGE) from error
        except (UnidentifiedImageError, OSError, ValueError) as error:
            raise LetterImageRejected(ImageRejection.UNREADABLE) from error
        if opened.format not in self._safety.image_formats:
            opened.close()
            raise LetterImageRejected(ImageRejection.UNSUPPORTED_FORMAT)
        width, height = opened.size
        if width * height > self._safety.max_image_pixels:
            opened.close()
            raise LetterImageRejected(ImageRejection.IMAGE_TOO_LARGE)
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
            prepared = self._convert_mode(image, image_format)
            prepared.info.clear()
            buffer = BytesIO()
            prepared.save(
                buffer,
                format=image_format,
                **self._save_options(image_format),
            )
        except (OSError, ValueError) as error:
            raise LetterImageRejected(ImageRejection.UNREADABLE) from error
        finally:
            opened.close()
        return LetterImage(
            data=buffer.getvalue(),
            media_type=self._safety.image_formats[image_format],
            format=image_format,
            width=prepared.width,
            height=prepared.height,
        )

    def _convert_mode(
        self, image: Image.Image, image_format: LetterImageFormat
    ) -> Image.Image:
        """Convert image modes that the target format cannot encode."""
        if image_format == "JPEG" and image.mode not in {"RGB", "L"}:
            return image.convert("RGB")
        if image_format == "WEBP" and image.mode not in {"RGB", "RGBA"}:
            return image.convert("RGB")
        return image

    def _save_options(
        self, image_format: LetterImageFormat
    ) -> dict[str, object]:
        """Return the encoder settings for the target image format."""
        if image_format == "JPEG":
            return {"quality": self._safety.image_jpeg_quality}
        if image_format == "WEBP":
            return {"quality": self._safety.image_webp_quality}
        return {}
