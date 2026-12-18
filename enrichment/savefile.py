"""Save-reading module — the single owner of GTA 6 save-format knowledge.

Owns the field hashes (SAVE_KEYS), decodes the JSAV container, and extracts a
PlaystyleProfile. Two entry points:
  - read_save(bytes)   : decrypted save bytes -> PlaystyleProfile
  - read_profile(json) : already-parsed CHAR-section JSON -> PlaystyleProfile

The crypto layers (the PS5 per-console encryption, then the game's white-box
AES-256-CTR + LZ4) sit *outside* the JSAV container and are removed upstream by
Save Garage / GarlicSaves — they need the console key and the game's white-box
key, which this project deliberately does not vendor. decode_container therefore
expects bytes that already begin with b'JSAV'. Field hashes and the container
layout are confirmed from NotHGM/save-garage (build 1.0.2.1). Nothing else in the
codebase needs to know the save's shape.
"""
from __future__ import annotations

import json
import struct

from .playstyle import (
    CriminalProfile,
    PlaystyleProfile,
    Relationship,
    profile_tier,
    tier_from_level,
)

# Save field hashes. Under the CHAR section; the pair's relationship fields sit
# next to the players array, each character's criminal profile sits inside it.
SAVE_KEYS = {
    "char_pair_root": "0x7a47cb05",       # wrapper holding the per-character sections
    "section_char": "0x22a87829",
    "section_looks": "0x9653b39d",
    "players": "0xdad204f6",              # array: the two characters
    "character_name": "0xacec22be",       # per character: name hash (JOAAT of 'lucia'/'jason')
    "relationship_value": "0xab1347a3",   # raw score (~52..100 in real saves)
    "relationship_cap": "0x41319109",     # relationshipScriptCap (69 early, 100 later)
    "relationship_lower_cap": "0xe32a3fbf",
    "relationship_level": "0x650b110b",   # relationshipLevel 1..4  <- the displayed tier
    "relationship_disabled": "0xa166f47a",
    "relationship_locked": "0x5a51aa09",
    "profile_score": "0x177caa16",        # per character: criminal-profile score (float)
    "profile_level": "0x5a5b3473",        # per character: breaking-point level 0..3
}

_CHARACTERS = ("lucia", "jason")


def joaat(text: str) -> int:
    """Jenkins one-at-a-time hash (lowercased) — how the save keys character names."""
    h = 0
    for ch in text.lower():
        h = (h + ord(ch)) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


_NAME_BY_HASH = {joaat(n): n for n in _CHARACTERS}


def _name_from_hash(value) -> str | None:
    if value is None:
        return None
    try:
        h = value if isinstance(value, int) else int(str(value), 16)
    except ValueError:
        return None
    return _NAME_BY_HASH.get(h)


def _unwrap(v):
    """JSAV scalars are sometimes plain, sometimes wrapped {"$data": ...} or
    {"$content": "...", "$data": ...}. Return the underlying value either way."""
    return v["$data"] if isinstance(v, dict) and "$data" in v else v


def _field(node, key_hash: str):
    """Fetch a field by its hash from a JSAV object node (keys are '$<hash>')."""
    if not isinstance(node, dict):
        return None
    return _unwrap(node.get(f"${key_hash}"))


def _node(node, key_hash: str):
    """Fetch a nested object (no unwrap) by its hash."""
    return node.get(f"${key_hash}") if isinstance(node, dict) else None


def read_profile(char_section: dict) -> PlaystyleProfile:
    """Extract a PlaystyleProfile from a decrypted save's CHAR-section JSON.

    `char_section` is the parsed JSON of the CHAR section (the object containing
    the `char_pair_root` key). Missing fields come back as None rather than raising,
    so a partial or future-shifted save still yields what it can.
    """
    K = SAVE_KEYS
    pair = _node(_node(char_section, K["char_pair_root"]), K["section_char"])

    rel = Relationship()
    if isinstance(pair, dict):
        rel.value = _field(pair, K["relationship_value"])
        rel.cap = _field(pair, K["relationship_cap"])
        rel.lower_cap = _field(pair, K["relationship_lower_cap"])
        rel.level = _field(pair, K["relationship_level"])
        rel.locked = _field(pair, K["relationship_locked"])
        rel.disabled = _field(pair, K["relationship_disabled"])
        if isinstance(rel.level, int):
            rel.tier = tier_from_level(rel.level)

    profiles: list[CriminalProfile] = []
    players = _field(pair, K["players"]) if isinstance(pair, dict) else None
    if isinstance(players, list):
        for i, p in enumerate(players):
            name = _name_from_hash(_field(p, K["character_name"]))
            level = _field(p, K["profile_level"])
            score = _field(p, K["profile_score"])
            profiles.append(CriminalProfile(
                character=name or f"player{i}",
                score=score,
                level=level,
                tier=profile_tier(level, score) if isinstance(level, int) else None,
            ))

    return PlaystyleProfile(relationship=rel, profiles=profiles)


# --- Container decode (the structural layer, post-crypto) ------------------
#
# A decrypted save is a JSAV container: a 16-byte header (b'JSAV' + <III version,
# section_count, flags>), a section table (<IIIII hash, type, flags, offset,
# length> per section), then the section payloads — each UTF-8 JSON. The AES/LZ4
# and console layers are removed upstream (see module docstring).

_MAGIC = b"JSAV"


def decode_container(data: bytes) -> dict[str, object]:
    """Parse a decrypted JSAV container into {section_hash: parsed_json}.

    Section hashes are formatted '0x%08x' (matching SAVE_KEYS). A section whose
    payload isn't JSON is returned as raw bytes. Raises ValueError if the bytes
    aren't a JSAV container — e.g. still AES/LZ4- or console-encrypted, which must
    be decrypted upstream first (Save Garage / GarlicSaves)."""
    if data[:4] != _MAGIC:
        raise ValueError(
            f"not a JSAV container (starts with {bytes(data[:4])!r}); remove the "
            "AES-256-CTR + LZ4 / console layer first (Save Garage / GarlicSaves)."
        )
    _version, count, _flags = struct.unpack_from("<III", data, 4)
    sections: dict[str, object] = {}
    for i in range(count):
        h, _type, _f, offset, length = struct.unpack_from("<IIIII", data, 16 + 20 * i)
        payload = data[offset:offset + length]
        key = f"0x{h:08x}"
        try:
            sections[key] = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            sections[key] = payload
    return sections


def read_save(data: bytes) -> PlaystyleProfile:
    """Decrypted save bytes -> PlaystyleProfile: decode the JSAV container, find
    the CHAR section, extract via read_profile. (Crypto layers removed upstream.)"""
    sections = decode_container(data)
    char = sections.get(SAVE_KEYS["section_char"])
    return read_profile(char if isinstance(char, dict) else {})
