# 03: Input preflight

**What to build:** The preflight node — text cap 4000 characters (over → rejected before any LLM call with a labelled message asking to shorten); image rules: at most one image per Letter, formats PNG/JPEG/WebP only, at most 10 MB, at most 25 megapixels checked from the image header before decoding; accepted images are decoded, downscaled to a 1,568 px longest side, re-encoded, and stripped of EXIF metadata; a preflight rejection rejects only the offending Letter, with the exact image-rejection message: "This image couldn't be used: <specific reason — unsupported format, file too large, image too large, or couldn't be read>. Please upload one PNG, JPEG, or WebP image up to 10 MB and 25 megapixels — a regular phone photo works fine."

**Blocked by:** 01, 02

**Status:** ready-for-agent

- [ ] unit tests for each rule, including an over-pixel image rejected from the header before decoding
- [ ] image pipeline tests for downscale, re-encode, and EXIF strip
