"""Save-reading tests — no database, no real save.

Builds a synthetic CHAR section mirroring the JSAV structure documented in
NotHGM/save-garage (tests/test_relationship_force.py) and checks that read_profile
extracts the relationship and per-character criminal profile. This is the "extract
half" of the Phase-1 parser, testable before any real save exists.
"""
import unittest

from enrichment import savefile as sf
from enrichment.savefile import SAVE_KEYS as K, joaat


def _char_section(value=85, cap=100, low=0, level=3, locked=True, disabled=False,
                  lucia_profile_level=3, lucia_profile_score=-100.0):
    """A minimal CHAR section: the pair's relationship fields plus the players
    array with each character's criminal-profile fields. Mirrors the game's JSAV
    encoding (some scalars wrapped in {"$data": ...})."""
    def player(name, plevel, pscore):
        return {
            f"${K['character_name']}": {"$data": "0x%08x" % joaat(name)},
            f"${K['profile_level']}": plevel,
            f"${K['profile_score']}": pscore,
        }
    pair = {
        f"${K['players']}": [
            player("lucia", lucia_profile_level, lucia_profile_score),
            player("jason", 0, 4.0),
        ],
        f"${K['relationship_value']}": value,
        f"${K['relationship_cap']}": cap,
        f"${K['relationship_lower_cap']}": low,
        f"${K['relationship_level']}": level,
        f"${K['relationship_locked']}": locked,
        f"${K['relationship_disabled']}": disabled,
    }
    return {f"${K['char_pair_root']}": {f"${K['section_char']}": pair}}


class ReadProfileTests(unittest.TestCase):
    def test_reads_relationship_fields_and_derives_tier(self):
        p = sf.read_profile(_char_section(value=85, cap=100, level=3, locked=True))
        r = p.relationship
        self.assertEqual((r.value, r.cap, r.level, r.locked, r.disabled), (85, 100, 3, True, False))
        self.assertEqual(r.tier, "Crazy in Love")  # level 3 -> TIERS[2]

    def test_reads_per_character_criminal_profiles(self):
        p = sf.read_profile(_char_section(lucia_profile_level=3, lucia_profile_score=-100.0))
        by_name = {cp.character: cp for cp in p.profiles}
        self.assertIn("lucia", by_name)
        self.assertIn("jason", by_name)
        self.assertEqual(by_name["lucia"].tier, "Irredeemable")   # level 3
        self.assertIsNone(by_name["jason"].tier)                  # level 0, score bands unknown

    def test_missing_fields_do_not_raise(self):
        p = sf.read_profile({})  # empty / unexpected shape
        self.assertIsNone(p.relationship.level)
        self.assertEqual(p.profiles, [])

    def test_joaat_is_stable(self):
        # sanity: same input -> same hash, and the two names differ
        self.assertEqual(joaat("lucia"), joaat("lucia"))
        self.assertNotEqual(joaat("lucia"), joaat("jason"))


if __name__ == "__main__":
    unittest.main()
