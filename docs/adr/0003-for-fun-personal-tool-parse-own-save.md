---
status: accepted (supersedes ADR-0002)
---

# A for-fun personal tool that parses your own save; drop verification

Supersedes [ADR-0002](./0002-build-on-single-player-save-via-pc-parsing.md). The project is a **for-fun personal build** for the builder and fellow-player friends — not a commercial product. That removes the trust problem that drove most prior decisions.

**Decision:** Parse the builder's **own** GTA 6 save, extract the Jason/Lucia **Relationship Status** (plus facets like outfits, crime, heists), and render a shareable **Relationship Card**. The community has already reverse-engineered the save format (JSAV → JSON, white-box AES-256-CTR + LZ4; the relationship is an editable value in the story JSON — per the Ethan Aldrich writeup and `0x000NULL/gta6-save-editor`), so the reverse-engineering is the fun centerpiece, not a blocked future bet.

**Drop all verification machinery** (Verified/Unverified badges, live screen capture). Spoofing is a non-issue for a personal toy, and data being self-sourced is accepted.

## Consequences

- **Platform: PS5.** The save is obtained off the retail console via Sony's **Data Transfer** feature (no jailbreak) using a tool like Save Garage, yielding a decrypted save to parse. Accepted caveat: this routes the save through a third-party decrypt service. (Old-firmware jailbreak ≤13.60 is an alternative only if the console happens to be on it.)
- Scope is **self + friends first**; dating-bio polish is explicitly deferred.
- Two-sided compatibility (comparing two players' profiles) remains a deferred "maybe later" nicety.
