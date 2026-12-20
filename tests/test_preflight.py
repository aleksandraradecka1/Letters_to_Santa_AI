"""Test the input preflight rules and the letter image pipeline."""

import logging
import struct
import zlib
from dataclasses import replace
from io import BytesIO

import pytest
from PIL import Image, PngImagePlugin

from letters_to_santa_ai.config import ConfigLoader
from letters_to_santa_ai.schemas import LetterDraft
from letters_to_santa_ai.workflow.preflight import InputPreflight

LOGGER = logging.getLogger(__name__)
CONFIG = ConfigLoader().load()
SAFETY = CONFIG.safety
NOTICES = CONFIG.notices


def _preflight() -> InputPreflight:
    """Build a preflight using the repository safety limits and notices."""
    return InputPreflight(SAFETY, NOTICES)


def _image_bytes(
    image_format: str = "PNG",
    size: tuple[int, int] = (64, 48),
) -> bytes:
    """Encode a solid-colour test image in the requested format."""
    buffer = BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buffer, format=image_format)
    return buffer.getvalue()


def _png_with_header_size(width: int, height: int) -> bytes:
    """Build a PNG whose header claims the given size without pixel data."""
    def chunk(kind: bytes, payload: bytes) -> bytes:
        """Wrap a payload in a PNG chunk with its checksum."""
        checksum = zlib.crc32(kind + payload) & 0xFFFFFFFF
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", checksum)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"\x00" * 16))
        + chunk(b"IEND", b"")
    )


def _image_rejection_message(reason: str) -> str:
    """Build the exact image rejection notice for one reason."""
    return (
        "This image couldn't be used: "
        + reason
        + ". Please upload one PNG, JPEG, or WebP image up to 10 MB and 25 "
        "megapixels — a regular phone photo works fine."
    )


def test_letter_within_character_limit_is_ready_for_extraction() -> None:
    """Accept a letter whose text is exactly at the character limit."""
    text = "x" * 4000
    state = _preflight().prepare(LetterDraft(text=text))
    assert state.raw_input == text
    assert state.rejection_message is None
    assert state.image is None
    assert state.toys == []
    assert state.address is None


def test_letter_over_character_limit_is_rejected_with_shortening_notice() -> None:
    """Reject a letter above the character limit with the shortening notice."""
    state = _preflight().prepare(LetterDraft(text="x" * 4001))
    assert state.rejection_message == (
        "This letter is too long — please shorten it to 4000 characters or fewer."
    )
    assert state.image is None
    assert state.toys == []
    assert state.address is None


def test_letter_with_two_images_is_rejected_with_one_image_notice() -> None:
    """Reject a letter carrying more than one image."""
    png = _image_bytes("PNG")
    state = _preflight().prepare(
        LetterDraft(text="Dear Santa", images=(png, png))
    )
    assert state.rejection_message == (
        "Only one image can go with each letter — please upload one PNG, JPEG, "
        "or WebP image up to 10 MB and 25 megapixels."
    )
    assert state.image is None
    assert state.toys == []


def test_png_image_is_prepared_for_extraction() -> None:
    """Accept a PNG image and hand over a decodable prepared image."""
    state = _preflight().prepare(
        LetterDraft(images=(_image_bytes("PNG", size=(64, 48)),))
    )
    assert state.rejection_message is None
    assert state.image is not None
    assert state.image.format == "PNG"
    assert state.image.media_type == "image/png"
    assert (state.image.width, state.image.height) == (64, 48)
    with Image.open(BytesIO(state.image.data)) as reopened:
        assert reopened.format == "PNG"
        assert reopened.size == (64, 48)


def test_gif_image_is_rejected_as_unsupported_format() -> None:
    """Reject an image format outside PNG, JPEG, and WebP."""
    state = _preflight().prepare(
        LetterDraft(images=(_image_bytes("GIF", size=(32, 32)),))
    )
    assert state.rejection_message == _image_rejection_message(
        "unsupported format"
    )
    assert state.image is None


def test_image_over_the_byte_limit_is_rejected_as_file_too_large() -> None:
    """Reject an image whose bytes exceed the configured file size."""
    safety = replace(SAFETY, max_image_bytes=100)
    state = InputPreflight(safety, NOTICES).prepare(
        LetterDraft(images=(b"x" * 101,))
    )
    assert state.rejection_message == _image_rejection_message("file too large")
    assert state.image is None


