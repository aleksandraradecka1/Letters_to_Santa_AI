# LangGraph letter-processing workflow

Type: grilling
Status: resolved
Blocked by: 03

## Answer

### 1. Typed State

The LangGraph state uses a Pydantic model `LetterState` with the following fields:

- `raw_input: str` — the raw letter text or image description
- `is_letter_to_santa: bool` — whether the input is identified as a letter to Santa Claus written by a child
- `toys: list[ToyExtraction]` — extracted toy descriptions
- `address: str | None` — extracted delivery address (optional)
- `child_name: str` — the child's name, extracted by the LLM and defaulted to "Santa's Fun" when the letter provides no name
- `rejection_message: str | None` — message when the letter is rejected (emotional wish without physical objects)
- `product_matches: list[ProductMatch]` — found products for extracted toys
- `geocoded_address: GeoCoord | None` — resolved coordinates for the address
- `route_geometry: dict | None` — route map geometry (precomputed or None)
- `ui_progress: str` — progress status streamed to the UI

### 2. Rejection Path (Santa-check)

**Goal**: Determine if the letter is a genuine child's request for physical toys, or an emotional message without physical objects.

**Logic**:
1. Extract toy mentions and address from the letter using multimodal AI (vision + text).
2. If no toys are extracted:
   - Decide whether the letter is a letter to Santa Claus using the LLM, based on the entire letter.
   - If it IS a letter to Santa but contains **no physical toy requests** (only emotional wishes like "I wish my parents were better"):
     - Set `is_letter_to_santa=True`, `rejection_message="Good luck! Santa Claus will know where you are, no worries, he will use his magic."`
   - If it is NOT a letter to Santa, or contains neither toys nor Santa greeting:
     - Set `is_letter_to_santa=False`, `rejection_message=None`
3. If toys are extracted, proceed normally regardless of emotional content.

**Fallback**: If the AI extraction is ambiguous, default to `is_letter_to_santa=False` and let the normal toy-search path handle it (which will find no products and render an empty shopping list).

### 3. Fan-out for Geocoding and Routing

**No-Address Behavior**:
- If `address` is `None` or empty after extraction:
  - Set `geocoded_address=None`, `route_geometry=None`
  - Set `ui_progress="No address provided; Santa will know where you are."`
  - The shopping list still renders, but the map/route section shows the message: **"Santa Claus will know where you are, no worries, he will use his magic."**
- If `address` is present, proceed with geocoding via `geopy` + Nominatim (cached at runtime).

### 4. Pydantic Schema Definitions

```python
from typing import Optional, list
from pydantic import BaseModel, Field

class ToyExtraction(BaseModel):
    name: str = Field(description="Toy description as written by the child")
    quantity: Optional[int] = Field(default=None, description="Optional quantity mentioned")

class GeoCoord(BaseModel):
    latitude: float = Field(description="Geocoded latitude")
    longitude: float = Field(description="Geocoded longitude")

class LetterState(BaseModel):
    raw_input: str = Field(description="Raw letter text or image description")
    is_letter_to_santa: bool = Field(default=False, description="Whether the input is a letter to Santa")
    toys: list[ToyExtraction] = Field(default_factory=list, description="Extracted toy requests")
    address: Optional[str] = Field(default=None, description="Extracted delivery address")
    child_name: str = Field(default="Santa's Fun", description="The child's name; extracted by the LLM and defaulted when the letter provides none")
    rejection_message: Optional[str] = Field(default=None, description="Message for emotional wishes without toys")
    product_matches: list[dict] = Field(default_factory=list, description="Product matches for extracted toys")
    geocoded_address: Optional[GeoCoord] = Field(default=None, description="Resolved coordinates")
    route_geometry: Optional[dict] = Field(default=None, description="Route map geometry")
    ui_progress: str = Field(default="", description="Progress status for UI streaming")
```