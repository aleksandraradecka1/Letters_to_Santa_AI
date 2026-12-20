# 03: Input preflight

**What to build:** The preflight node — text cap 4000 characters (over → rejected before any LLM call with a labelled message asking to shorten); image rules: at most one image per Letter, formats PNG/JPEG/WebP only, at most 10 MB, at most 25 megapixels checked from the image header before decoding; accepted images are decoded, downscaled to a 1,568 px longest side, re-encoded, and stripped of EXIF metadata; a preflight rejection rejects only the offending Letter, with the exact image-rejection message: "This image couldn't be used: <specific reason — unsupported format, file too large, image too large, or couldn't be read>. Please upload one PNG, JPEG, or WebP image up to 10 MB and 25 megapixels — a regular phone photo works fine."

**Blocked by:** 01, 02

**Status:** resolved

- [x] unit tests for each rule, including an over-pixel image rejected from the header before decoding
- [x] image pipeline tests for downscale, re-encode, and EXIF strip

## Comments

Implemented in `0e619d6`, with review fixes in `4643d9e`.

- Implemented as `InputPreflight.prepare(LetterDraft) -> LetterState` in `workflow/preflight.py`, with the image pipeline in `workflow/image_preflight.py` and `LetterDraft` in `schemas.py`. A rejection sets `rejection_message` on the state of that single Letter before any external call; callers skip Letters whose state carries a rejection message and keep processing the others.
- The processed image is carried on `LetterState.image` (`LetterImage`: bytes, media type, format, dimensions) so the multimodal extract node stays a pure function over the typed state.
- Visitor-facing notices live in a new top-level `NOTICES` config section; image formats, media types, the per-Letter image limit, and re-encode quality live under `SAFETY`. The text-cap and too-many-images wording is authored here because the spec fixes only the image-rejection string.
- Re-encoding keeps the source format (PNG stays PNG, JPEG stays JPEG, WebP stays WebP), applies EXIF orientation, clears all image metadata, and converts modes the target format cannot encode.
