# 16: Normalize the extracted address for geocoding

Type: task
Status: resolved
Blocked by: none
Assignee: none

## What to build

Make geocoding more robust by having the extraction model also return the
delivery address rewritten for a map search, while the verbatim address keeps
powering the letter card highlight and the route stop labels.

## Intent and why

Nominatim resolves an address well only when it is written in a clear order.
Live letters often wrap the address in prose, so the routed address is
occasionally malformed. Asking the model for a second, ordered form fixes that
without losing the highlight of the address inside the letter.

## Goals

- The model returns a second field, `geocoding_address`, ordered as
  `street, city, [postal code or region,] country`, or `city, country` when the
  letter names no street. The street name and number stay in the order the
  letter writes them (`Koskikatu 20` or `12 Oak Lane`).
- Geocoding geocodes `geocoding_address`, falling back to the verbatim
  `address` when the model leaves it null.
- The letter card keeps highlighting the verbatim `address`; stop labels keep
  showing it.

## Non-goals

- No address parsing in Python; only the model normalizes.
- No change to the Nominatim client policy, the OSRM/routing client, or the
  routing mode rules.
- No change to the letter card layout or its highlight matching.

## Anti-goals

- Silently dropping the address highlight on the letter card.
- Inventing address parts the letter does not contain.
- Blocking or rejecting a letter that has an address.

## Constraints

- All domain values live in config; the new prompt line belongs in
  `MODEL.system_prompt` in `config.yaml`.
- Committed demo artifacts and the recorded extraction fixture must stay valid.

## Approaches

**A. A second model field (chosen).** Keep `address` verbatim; add
`geocoding_address`. Geocoding reads the new field, the UI keeps the old one.
Trades a schema field and artifact updates for keeping every existing behavior.

**B. Reformat `address` in place.** One prompt line, no schema change, but the
letter card loses the address highlight whenever the model's wording no longer
matches the letter (the presenter only highlights an exact substring).
Rejected.

**C. Normalize in Python.** Rejected: a deterministic parser cannot reliably
pull city and country out of prose; that is what the model is for.

## The how, as decided

- `config.yaml` `MODEL.system_prompt`: after the existing address line, add
  `Also return that address in \`geocoding_address\`, written for a map search: the street with its name and number as the letter writes them, then the city, then any postal code or region, then the country, joined with commas — or just the city and country when the letter names no street.`
- `schemas.py`: `ExtractionResult.geocoding_address: str | None = None` and
  `LetterState.geocoding_address: str | None = None`.
- `workflow/extract.py`: map the stripped `result.geocoding_address` (or `None`)
  into the state beside `address`.
- `workflow/geocode_addresses.py`: geocode `state.geocoding_address or
  state.address`; no address at all still means no geocode.
- `services/demo_catalog.py`: count demo geocodes with the same
  `geocoding_address or address` expression so the stop-count check stays true.
- `tests/fixtures/openrouter_extraction.json` and the demo extraction snapshots
  gain `geocoding_address` equal to their `address`, so the artifacts stay
  faithful to what the model now returns.
- `GLOSSARY.md`: add the term **Geocoding address**.
- `.scratch/santa-app/spec.md`: add the field to the `ExtractionResult` and
  `LetterState` field lists and note the node behavior.

## Left to the builder

- Exact wording and placement of the new prompt line.
- Whether `geocoding_address` keeps a default so older snapshots still parse
  (decided: yes, default `None`, with the verbatim-address fallback).
- Which unit tests to extend for the extract mapping and the geocode fallback.

## Answer

Implemented as planned. `ExtractionResult` and `LetterState` carry
`geocoding_address` beside the verbatim `address`, and both expose
`geocodable_address` (`geocoding_address or address`) as the single rule for
what reaches the geocoder. `MODEL.system_prompt` asks the model for the
map-search form, `workflow/extract.py` maps it into the state, and
`workflow/geocode_addresses.py` geocodes it with the verbatim address as
fallback. The demo stop count and the demo builder use the same rule, the
recorded fixture and all 11 demo extraction snapshots gained the new field
(equal to their address, or null), and `GLOSSARY.md` and `spec.md` document it.
Verified with `uv run pytest` (368 passed, 4 skipped).

Beyond the plan's list, the demo builder's geocode guard (`demo_builder.py`)
also switched to the geocodable address so its recorded keys stay aligned with
the geocode node.

## Comments

### Follow-up: the map-search form must actually resolve

A live letter whose address was written as prose ("Sarmacka street number 5
appartment 10 in Warsaw (Poland)") still failed to geocode. Reproduced against
the real model and Nominatim: the model filled `geocoding_address`, but copied
the letter's own prose with the country glued on, and Nominatim matches nothing
for that string. The prompt wording, "as the letter writes them", was the cause.

The prompt now asks for one fixed pattern, `street name, building number, city,
country`, and tells the model to leave out any apartment, unit, suite or floor
number and wording such as "street number". This supersedes the pattern in the
Goals above and the prompt line quoted under "The how, as decided"; the current
`MODEL.system_prompt` lines are:

- `Also return that address in \`geocoding_address\`, written for a map search in a fixed pattern: the street name, then the building number, then the city, then the country, each part joined with commas.`
- `In \`geocoding_address\`, leave out any apartment, unit, suite or floor number and any extra wording such as "street number"; when the letter names no street, return just the city and the country.`

The postal code and region are dropped in favour of the four fixed parts, and
the street name and building number are separated by a comma. The reported
letter now yields `Sarmacka, 5, Warsaw, Poland` and resolves to 52.1656429,
21.076722, and each of the five committed demo addresses resolves in the pattern
too.

`tests/test_live_connections.py` covers both sides:
`test_openrouter_writes_a_map_search_address` checks the model rewrites the
reported prose letter into the pattern, with no "street number" or "appartment"
wording left, and `test_nominatim_geocodes_the_map_search_pattern` checks the
pattern string itself resolves.

The committed demo snapshots and the recorded extraction fixture keep the
`geocoding_address` values written before this change (equal to their
already-canonical address, or null). They are authored recordings that still
resolve, and only a live run writes the comma pattern; rewriting them would mean
re-recording artifacts rather than fixing behavior.
