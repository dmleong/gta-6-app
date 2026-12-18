# Build Plan — RE-first

A sketch, not a contract. Sequencing for the for-fun build defined in [ADR-0003](./adr/0003-for-fun-personal-tool-parse-own-save.md); vocabulary in [CONTEXT.md](../CONTEXT.md).

**Goal:** read my own GTA 6 PS5 save → extract my **Relationship Status** (+ outfits, crime, heists) → render a shareable **Relationship Card**.

## Guiding principles

- **RE-first.** Get *any* real value out of a save before building anything pretty. The reverse-engineering is half the fun — don't skip to the UI.
- **Smallest thing that works, each step.** Every phase ends in something I can run and see.
- **Out of scope (on purpose):** verification, anti-spoof, trust, accounts, monetization, marketplace. It's a personal toy; faking your own save defeats no one.
- **For me + fellow-player friends first.** Dating-bio polish is later.

## Phase 0 — Get a decrypted save off the PS5

The real blocker, done first so nothing downstream is theoretical.

**Tool: Save Garage** (NotHGM, free, open-source GPLv3; Win/Mac/Linux). Uses the PS5's built-in **Data Transfer** (no jailbreak, nothing installed on the console); the online **GarlicSaves** service works out the session keys and decrypts (the save key never leaves the PS5). Download **only** from the official GitHub Releases / `savegarage.dev` (fake "GTA 6 PC" tools carry malware).

**Key simplification: we only need the DOWNLOAD half, never the send-back.** We're reading, not editing — so we skip re-encrypt/re-sign/upload entirely. That (a) avoids the 14.40 send-back bug, (b) sidesteps the riskiest ToS surface (we never modify or re-upload the game's save), and (c) is much simpler.

Steps (download-only):
1. Back up saves to USB first (Saved Data → Console Storage → Copy to USB). Good hygiene.
2. Install Save Garage on a computer on the **same home network** as the PS5 (Mac needs Python 3.9+). Sign in once to a **GarlicSaves** account (device auth on GarlicSaves' own site — it never sees your PSN password).
3. In Save Garage, **Start pairing**; within 5 min, on the PS5 open Settings → System → System Software → **Data Transfer**, pick **Save Garage Pairing**, tick **User data** only (leave Console Settings unticked). Press your PS5's power button when asked (the download *does* use it; only the send-back must not).
4. The save downloads to your computer and GarlicSaves decrypts it → **decrypted save on disk.** Originals stay on your computer.

- **Capture several saves**, not one: baseline + saves at different relationship tiers (Phase 2 diffing needs them). Download-only makes this cheap — play, download, repeat.
- Save Garage's engine is **Python** (like our enrichment module) and open-source — we can reuse / learn its decrypt path for Phase 1.

**Caveats (ADR-0003, stated once):** the decrypt sends the encrypted save + your PSN account ID to GarlicSaves (held in memory, not stored); PSN terms forbid circumventing encryption and Sony may suspend — no ban for a single-player save has been reported, and we only *read* our own save. Own saves only, at your own risk.

**Milestone:** a decrypted save (`SARC00xx` / `memory.dat` → JSAV/JSON) sitting on my disk.

## Phase 1 — Parse a save to JSON

**Status: structural decode built** in `enrichment/savefile.py` and tested (round-trip, no real save):
- `decode_container(bytes) → {section_hash: json}` — parses the JSAV container (header + section table + JSON payloads).
- `read_save(bytes) → PlaystyleProfile` — decode + find CHAR section + `read_profile`.

The crypto layers sit **outside** the JSAV container and are handled **upstream**, not by us:
- the **PS5 per-console** layer → GarlicSaves (needs the console key; unavoidably external);
- the game's **white-box AES-256-CTR + LZ4** → Save Garage / GarlicSaves (needs the game's extracted key).

