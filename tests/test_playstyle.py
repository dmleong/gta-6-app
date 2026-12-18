"""Pure playstyle tests — no database, no save file, no I/O.

This is the payoff of lifting the pure mappings out of the SQLite adapter:
the tier/profile/format logic is exercised through its own interface with zero setup.
"""
import unittest

from enrichment import playstyle as ps


class TierTests(unittest.TestCase):
    def test_level_maps_to_tier_in_order(self):
        self.assertEqual([ps.tier_from_level(l) for l in (1, 2, 3, 4)], ps.TIERS)

    def test_level_out_of_range_is_none(self):
        for bad in (0, 5, -1, None, "3"):
            self.assertIsNone(ps.tier_from_level(bad))

    def test_tier_from_score_is_none_without_thresholds(self):
        self.assertIsNone(ps.tier_from_score(80))

    def test_tier_from_score_with_thresholds(self):
        cuts = [20, 50, 70]
        self.assertEqual(ps.tier_from_score(10, cuts), "Running on Empty")
        self.assertEqual(ps.tier_from_score(60, cuts), "Crazy in Love")
        self.assertEqual(ps.tier_from_score(90, cuts), "Hot Together")


class ProfileTierTests(unittest.TestCase):
    def test_level_3_is_irredeemable_regardless_of_score(self):
        self.assertEqual(ps.profile_tier(3, score=0), "Irredeemable")
        self.assertEqual(ps.profile_tier(3, score=-100), "Irredeemable")

    def test_mid_levels_are_breaking_points(self):
        self.assertEqual(ps.profile_tier(1), "Breaking point")
        self.assertEqual(ps.profile_tier(2), "Breaking point")

    def test_level_0_needs_score_bands_not_yet_known(self):
        self.assertIsNone(ps.profile_tier(0, score=4))

    def test_bad_level_is_none(self):
        self.assertIsNone(ps.profile_tier(None))


class FormatTests(unittest.TestCase):
    def test_format_ms(self):
        self.assertEqual(ps.format_ms(5_400_000), "1h 30m")
        self.assertEqual(ps.format_ms(90_000), "1m")
        self.assertEqual(ps.format_ms(200_000_000), "2d 7h")

    def test_format_distance(self):
        self.assertEqual(ps.format_distance_m(12_345), "12.3 km")


class SeamTypeTests(unittest.TestCase):
    def test_playstyle_profile_defaults(self):
        p = ps.PlaystyleProfile()
        self.assertIsInstance(p.relationship, ps.Relationship)
        self.assertEqual(p.profiles, [])
        self.assertEqual(p.stats, {})


if __name__ == "__main__":
    unittest.main()
