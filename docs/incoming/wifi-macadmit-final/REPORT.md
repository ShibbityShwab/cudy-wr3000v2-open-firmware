# REPORT - what admits the client's UNICAST AUTH at the MAC: the address-match census, the vendor's real MAC-set messages, and the last unread state

**Lane:** `wifi-macadmit-final` (the final 2.4 GHz question of the macadmit campaign).
**HOST-ONLY** static analysis of the local artifacts; no router contact, no writes, no build.
**Written:** 2026-11-28 (repo-ledger clock; the newest ledger entries are the 11:45/12:00 ones).
Every `[V]` row below is re-derived from the pinned image by
[tools/macadmit_final_re.py](tools/macadmit_final_re.py) `--selftest` (**8/8 groups PASS**);
the instruction dump is [evidence/decode.txt](evidence/decode.txt), the store census
[evidence/block-census.txt](evidence/block-census.txt), the dispatch tables
[evidence/tables.txt](evidence/tables.txt).

Grades: **[V]** asserted from the pinned image by the KAT, **[V\*]** committed lane/bench
datum, **[I]** inference, **[U]** needs a device read.

---

## 0. THE ANSWER (one paragraph)

The MAC's own-address surface is **one** per-band register table and nothing else: the
16-slot "chain" block at `u32[ctx+0x2A0]` (band0 device `0x40042000`), where each slot
`idx` carries two address pairs, pair A at `+0xEC/+0xF0` and pair B at `+0xF4/+0xF8`
**[V]**. A whole-image store census through `u32[ctx+0x2A0]` (114 store-bearing load sites,
306 stores) shows **exactly one code writer per pair word** - the two encoders
`0xBD038`/`0xBC830` - and **no writer at `+0x40/+0x44`**, no separate RX-accept word, and no
second address table **[V]**. The runtime "MAC set" paths the mission suspected
(`CA 0x5E2CA`, `0x62F5A`) are **not** AP paths: they are the handlers of the *user/station*
message family (dispatch table CA `0x10CD34`, keys `0x0F`/`0x10`/`0x11` → `0x62EC0`/
`0x5E28C`/`0x62E1C`), i.e. the station join/connect path; the vendor never sends them for
the AP VAP before the first client auth, so they cannot be the missing admission **[V]**.
What the vendor's AP start *does* set is exactly what we now set: the `set_mac` chain-A
branch (both pairs, mode byte 0) and the VAP-start staging (VAP MAC into `vap+0x494`, the
0x118 per-VAP record built and published, the VAP' s own "user" registered through
`0x5F450 -> 0xB524C` into `[perlink+0x6B0 + 4*slot]`) **[V]**. Therefore the decode does
**not** support a missing host message as the cause of the zero-arrival auth; the remaining
admission state is either the band-block mode/status word pair `+0x50/+0x54` (left at
`0xFFFFFFFF`/`0xFFFFFFFF` by the band start, `-1` written at `0x4DEA0/0x4DEA6`, restored at
`0x4DF68/0x4DF72`, and the **only** word the user-connect path ORs `0x10000|0x20000` into)
**[V]** - which has **never been read on the bench** - or the SMAC hard-MAC comparator
itself. **The deliverable is therefore the exact 15-probe read pack that names which of the
two it is, plus the one computed host-write fix** (`0x403FA050`/`0x403FA054 = 0xFFFFFFFF`
after the AP start) for the case where the mode words are not at the vendor value.

## 1. The bench state this answers

The decisive facts (Lead, `mem-entries.md`; all **[V\*]**):

* the client transmits the auth 3x and reports "authentication timed out" - no ACK
  (`mem-entries` 07:20, 05:50);
* the box sees **zero** arrival for the auth: no `g1 id13`, no `rx_parse` line, no refuse
  line, and the band0 RX counters `+0xCC0`/`+0xCC1` do not move (`mem-entries` 07:20, 19:30);
* the probes (broadcast) deliver - so the RX path itself is open;
* the 12-byte admission record `0x02000009` (role 0, the MAC) was present (`PD5C`,
  `mem-entries` 19:30) and **both** SMAC address pairs `0x00000200`/`0x68693501` (band0
  `+0xEC/+0xF0` **and** `+0xF4/+0xF8`) were firmware-written and persisted (`PD18`,
  `mem-entries` 11:45) - **the auth still timed out**;
