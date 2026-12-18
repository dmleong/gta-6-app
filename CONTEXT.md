# GTA 6 Relationship Card (working title)

A for-fun personal tool that parses the builder's **own** GTA 6 save to read how they played the Jason/Lucia relationship — plus facets like outfits, crime, and heists — and renders a shareable card. Built for the builder and fellow-player friends first; dating-bio use is a later polish. Data is self-sourced and spoofing is a non-issue (it's a personal toy); there is no verification. See [ADR-0003](./docs/adr/0003-for-fun-personal-tool-parse-own-save.md).

## Language

### The signal (what we surface)

**Relationship Card**:
The shareable artifact the tool produces — a rendering of the builder's Playstyle Profile.
_Avoid_: badge, report

**Playstyle Profile**:
The structured artifact at the **seam** between save-reading and the enrichment/card: the facets describing how a player played the GTA 6 single-player story (relationship, criminal profiles, stats), with values resolved to tiers but names not yet looked up. Produced by the save-reading module (`enrichment/savefile.py`), consumed by enrichment (`enrichment/leonida.py`) and the card.
_Avoid_: score, rating, ranking

**Relationship Status**:
The GTA 6 single-player relationship state between protagonists Jason and Lucia. The save stores a **tier** (`relationshipLevel`, 1–4: "Running on Empty" → "Partners in Crime" → "Crazy in Love" → "Hot Together") directly, plus a raw **score** and **cap**, and **locked**/**disabled** flags the story sets. Story choices can also flip its **romantic↔platonic** character. The headline facet of the Playstyle Profile.
_Avoid_: love meter, affinity (the stored band is the "tier"/`relationshipLevel`; the underlying number is the "score")

**Heist Reputation**:
A player's standing/performance across the story's heists. A Playstyle Profile facet.
_Avoid_: heist score

**Violence**:
How violently/recklessly the player plays. A Playstyle Profile facet.
_Avoid_: aggression rating

### Source concepts

**Save connection**:
Reading the builder's own local GTA 6 save file and parsing it (JSAV container → JSON, AES-256-CTR + LZ4) to extract the Playstyle Profile. The community has already documented the format; the open blocker is getting the decrypted save off a locked console (platform-dependent). See ADR-0003.
_Avoid_: login, account link, API

### Deferred (maybe later)

**Compatibility read**:
An optional comparison between two players' Playstyle Profiles (e.g. the builder and a friend). A nicety, not in initial scope.
_Avoid_: match score, compatibility percentage
