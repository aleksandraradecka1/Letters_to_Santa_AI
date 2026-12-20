# 17: Keep the letter card highlights when the model rewords a value

Type: task
Status: resolved
Blocked by: none
Assignee: none

## What to build

Keep the letter card highlighting the child's name, the delivery address and each
wish even when the extracted text is not a word-for-word copy of the letter, and
ask the model to copy the address and toy names character-for-character so the
fallback is rarely needed.

## Intent and why

A visitor reported that the address and the wishes were no longer highlighted in
the letter. The presenter highlights each extracted value by searching the letter
for it as an exact case-insensitive substring, so any value the model reworded
silently lost its highlight. The model rewrites prose addresses ("I live at
Sarmacka street number 5 appartment 10 in Warsaw (Poland)" becomes "Sarmacka
street number 5 appartment 10, Warsaw, Poland") and can paraphrase a toy name.
The same rule governs the child's name, the address and every wish.

## Goals

- The presenter highlights the longest run of consecutive words a value shares
  with the letter when the value is not an exact substring, ignoring case and
  punctuation.
- The prompt asks the model to copy each toy name and the delivery address
  character-for-character from the letter, rewriting only `geocoding_address`.
- The highlighted segments still rejoin to exactly the letter text.

## Non-goals

- No fuzzy matching: no stemming, plural folding, synonyms or typing tolerance.
- No change to the map-search address pattern or the geocoding behavior.
- No change to the letter card layout, colours or the highlight styles.

## Anti-goals

- Highlighting words the letter does not contain.
- Two highlights claiming the same stretch of the letter, or one value holding
  two highlights.
- Losing the invariant that the segments rebuild the letter text unchanged.

## Constraints

- Domain values live in config; the prompt belongs in `MODEL.system_prompt` in
  `config.yaml`.
- Only the model may rewrite `geocoding_address`; the verbatim `address` keeps
  powering the card highlight and the route stop labels.

## Approaches

**A. A tolerant matcher (chosen half).** When a value is not an exact substring,
highlight the longest run of consecutive words it shares with the letter. No
model involved, deterministic, and still shows the child's own words.

**B. Prompt only.** Ask the model to copy values verbatim. Cheap, but the model is
stochastic, so a reworded address still loses its highlight.

**C. Both (chosen).** A does the work deterministically; B cuts how often the
fallback is needed.

## The how, as decided

- `ui/presenter.py` `_locate_spans` asks `_exact_span` first and falls back to
  `_shared_span`, which finds the longest common run of consecutive words
  (case- and punctuation-insensitive) between the value and the letter. Spans
  stay first-come and non-overlapping, as before.
- `config.yaml` `MODEL.system_prompt` gains the line: `Copy each toy name and the
  delivery address character-for-character from the letter; rewrite only
  `geocoding_address`.` (no space inside the backticks in the file).

## Left to the builder

- How to break word runs into spans (chosen: `\w+` tokens and a longest-run scan).
- Which unit tests to add for the two reported cases.

## Answer

Implemented both halves. `UiPresenter._shared_span` highlights the letter's
longest run of consecutive words shared with a value, and `_locate_spans` uses it
only when the exact substring is absent, so an exact match behaves as before. The
prompt now requires character-for-character copies of the address and toy names
while `geocoding_address` stays the only rewritten field.

`tests/test_ui_presenter.py` gains `test_highlight_keeps_a_rewritten_address_highlighted`
(the reported wording, expecting the letter's own "Sarmacka street number 5
appartment 10" highlighted) and `test_highlight_keeps_a_rewritten_wish_highlighted`
("a big LEGO spaceship" rendering as "big lego spaceship"). `tests/test_config.py`
asserts the new prompt line.

Verified with `uv run pytest` (377 passed, 6 skipped) and a live probe: with the
new prompt the model copied the reported address verbatim in 3 of 3 runs (it had
rewritten it in 3 of 3 runs before), and all 11 committed demo letters still
highlight every role.

## Comments

### Reported letter and why it failed

The visitor's letter read "I live at Sarmacka street number 5 appartment 10 in
Warsaw (Poland)". The model returned `address` as "Sarmacka street number 5
appartment 10, Warsaw, Poland", which is not a substring of the letter, so the
address highlight vanished. A differential probe (old single geocoding prompt
line versus the current two, two runs each) showed the loss predates the
map-search change: the old prompt lost the address highlight in 2 of 2 runs and
the new one in 1 of 2, because the model rewrites the address stochastically.
Toy names happened to stay exact in every probe run, but the same substring rule
governs them, so a paraphrased wish would have lost its highlight identically.

### Review of the fix, and what it changed

Both review axes ran over the change. Standards accepted two fixes: the duplicate
tokenising comprehension in `_shared_span` became a `_tokens` helper, and the
lowering contract between the two span helpers was made consistent. Declined with
reasons: the `re.compile(r"\w+")` stays in code, because splitting text into words
is how the matcher works rather than a config value like an endpoint or a
threshold; the two span helpers stay presenter methods; and `HighlightRole.WISH`
keeps its name even though `GLOSSARY.md` calls the concept a **Toy**, because that
is the UI vocabulary the spec already uses.

The spec axis found the tolerant fallback too permissive, with two reproduced
consequences: a lone shared stopword could be highlighted (the wish "a bicycle"
against "a puppy" highlighted just "a"), and worse, that stopword claimed the text
first, so another wish's exact match lost its highlight. Both are fixed: every
exact span is claimed before any shared span, and a shared run must cover at least
two words. Two tests pin them.

Verified again with `uv run pytest` (379 passed, 6 skipped).
