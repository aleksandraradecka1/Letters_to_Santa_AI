# UI refinements

Type: implement
Status: done
Blocked by: none
Assignee: none

## Question

Ten small presentation changes requested for the finished Streamlit app, decided in a
grilling session. Each change is scoped to copy, styling and view wiring; no workflow or
provider behaviour changes.

## Answer

1. **Landing choices are the wood panels**: the three Single / Batch / Demo choices render as
   one clickable wood button each, with the label and its one-line detail inside the button;
   the separate `<div class='wood choice'>` panel and the detached button are removed.
2. **Legible text everywhere**: app copy is light on the dark red/wood background; dark text is
   kept only inside light surfaces (the wish cards and the magic card). The demo-letters heading
   and hint are readable.
3. **Demo picker alignment**: the five theme buttons lay out 3-over-2, the second row centred.
4. **Wish highlights**: each highlighted segment is dark letter text on a translucent coloured
   background (name, address and wish each keep their own colour), replacing the coloured text.
5. **Product thumbnails**: every shopping row shows one product image, choosing the main image
   when one is flagged and the first image otherwise; demo runs resolve the committed local files
   and live runs use the remote URL.
6. **Start over**: every page other than the landing hero ends with a "↺ Start over" button that
   clears the visit and returns to the landing stage. The transient reading step is not given one.
7. **Christmas elves**: the finale draws two inline SVG Christmas elves instead of the fantasy
   elf emoji.
8. **Shopping groups by child**: when a submission carries more than one wish letter, the
   shopping list splits into "For <child name>" sections; a single wish letter stays flat.
9. **Numbered stops**: a multi-stop route marks each stop with its gift emoji **and** a small
   numbered badge showing the stop order. The base marker stays a plain, unnumbered Santa emoji.
10. **Notices at the bottom**: the privacy notice and the Channel-3 commission note move to a
    greyed footer at the bottom of every page, including the landing hero. This overrides the
    issue 09 "beside the letter input" placement. The near-BuyLink disclosure
    "We may earn a commission when you buy through links on this page." (issue 01) stays next to
    the BuyLink buttons.

All new copy, colours and marker settings live in `config.yaml` under `UI:`.
