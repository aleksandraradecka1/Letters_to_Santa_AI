# 07: Geocoding client and geocode_addresses node

**What to build:** The geocode_addresses node plus the geocoding client (geopy Nominatim; 1 req/s, identifying User-Agent, mandatory caching, 10 s timeout, no retry); geocode extracted Addresses and the Base of Operations; a failed base search keeps the previous Base (Rovaniemi by default) with the exact message "Santa couldn't find that base — he'll start from his home in Rovaniemi!".

**Blocked by:** 01, 02, 04, 05

**Status:** ready-for-agent

- [ ] unit tests with a fake geocoder for the delay/caching/User-Agent policy
- [ ] contract tests with recorded fixtures for the geocoding response
