# Author the demo letters

Type: task
Status: resolved
Blocked by: 07
Assignee: none

## Question

Write the demo letters, following the formats, mix, and file locations decided by the Demo letter catalog and cached artifacts ticket. All demo letters are text; they are committed as text files. Resolve the ticket when all demo letters are committed, human-readable, and ready to become cached artifacts.

## Answer

The demo letters are authored and committed as text files under `demos/<demo-id>/letters/NN.txt` (two-digit zero-padded in letter order), ready to become cached artifacts.

### 1. The authored letter set

| Demo id | Letters | Each letter from a separate child | Route mode |
| --- | --- | --- | --- |
| `sleigh-batch` | 5 | yes | Sleigh Mode (any address >= 50 km from Base) |
| `car-batch` | 3 | yes | Xmas Car (all addresses < 50 km) |
| `car-single` | 1 | n/a | Xmas Car |
| `no-address` | 1 | n/a | none (no map) |
| `heart` | 1 | n/a | none (no route; warm magic reply) |

Total: 11 letters (5 + 3 + 1 + 1 + 1).

### 2. The letters

- Each letter starts with one of a few Santa greetings ("Hello Santa,", "Dear Santa,", "Dear Santa Clause,") and ends with a sign-off naming the child.
- The address is stated at the end of the letter (as "I live at ..."), after the wishes; letters without an address omit it.
- Some letters ask for several wishes (for example a spaceship plus a telescope) and some include an extra sentence like "I was very good this year."
- Batch letters come from totally separate children: different names, ages, addresses, and wishes.
- Children are worldwide: USA and Europe (New York, Paris, Berlin, London, Stockholm) plus Rovaniemi (Finland) for the car demos.
- `sleigh-batch` addresses are all >= 50 km from the Rovaniemi base; `car-batch` and `car-single` addresses are all < 50 km from it.
- `no-address` has no address (no map, shopping list still renders).
- `heart` contains no toys; per the letter workflow it gets the warm magic reply ("Good luck! Santa Claus will know where you are, no worries, he will use his magic.").
