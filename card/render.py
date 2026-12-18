"""Render a PlaystyleProfile into a shareable Relationship Card (self-contained HTML).

`render_html` is pure — it takes a PlaystyleProfile (the seam type from
enrichment.playstyle) plus optional pre-formatted stat rows, and returns an HTML
string. No database, no save file, no I/O. `build_card` is the convenience layer
that pulls stat names/units from a Leonida adapter when one is supplied.

    python3 -m card                 # write a sample card to ./card.html
    python3 -m card out.html        # choose the path
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

from enrichment import playstyle
from enrichment.playstyle import CriminalProfile, PlaystyleProfile, Relationship

# Character accent colours, echoing the game's own (Lucia orchid, Jason lagoon).
_ACCENT = {"lucia": "#c797fd", "jason": "#46ded6"}


def _esc(x) -> str:
    return html.escape(str(x))


def _tier_pips(level: int | None) -> str:
    n = level or 0
    pips = "".join(
        f'<span class="pip{" on" if i < n else ""}"></span>' for i in range(len(playstyle.TIERS))
    )
    return f'<div class="pips" aria-label="tier {n} of {len(playstyle.TIERS)}">{pips}</div>'


def _relationship_block(rel: Relationship) -> str:
    tier = rel.tier or playstyle.tier_from_level(rel.level) or "Unknown"
    pct = 0
    if isinstance(rel.value, (int, float)) and isinstance(rel.cap, (int, float)) and rel.cap:
        pct = max(0, min(100, round(100 * rel.value / rel.cap)))
    flag = ""
    if rel.disabled:
        flag = '<span class="flag off">switched off by the story</span>'
    elif rel.locked:
        flag = '<span class="flag lock">locked by the story</span>'
    meter = (
        f'<div class="meter"><div class="fill" style="width:{pct}%"></div></div>'
        f'<div class="meter-cap">{_esc(rel.value)} / {_esc(rel.cap)}</div>'
        if rel.value is not None and rel.cap is not None else ""
    )
    return f"""
    <section class="rel">
      <div class="rel-label">Jason &amp; Lucia</div>
      <h1 class="tier">{_esc(tier)}</h1>
      {_tier_pips(rel.level)}
      {meter}
      {flag}
    </section>"""


def _profile_chip(cp: CriminalProfile) -> str:
    accent = _ACCENT.get(cp.character.lower(), "#fbd26b")
    name = cp.character.capitalize()
    tier = cp.tier or "—"
    return f"""
      <div class="who" style="--accent:{accent}">
        <div class="who-name">{_esc(name)}</div>
        <div class="who-tier">{_esc(tier)}</div>
        <div class="who-sub">criminal profile</div>
      </div>"""


def _stat_chips(stat_rows: list[dict] | None) -> str:
    if not stat_rows:
        return ""
    chips = "".join(
        f'<div class="stat"><span class="stat-v">{_esc(r.get("value", ""))}</span>'
        f'<span class="stat-k">{_esc(r.get("label", ""))}</span></div>'
        for r in stat_rows
    )
    return f'<section class="stats">{chips}</section>'


def render_html(profile: PlaystyleProfile, stat_rows: list[dict] | None = None,
                title: str = "My GTA VI Relationship") -> str:
    """Pure: PlaystyleProfile (+ optional pre-formatted stat rows) -> self-contained HTML."""
    whos = "".join(_profile_chip(cp) for cp in profile.profiles)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)}</title>
<style>
  :root {{ --magenta:#fa2889; --coral:#fd5d62; --tangerine:#ff943c; --ink:#120a1e; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; min-height:100vh; display:grid; place-items:center;
    background:radial-gradient(120% 120% at 50% -10%, #2a1140, #0a0714 60%);
    font-family:"Archivo","Helvetica Neue",Arial,sans-serif; color:#f6eefb; padding:32px; }}
  .card {{ width:min(420px,100%); border-radius:22px; padding:28px 26px 22px;
    background:linear-gradient(160deg, rgba(250,40,137,.14), rgba(70,222,214,.06)), #150c24;
    border:1px solid rgba(255,255,255,.10); box-shadow:0 30px 80px -30px rgba(250,40,137,.45); }}
  .brand {{ font-size:12px; letter-spacing:.3em; text-transform:uppercase; color:#b79fd6; }}
  .rel {{ text-align:center; margin:14px 0 20px; }}
  .rel-label {{ font-size:13px; letter-spacing:.18em; text-transform:uppercase; color:#cdbfe6; }}
  .tier {{ margin:.18em 0 .3em; font-size:40px; line-height:1;
    background:linear-gradient(100deg,var(--magenta),var(--coral) 55%,var(--tangerine));
    -webkit-background-clip:text; background-clip:text; color:transparent; }}
  .pips {{ display:flex; gap:8px; justify-content:center; margin:6px 0 14px; }}
  .pip {{ width:34px; height:6px; border-radius:99px; background:rgba(255,255,255,.14); }}
  .pip.on {{ background:linear-gradient(90deg,var(--magenta),var(--tangerine)); }}
  .meter {{ height:10px; border-radius:99px; background:rgba(255,255,255,.10); overflow:hidden; }}
  .fill {{ height:100%; background:linear-gradient(90deg,var(--magenta),var(--tangerine)); }}
  .meter-cap {{ font-size:12px; color:#cdbfe6; margin-top:6px; letter-spacing:.04em; }}
  .flag {{ display:inline-block; margin-top:12px; font-size:11px; letter-spacing:.12em;
    text-transform:uppercase; padding:4px 10px; border-radius:99px; }}
  .flag.lock {{ background:rgba(255,148,60,.18); color:#ffcf9a; }}
  .flag.off {{ background:rgba(255,255,255,.12); color:#d9cff0; }}
  .whos {{ display:flex; gap:12px; }}
  .who {{ flex:1; text-align:center; padding:14px 8px; border-radius:14px;
    background:rgba(255,255,255,.04); border:1px solid rgba(255,255,255,.08);
    border-top:3px solid var(--accent); }}
  .who-name {{ font-weight:700; color:var(--accent); letter-spacing:.04em; }}
  .who-tier {{ font-size:17px; margin:2px 0 1px; }}
  .who-sub {{ font-size:10px; letter-spacing:.14em; text-transform:uppercase; color:#9d8fbb; }}
  .stats {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:16px; }}
  .stat {{ flex:1 1 40%; background:rgba(255,255,255,.04); border-radius:12px; padding:10px 12px;
    border:1px solid rgba(255,255,255,.07); }}
  .stat-v {{ display:block; font-size:18px; font-weight:700; }}
  .stat-k {{ font-size:11px; letter-spacing:.08em; text-transform:uppercase; color:#b0a0cf; }}
  .foot {{ margin-top:18px; text-align:center; font-size:11px; color:#8f80ae; letter-spacing:.06em; }}
</style></head>
<body><div class="card">
  <div class="brand">Grand Theft Auto VI</div>
  {_relationship_block(profile.relationship)}
  <div class="whos">{whos}</div>
  {_stat_chips(stat_rows)}
  <div class="foot">how I played the Jason &amp; Lucia story</div>
</div></body></html>"""


