# 06: Product search client and find_products node

**What to build:** The Channel3 client (POST /v1/search with the x-api-key header; query is the Toy description only; one query per request; envelope {products, next_page_token}) and the find_products node — identical Toys (trim, collapse whitespace, case-fold) searched once and reused; per Letter only the first 5 Toys are searched (toys beyond 5 still named in the Letter's Shopping list with the exact message "We took the first 5 wishes from this letter — Santa needs to save some $$$ for other wishes too!"); distinct searches capped at 20 per Submission (toys beyond listed by name, unsearched, under the catalogue notice); each Toy yields at most one ProductMatch (the first product returned for that Toy's search); Channel3 15 s timeout, one retry on 429/5xx only, same reserved search slot; catalogue-unavailable fallback (toys by name, no BuyLinks, no Attribution, "Santa's toy catalogue is unavailable right now"); the mandatory Attribution "We may earn a commission when you buy through links on this page." appears only next to BuyLinks.

**Blocked by:** 01, 02, 04, 05

**Status:** ready-for-agent

- [ ] contract tests with recorded fixtures for the Channel3 search response
- [ ] unit tests for dedupe, caps, first-product mapping, fallbacks, and the retry policy
