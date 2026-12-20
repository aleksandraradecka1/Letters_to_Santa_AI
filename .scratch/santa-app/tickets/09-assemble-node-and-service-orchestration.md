# 09: Assemble node and service orchestration

**What to build:** The assemble node (no-address fan-out: with no geocoded Address there is no route and no map, the Shopping list still renders, and the no-address notice shows the exact message "Santa Claus will know where you are, no worries, he will use his magic.") plus the stateless service layer that runs the graph in-process with injected thin adapters and enforces the guardrails: 10 Letters per Submission (rest set aside unprocessed with the exact notice "Santa can handle 10 letters at a time — the rest were set aside, please submit them again."), 20 distinct Toy searches per Submission, the process-wide circuit breaker (300 live Letters per rolling hour, USD 5.00 per rolling 24 h, 2000 distinct ProductSearches per rolling day; Demo runs never count and are never paused; resting notice exact: "Santa's elves are resting right now — please try a Demo Letter, and come back soon for live letters"), per-letter budget ledger (cap 0.11, pre-check spent + tier_worst_case <= cap before every attempt, record actual usage.cost), hard ceilings (USD 20 monthly limit for the OpenRouter key; Channel3 free credits only); a Letter whose extraction fails after the ladder shows "Santa's elves couldn't read this letter right now"; and fail-soft degradation (each stage's failure degrades only its own output; earlier results stay visible).

**Blocked by:** 01, 02, 04, 05, 06, 07, 08

**Status:** resolved

- [x] unit tests for each cap/breaker threshold boundary, budget pre-check, Demo non-counting, and fail-soft degradation
- [x] service layer is stateless and wired to injected adapters

## Comments

Implemented in `b97cbae` and hardened in the follow-up review-fix commit on the same branch. The per-letter workflow now runs as a real compiled LangGraph graph (`src/letters_to_santa_ai/workflow/graph.py`: `StageSpec`, `GuardedStage`, `LetterGraph` over the typed `LetterState`), wired by the stateless `LetterService` in `src/letters_to_santa_ai/services/pipeline.py` with injected adapters.

Deliberate deviations recorded from the review:

- The circuit breaker counts every live ProductSearch request left after per-submission dedup, not unique query strings, because request-volume protection is the conservative reading and never under-counts the provider's exposure.
- The USD 20 monthly ceiling remains a limit on the dedicated OpenRouter key rather than an in-app counter.
- The breaker is a per-`LetterService` instance at this layer; the process-wide `st.cache_resource` singleton belongs to the UI ticket 10.
- The catalogue-unavailable label "Santa's toy catalogue is unavailable right now" was missing repo-wide and is now emitted by the service layer as a Submission notice.
