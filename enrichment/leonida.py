"""Enrichment layer: translate raw GTA 6 save values into human-readable facets.

Backed by the local LeonidaPedia SQLite (build 1.0.2.1), which is derived from
the game files. Read-only. This module needs NO save file — it's the lookup half
of the build, ready for when a decrypted save exists (see docs/BUILD-PLAN.md).

Usage:
    from enrichment.leonida import Leonida
    lp = Leonida()                      # auto-finds gta6-leonidapedia-sqlite/gta6.sqlite
    lp.tier_label(3)                    # -> "Hot Together"
    lp.label_text("8122f868")           # -> "Hot Together"
    lp.outfit("0x0008A1AE")             # -> {"name": "...", "category": "..."}
    lp.relationship_stats()             # -> the Jason & Lucia stat group
    lp.export_bundle("card-data.json")  # tiny static bundle for a future card

Run `python3 enrichment/leonida.py` for a demo, or `... export out.json`.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

# Relationship tiers, low -> high. Confirmed from the `strings` table (en-US).
# The save stores the displayed tier DIRECTLY as relationshipLevel (1..4), so the
# tier needs NO threshold calibration — use tier_from_level(). The raw score/cap
# give finer "progress" detail if wanted.
TIERS = ["Running on Empty", "Partners in Crime", "Crazy in Love", "Hot Together"]
SCORE_THRESHOLDS: list[int] | None = None  # optional; not needed for the tier

# Save field hashes, confirmed from NotHGM/save-garage engine/player.py.
# Under the CHAR section; these are what the Phase-1 parser reads.
SAVE_KEYS = {
    "section_char": "0x22a87829",
    "section_looks": "0x9653b39d",
    "relationship_value": "0xab1347a3",      # raw score (~52..100 in real saves)
    "relationship_cap": "0x41319109",         # relationshipScriptCap (69 early, 100 later)
    "relationship_lower_cap": "0xe32a3fbf",   # relationshipScriptLowerCap (22 early, 0 later)
    "relationship_level": "0x650b110b",       # relationshipLevel 1..4  <- the displayed tier
    "relationship_disabled": "0xa166f47a",
    "relationship_locked": "0x5a51aa09",
    "profile_score": "0x177caa16",            # per-character criminal profile score (float)
    "profile_level": "0x5a5b3473",            # criminal profile breaking-point level 0..3
}

# Criminal profile tiers (the "Crime Reputation" facet), from engine/player.py.
# level 3 => Irredeemable regardless of score; level 0 => decided by the score.
PROFILE_TIERS = ["Professional", "Hardened", "Violent", "Psycho", "Irredeemable"]

# The Jason & Lucia stat IDs most worth surfacing (the relationship-flavored ones).
# `relationship_stats()` returns the full, live group from the DB; this is just the
# curated shortlist for a default card.
RELATIONSHIP_STAT_HIGHLIGHTS = [
    "Time Played Together",
    "Time Holding Hands",
    "Robberies Together",
    "Gang Operations Hit Together",
    "Story Completion",
]

_DEFAULT_DB = "gta6-leonidapedia-sqlite/gta6.sqlite"


def _project_root() -> Path:
    # enrichment/leonida.py -> project root is one level up.
    return Path(__file__).resolve().parent.parent


def _hex_forms(value) -> list[str]:
    """Candidate string forms of a hash/id, since tables differ in style
    (clothing uses '0x0008A1AE' upper; strings.label_hash uses '059a5169' lower)."""
    if isinstance(value, int):
        h = f"{value:08x}"
        raw = h
    else:
        raw = str(value).strip()
        low = raw.lower()
        raw = low[2:] if low.startswith("0x") else low
        raw = raw.lstrip("#")
    forms = {
        value if isinstance(value, str) else str(value),
        raw, raw.upper(),
        f"0x{raw}", f"0x{raw.upper()}",
        raw.zfill(8), f"0x{raw.zfill(8).upper()}",
    }
    return [f for f in forms if f]


class Leonida:
    def __init__(self, db_path: str | os.PathLike | None = None):
        path = Path(db_path or os.environ.get("GTA6_SQLITE") or (_project_root() / _DEFAULT_DB))
        if not path.exists():
            raise FileNotFoundError(
                f"LeonidaPedia SQLite not found at {path}. Set GTA6_SQLITE or pass db_path."
            )
        self.path = path
        # Read-only; we never mutate the (large, leaked-derived) DB.
        self._con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self._con.row_factory = sqlite3.Row

    def close(self) -> None:
        self._con.close()

    def __enter__(self) -> "Leonida":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _rows(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return list(self._con.execute(sql, params))

    def _one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        cur = self._con.execute(sql, params)
        return cur.fetchone()

    # --- Relationship tier -------------------------------------------------
    def tier_label(self, index: int) -> str | None:
        """Tier by 0-based index (0 = Running on Empty .. 3 = Hot Together)."""
        return TIERS[index] if 0 <= index < len(TIERS) else None

    def tier_from_level(self, level: int) -> str | None:
        """Tier from the save's stored `relationshipLevel` (1..4). The preferred
        path — the game stores the displayed tier directly, no thresholds needed."""
        if isinstance(level, int) and 1 <= level <= len(TIERS):
            return TIERS[level - 1]
        return None

    def tier_from_score(self, score: int) -> str | None:
        """Optional: derive a tier from the raw score. Normally unnecessary — the
        save stores the level directly (use tier_from_level). Only useful if you
        want a tier when the level is missing and SCORE_THRESHOLDS is set."""
        if SCORE_THRESHOLDS is None:
            return None
        return self.tier_label(sum(1 for t in SCORE_THRESHOLDS if score >= t))

    def profile_tier_from_level(self, level: int) -> str | None:
        """Crime-reputation tier from a character's criminal-profile breaking-point
        level (0..3). Level 3 == Irredeemable; lower levels map by index."""
        if isinstance(level, int) and 0 <= level < len(PROFILE_TIERS):
            return PROFILE_TIERS[level]
        return None

    # --- Text / label resolution ------------------------------------------
    def label_text(self, label_hash, language: str = "en-US") -> str | None:
        """Resolve a GTA 6 label hash (as stored in the save) to display text.

        NOTE: `strings` is ~7.5M rows and label_hash is unindexed, so a single
        lookup scans. For many lookups, prefetch with label_map().
        """
        for form in _hex_forms(label_hash):
            row = self._one(
                "SELECT text FROM strings WHERE label_hash=? AND language=? LIMIT 1",
                (form, language),
            )
            if row:
                return row["text"]
        return None

    def label_map(self, label_hashes, language: str = "en-US") -> dict[str, str]:
        """Resolve many label hashes in one scan (far cheaper than N lookups)."""
        wanted: dict[str, set] = {}
        for h in label_hashes:
            wanted[str(h)] = set(_hex_forms(h))
        out: dict[str, str] = {}
        for row in self._con.execute(
            "SELECT label_hash, text FROM strings WHERE language=?", (language,)
        ):
            lh = row["label_hash"]
            for key, forms in wanted.items():
                if key not in out and lh in forms:
                    out[key] = row["text"]
            if len(out) == len(wanted):
                break
        return out

    # --- Catalog lookups ---------------------------------------------------
    def outfit(self, item_or_id, language: str = "en-US") -> dict | None:
        """Look up a clothing item by its id/item/model hash."""
        name_col = "name" if language == "en-US" else f'"names.{language.split("-")[0]}"'
        for form in _hex_forms(item_or_id):
            row = self._one(
                f'SELECT item, {name_col} AS name, category_name, price '
                "FROM clothing WHERE item=? OR id=? OR model=? LIMIT 1",
                (form, form, form),
            )
            if row:
                return {"item": row["item"], "name": row["name"],
                        "category": row["category_name"], "price": row["price"]}
        return None

    def mission(self, key_or_title: str) -> dict | None:
        row = self._one(
            'SELECT mission, title, chapter_name, arc, "order" FROM missions '
            "WHERE mission=? OR title=? LIMIT 1",
            (key_or_title, key_or_title),
        )
        if not row:
            return None
        return {"mission": row["mission"], "title": row["title"],
                "chapter": row["chapter_name"], "arc": row["arc"], "order": row["order"]}

    def character(self, key_or_name: str) -> dict | None:
        # Exact (case-insensitive) first, then a partial name/key match
        # (e.g. "Lucia" -> "Lucia Caminos", key "lucia").
        row = self._one(
            "SELECT character, name, role, bio FROM characters "
            "WHERE character=? COLLATE NOCASE OR name=? COLLATE NOCASE "
            "OR name LIKE ? OR character LIKE ? LIMIT 1",
            (key_or_name, key_or_name, f"%{key_or_name}%", f"%{key_or_name}%"),
        )
        if not row:
            return None
        return {"character": row["character"], "name": row["name"],
                "role": row["role"], "bio": row["bio"]}

    def catalog_item(self, table: str, id_or_name: str) -> dict | None:
        """Generic lookup for robberies / gang_operations / activities / equipment."""
        if table not in {"robberies", "gang_operations", "activities", "equipment"}:
            raise ValueError(f"unsupported catalog table: {table}")
        row = self._one(
            f"SELECT id, name, description, \"group\" FROM {table} "
            "WHERE id=? OR name=? LIMIT 1",
            (id_or_name, id_or_name),
        )
        if not row:
            return None
        return {"id": row["id"], "name": row["name"],
                "description": row["description"], "group": row["group"]}

    # --- Stats -------------------------------------------------------------
    def relationship_stats(self) -> list[dict]:
        """The full 'Jason & Lucia' stat group: what to read from the save + how to label it."""
        return [
            {"name": r["name"], "stat_id": r["stat_id"],
             "stat_item": r["stat_item"], "unit": r["unit"]}
            for r in self._rows(
                "SELECT name, stat_id, stat_item, unit FROM stats "
                "WHERE section='Jason & Lucia' ORDER BY rowid"
            )
        ]

    # --- Display formatting for common units -------------------------------
    @staticmethod
    def format_ms(ms: int) -> str:
        s = int(ms) // 1000
        h, rem = divmod(s, 3600)
        m, _ = divmod(rem, 60)
        if h >= 24:
            d, h = divmod(h, 24)
            return f"{d}d {h}h"
        return f"{h}h {m}m" if h else f"{m}m"

    @staticmethod
    def format_distance_m(m: float) -> str:
        return f"{m/1000:.1f} km"

    # --- Export ------------------------------------------------------------
    def export_bundle(self, out_path: str | os.PathLike) -> dict:
        """Write a tiny static JSON bundle a card can ship with (no 1.6 GB DB).

        Per-save, outfit/mission names are looked up on demand from the DB —
        only the static scaffolding (tiers, stat defs, tier label map) is exported.
        """
        # label hashes for the four tiers, for matching save values directly.
        tier_hashes = {
            tier: [r["label_hash"] for r in self._rows(
                "SELECT DISTINCT label_hash FROM strings WHERE language='en-US' AND text=?",
                (tier,))]
            for tier in TIERS
        }
        bundle = {
            "source": "LeonidaPedia SQLite, GTA 6 build 1.0.2.1 (fan-extracted)",
            "tiers": TIERS,
            "score_thresholds": SCORE_THRESHOLDS,
            "tier_label_hashes": tier_hashes,
            "relationship_stats": self.relationship_stats(),
        }
        Path(out_path).write_text(json.dumps(bundle, indent=2, ensure_ascii=False))
        return bundle


def _demo() -> None:
    lp = Leonida()
    print(f"DB: {lp.path}\n")
    print("Tiers (low->high):", " -> ".join(TIERS))
    print("tier_label(3):    ", lp.tier_label(3))
    print("tier_from_score(42):", lp.tier_from_score(42), "(uncalibrated until Phase 2)")
    print("label_text('8122f868'):", lp.label_text("8122f868"))
    print("outfit('0x0008A1AE'):", lp.outfit("0x0008A1AE"))
    print("mission('INT_PROLO'):", lp.mission("INT_PROLO"))
    print("character('Lucia'):", (lp.character("Lucia") or {}).get("name") or "(not found by that key)")
    print("catalog_item('robberies','robberies_liquor_stores'):",
          (lp.catalog_item("robberies", "robberies_liquor_stores") or {}).get("name"))
    print("\nRelationship stat group (first 6):")
    for s in lp.relationship_stats()[:6]:
        print(f"  - {s['name']:24} stat_id={s['stat_id']} item={s['stat_item'] or '-'} unit={s['unit'] or '-'}")
    print(f"  ... ({len(lp.relationship_stats())} stats total)")
    print("\nformat_ms(5400000):", lp.format_ms(5400000))
    lp.close()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "export":
        with Leonida() as lp:
            b = lp.export_bundle(sys.argv[2])
        print(f"Wrote {sys.argv[2]}: {len(b['relationship_stats'])} stats, "
              f"{len(b['tiers'])} tiers, tier hashes for "
              f"{sum(len(v) for v in b['tier_label_hashes'].values())} label variants.")
    else:
        _demo()
