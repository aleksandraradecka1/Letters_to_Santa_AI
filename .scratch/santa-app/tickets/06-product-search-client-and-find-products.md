# 06: Product search client and find_products node

**What to build:** The Channel3 client (POST /v1/search with the x-api-key header; query is the Toy description only; one query per request; envelope {products, next_page_token}) and the find_products node — identical Toys (trim, collapse whitespace, case-fold) searched once and reused; per Letter only the first 5 Toys are searched (toys beyond 5 still named in the Letter's Shopping list with the exact message "We took the first 5 wishes from this letter — Santa needs to save some $$$ for other wishes too!"); distinct searches capped at 20 per Submission (toys beyond listed by name, unsearched, under the catalogue notice); each Toy yields at most one ProductMatch (the first product returned for that Toy's search); Channel3 15 s timeout, one retry on 429/5xx only, same reserved search slot; catalogue-unavailable fallback (toys by name, no BuyLinks, no Attribution, "Santa's toy catalogue is unavailable right now"); the mandatory Attribution "We may earn a commission when you buy through links on this page." appears only next to BuyLinks.

**Blocked by:** 01, 02, 04, 05

**Status:** resolved

- [x] contract tests with recorded fixtures for the Channel3 search response
- [x] unit tests for dedupe, caps, first-product mapping, fallbacks, and the retry policy

## Comments

Implemented in `b4ef5f2`, with a follow-up in `03fa0ab` so every leading toy is searched rather than stopping at the first without a product. The `find_products` node (`src/letters_to_santa_ai/workflow/find_products.py`) uses the Channel3 client (`src/letters_to_santa_ai/clients/product_search.py`) and the `ProductSearchSession` for dedupe and caps. Covered by `tests/test_product_search_contract.py`, `tests/test_product_search_client.py`, `tests/test_find_products_node.py`, `tests/test_product_search_session.py` and `tests/test_product_search_utils.py`.
