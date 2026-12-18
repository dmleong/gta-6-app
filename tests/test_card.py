"""Card rendering tests — pure, no DB and no save.

render_html takes the PlaystyleProfile seam type and returns self-contained HTML.
"""
import unittest

from card import render
from enrichment.playstyle import CriminalProfile, PlaystyleProfile, Relationship


class RenderTests(unittest.TestCase):
    def test_sample_card_contains_the_headline_facts(self):
        htmlout = render.render_html(render.sample_profile())
        for needle in ("Hot Together", "Jason", "Lucia", "Irredeemable",
                       "Grand Theft Auto VI", "92 / 100"):
            self.assertIn(needle, htmlout)

    def test_locked_relationship_shows_a_flag(self):
        p = PlaystyleProfile(relationship=Relationship(level=2, tier="Partners in Crime",
                                                       value=60, cap=69, locked=True))
        self.assertIn("locked by the story", render.render_html(p))

    def test_stat_rows_render_as_chips(self):
        out = render.render_html(render.sample_profile(),
                                 [{"label": "Time Holding Hands", "value": "3h 20m"}])
        self.assertIn("Time Holding Hands", out)
        self.assertIn("3h 20m", out)

    def test_escapes_untrusted_text(self):
        p = PlaystyleProfile(profiles=[CriminalProfile(character="<script>", tier="x")])
        self.assertNotIn("<script>", render.render_html(p))

    def test_build_card_without_adapter_omits_stats(self):
        # no lp -> no stat chips, but still renders the relationship/profiles
        out = render.build_card(render.sample_profile(), lp=None)
        self.assertIn("Hot Together", out)
        self.assertNotIn('class="stats"', out)


if __name__ == "__main__":
    unittest.main()
