# 09: Assemble node and service orchestration

**What to build:** The assemble node (no-address fan-out: with no geocoded Address there is no route and no map, the Shopping list still renders, and the no-address notice shows the exact message "Santa Claus will know where you are, no worries, he will use his magic.") plus the stateless service layer that runs the graph in-process with injected thin adapters and enforces the guardrails: 10 Letters per Submission (rest set aside unprocessed with the exact notice "Santa can handle 10 letters at a time — the rest were set aside, please submit them again."), 20 distinct Toy searches per Submission, the process-wide circuit breaker (300 live Letters per rolling hour, USD 5.00 per rolling 24 h, 2000 distinct ProductSearches per rolling day; Demo runs never count and are never paused; resting notice exact: "Santa's elves are resting right now — please try a Demo Letter, and come back soon for live letters"), per-letter budget ledger (cap 0.11, pre-check spent + tier_worst_case <= cap before every attempt, record actual usage.cost), hard ceilings (USD 20 monthly limit for the OpenRouter key; Channel3 free credits only); a Letter whose extraction fails after the ladder shows "Santa's elves couldn't read this letter right now"; and fail-soft degradation (each stage's failure degrades only its own output; earlier results stay visible).

**Blocked by:** 01, 02, 04, 05, 06, 07, 08

**Status:** ready-for-agent

- [ ] unit tests for each cap/breaker threshold boundary, budget pre-check, Demo non-counting, and fail-soft degradation
- [ ] service layer is stateless and wired to injected adapters
