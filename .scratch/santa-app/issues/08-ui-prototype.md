# UI prototype: page flow, shopping list, and Santa animation

Type: prototype
Status: resolved
Blocked by: 01, 06
Assignee: none

## Question

What does the page look and feel like? Prototype the layout, the privacy warning, the example-letter "Try" picker, upload and processing states, the "Don't mess with the Santa" rejection state, the shopping-list product cards, and the map with the animated Santa on his sleigh. Include empty, fallback, and error states, and show the no-address state with no map. Make the prototype concrete enough to hand to an implementer.

## Prototype

Throwaway single-file HTML at [`../prototypes/08-ui-prototype.html`](../prototypes/08-ui-prototype.html) — sub-shape B (no app page exists yet; the earlier Streamlit draft `08-ui-design.py` was superseded and removed). It is **not** the implementation: the winning variant gets re-implemented in Streamlit (`app.py`, issue 04). No real APIs; uploads and buy links are stubs; the map is a stylised SVG with the sleigh/car animated along the route path.

Run it:

```powershell
uv run python -m http.server 8000 --directory .scratch/santa-app/prototypes
```

Then open `http://localhost:8000/08-ui-prototype.html`. The top "Moment:" strip (prototype-only chrome) jumps between landing, compose, demo, processing, and each result state.

### Variants

- **A — Workshop bench**: festive split dashboard. Left column: "Try" picker, type/photo tabs, letter box, upload drop zone, big send button, step list while processing. Right column: shopping-list rows, then the route card. Rejection swaps the right column for a stamped card.
- **B — Storybook letter**: a paper letter is the hero (Try = envelopes to pick, send = wax seal). The outcome unfolds as chapters: gift tags hanging on strings, then a full-bleed night-sky journey with the sleigh flying the arc. Rejection stamps diagonally across the paper itself.
- **C — Mission control**: monospace ops board. A five-stage pipeline stepper (Letter → Santa check → Toys → Shopping → Route) reflects state, intake/check/shopping are board panels, and the route is a wide bottom panel with a stop timeline. Rejection halts the pipeline at the Santa check and dims everything downstream.

### States covered in every variant (`?scenario=`)

`empty` (placeholders, no map) · `processing` (steps/skeletons) · `sleigh` (Sleigh Mode, ≥50 km, optimised stop order, animated arc) · `car` (Xmas Car, <50 km, animated road path) · `noaddress` (shopping list renders, map omitted with the "Santa Claus will know where you are…" notice) · `rejected` ("Don't mess with the Santa" stamp) · `fallback` (labelled example-catalogue products + "Address not found on Santa's map", no map). The privacy warning (warning-only), the "Try" picker, the upload stub, mandatory commission disclosure near buy links, and the Base of Operations (Rovaniemi, changeable) appear throughout, per issues 01/04/06.

### Still open for the verdict / handoff

- Which variant wins — or which bits to steal from each (e.g. A's layout with B's map chapter).
- Streamlit mapping is left to implementation: `pydeck`/`st.map` vs a custom component for the animated sleigh, and animation assets/performance — already flagged in the map's "Not yet specified".
- Final copy (privacy wording, rejection microcopy) stays with issue 09 / copy sharpening; strings here are placeholders.

Status stays **claimed** until a variant (or a mix) is picked; then fold the winner into the spec (issue 11) and capture this prototype per the prototype skill (throwaway branch / primary source), not into production code.

## Round 2 — chosen direction (mostly A, factory theme)

Verdict: a mix with most of **A**, re-themed as **Santa's Toy Factory** (brick wall, wood signs, string lights, conveyor belt). The three-variant switcher is gone; the single flow now reveals sections only when they carry news:

1. **Landing first** — big Santa, "Letters to Santa AI", "Share your wishes with Santa", and exactly three choices: Single letter / Family batch / Demo. Nothing else is on screen at startup.
2. **Compose** — A-style write/photo tabs; batch mode shows one text field per family member with "+ Add another letter" (the limit is never stated up front; hitting it shows a funny sleigh-weight-limit message instead).
3. **No technical talk** anywhere user-facing — no cache/live/limit wording; degradation is phrased as "from the workshop shelf" with a plain-language explanation.
4. **Privacy note** shrunk to small grey type at the very end of the page, no icon.
5. **Demo picker** names themes, not outcomes ("Space enthusiast", "Train lover next door", "Bear hug seeker", "Wish from the heart", "Star gazer") — transport mode stays a surprise; internally they still cover sleigh / car / no-address / rejected / shelf.
6. **Processing** keeps A's substeps under a friendly "Santa is reading…" heading (opening envelope → really-for-Santa check → listening for wishes → shopping list → reindeer directions), auto-advancing ~0.65 s/step; the rejected path stops at the Santa check.
7. **Wishes ≠ Shopping list** are now separate sections: the section previously called "Wishes" is now "Letter with wishes" and prints the whole text of the letter, with the child's name, the address, and the wishes each highlighted in a different color; each letter is formatted as a graphical card/paper letter, and in the batch case several cards appear next to each other, scattered a little. Then what the elves picked to buy for each wish, on a conveyor belt.
8. **Maps**: Sleigh Mode keeps the animated night-sky arc; Xmas Car now sits on an OSM-style street-tile background (roads, blocks, park, river, Finnish street names) with an animated car.
9. **Finale**: after the map, "The elves have started work already!" with an elf scene and a "Write another letter" reset.
10. **Factory theme** throughout (see above).