# --- Enrichment convenience (needs the SQLite adapter) ---------------------
_UNIT_FORMATTERS = {
    "LocalizedLongTime": lambda v: playstyle.format_ms(v),
    "LocalizedDistance": lambda v: playstyle.format_distance_m(v),
}


def build_card(profile: PlaystyleProfile, lp=None, title: str = "My GTA VI Relationship") -> str:
    """Render a card, resolving stat names/units from a Leonida adapter if given.
    Pass lp=None to render relationship + profiles only (no stat chips)."""
    stat_rows = None
    if lp is not None and profile.stats:
        defs = {(s["stat_id"], s.get("stat_item")): s for s in lp.relationship_stats()}
        stat_rows = []
        for key, raw in profile.stats.items():
            stat_id, _, item = key.partition("/")
            d = defs.get((stat_id, item or None)) or defs.get((stat_id, None))
            label = d["name"] if d else stat_id
            fmt = _UNIT_FORMATTERS.get(d["unit"]) if d else None
            stat_rows.append({"label": label, "value": fmt(raw) if fmt else raw})
    return render_html(profile, stat_rows, title)


def sample_profile() -> PlaystyleProfile:
    """A demo profile so the card can be built/previewed with no save."""
    return PlaystyleProfile(
        relationship=Relationship(level=4, tier="Hot Together", value=92, cap=100,
                                  lower_cap=0, locked=False, disabled=False),
        profiles=[
            CriminalProfile(character="lucia", level=3, score=-100.0, tier="Irredeemable"),
            CriminalProfile(character="jason", level=1, score=-40.0, tier="Breaking point"),
        ],
    )


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    out = Path(argv[0]) if argv else Path("card.html")
    rows = [
        {"label": "Time Holding Hands", "value": "3h 20m"},
        {"label": "Time Together", "value": "41h"},
        {"label": "Robberies Together", "value": 7},
        {"label": "Story Completion", "value": "68%"},
    ]
    out.write_text(render_html(sample_profile(), rows))
    print(f"Wrote {out.resolve()}")


if __name__ == "__main__":
    main()