**Deliberately not vendored:** the white-box key. A fully self-contained decoder would mean embedding it; for a for-fun tool we lean on Save Garage for crypto and own the structural layer. `read_save` expects bytes already starting with `b'JSAV'`. Reference: Ethan Aldrich's writeup and `0x000NULL/gta6-save-editor`.

**Milestone:** ✅ a decrypted save's JSAV → `PlaystyleProfile` (tested); real-save verification waits on Phase 0.

## Phase 2 — Find the relationship field (save-diffing)

The exact field name/offset isn't publicly documented — Aldrich confirmed it's an *editable value in the story JSON* that moves with the tier, so locate it empirically.

- Produce saves at **each tier transition**: Running on Empty → Partners in Crime → Crazy in Love → Hot Together.
- **Diff the decrypted JSON** across them; the value that tracks the tier is the relationship score.
- Nail down the thresholds (which integer → which displayed tier).

**Milestone:** reliably read "my relationship tier" from any save, by field.

## Phase 3 — Extract the rest of the Playstyle Profile

**Status: enrichment built** (ahead of the save), split into three modules by dependency (see the architecture review):
- `enrichment/playstyle.py` — **pure** (no DB, no save format): tiers, criminal-profile tiers, formatters, and the **`PlaystyleProfile`** seam type. The `SCORE_THRESHOLDS` TODO is retired (the save stores `relationshipLevel` 1–4 directly); criminal-profile level-0 score bands remain an open pure calibration.
- `enrichment/savefile.py` — **owns save-format knowledge** (`SAVE_KEYS`) and `read_profile(char_section) → PlaystyleProfile` (the Phase-1 *extract* half; decode still to come).
- `enrichment/leonida.py` — the **SQLite adapter**: `label_text`/`label_map`, `outfit`, `mission`, `character`, `catalog_item`, `relationship_stats`, `export_bundle`. Canonical hash forms (one query per lookup).

Tested with zero setup (`tests/`, 15 tests, no DB / no save): `python3 -m unittest discover -s tests -t .`. The DB-backed demo/export verified against the real DB via `python3 -m enrichment.leonida`.

Iterate the same diff technique for the other facets; lean on the wiki to decode opaque values.

- Facets: **outfits, crime/criminal profile, heist reputation, violence** (and whatever else looks fun in the JSON).
- Use **LeonidaPedia as the translation layer** (`leonidapedia` MCP, or the read-only API at `/api/openapi.json`) for on-demand value→name lookups, citing returned URLs. Keeps this mapping out of the parser.
- **Two access tiers (confirmed by probing the API):**
  - *Live `query_data` serves only a subset* — includes `characters`, `activities`, `challenges`, `trophies`, `chapter_availability`, `vehicles`, `weapons`, `shop_items`, etc. Returns `{dataset, total_matching, rows}`, each row with a citable `url`. (Filter shape is finicky — nail it down when wiring; no-filter + `limit` works.)
  - *SQLite-download-only (not on live `query_data`)* — `clothing`, `tattoos`, `missions`, `stats`, `strings`. For these: use the `/api/search` endpoint, the MCP's own tools, or pull just those tables from the SQLite DB.
- **Check the relationship tiers via `/api/search` or the MCP first** — a search for "relationship Jason Lucia" already returns the in-game tracking text; the `stats`/`strings` tables likely hold the tier labels and may shortcut Phase-2 diffing.
- **Footprint discipline:** single lookups via API/MCP; at most pull the few small relevant tables from SQLite. Do **not** download the full 485 MB DB or the 72 GB media bulk — the card needs names/IDs, not ripped assets. (Data is from the leaked build 1.0.2.1; keep the slice minimal.)

**Milestone:** a structured Playstyle Profile object built from one save.

## Phase 4 — Render the Relationship Card

**Status: minimal card built** in `card/` (`python3 -m card [out.html]`).