The top strip ("Moment: Landing / Writing / Family / Demo / Reading / Sleigh reply / …") is prototype-only chrome for jumping between moments; it is not part of the design. Status stays **claimed** pending feedback on this round.

## Round 3 — refinements

Applied on user feedback:

1. **Batch, not family** — the landing choice is now "Batch of letters" with a row of children icons (🧒👦👧👶): "Letters from lots of children, to lots of addresses". Compose copy changed likewise ("each letter can end at a different address") since one household's single address no longer fits the concept.
2. **Modern fonts** — Georgia/serif replaced by a system sans stack (Segoe UI/system-ui/Roboto/Helvetica/Arial) everywhere.
3. **Commission disclosure removed** from the shopping list at the user's request. ⚠️ This conflicts with issue 01's mandatory FTC disclosure next to buy links — spec assembly (issue 11) must resolve whether the prototype or the research requirement wins before implementation.
4. **"Write another letter" button removed** from the finale (the prototype chrome's Start over / jump controls remain).
5. **Elves redrawn** as a flat Christmas-elf SVG (green/red outfits, white-trimmed hats with gold bells, rosy cheeks, gift and candy cane) replacing the fantasy-ear elf emojis.
6. **Two distinct no-toy outcomes**, per issue 05's Santa-check exactly:
   - Input that is **not a letter to Santa at all** (e.g. a spaghetti recipe — new demo "A recipe for spaghetti", "Definitely not a letter") → the "Don't mess with the Santa" stamp; processing stops at the Santa check.
   - A genuine letter to Santa with **only emotional wishes** (demo "Wish from the heart") → no stamp, no shopping list; a warm "Santa will work on it" card carrying issue 05's exact `rejection_message`: *"Good luck! Santa Claus will know where you are, no worries, he will use his magic."* (Note: issue 05 reuses that same sentence for the no-address notice; the prototype keeps both usages in their separate contexts.)

Status stays **claimed** pending feedback on this round.

## Round 4 — small removals

- The spaghetti-recipe demo was only an explanatory example in conversation, so it is removed from the Demo list entirely (no "spaghetti"/recipe mentions remain in the prototype). The "Don't mess with the Santa" state itself is kept, generalised as "Not a letter", still reachable via the prototype chrome's Moment strip.
- "…to lots of addresses" removed from the Batch of letters card (now just "Letters from lots of children").
- The "e.g. Kasia, the twins…" placeholder removed from batch letter fields.

## Resolution

Resolved with the user's approval of the Round 4 prototype.

**Verdict:** the mix with most of variant A, restyled as **Santa's Toy Factory** (Round 2 above, refined in Rounds 3–4). The single-file HTML at `../prototypes/08-ui-prototype.html` is the validated design and the primary source for the implementer — it is throwaway code, not production: the winner is re-implemented in Streamlit (`app.py`, issue 04) during implementation; do not port the HTML as-is.

**Final flow:** landing hero (big Santa, title, "Share your wishes with Santa", three choices — Single letter / Batch of letters / Demo) → compose (write/photo tabs; Batch = one field per child with add-letter) or a theme-named Demo picker → "Santa is reading…" processing with friendly substeps → progressively revealed results: the Letter with wishes section (whole letter text, colored categories) first, then the Shopping list on a conveyor belt, then the route (animated Sleigh Mode night arc, or Xmas Car on an OSM-style map; no map when no address) → "The elves have started work already!" finale with Christmas elves. Covered states: processing, sleigh, car, no-address, not-a-letter ("Don't mess with the Santa"), emotional-wishes-only (warm reply, issue 05's exact text), and workshop-shelf fallback.

**Handoff notes for spec assembly (issue 11) — known conflicts to settle there:**

- The prototype removed the buy-link commission disclosure at the user's request (Round 3, item 3); issue 01 mandates it. Spec assembly must pick one before implementation.
- The prototype shrank the privacy note to small grey footer text; issue 09 (resolved in parallel) prescribes its exact copy placed beside the Letter input. Reconcile copy and placement in the spec.
- The prototype's hidden batch cap (funny sleigh-weight message, no upfront numbers) vs issue 09's caps (10 Letters/Submission, 5 Toys/Letter) with their exact overflow notices — carry 09's texts unless overridden.
- Streamlit mapping for the animated sleigh/car (pydeck/`st.map` vs a custom component) and final tile/attribution choices remain implementation details, already flagged in the map's "Not yet specified".
