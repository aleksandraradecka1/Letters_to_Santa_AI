# 05: Santa check

**What to build:** The santa_check node — is_letter_to_santa decided by the LLM from the entire Letter (not a greeting-prefix check); a letter to Santa with only emotional wishes gets is_letter_to_santa=True and the warm magic text ("Good luck! Santa Claus will know where you are, no worries, he will use his magic."); a non-letter gets the "Don't mess with the Santa" stamp; a Letter with toys proceeds regardless of emotional content.

**Blocked by:** 01, 02, 04

**Status:** ready-for-agent

- [ ] unit tests for each path, including toy plus emotional wishes, with exact microcopy assertions
