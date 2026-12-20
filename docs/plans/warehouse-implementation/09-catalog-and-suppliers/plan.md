# Phase 09 · Catalog and suppliers

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**09.1 Define product families.** Start with kitchen linens, cookware, tableware, bedding and home fragrance. Extend the range across dated departments, categories, styles and sellable variants. Define compatible materials, measurements, colors, units, package sizes, prices and eligible years for each family. A tea towel can come in several colors under one cotton style.

**09.2 Prepare creative content.** Give the LLM the family rules, era and brand voice. Request structured options for fictional brands, collections, names, descriptions, suppliers, street names and campaigns. Exclude transaction data, scenario keys and answer material. Record the model, prompt version and candidate source in maintainer notes.

**09.3 Approve and freeze.** Reject invalid fields, duplicates, misleading descriptions, anachronisms and clues to discovery cases. Review exceptions and samples across families and eras. Save accepted content by stable ID and digest. New wording requires a new input version. Routine builds need neither model credentials nor network access.

**09.4 Connect the range to suppliers.** Give suppliers capabilities, dated terms, lead times, pack quantities and costs. Schedule introductions, markdowns, replacement products, end of supply and sell-through. Author price books and offer rules before receipts.

**Handoff check.** Every sellable SKU has one valid primary classification, consistent physical attributes, a price basis and a supply path. Check active and discontinued lines, a supplier change and a deliberately impossible material. Preserve historical cases where a source item code was initially unmapped.

## Review on 2026-12-20

**09.1–09.4** Separate LLM-assisted wording from structured product rules. Use immutable reviewed files for offline builds. Dated prices, supplier changes and a clearance period govern trading.

Reviewed creative inputs, dated variants, supplier terms, costs and substitutions. [Next phase](../10-locations-and-people/plan.md)

**2026-12-20 · 09.1–09.4** Check category coverage by joining variants to styles and then to the merchandise hierarchy. Count named products separately from descriptions and pack sizes.
