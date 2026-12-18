"""Pure playstyle domain — no SQLite, no save-format knowledge, no I/O.

Owns the tier/profile vocabulary, the value->label mappings, display formatting,
and the Playstyle Profile seam type that the save-reading module produces and the
enrichment / card consume. Everything here is testable with zero setup — no 1.6 GB
database, no save file.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Relationship tiers, low -> high. Confirmed from the game's `strings`.
TIERS = ["Running on Empty", "Partners in Crime", "Crazy in Love", "Hot Together"]
# Criminal-profile ("Crime Reputation") named presets, most to least reputable.
# These are score-based (at breaking-point level 0); the level overrides (see
# profile_tier). From NotHGM/save-garage engine/player.py.
PROFILE_TIERS = ["Professional", "Hardened", "Violent", "Psycho"]
PROFILE_LEVEL_MAX = 3  # breaking-point level 3 == Irredeemable (permanent)
# Optional score->tier cut points — normally unused; the save stores the level directly.
SCORE_THRESHOLDS: list[int] | None = None

# The Jason & Lucia stats most worth leading a card with (names as the game shows them).
RELATIONSHIP_STAT_HIGHLIGHTS = [
    "Time Played Together", "Time Holding Hands", "Robberies Together",
    "Gang Operations Hit Together", "Story Completion",
]


def tier_label(index: int) -> str | None:
    """Tier by 0-based index (0 = Running on Empty .. 3 = Hot Together)."""
    return TIERS[index] if isinstance(index, int) and 0 <= index < len(TIERS) else None


def tier_from_level(level: int) -> str | None:
    """Tier from the save's stored `relationshipLevel` (1..4). The preferred path —
    the game stores the displayed tier directly, no thresholds needed."""
    return tier_label(level - 1) if isinstance(level, int) and 1 <= level <= len(TIERS) else None


def tier_from_score(score: int, thresholds: list[int] | None = None) -> str | None:
    """Optional: derive a tier from the raw score when thresholds are supplied.
    Normally unnecessary — use tier_from_level (the save stores the level)."""
    thresholds = thresholds if thresholds is not None else SCORE_THRESHOLDS
    if thresholds is None:
        return None
    return tier_label(sum(1 for t in thresholds if score >= t))


def profile_tier(level: int, score: float | None = None) -> str | None:
    """Crime-reputation tier. The breaking-point level decides first: 3 is a
    permanent 'Irredeemable' hold, 1-2 are breaking points on the way there. At
    level 0 the score decides (Professional..Psycho) — but the exact score bands
    aren't known yet, so level 0 returns None until they're calibrated."""
    if not isinstance(level, int):
        return None
    if level >= PROFILE_LEVEL_MAX:
        return "Irredeemable"
    if level >= 1:
        return "Breaking point"
    return None  # level 0: decided by score; score bands not yet known (cf. SCORE_THRESHOLDS)


def format_ms(ms: int) -> str:
    """Milliseconds -> compact duration, e.g. 5400000 -> '1h 30m'."""
    s = int(ms) // 1000
    h, rem = divmod(s, 3600)
    m, _ = divmod(rem, 60)
    if h >= 24:
        d, h = divmod(h, 24)
        return f"{d}d {h}h"
    return f"{h}h {m}m" if h else f"{m}m"


def format_distance_m(m: float) -> str:
    """Metres -> '12.3 km'."""
    return f"{m / 1000:.1f} km"


@dataclass
class Relationship:
    """Jason & Lucia relationship state, as read from the save."""
    level: int | None = None
    tier: str | None = None
    value: int | None = None
    cap: int | None = None
    lower_cap: int | None = None
    locked: bool | None = None
    disabled: bool | None = None


@dataclass
class CriminalProfile:
    """A character's criminal profile (the Crime Reputation facet)."""
    character: str
    score: float | None = None
    level: int | None = None
    tier: str | None = None


@dataclass
class PlaystyleProfile:
    """The seam between the save-reading module and enrichment / card.

    Raw-but-structured: values are resolved to tiers here, but turning IDs and
    label hashes into display names is the enrichment layer's job (it owns the
    SQLite lookups). Carries no save-format or database knowledge.
    """
    relationship: Relationship = field(default_factory=Relationship)
    profiles: list[CriminalProfile] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)  # "stat_id" or "stat_id/item" -> raw value