- `render_html(profile, stat_rows=None)` — **pure** (no DB, no save): `PlaystyleProfile` → self-contained HTML card (GTA/Vice neon; Lucia orchid, Jason lagoon; tier headline + pips + value/cap meter + locked/disabled flag + per-character crime-rep + stat chips).
- `build_card(profile, lp=None)` — resolves stat names/units from a `Leonida` adapter when supplied; `lp=None` renders relationship + profiles only.
- `sample_profile()` — a demo profile so the card previews with no save.

Verified: `save bytes → read_save → render_html` end-to-end on a synthetic save; 5 pure card tests (no DB, no save). Design polish (the `frontend-design` pass, a real shareable link) stays deferred — minimal first, per the plan.

**Milestone:** ✅ a card renders from a `PlaystyleProfile`; generating from *my real save* waits on Phase 0.

## Known facts (from local `gta6-leonidapedia-sqlite/gta6.sqlite`, build 1.0.2.1)

Discovered by querying the downloaded DB — the concrete targets for the parser.

- **Relationship tiers** (from `strings`, en-US), in order: **Running on Empty → Partners in Crime → Crazy in Love → Hot Together**.
- **Relationship save fields** (confirmed from `NotHGM/save-garage` `engine/player.py`; CHAR section `0x22a87829`; mirrored in `enrichment/leonida.py` `SAVE_KEYS`): **`relationshipLevel` `0x650b110b` stores the displayed tier directly (1–4)** — so NO score-threshold diffing is needed for the tier. Also present: value `0xab1347a3` (~52–100), cap `0x41319109` (69 early → 100 later), lowerCap `0xe32a3fbf`, locked `0x5a51aa09` (true later in story), disabled `0xa166f47a`.
- **Criminal profile** ("Crime Reputation" facet), per character: score float `0x177caa16` + breaking-point level `0x5a5b3473` (0–3) → tiers **Professional → Hardened → Violent → Psycho → Irredeemable** (level 3 = Irredeemable regardless of score).
- **The relationship has a romantic↔platonic axis** — *"This can change their relationship from romantic to platonic and vice versa"*; *"Certain decisions during the Story will have an impact on Jason and Lucia's relationship."* So there may be two things to read: the tier/score **and** a romantic/platonic flag.
- **Jason & Lucia stat group** (`stats` table) — concrete, relationship-flavored facets to surface, keyed by `stat_id` (/`stat_item`): Story Completion (`TotalProgressMade`), Time Played Together / as Jason / as Lucia (`TotalPlayingTimeMS`), **Time Holding Hands** (`TotalPlayingTimeMS` / `PartnerHandHolding`), **Robberies Together** (`Robbed` / `Shop`), **Gang Operations Hit Together** (`SuccessfulHits` / `AllGangs`). The full section also has ~50 lifestyle stats (distance by mode, food/drink/smoking, etc.) if the card wants flavour.
- **Name-mapping tables present locally** for the enrichment layer: `clothing`, `tattoos`, `missions`, `robberies`, `gang_operations`, `activities`, `characters`, `strings`.

## Deferred (maybe later)

- Dating-bio polish (reads well to someone on a phone, maybe a non-player).
- **Compatibility read** — compare two players' profiles (me vs. a friend).

## Tools & references

- **Save access:** PS5 Data Transfer + Save-Garage-style decrypt (`savegarage.dev`).
- **Format spec:** Aldrich blog; `0x000NULL/gta6-save-editor` (`FORMAT.txt`).
- **RAGE precedent:** `Kalmarv/rage-engine-formats`.
- **Value lookup:** `leonidapedia` MCP (project `.mcp.json`) — reconnect + approve + `/mcp` to activate.
- **If a runnable build ever exists:** Cheat Engine for live memory scanning (maps RAM values back to save fields).

## Known risks / unknowns

- Relationship field location is **undocumented** → Phase 2 diffing is the way; budget time for it.
- Format is **version-specific** (build 1.0.2.1); a game patch may shift things.
- The decrypt route trusts a **third-party service** with your save (accepted).
- LeonidaPedia data is **derived from the leaked build** — fine for a personal toy, noted for the record.
