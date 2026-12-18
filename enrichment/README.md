# enrichment/

The translation layer: turns raw GTA 6 save values into human-readable facets for the Relationship Card. Built against the local LeonidaPedia SQLite (build 1.0.2.1); needs **no save file**.

## Run

```bash
python3 enrichment/leonida.py            # demo of every lookup
python3 enrichment/leonida.py export card-data.json   # tiny static bundle for a card
```

The DB is found automatically at `gta6-leonidapedia-sqlite/gta6.sqlite`, or set `GTA6_SQLITE=/path/to/gta6.sqlite`.

## What it provides

- `tier_label(i)` — tier by index (`Running on Empty` → `Hot Together`)
- `tier_from_score(score)` — **uncalibrated**; needs `SCORE_THRESHOLDS` from Phase-2 save-diffing
- `label_text(hash)` / `label_map([hashes])` — resolve save label-hashes to text (`label_map` for batches, one scan)
- `outfit(id)`, `mission(key)`, `character(name)`, `catalog_item(table, id)` — name lookups
- `relationship_stats()` — the "Jason & Lucia" stat group (what to read from the save + how to label/format it)
- `format_ms`, `format_distance_m` — display helpers for the game's units

## Notes

- **Read-only.** Never mutates the DB.
- **Footprint:** single lookups / the small `card-data.json` export — not the 485 MB DB or 72 GB media.
- **Provenance:** data is fan-extracted from the leaked build 1.0.2.1. Fine for a personal toy; noted for the record.
- The one open calibration (`SCORE_THRESHOLDS`) is the only thing blocking `tier_from_score`, and it's a Phase-2 (save-diff) task.