* the class stamp (PD5C) did not help (`mem-entries` 19:30).

Every host-writable structure named by the earlier lanes is therefore set, and the frame is
still dropped before any firmware counter. This lane asks what the MAC compares, where that
state lives, and which writer (host message or firmware path) still differs from the stock.

## 2. The address-match surface: one table, four words, one writer each

Both encoders resolve `base = u32[ctx+0x2A0]`, `slot = base + idx*0x80`,
`idx = u8[helper+2]`, `helper = u32[mctx+0x4AC]`, `ctx = 0xF4F48(u8[helper], u8[helper+1])`
(band0 `CA 0x174BF0` / band1 `CA 0x175A18`) **[V]** - already decoded by
`../wifi-macrx-admit`; this lane re-derives it and adds the **census**:

| word | store site | encoder | value for `02:00:68:69:35:01` |
| --- | ---: | --- | --- |
| slot `+0xEC` | `0xBD0AC` | `0xBD038` pair A | `0x00000200` |
| slot `+0xF0` | `0xBD0B0` | `0xBD038` pair A | `0x68693501` |
| slot `+0xF4` | `0xBC8A2` | `0xBC830` pair B | `0x00000200` |
| slot `+0xF8` | `0xBC8A6` | `0xBC830` pair B | `0x68693501` |

The census (every 2-byte slot, capstone-decoded, `ldr.w rX,[rY,#0x2a0]` then straight-line
stores through the register, [evidence/block-census.txt](evidence/block-census.txt)):

* **133** `u32[ctx+0x2A0]` load sites, **114** of them store through the base, **306**
  stores in total;
* `+0xEC`, `+0xF0`, `+0xF4` have **exactly one** writer each (the sites above);
* `+0xF8` has one code writer (`0xBC8A6`) plus one hit at `0xD3FFA` that is inside the
  literal/data blob at `0xD3FA4..0xD4034` (capstone misdecode - it yields impossible
  instructions such as `ands.w r0, sp, sl`), not reachable code **[V]**;
* **no** firmware writer exists at `+0x40`/`+0x44` - the "TX descriptor pointer" hypothesis
  has no programming site, so the ACK path cannot be fed by a host-writable
  descriptor-pointer word **[V]**;
* the only other state the firmware writes into this block is the mode/status/misc set:
  `+0x50` (9 sites), `+0x54` (4 sites), `+0xC0` (1), `+0x60` (14), `+0x5C`, `+0xE4`/`+0xE8`,
  `+0x8EC`..`+0x8FC`, and the `+0x91C` array (74 stores) **[V]**.

So the MAC comparator can only be fed by the chain-slot pair. Both pairs are set; the drop
is therefore either gated by the mode/status pair or decided inside the SMAC.

### 2.1 The mode/status pair `+0x50/+0x54` (the last unread state)

| owner | site | effect |
| --- | ---: | --- |
| band start (g0 id1 key `0x0242`, worker CA `0x4C524`; the handler-address range attribution is **[I]**, no table entry lies between `0x4C524` and `0x4DE80`) | `0x4DE9C`/`0x4DEA0`/`0x4DEA6` | saves the two words to the per-band save area (`[0x7C*band+base]+0x90/0x94`, `0x4DE88-0x4DE98`), then writes **`-1`** to `+0x50` and `+0x54` |
| the same worker / stop path | `0x4DF68`/`0x4DF72` | restores the saved words |
| g0 id1 key `0x017D` (worker CA `0x43A49`) | `0x43ABC`/`0x43ACA` | `bit0` of `+0xC0` and of `+0x54` := body flag |
| user connect (user key `0x0F`, CA `0x62EC0`) | `0x62FD4`/`0x62FE0` (and `0x631A4`/`0x63202`) | ORs `0x20000` then `0x10000` into `+0x50`, gated on message `body[0x1C]==1` |
| worker CA `0xAE8A5` (g0 id1 key `0x0104`) | `0xAE942`/`0xAE99E`, `0xAEE7C` | writes/ORs `+0x50` |

The vendor's own boot value is therefore `+0x50 = +0x54 = 0xFFFFFFFF` (band start) and the
connect path only adds bits. **No bench probe in any lane has ever read these two words**
(the P-packs read the chain base, the pairs, the helper bytes, the enable masks and the
per-user table - never `+0x50/+0x54`). If our band start did not run over the AP's band
block, they read 0 and the MAC's receive mode is not the vendor's - that is the one
host-writable admission word left.

