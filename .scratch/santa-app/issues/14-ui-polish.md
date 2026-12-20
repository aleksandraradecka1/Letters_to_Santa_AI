# UI polish after the first walkthrough

Type: implement
Status: done
Blocked by: 13
Assignee: none

## Question

After walking through the finished app, the reporter asked for eight small fixes.

## Answer

1. **Landing font**: enlarge the text on the brown choice panels a little.
2. **Tagline**: put the exclamation mark at the end of "Share your wishes with Santa".
3. **Button rest state**: buttons look white before hover (their hover look is correct). Style their resting state for the demo panels and the "View toy", "Start over", "Set base", "Send to Santa" and "Upload" controls.
4. **"Wish from the heart" finale**: this demo has no presents, so drop the "The elves have started work already!" text (show the finale only when a letter carries toys).
5. **Demo labels**: the demo buttons are named after the first member of each letter set; rename them to "X with friends", e.g. "Star gazer with friends".
6. **Wish card text**: the non-highlighted words are white on the paper card; make them dark again.
7. **Route map**: zoom in a little more.
8. **Letter text box**: the typed text is invisible (white) in the "Write it" box; make it dark.

All new copy and styling live in `config.yaml` under `UI:`.
