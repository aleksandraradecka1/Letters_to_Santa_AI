# Letters to Santa AI

A playful public demo in which a child's letter to Santa is validated, toys and an address are extracted, products are found via product search, and a Santa route from Rovaniemi is mapped.

## Language

### Letters

**Address**:
A postal delivery address extracted from a **Letter**, copied as the child wrote it.
_Avoid_: Location

**Geocoding address**:
The same **Address** rewritten for a map search in a fixed pattern of the street name, the building number, the city and the country, with any apartment, unit or floor details left out, or just the city and country when no street is named; kept apart from the verbatim **Address** so the **Letter** still highlights the words the child wrote.
_Avoid_: Normalized address, formatted address

**Demo Letter**:
One of the authored example letters, runnable end-to-end with zero live API calls.

**Letter**:
A child's message to Santa, entered as text or as an image; it may name several **Toy**s and carry one **Address**.
_Avoid_: Message, note

**Toy**:
A children's gift item named in a **Letter**.
_Avoid_: Present, gift

**Emotional wish**:
A wish in a **Letter** for something that is not a physical **Toy**, such as a wish for a family to be happy.
_Avoid_: Sentiment, feeling

**Warm magic reply**:
The message shown for a **Letter** to Santa that carries only **Emotional wish**es.
_Avoid_: Magic text, magic card

### Demos

**Artifact**:
A committed file or set of files (a letter source, an extraction snapshot, the product snapshot with cached product images, geocodes, or route geometry) that a **Demo run** reads.
_Avoid_: Cache

**Demo run**:
A run of a **Demo Letter** that reads only the committed **Artifact**s and makes zero live API calls.
_Avoid_: Offline run

### Products

**Attribution**:
The required disclosure shown near **BuyLink**s, saying that the operator may earn a commission when a visitor buys through the link.

**BuyLink**:
A link, hosted on buy.trychannel3.com, through which a visitor can buy a **ProductMatch**.
_Avoid_: Purchase link, URL

**Offer**:
A purchasable offer of a **ProductMatch**, with a price ({price, compare_at_price, currency}) and an availability.
_Avoid_: Price, sale

**ProductMatch**:
A purchasable product found for a **Toy** description.
_Avoid_: Product, match

**ProductSearch**:
The external service used to turn **Toy** descriptions into purchasable product matches.
_Avoid_: Search, lookup

**Shopping list**:
The collection of found products, shown even when no address is found.

### Routing

**Base of Operations**:
Santa's starting point, defaulting to Rovaniemi, Finland, and changeable via a search box.
_Avoid_: Starting point

**Geocoding**:
Resolving a **Geocoding address** into map coordinates.
_Avoid_: Lookup

**Route**:
The Santa delivery route from the **Base of Operations** to each geocoded **Geocoding address** in travel-optimized order, computed and mapped only when at least one address is found.
_Avoid_: Path, trajectory

**Sleigh Mode**:
A routing mode, drawn as Great Circle arcs as a flight simulation, usually for deliveries whose distance from the **Base of Operations** is 50 km or more, but sometimes also when the car route does not work.
_Avoid_: Flight

**Xmas Car**:
A routing mode for deliveries whose distance from the **Base of Operations** is under 50 km and whose road route can be drawn, drawn as real road paths.
_Avoid_: Neighborhood

### People and use

**Fallback**:
A labelled degraded substitute shown in place of a failed stage's output, never a silent substitution.
_Avoid_: Offline mode

**Live run**:
Processing of a **Submission** using live external services.

**Submission**:
A batch of **Letter**s submitted together for processing.
_Avoid_: Visit

**Visitor**:
An anonymous person using the public app.
_Avoid_: User, child, customer

**Child name**:
The name of the child whose **Letter** was processed, extracted by the LLM and defaulting to "Santa's Fun" when the letter provides no name.
_Avoid_: Child, kid, recipient

## Runtime

### Service layer

**Service layer**:
The in-process Python layer that runs the letter-processing pipeline, independent of the Streamlit UI.
_Avoid_: HTTP service

### Map rendering

**Background map**:
The interactive map background shown with any route, drawn from live OpenStreetMap tiles via streamlit-folium; the only exception to the zero-live-API **Demo run** guarantee.
_Avoid_: Basemap
