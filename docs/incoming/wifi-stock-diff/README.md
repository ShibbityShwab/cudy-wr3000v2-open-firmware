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
body byte-for-byte. Our ladder matches their *ids* and *lengths* but carries the wrong
**per-VAP mode / bandwidth** values, and it runs the VAP-FSM state sync at the wrong
time: the stock starts the AP VAP with `0x0069 {mode=10(HE), band=0, bw=2}` and
`0x0065 {arg=1, mode=10, band=0, bw=2, cookie, 0}`, and drives the FSM
`state 3 → state 1` (the state-1 transition is what posts `0x0124` and the 40 M-intol
sync, and it happens right before the VAP start). Our ladder sends `0x0069 {10,0,0,0}`,
`0x0065 {0,1,0,0,0,…}` and a single early `0x0073{1}`. The firmware worker CA 0x46394
passes `0x0065.body[1]` to the VAP FSM CA 0xD4048, which writes `mctx[0x0F]` — so our
ladder **overwrites the HE protocol value 10 back to 1**, and leaves `mctx[0x12]`
(VAP bandwidth) at 0 instead of the stock's 2. Our own module already carries the
zero-rebuild knob that fixes the mode clobber (`vap_start_fsm_mode=1`) — it was not in
the accepted fire line. The remaining AP-bring-up message bodies (assoc-path per-user
family, the 0x00F7 country/descriptor frame, and the steady-state keys) are MISSING
from our ladder but are downstream of the admission decision; the previously suspected
`0x00EB`, `0x02EA`, `g2 id 0x18` and `0x006D` deltas are **refuted/closed** (see
[REPORT.md](REPORT.md) §6).

**The ranked fixes** (details in [FIRE-RECIPE.md](FIRE-RECIPE.md)):

1. **`vap_start_fsm_mode=1`** in the load line — zero rebuild; stops the `0x0065`
   from clobbering `mctx[0x0F]` = 10 (HE) back to 1.
2. `0x0069.body[2] = 2` and `0x0065.body[3] = 2` (2.4 GHz 20 MHz) — set the VAP
   bandwidth field `mctx[0x12]` to the stock value (code fix).
3. `0x0073` **state 3 early + state 1 after the channel step / immediately before the
   VAP start** — the stock's FSM path (code fix).
4. `0x0124.body[1]` = the bandwidth enum (`1` @ 2.4 GHz 20 MHz, `7` @ 80 MHz 5G)
   instead of our VAP index (code fix); the stock posts `0x0124` twice per VAP (the
   userspace channel config + the FSM state-1 channel-follow).
5. `0x0127` minor field deltas (`body[0x8B]` short-GI bit rule, `body[0x93]`).
6. The assoc-path per-user family (exact bodies now decoded) and `g0 id 8` / `g0 id 5`
   — needed after the auth works, for the 4-way/DHCP stage.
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
