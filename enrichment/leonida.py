"""Enrichment adapter: SQLite-backed lookups that turn raw save values and IDs
into human-readable names.

This module is the one place that needs the LeonidaPedia SQLite (build 1.0.2.1).
Pure tier/profile/formatting logic and the PlaystyleProfile seam type live in
`playstyle` (no DB); save-format knowledge lives in `savefile`. Run the demo with:

    python3 -m enrichment.leonida             # demo
    python3 -m enrichment.leonida export out.json
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

from . import playstyle

_DEFAULT_DB = "gta6-leonidapedia-sqlite/gta6.sqlite"


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _canon(value, style: str) -> str:
    """Canonical hash form for one table's column. The game/DB store the same
    hash in different styles: `strings.label_hash` is lowercase 8-hex ('059a5169');
    `clothing.item`/`model` are '0x'+UPPER ('0x0008A1AE'). Normalise once, query once."""
    if isinstance(value, int):
        raw = f"{value:08x}"
    else:
        s = str(value).strip().lower().lstrip("#")
        raw = (s[2:] if s.startswith("0x") else s).zfill(8)
    return "0x" + raw.upper() if style == "clothing" else raw


class Leonida:
    def __init__(self, db_path: str | os.PathLike | None = None):
        path = Path(db_path or os.environ.get("GTA6_SQLITE") or (_project_root() / _DEFAULT_DB))
        if not path.exists():
            raise FileNotFoundError(
                f"LeonidaPedia SQLite not found at {path}. Set GTA6_SQLITE or pass db_path."
            )
        self.path = path
        self._con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)  # read-only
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
        return self._con.execute(sql, params).fetchone()

    # --- Text / label resolution ------------------------------------------
    def label_text(self, label_hash, language: str = "en-US") -> str | None:
        """Resolve a GTA 6 label hash (as stored in the save) to display text.

        NOTE: `strings` is ~7.5M rows and label_hash is unindexed, so a single
        lookup scans. For many lookups, prefetch with label_map()."""
        row = self._one(
            "SELECT text FROM strings WHERE label_hash=? AND language=? LIMIT 1",
            (_canon(label_hash, "strings"), language),
        )
        return row["text"] if row else None

    def label_map(self, label_hashes, language: str = "en-US") -> dict[str, str]:
        """Resolve many label hashes in one scan (far cheaper than N lookups).
        Keyed by the caller's original hash values."""
        wanted = {str(h): _canon(h, "strings") for h in label_hashes}
        by_canon = {c: k for k, c in wanted.items()}
        out: dict[str, str] = {}
        for row in self._con.execute(
            "SELECT label_hash, text FROM strings WHERE language=?", (language,)
        ):
            key = by_canon.get(row["label_hash"])
            if key is not None and key not in out:
                out[key] = row["text"]
            if len(out) == len(wanted):
                break
        return out

    # --- Catalog lookups ---------------------------------------------------
    def outfit(self, item_or_id, language: str = "en-US") -> dict | None:
        """Look up a clothing item by its id/item/model hash."""
        name_col = "name" if language == "en-US" else f'"names.{language.split("-")[0]}"'
        form = _canon(item_or_id, "clothing")
        row = self._one(
            f'SELECT item, {name_col} AS name, category_name, price '
            "FROM clothing WHERE item=? OR id=? OR model=? LIMIT 1",
            (form, form, form),
        )
        if not row:
            return None
        return {"item": row["item"], "name": row["name"],
                "category": row["category_name"], "price": row["price"]}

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

    # --- Export ------------------------------------------------------------
    def export_bundle(self, out_path: str | os.PathLike) -> dict:
        """Write a tiny static JSON bundle a card can ship with (no 1.6 GB DB)."""
        tier_hashes = {
            tier: [r["label_hash"] for r in self._rows(
                "SELECT DISTINCT label_hash FROM strings WHERE language='en-US' AND text=?",
                (tier,))]
            for tier in playstyle.TIERS
        }
        bundle = {
            "source": "LeonidaPedia SQLite, GTA 6 build 1.0.2.1 (fan-extracted)",
            "tiers": playstyle.TIERS,
            "score_thresholds": playstyle.SCORE_THRESHOLDS,
            "tier_label_hashes": tier_hashes,
            "relationship_stats": self.relationship_stats(),
        }
        Path(out_path).write_text(json.dumps(bundle, indent=2, ensure_ascii=False))
        return bundle


def _demo() -> None:
    lp = Leonida()
    print(f"DB: {lp.path}\n")
    print("Tiers (low->high):", " -> ".join(playstyle.TIERS))
    print("tier_from_level(4):", playstyle.tier_from_level(4), "(pure — no DB)")
    print("label_text('8122f868'):", lp.label_text("8122f868"))
    print("outfit('0x0008A1AE'):", lp.outfit("0x0008A1AE"))
    print("mission('INT_PROLO'):", lp.mission("INT_PROLO"))
    print("character('Lucia'):", (lp.character("Lucia") or {}).get("name"))
    print("catalog_item('robberies','robberies_liquor_stores'):",
          (lp.catalog_item("robberies", "robberies_liquor_stores") or {}).get("name"))
    print("\nRelationship stat group:", len(lp.relationship_stats()), "stats")
    print("format_ms(5400000):", playstyle.format_ms(5400000), "(pure — no DB)")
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
