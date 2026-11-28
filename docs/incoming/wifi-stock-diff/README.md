# wifi-stock-diff — the stock's own 2.4 GHz AP setup, enumerated and diffed against our ladder

**Lane:** `wifi-stock-diff` (HOST-ONLY RE, 2026-11-28). No router contact, no build, no
flash, no git. Writes only under this directory and `/home/shibbityshwab/stockdiff/`.
No vendor binary bytes are reproduced: message ids, config keys, lengths, field
offsets and derived field values only; MAC addresses/quoted values are documentation
examples. Read `TOOLING.md` before re-running anything here.

**Mission.** The stock works end-to-end with the same firmware blob and the same
silicon, so the answer is in the exact SETUP the stock performs. This lane produces
the complete, ordered, byte-exact census of every H2D message and register write the
vendor stack performs during (a) the 2.4 GHz AP bring-up and (b) client
authentication/association, diffs it against our current 2.4 ladder, and ranks the
deltas by their likelihood of causing the **unicast-auth drop** (client auth never
ACKed / never delivered — probes arrive, auth does not).

**Answer in one paragraph.** The stock's own captured frames give every AP-bring-up
body byte-for-byte. Our ladder matches their *ids*, carriers, lengths and most values,
and the accepted fire line already carries `vap_start_fsm_mode=1`, so the `0x0065`
**does not** clobber the HE protocol (`mctx[0x0F]` stays 10 — verified against the
accepted H2 line, not assumed). What still differs is the **bandwidth field** and the
**VAP-FSM sequence**: the stock starts the AP VAP with `0x0069 {mode=10(HE), band=0,
bw=2}` and `0x0065 {arg=1, mode=10, band=0, bw=2, cookie, 0}` and drives the FSM
`state 3 → state 1` — the state-1 transition posts `0x0124` (channel) and the
40 M-intolerance sync `0x015D` and runs the AP-UP side effects right before the VAP
start. Our ladder sends the same two frames with **bandwidth 0** (`mctx[0x12]` = 0 vs
the stock's 2) and a single early `0x0073{1}` with no `{3}`/`{1}` transition, so the
AP-UP side effects run before the channel/VAP are configured and are never repeated.
The rest of the diff is either downstream of the admission decision (the assoc-path
per-user family, the 0x00F7 country/descriptor frame, the steady-state MIB keys) or
bench-only extras with no vendor counterpart (`0x0006`, `0x0242`, the C2 create,
`0x02EA`). The previously suspected deltas `0x00EB`, `0x02EA`, `g2 id 0x18`, `0x006D`
and the `0x07E8` TX cali are **refuted/closed**; the `0x0101`/PSD family is the
stock's `g0 id 2` alg-config, not a PSD register.

**The ranked fixes** (details in [FIRE-RECIPE.md](FIRE-RECIPE.md)):

1. **The bandwidth byte**: `0x0069.body[2] = 2` and `0x0065.body[3] = 2` for the
   2.4 GHz 20 MHz AP (7 for 80 MHz 5G) so `mctx[0x12]` carries the stock's value
   instead of 0. This is the only remaining *body* delta in the per-VAP context
   (code fix; both writers).
2. **The VAP-FSM sequence**: post `0x0073{3}` at the start, then `0x0073{1}` after the
   channel step and immediately before the `0x0065` — the stock's AP-UP transition,
   with its channel re-post and `0x015D` (code fix). This is the structural delta.
3. **`0x0124` at AP-UP**: the stock's channel context is programmed again at AP-UP;
   its `body[1]` is the bandwidth enum (`1` @ 2.4 GHz 20 MHz) vs our VAP index (the
   byte's firmware consumer is undecoded [U]).
4. **`0x0127` field rules** (`body[0x8B]` short-GI bit gated on bandwidth not band,
   `body[0x93]` start-only).
5. The assoc-path per-user family (exact bodies now decoded) and `g0 id 8` / `g0 id 5`
   — needed after the auth works, for the 4-way/DHCP stage.
6. The 2.4 country/descriptor frame `0x00F7` (136-B stock body, both bands) and the
   steady-state 2.4 keys (`0x0052`, `0x01CF`, `0x015D`, `0x003C`, `0x000B`, `0x006F`,
   `0x00EC`, `0x02BD`, `0x02C2`, `0x07D9`).
7. Our ladder's extra non-stock messages (`0x0006`, `0x0242`, the C2 create,
   `0x02EA`) — keep only if the ladder still needs them; they have no vendor
   counterpart on this path.

**Files**

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | method, the vendor censuses (AP bring-up + assoc), our census, the diff + ranking, limits |
| [TABLES.md](TABLES.md) | T1–T10: every ordered sequence, every body map, the diff matrix, the refuted deltas, the pins |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the exact fixes (file/line/field), the fire line, the readbacks, the stop rules |
| [evidence/](evidence/) | derived evidence: source pins, the decode census, the message-body maps (ids/offsets/field values, no binary blobs) |

Local scratch (gitignored, not evidence-grade): `/home/shibbityshwab/stockdiff/`
(`tools/stock_timeline.py`, `tools/fieldmap.py`, `evidence/STOCK-TIMELINE.txt`, raw
per-key field maps).