def test_image_at_the_byte_limit_is_accepted() -> None:
    """Accept an image whose bytes sit exactly at the file size limit."""
    data = _image_bytes("PNG", size=(64, 48))
    safety = replace(SAFETY, max_image_bytes=len(data))
    state = InputPreflight(safety, NOTICES).prepare(
        LetterDraft(images=(data,))
    )
    assert state.rejection_message is None
    assert state.image is not None


def test_over_pixel_image_is_rejected_from_header_before_decoding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject an over-pixel image from its header without decoding pixels."""
    def fail_decode(self: Image.Image) -> None:
        """Fail loudly when any pixel data is decoded."""
        raise AssertionError("image pixels were decoded before the header check")

    monkeypatch.setattr(Image.Image, "load", fail_decode)
    data = _png_with_header_size(6000, 6000)
    state = _preflight().prepare(LetterDraft(images=(data,)))
    assert state.rejection_message == _image_rejection_message("image too large")
    assert state.image is None


def test_image_at_the_pixel_limit_is_accepted() -> None:
    """Accept an image whose pixel count sits exactly at the limit."""
    safety = replace(SAFETY, max_image_pixels=64 * 48)
    state = InputPreflight(safety, NOTICES).prepare(
        LetterDraft(images=(_image_bytes("PNG", size=(64, 48)),))
    )
    assert state.rejection_message is None
    assert state.image is not None


def test_image_one_pixel_over_the_limit_is_rejected() -> None:
    """Reject an image whose pixel count exceeds the limit by one pixel."""
    safety = replace(SAFETY, max_image_pixels=64 * 48 - 1)
    state = InputPreflight(safety, NOTICES).prepare(
        LetterDraft(images=(_image_bytes("PNG", size=(64, 48)),))
    )
    assert state.rejection_message == _image_rejection_message("image too large")
    assert state.image is None


def test_unreadable_bytes_are_rejected_as_couldnt_be_read() -> None:
    """Reject bytes that are not an image at all."""
    state = _preflight().prepare(LetterDraft(images=(b"not an image",)))
    assert state.rejection_message == _image_rejection_message(
        "couldn't be read"
    )
    assert state.image is None


def test_truncated_image_is_rejected_as_couldnt_be_read() -> None:
    """Reject an image whose header reads but whose pixel data is broken."""
    data = _image_bytes("PNG", size=(200, 200))
    state = _preflight().prepare(
        LetterDraft(images=(data[: len(data) // 2],))
    )
    assert state.rejection_message == _image_rejection_message(
        "couldn't be read"
    )
    assert state.image is None


def test_text_and_image_travel_together_in_the_prepared_state() -> None:
    """Keep the letter text alongside its prepared image."""
    state = _preflight().prepare(
        LetterDraft(text="Dear Santa", images=(_image_bytes("PNG"),))
    )
    assert state.raw_input == "Dear Santa"
    assert state.image is not None
    assert state.rejection_message is None


def test_image_is_downscaled_to_the_longest_side_limit() -> None:
    """Downscale a large image so its longest side meets the limit."""
    state = _preflight().prepare(
        LetterDraft(images=(_image_bytes("JPEG", size=(3000, 2000)),))
    )
    assert state.rejection_message is None
    assert state.image is not None
    assert state.image.format == "JPEG"
    assert (state.image.width, state.image.height) == (1568, 1045)


def test_small_image_is_not_enlarged() -> None:
    """Leave an image smaller than the longest-side limit at its own size."""
    state = _preflight().prepare(
        LetterDraft(images=(_image_bytes("JPEG", size=(64, 48)),))
    )
    assert state.image is not None
    assert (state.image.width, state.image.height) == (64, 48)


def test_reencoded_jpeg_is_stripped_of_exif_metadata() -> None:
    """Re-encode a JPEG so its EXIF metadata is gone."""
    image = Image.new("RGB", (40, 20), (10, 20, 30))
    exif = Image.Exif()
    exif[0x010E] = "secret caption"
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    source = buffer.getvalue()
    with Image.open(BytesIO(source)) as original:
        assert "exif" in original.info

    state = _preflight().prepare(LetterDraft(images=(source,)))
    assert state.image is not None
    assert state.image.data != source
    with Image.open(BytesIO(state.image.data)) as prepared:
        assert "exif" not in prepared.info
        assert prepared.getexif().get(0x010E) is None


def test_reencoded_png_is_stripped_of_text_metadata() -> None:
    """Re-encode a PNG so its text metadata is gone."""
    png_info = PngImagePlugin.PngInfo()
    png_info.add_text("Comment", "secret caption")
    buffer = BytesIO()
    Image.new("RGB", (40, 20), (10, 20, 30)).save(
        buffer, format="PNG", pnginfo=png_info
    )
    source = buffer.getvalue()
    with Image.open(BytesIO(source)) as original:
        original.load()
        assert "Comment" in original.info

    state = _preflight().prepare(LetterDraft(images=(source,)))
    assert state.image is not None
    with Image.open(BytesIO(state.image.data)) as prepared:
        prepared.load()
        assert "Comment" not in prepared.info


def test_reencoded_webp_is_stripped_of_exif_metadata() -> None:
    """Re-encode a WebP so its EXIF metadata is gone."""
    exif = Image.Exif()
    exif[0x010E] = "secret caption"
    buffer = BytesIO()
    Image.new("RGB", (40, 20), (10, 20, 30)).save(
        buffer, format="WEBP", exif=exif
    )
    source = buffer.getvalue()
    with Image.open(BytesIO(source)) as original:
        assert "exif" in original.info

    state = _preflight().prepare(LetterDraft(images=(source,)))
    assert state.image is not None
    with Image.open(BytesIO(state.image.data)) as prepared:
        assert "exif" not in prepared.info
        assert prepared.getexif().get(0x010E) is None


def test_image_orientation_from_exif_is_applied_before_stripping() -> None:
    """Apply the EXIF orientation to the pixels before removing metadata."""
    image = Image.new("RGB", (40, 20), (10, 20, 30))
    exif = Image.Exif()
    exif[0x0112] = 6
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)

    state = _preflight().prepare(LetterDraft(images=(buffer.getvalue(),)))
    assert state.image is not None
    assert (state.image.width, state.image.height) == (20, 40)


def test_webp_image_keeps_its_format_and_media_type() -> None:
    """Re-encode a WebP image as WebP with the matching media type."""
    state = _preflight().prepare(
        LetterDraft(images=(_image_bytes("WEBP", size=(80, 60)),))
    )
    assert state.rejection_message is None
    assert state.image is not None
    assert state.image.format == "WEBP"
    assert state.image.media_type == "image/webp"
    with Image.open(BytesIO(state.image.data)) as reopened:
        assert reopened.format == "WEBP"
        assert reopened.size == (80, 60)


def test_transparent_png_keeps_its_alpha_channel() -> None:
    """Keep transparency when re-encoding a PNG image."""
    buffer = BytesIO()
    Image.new("RGBA", (30, 20), (10, 20, 30, 120)).save(buffer, format="PNG")
    state = _preflight().prepare(LetterDraft(images=(buffer.getvalue(),)))
    assert state.image is not None
    with Image.open(BytesIO(state.image.data)) as reopened:
        assert reopened.mode == "RGBA"


def test_rejected_letter_leaves_following_letters_unaffected() -> None:
    """Keep a rejected letter from changing how the next letter is prepared."""
    preflight = _preflight()
    rejected = preflight.prepare(LetterDraft(images=(b"not an image",)))
    accepted = preflight.prepare(
        LetterDraft(text="Dear Santa", images=(_image_bytes("PNG"),))
    )
    assert rejected.rejection_message == _image_rejection_message(
        "couldn't be read"
    )
    assert accepted.rejection_message is None
    assert accepted.image is not None
    assert accepted.raw_input == "Dear Santa"


def test_image_rejection_logs_the_human_reason(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Log the human-readable rejection reason for an unusable image."""
    with caplog.at_level(logging.WARNING):
        _preflight().prepare(
            LetterDraft(images=(_image_bytes("GIF", size=(32, 32)),))
        )
    assert "unsupported format" in caplog.text


def test_rejection_logs_reason_without_letter_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Log that a letter was set aside without leaking its text."""
    secret_text = "Dear Santa, I live at 12 Maple Street " + "x" * 4000
    with caplog.at_level(logging.WARNING):
        _preflight().prepare(LetterDraft(text=secret_text))
    assert "Set aside a letter" in caplog.text
    assert "12 Maple Street" not in caplog.text
