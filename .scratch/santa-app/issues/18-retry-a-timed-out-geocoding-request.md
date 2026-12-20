# 18: Retry a geocoding request that times out

Type: task
Status: resolved
Blocked by: none
Assignee: none

## What to build

Retry a geocoding request that fails at the transport level a bounded number of
times before the letter is left without a coordinate, so one slow answer from
Nominatim no longer costs the letter its map.

## Intent and why

A visitor reported that the delivery address was highlighted in the letter card
but the map did not appear for "4606 S Rockwell St, Chicago, IL 60632, USA". The
Streamlit logs show why:

```
18:21:45,650 INFO  - ...find_products - Found 2 products for this letter's toys.
18:21:55,711 WARNING - ...geocode_addresses - The geocoding service could not be reached.
```

That is 10.06 seconds, exactly `SAFETY.nominatim_timeout_seconds`. The Nominatim
request timed out, `NominatimGeocoder` raised `GeocodingUnavailable(TRANSPORT)`,
and `GeocodeAddressesNode` gave up on the first transport failure. The letter kept
its highlight because the highlight comes from the verbatim `address`, which is
present, but it lost its coordinate, so there was no route, no map, and only the
no-address notice.

## Goals

- Retry a transport failure from the geocoding service up to
  `SAFETY.nominatim_max_retries` times before leaving the letter without a
  coordinate.
- Keep the configured pacing on every attempt, so retries stay inside the
  Nominatim usage policy.
- Treat a no-match answer as final: an address Nominatim does not know is never
  asked for twice.
- Report the failure once the retries are used, exactly as before.

## Non-goals

- No change to the map-search address pattern or to the prompt.
- No change to the sleigh/road routing or to the no-address notice.
- No change to the geocoding timeout.

## Anti-goals

- Retrying an address the service already answered with no match.
- Caching a transport failure.
- Making unit tests wait on a real sleep.

## Constraints

- Domain values live in config: the retry count is `SAFETY.nominatim_max_retries`
  in `config.yaml`.
- The client already owns the pacing interval and the injected sleeper, so the
  retry belongs there rather than in the node or the adapter.
- The verbatim address must stay out of the logs.

## Approaches

**A. Retry inside the client (chosen).** `GeocodingClient` already caches, paces
and holds the sleeper. A bounded retry loop there covers every `GeopyError` —
timeout, connection refused, DNS — and reuses the pacing interval as the backoff.

**B. Transport-level retry on the geopy adapter.** `RequestsAdapter(max_retries=N)`
retries connection errors, but urllib3 does not retry read timeouts unless given
an explicit `Retry(read=...)`, so the failure we actually saw would survive it.

**C. Raise the timeout.** A gamble: the request took longer than 10 seconds for an
unknown reason, and a longer wait can fail just as well.

## The how, as decided

- `config.yaml` `SAFETY` gains `nominatim_max_retries: 1`, next to
  `nominatim_timeout_seconds`.
- `config.py` `SafetyConfig` gains `nominatim_max_retries: int`, the loader reads
  it through `_expect_non_negative_int`, and the expected key list gains the name.
- `clients/geocoding.py` `GeocodingClient.__init__` takes `max_retries` as its
  third argument and `from_config` passes `config.safety.nominatim_max_retries`.
- `GeocodingClient.geocode` delegates to `_resolve`, which paces and calls the
  adapter in a loop, catches `GeocodingUnavailable`, asks again while retries
  remain, and re-raises once they are used. Only a real answer is cached.

## Left to the builder

- Whether the retry delay reuses the pacing interval (chosen) or a separate
  backoff value.
- Which unit tests to add.

## Answer

Implemented A. `GeocodingClient._resolve` retries a transport failure
`SAFETY.nominatim_max_retries` times, each attempt paced by the existing
`_wait_for_slot`, and caches only a real answer — a coordinate or a no-match. The
node is unchanged: it still turns an exhausted failure into a letter without a
coordinate. Every construction site now states its policy: production passes the
configured value, while the unit tests that script exact adapter results pass
`max_retries=0`.

`tests/test_geocoding_client.py` gains `test_retries_a_transport_failure` (the
coordinate arrives on the second attempt and one pacing delay was slept),
`test_gives_up_when_the_retries_are_used`, and
`test_does_not_retry_an_unmatched_address`. `tests/test_config.py` asserts the new
value.

Verified with `uv run pytest` (382 passed, 6 skipped) and a live probe of the
reported address, running the whole pipeline twice over the same induced
first-attempt failure: with `max_retries=0` the letter ends with no coordinate, no
route and no map, reproducing the visitor's log line; with `max_retries=1` the
same failure logs "The geocoding service did not answer; trying again.", resolves
41.8099022, -87.6894787, builds the sleigh route and renders the map.

## Comments

### Why a highlighted address and a missing map can disagree

The letter card highlight comes from the verbatim `address`, which the model
returns whether or not the coordinate resolves. The map comes from
`geocoded_address`, which the geocoding step fills in. A geocoding failure
therefore always looks like this bug: the address stays highlighted while the map
silently disappears, with only the no-address notice to explain it.

### What the probe ruled out

The rewritten map-search address geocodes reliably for this address. Six
extractions of the reported letter all returned `address` "4606 S Rockwell St,
Chicago, IL 60632, USA" and `geocoding_address` "S Rockwell St, 4606, Chicago,
USA", and every variant of that rewrite that keeps the "S" directional resolved
to the same point, 41.8099022, -87.6894787. The folium map renders for the
scenario, so the missing map was a transport failure and not a bad query.

### Known fragility left alone

Dropping the "S" directional from the rewrite resolves to 41.9649758, -87.6935763
— 4606 N Rockwell St on the other side of the city. The pattern is ambiguous for
US addresses, but the model kept the directional in every probe run, and changing
the pattern is out of scope here.
