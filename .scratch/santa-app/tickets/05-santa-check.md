# 05: Santa check

**What to build:** The santa_check node — is_letter_to_santa decided by the LLM from the entire Letter (not a greeting-prefix check); a letter to Santa with only emotional wishes gets is_letter_to_santa=True and the warm magic text ("Good luck! Santa Claus will know where you are, no worries, he will use his magic."); a non-letter gets the "Don't mess with the Santa" stamp; a Letter with toys proceeds regardless of emotional content.

**Blocked by:** 01, 02, 04

**Status:** resolved

- [x] unit tests for each path, including toy plus emotional wishes, with exact microcopy assertions

## Comments

Implemented in `95ee189`, with a test tidy-up and glossary vocabulary in `a3ec16e`. `src/letters_to_santa_ai/workflow/santa_check.py` decides from the whole letter: a letter with toys continues, a letter with only emotional wishes gets the warm magic reply, and other input stops at the Santa check. Covered by `tests/test_santa_check.py`.