## 3. The vendor's runtime MAC-set messages - and why they are not the AP's admission

The firmware's message dispatch is two tables separated by family:

* **Table A** - the `g0 id1` config keys, CA `0x10C244`, stride 8 `{key, handler|1}`, **198
  keys** [evidence/tables.txt](evidence/tables.txt). The keys this campaign uses all resolve
  correctly: `0x0000 set_mac -> 0x840B4`, `0x0064 vap create -> 0x449E4`, `0x0065 vap start
  -> 0x46394`, `0x0069 set_mode -> 0x839B4`, `0x0073 vap_state_syn -> 0x84920`,
  `0x0242 band_start -> 0x4C524`, `0x07E8 chan_tx_cali -> 0x429B0` **[V]**. **No key in
  Table A writes the chain pair except `0x0000`** (the set_mac worker).
* **Table B** - the user/station family, CA `0x10CD34`, stride 12 `{0, key, handler|1}`,
  **24 keys** `0x07..0x22` **[V]**. Keys `0x000F -> 0x62EC0`, `0x0010 -> 0x5E28C`,
  `0x0011 -> 0x62E1C`, `0x0012 -> 0x5DE7C`, `0x000B -> 0x5E2F4`, `0x0017 -> 0x5F950`,
  `0x0018 -> 0x5F8BC`.

The mission's suspects `CA 0x5E2CA` and `0x62F5A` are inside **Table B handlers**, i.e. the
*user* message family:

```
CA 0x62EC0 (user key 0x0F): 0xBD114(vap, body+0xC)   ; vap+0x494 = the MAC
                            0xBC830(helper, body+0xC) ; pair B
                            strb 1 -> [vap+0x52E]     ; "peer programmed"
                            if body[0x1C]==1: base+0x50 |= 0x20000 ; base+0x50 |= 0x10000
CA 0x5E28C (user key 0x10): 0xBC830(helper, body+0x14); pair B
                            0xBD114(vap, body+0x14)   ; vap+0x494
                            strb 1 -> [vap+0x52E]
```

