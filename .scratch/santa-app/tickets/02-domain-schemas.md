# 02: Domain schemas

**What to build:** The Pydantic schema set from the spec: `ToyExtraction`, `GeoCoord`, `LetterState`, `ProductMatch` (with the optional Channel3 product fields), `Offer` (url, domain, price, availability, condition, max_commission_rate, shipping_policy, return_policy), `Price` (price, compare_at_price, currency), `Channel3SearchResponse` (products, next_page_token), and `ExtractionResult` (is_letter_to_santa, child_name, toys, address).

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] each model validates the spec field types and defaults
- [ ] contract tests with recorded fixtures pin the external-service payloads
