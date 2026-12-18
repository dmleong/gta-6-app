---
status: superseded by ADR-0003
---

# Build on single-player save data via PC save-file parsing

> **Superseded by [ADR-0003](./0003-for-fun-personal-tool-parse-own-save.md).** The decision to use single-player save data holds, but the project was reframed as a for-fun personal tool, verification was dropped, and the "wait for PC + community parser" framing was overtaken by the fact that the save format is already reverse-engineered. Kept for the record.

Supersedes [ADR-0001](./0001-build-on-gta-online-playstyle-not-single-player-relationship.md). When pressed on which facets mattered, the user confirmed the **single-player Jason/Lucia story** is the heart — the romance, their heist reputation, optional quests, and how violently they play. Generic GTA Online playstyle (your own custom character, no Jason/Lucia) would feel hollow.

**Decision:** Build around **parsing the GTA 6 single-player save file on PC.** This is the only integration path that reaches the single-player story data the user actually wants. Ingestion is a one-time desktop "connect your save" step; distribution stays phone-friendly via the standalone shareable link (ADR/CONTEXT), so the dating-facing side is unaffected by the desktop requirement.

## Consequences

- **Blocked on two things that don't exist yet:** the GTA 6 PC release (no announced date) and a save-parser for GTA 6's save format (does not exist; GTA V save editors are the precedent that it's achievable). This is a design-now, build-when-available product, not a near-term ship.
- The save is a local file the user controls, so it is **technically spoofable via a save editor** — accepted, since the product is a shared-interest/compatibility signal, not a verification.
- The parser is the **critical-path dependency** — nothing works without it. It will be **sourced from the modding community** (GTA V precedent), not built in-house; the product plugs into whatever parser emerges.
- The published profile is **not curated** — all parsed facets are shown, straight from the save. This favours authenticity over self-presentation, at the cost of raising the bar for men to opt in (they cannot hide an unflattering facet).
