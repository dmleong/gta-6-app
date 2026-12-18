# enrichment/

Turns a decrypted GTA 6 save into a named, human-readable playstyle. Three modules, split by what they depend on:

| Module | Depends on | Role |
|---|---|---|
| `playstyle.py` | nothing (pure) | tiers, profiles, formatting, and the **`PlaystyleProfile`** seam type |
| `savefile.py` | `playstyle` | owns save-format knowledge (`SAVE_KEYS`) → `read_profile()` → `PlaystyleProfile` |
| `leonida.py` | SQLite DB | name lookups (labels, outfits, missions, characters, stats) |

The seam is `PlaystyleProfile`: `savefile` produces it from raw save values; `leonida` adds names; the card renders it. Only `leonida` needs the 1.6 GB database — the pure logic and the save-reading extract test with zero setup.

## Run

```bash
python3 -m enrichment.leonida                 # demo (uses the DB)
python3 -m enrichment.leonida export out.json # tiny static bundle for a card
python3 -m unittest discover -s tests -t .    # tests — no DB, no save needed
```

The DB is found at `gta6-leonidapedia-sqlite/gta6.sqlite`, or set `GTA6_SQLITE=/path/to/gta6.sqlite`.

## Notes

- **`leonida` is read-only** over the DB and never mutates it.
- **Footprint:** single lookups / the small `card-data.json` export — not the 485 MB DB or 72 GB media.
- Open calibrations (both pure, in `playstyle`): relationship-score bands (`SCORE_THRESHOLDS`) and criminal-profile level-0 score bands — neither is needed for the tier, since the save stores `relationshipLevel` directly.
- `savefile.read_profile()` is the Phase-1 "extract" half; the decode pipeline (JSAV → AES-256-CTR → LZ4 → JSON) still lands there.
