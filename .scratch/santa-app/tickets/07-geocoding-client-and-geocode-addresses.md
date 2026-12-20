# 07: Geocoding client and geocode_addresses node

**What to build:** The geocode_addresses node plus the geocoding client (geopy Nominatim; 1 req/s, identifying User-Agent, mandatory caching, 10 s timeout, no retry); geocode extracted Addresses and the Base of Operations; a failed base search keeps the previous Base (Rovaniemi by default) with the exact message "Santa couldn't find that base — he'll start from his home in Rovaniemi!".

**Blocked by:** 01, 02, 04, 05

**Status:** resolved

- [x] unit tests with a fake geocoder for the delay/caching/User-Agent policy
- [x] contract tests with recorded fixtures for the geocoding response

## Comments

Implemented in `ce0ac9e`, with review fixes in `330085c`. `src/letters_to_santa_ai/workflow/geocode_addresses.py` and the geopy/Nominatim client (`src/letters_to_santa_ai/clients/geocoding.py`) handle the extracted addresses, while `src/letters_to_santa_ai/workflow/base_of_operations.py` keeps Rovaniemi when a searched base cannot be found. Covered by `tests/test_geocoding_contract.py`, `tests/test_geocoding_client.py`, `tests/test_geocode_addresses_node.py` and `tests/test_base_of_operations.py`.
