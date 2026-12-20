# UI polish after the second walkthrough

Type: implement
Status: done
Blocked by: 14
Assignee: none

## Question

After the second walkthrough, the reporter asked for three more small fixes.

## Answer

1. **Landing font**: enlarge the text on the brown choice panels further, but only the first phrase (e.g. "Single letter" or "Demo") to about 1.8.
2. **Tagline**: the sentence "Share your wishes with Santa!" looks shifted to the right; center it.
3. **Demo labels**: "with friends" was appended to every demo button, including the single-child ones. Append it only when a demo holds more than one child (the batch demos `sleigh-batch` and `car-batch`).

The " with friends" suffix and the per-demo friends flag live in `config.yaml` under `UI:`; the presenter appends the suffix only when the flag is set. All other copy and styling stay in `config.yaml`.