Both take a station/user object resolved from `body[3]` (`0x961AE`) and a MAC from the
body. They are the vendor's **user join / user MAC-set** handlers; the vendor's host sends
them from the `hdpp_user_sync_*` / `hmac_user_*` (station) paths, which for an AP run **only
when a client associates** - never before the first auth. They therefore **cannot** be the
missing pre-association admission: the stock admits the client's auth before any of them
could have run **[I, strongly supported]**. (The earlier report's "pair B has only runtime
writers" is correct but those writers are user paths, not AP paths.)

## 4. What the vendor's AP start does set (and we now reproduce)

`g0 id1 key 0x0065` -> worker CA `0x46394`. Its AP branch (`u8[vap+4]==2`) **[V]**:

| site | action |
| ---: | --- |
| `0x46414` | `0xBD114(vap, u32[vap+0x190])` -> **`vap+0x494` = the VAP MAC (6 B)** |
| `0x464B6` | `0x5F450(user_start)`; that path at `0x5F576` calls `0xB524C` -> `[u32[mctx+0x4B0]+0x6B0 + 4*slot] = translate(u32[mctx+0x4A0]+0x20)` - the VAP's own per-user device pointer |
| `0x464F2-0x4659A` | per-link start: allocates the **0x118**-byte per-VAP record (`[perlink+0x6B8]`), allocates the 0x5C descriptor (`[perlink+0x6C0]`), sets `[perlink+0x6C4]=0x10`, `[perlink+0x6C6]=1` (the "record staged" flag) |
| `0x466CE` | `0xB5290(perlink, record, sp+0x3C)` - record publish |
| `0x46708-0x46714` | `translate(record+0x20)` stored through `[perlink+0x6BC]` - the device-side pointer publication |

This is the mission's suspect (a) family, and the decode shows it is **written by the VAP
start itself** - not by a host message we might be missing. The bench has never read
`[perlink+0x6B8/0x6BC/0x6C0/0x6C4/0x6C6]` either; P10-P13 do.

**Suspect (d) - the SMAC control block `+0x114/+0x115`:** the 0x118-byte block is the
per-VAP record above; the image has only three literal references to the SMAC block
`CA 0x416480` (`0x46CDA`, `0x5E994` clear, `0xA3BA2` beacon build) **[V]**, none of which is
a host-message handler writing a `+0x114/+0x115` pair. The boot-written `u16 0x0100` is not
a host-reachable lever; no message in either table writes it **[V]**.

**Suspect (e) - `+0x40/+0x44`:** no writer exists (section 2) **[V]**.

## 5. Verdict and the last discriminating probe

The decode excludes, as the cause, every host-message-reachable structure the mission listed:

* the pairs - written, and the only writer is `set_mac`/the user paths;
* the record - a firmware peer DB, present, not an RX filter;
* the class stamp - downstream of the MAC;
* the per-user table - written by the VAP start (`0x5F450 -> 0xB524C`);
* the vendor runtime MAC-set messages - user/station family only (section 3);
* `+0x40/+0x44` - no writer at all;
* the SMAC `+0x114/+0x115` - no host-message writer.

What is left is (i) the band-block mode/status pair `+0x50/+0x54` (never read), and (ii) the
SMAC's comparator itself. The **probe pack in [PROBES.md](PROBES.md)** reads all 15 words in
one coherent AP boot and the decision rules name which. If every read is nominal
(pairs set, mode words `0xFFFFFFFF`, staging flag 1, per-user pointer non-zero) the
admission is **hardware-internal**: the MAC's receive-address comparator, fed by the VAP
record staged at VAP start, with no further host- or firmware-writable input - and the 2.4 GHz
RX line is at the same hardware boundary the 5G line reached (`mem-entries` 20:40).

## 6. The computed host-write fix (conditional on the probe)

**If `P5`/`P6` read anything other than `0xFFFFFFFF`** (the value the band start writes at
`0x4DEA0/0x4DEA6`), write the vendor value after the AP is up and before the stimulus:

```
u32 0x403FA050 = 0xFFFFFFFF      # band0 block +0x50 (base 0x40042000 + 0x3B8000 + 0x50)
u32 0x403FA054 = 0xFFFFFFFF      # band0 block +0x54
# band1 equivalents (base 0x40062000): 0x4041A050 / 0x4041A054
```

Save the previous values first and restore them if the AP drops. This is the only
host-writable admission word the decode leaves; it follows the precedent of the proven
`0x403FA0EC/F0` write (same block, same safety class) and it is what the vendor's own band
start leaves in place. Do **not** write it before the AP start (the start saves/restores the
pair) and do not touch `+0xE4/+0xE8` (start/stop snapshot words).

**If `P13 != 1` or `P10/P11 == 0`** the VAP record was never staged/published; the fix is
not a host write - record the values and re-open the `0x0065` staging (the same defect the
5G lane found as `entry+0x48 == 0`, `mem-entries` 20:00).

## 7. What would falsify this report

* P1-P4 read the AP MAC and P5/P6 read `0xFFFFFFFF` and P13=1 and P9 non-zero, yet the auth
  is still silent -> the admission is hardware-internal (the report's section 5 verdict),
  and no further host write should be attempted on this axis.
* The `+0x50/+0x54` write makes the auth arrive -> the mode/status pair was the gate, and
  the fix becomes part of the permanent AP line.
* P10/P11 read 0 on a beaconing AP boot -> the staging is the missing state and the 5G
  staging decode is the template.
* The user-family keys `0x0F/0x10` turn out to be sent by the vendor's AP path after all
  (a stock H2D capture shows them before the first auth) -> the runtime MAC-set paths are
  back in play; that would refute section 3.

## 8. Limits

* Host-only static decode; the comparator step is **[I]**, not silicon-proof. The census
  proves the writers and the absence of a further writable state, not the wire behaviour.
* The `0xD3FFA` census hit is a decode artifact and is labelled as such; the pair code
  writers are unique.
* The Table-B "user family" label rests on the handler contents (user object from
  `body[3]`, MAC in the body, `vap+0x52E`) and the vendor's user-sync symbol names; a stock
  capture would make it a **[V]**.
* No vendor byte is reproduced; only addresses, keys, mnemonics and derived values.

## 9. Reproduce

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-macadmit-final/tools/macadmit_final_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-macadmit-final/tools/macadmit_final_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-macadmit-final/tools/macadmit_final_re.py --probes
```
