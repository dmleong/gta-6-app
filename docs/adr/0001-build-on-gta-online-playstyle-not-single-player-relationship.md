---
status: superseded by ADR-0002
---

# Build v1 on GTA Online playstyle data, not single-player relationship data

> **Superseded by [ADR-0002](./0002-build-on-single-player-save-via-pc-parsing.md).** The user confirmed the single-player Jason/Lucia story is the heart, so we reversed this and committed to PC save-file parsing instead. Kept for the record of why the Online path was considered and dropped.

The original concept was to surface a man's GTA 6 **single-player** Jason/Lucia Relationship Status to women in a dating context. Research (Dec 2026) established that single-player narrative data lives **only in the local console save** — no Rockstar API, web profile, companion app, or cloud sync exposes it — and that dating apps (Hinge/Bumble) have no write API and bar automated access. The user also required a real "connect your account" integration (not screenshots or manual self-entry) backed by server-side (not casually spoofable) data.

**Decision:** Build v1 around **GTA Online playstyle stats pulled via an authenticated Rockstar account connection.** This is the only path that is both a genuine game-data integration and server-backed. We accept that v1 signals *"how he plays GTA"* (playstyle) rather than *"how he treats Lucia"* (the single-player romance), and that it ships against **GTA Online's launch** (unannounced, rumored ~summer 2027).

## Considered and rejected

- **Screenshot upload + vision** and **manual self-entry** — buildable today, but self-reported; the user wanted a real integration, not a photo or a typed value.
- **PC save-file parsing** — would reach the actual single-player relationship data, but requires the unreleased PC version (no date) plus a community save-parser (does not exist), and is desktop-only (bad fit for a phone-first dating flow).

## Consequences

- The **single-player Relationship Status signal is parked**, not deleted — it could return as a later "verified" tier if PC + a save-parser ever exist (see CONTEXT.md).
- v1 is **blocked on GTA Online launching**; nothing ships before then on this path.
- The read mechanism is an **unofficial, self-authenticated, reverse-engineered** Rockstar stats API (no official one exists), which carries ToS risk and fragility — to be designed around.
