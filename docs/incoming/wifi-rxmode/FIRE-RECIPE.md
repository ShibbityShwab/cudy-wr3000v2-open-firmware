# FIRE-RECIPE — the 2.4 GHz RX-mode field: read it at the right address, then the auth stimulus

**Lane:** `wifi-rxmode` (host-only decode + fire plan). Companion: [REPORT.md](REPORT.md).
**Date:** 2026-11-28 (repo clock). **Bench-attended only**; no router contact from the host-only
lane. This recipe needs **no new build**: it re-probes an existing fire line and adds one
optional causal instrument.

> **The one-line change vs the previous recipe:** the RX-mode field the key-0x0069 worker writes
> is **not** at `0x403FA054`. It is at **`0x403FC054 + 0x40*i`** (band 0, i = 0..15) and
> **`0x4041C054 + 0x40*i`** (band 1). `0x403FA054` is CA `0x40042054` — the *first* per-band
> device block's `+0x54` — and it is kept in this recipe only as the negative control that shows
> the two blocks are different. See REPORT.md §4 for the derivation (boot SMAC init `CA 0xD1B68`
> writes `u32[rxctx+0x2A4] = 0x40044000` / `0x40064000`).

Address convention (driver contract, [V]): device-IO CA `0x40000000..0x4011FFFF` → host phys
`= CA + 0x3B8000`; firmware-RAM CA → host phys `= CA + 0x406B8000`. All `bar0read*`/`bar0write*`
arguments below are **host physical addresses** (same convention as
`../wifi-macrx-admit/PROBES.md`).

---

## 0. Preconditions (do not fire without all of them)

* `tools/bench-link.sh` PASS, recovery card READY, a human at the bench, TFTP armed for the
  physical RESET-hold recovery.
* The image under test is the current F1-closed line (beacon + AP-ENABLED capable) and boots to
  page **golden / state 1 / mask 0**; `cat $D/boot $D/status` before and after **every** write.
* The current 2.4 GHz fire line as already loaded (the 14:30 RX-mode fire line), including
  `beacon_static=1 vap_start_g0=1 band_start=1 desc_table=1 dfs_mode=1 chan_tx_cali=1
  ctx_create_band=1 vap_set_mac=1 set_mode_event=10 vap_state_syn=4 allow_frames=64`
  (`set_mode_event=1` — derive from the HE beacon — also posts the same `{10,0,0,0}` body) and
  the rest of that line unchanged. The vendor-parity message pair is **already posted** —
  this recipe does not add a message in its primary path.
* Stop rules: never write CA `0x400392F0`; never read the RC misc window `0x10161000`; no write
  while the page is not golden / mask != 0; one attempt per rung; after any exception
  (mask != 0) power-cycle and re-analyse offline — never re-send.

---

## 1. S0 — the two dmesg lines the driver emits at the 0x0069 post (no device action)

The current driver logs the exact binding state we need **at the time the key-0x0069 worker
runs** (read-only, already in the fire; if the fire's tree predates these lines, use the S1.1
probes `0x407D1C10` and `0x40816408` instead):

```sh
dmesg | grep -E "vap_add post|vap_set_mode post|vap_set_mode:|vap_state_syn:"
```

Expected/needed shapes:

```
cfg80211: vap_add post: index=0 band=0 ctx=0x00119758 perlink=… vap=… bandobject=0x0015CA08 bandlist_count=1 published=0x00174BF0 (bound, …)
cfg80211: vap_set_mode: posted g0 id1 key 0x0069 body {10,0,0,0} (… field B=0) …
cfg80211: vap_set_mode post: mctx[0x0e]=… mctx[0x0f]=10 mctx[0x11]=0 mctx[0x12]=0 (mode landed at mctx+0x0F)
```

Interpretation (this is the band-binding discriminator of REPORT.md §3):

| dmesg datum | meaning |
| --- | --- |
| `bandobject=0x0015CA08` and `published=0x00174BF0` | the `0x0069` ran against the **band-0** object → it wrote the band-0 table at `0x403FC054+0x40*i`, bit 26. Go to S1 expecting PASS. |
| `bandobject` = the 5 GHz object (S1's `0x4082DCBC` chain resolves `0x175A18`), or `published=0x00175A18` | the `0x0069` ran against the **band-1** object with the band-0 bit → band/bit mismatch → the band-0 table is untouched. Go to S2 case B. |
| `mctx[0x0f] != 10` | the worker did not land the mode → the message did not run as intended; do not write anything, report the dmesg and stop. |

If S0 already shows `bandobject=0x0015CA08 / published=0x00174BF0`, the decode predicts the
band-0 field is **already set** on that boot (the previous fire's "clear" was the wrong address).
S1 confirms it.

> **Read this before firing:** if the previous (14:30) fire's dmesg already shows the band-0
> binding (`bandobject=0x0015CA08`, `published=0x00174BF0`), then S1's expected readback is
> **bit 26 SET** — the field was already programmed during that fire, and that fire's auth drop
> was therefore never explained by the field. S1 is then a decisive *negative* instrument: it
> converts the inference into a live datum and tells the campaign to stop chasing this field
> (and to move to the class/route residual of `../wifi-vendor-assoc/REPORT.md` §4), rather than
> re-firing a working message.

---

## 2. S1 — the read-only probe pack (the corrected field)

Run in one golden boot after the AP is up (`wlan0: AP-ENABLED`), before the auth stimulus.
Everything here is **read-only**.

### S1.1 the base-pointer chain (band 0)

| # | host phys | width | what | expected |
| ---: | ---: | ---: | --- | --- |
| P1 | `0x40829458` | u32 | module-table slot 0 (CA `0x171458`) | `0x00119758` |
| P2 | `0x4082A504` | u16 | module-table base offset (CA `0x172504`) | `0x0000` |
| P3 | `0x407D1C10` | u32 | **mctx0 + 0x4B8** = the band object bound at the `0x0069` post (`mctx0 = P1 + P2 = 0x119758`, phys `0x407D1758`) | **`0x0015CA08`** (band 0) |
| P4 | `0x40816408` | u32 | bandobj + 0x1A00 = published rxctx (CA `0x15E408`) | **`0x00174BF0`** |
| **P5** | **`0x4082CE94`** | u32 | **rxctx + 0x2A4 = the 16-entry field base** (CA `0x174E94`) | **`0x40044000`** |
| P6 | `0x4082CEBC` | u32 | rxctx + 0x2CC = the control-block pointer (CA `0x174EBC`) | `0x40080800` |
| P7 | `0x40438800` | u32 | the control word itself (CA `0x40080800`), **bit 0** | bit 0 = **0** for band 0 |
| P8 | `0x4082CE90` | u32 | rxctx + 0x2A0 (sanity: chain-A base) | `0x40042000` (or the attached value — not used by `0xF4EF4`) |
| P9 | `0x403FA054` | u32 | **negative control**: CA `0x40042054`, first block `+0x54` (the word the last fire called "the field") | a small status word (e.g. `0x…2`); it must **not** be interpreted as the RX-mode field |

If P1/P2 resolution is not stable, read `mctx0` from dmesg (`vap_add post: ctx=0x…`) and use
`mctx0 + 0x4B8` with the same translation (`phys = 0x406B8000 + CA`). If the fire line uses
`vap_add_index = k != 0`, use that module's context: read slot `k` at CA
`0x171458 + 4*k` (host phys `0x40829458 + 4*k`), add the same base, and probe `mctx_k + 0x4B8`
instead of P3. If P5 differs from `0x40044000`, **use the value you read** in S1.2
(`phys = P5 + 0x3B8000 + 0x54 + 0x40*i`); do not reuse the constant.

### S1.2 the field words — band 0 (THE PASS DATUM)

`16 × u32` at `0x403FC054 + 0x40*i`. Copy-paste block:

```sh
for i in $(seq 0 15); do
  o=$(printf '0x%X' $((0x403FC054 + 0x40*i)))
  printf 'band0 i=%2d %s = %s\n' "$i" "$o" "$(bar0read4 $o)"
done
```

Exact addresses (host phys), for the record:

| i | address | i | address |
| ---: | ---: | ---: | ---: |
| 0 | `0x403FC054` | 8 | `0x403FC254` |
| 1 | `0x403FC094` | 9 | `0x403FC294` |
| 2 | `0x403FC0D4` | 10 | `0x403FC2D4` |
| 3 | `0x403FC114` | 11 | `0x403FC314` |
| 4 | `0x403FC154` | 12 | `0x403FC354` |
| 5 | `0x403FC194` | 13 | `0x403FC394` |
| 6 | `0x403FC1D4` | 14 | `0x403FC3D4` |
| 7 | `0x403FC214` | 15 | `0x403FC414` |

**Expected after the key-0x0069 with `band=0`: bit 26 SET in every word**, i.e. each word =
`0x04000000 | (pre-write & 0xF9FFFFFF)` (typically `0x04000000` for unused slots). PASS datum =
**at least one word has bit 26 set and no word has bit 25 with bit 26 clear**; all 16 set is the
clean result (the firmware loop sets all 16).

### S1.3 the cross-check — band 1

```sh
bar0read4 0x4082DCBC      # band-1 rxctx (0x175A18) + 0x2A4  -> expect 0x40064000
bar0read4 0x4082DCE4      # band-1 rxctx + 0x2CC            -> expect 0x400B0800
for i in $(seq 0 15); do
  o=$(printf '0x%X' $((0x4041C054 + 0x40*i)))
  printf 'band1 i=%2d %s = %s\n' "$i" "$o" "$(bar0read4 $o)"
done
```

Band 1 is a **cross-check only** in this fire: after the 2.4 AP start its words should show bit
25 if a 5 GHz channel path ran last, or the previous state if not. The informative case is "band 0
clear, band 1 shows bit 26" — the band/bit mismatch of S2 case B.

### S1.4 counters (baseline for the auth)

```sh
bar0read4 0x4082D8B0      # CA 0x174BF0 + 0xCC0: byte0 producer / byte1 descriptor
```

Record before the auth stimulus; the auth PASS needs the producer to move across it (and the
`g1 id13` / `rx_parse subtype 0x0b` lines to appear).

### S1.5 optional: did the worker run its tail (`CA 0xF4DEC`)?

Read-only sanity that the `0x0069` worker reached the post-write steps (the channel-timing words;
values depend on the op-class, so only "plausible/nonzero" is asserted):

```sh
bar0read4 0x4043880C      # CA 0x4008080C = [rxctx+0x2CC]+0xC
bar0read4 0x4043A2FC      # CA 0x400822FC = [rxctx+0x2D8]+0x2FC
bar0read4 0x4043A838      # CA 0x40082838 = [rxctx+0x2DC]+0x38
bar0read4 0x40438D98      # CA 0x40080D98 = [rxctx+0x2CC]+0x598
```

These move when the channel/op-class configuration is applied; they are not the field.

---

## 3. S2 — the decision tree

| S1 result (band-0 words) | interpretation | action |
| --- | --- | --- |
| **bit 26 SET** (expected) | the vendor path already programmed the RX mode; the previous "clear" datum was the wrong address (`0x403FA054`) | **no fix, no write**. Go to S3 (auth stimulus). If the auth then arrives, the field hypothesis is confirmed and the campaign moves on; if it still drops, the field is **not** the admission gate (REPORT.md §8) |
| **bit 26 CLEAR and band 1 shows bit 26** (or dmesg `bandobject` = 5 GHz) | **case B — band/bit mismatch**: the `0x0069` ran against the bound 5 GHz object. The band-0 table was never written | apply **FIX-B** (§4) and re-probe; then S3 |
| **both bands clear / untouched** | **case C — the worker did not reach `0xF4EF4`** against a usable band context (or the words are masked to the host) | first check S0's `mctx[0x0f]`; if the mode landed, try the **host RMW instrument** (§5) as a one-shot causal test with readback; if the readback does not change, the bits are firmware-write-only in this aperture → apply **FIX-B** (re-post) and re-probe |
| band-0 words read `0x04000002`-like (bit 26/25 clear, low bits only) at **`0x403FA054`** | that is the **first block's** status word — expected, not a failure; it is the negative control | ignore it; use S1.2's addresses |

---

## 4. S2 case B — the fix (ordering / re-post; no new message semantics)

The condition from REPORT.md §3: the message's band byte must name the band the module context is
bound to (`u32[mctx+0x4B8]`) **at post time**. The current plan posts `set_mode` (step 3) before
the channel bring-up (step 7) and the band start (step 13), so the write uses the binding left by
the step-1 create. Two vendor-shaped fixes, in order of preference for the next fire:

**FIX-B1 (recommended, smallest delta): a late re-post of the same frame.**
Post **one extra** `g0 id1 key 0x0069` body `{10,0,0,0}` **after `band_start` succeeds** (and
before the auth stimulus). This is vendor-shaped: the stock sends the message n=7 times across
its boot, the last send after the band is configured. The worker's side effects are the same ones
the step-3 post already performs on an unbound/other-band object; on the up band it additionally
writes the correct table. Implementation = a new fail-closed driver step (e.g. a
`set_mode_event_late=1` knob that re-posts the already-built frame after the `band_start` step);
no wire/body change is needed.

**FIX-B2 (in flight elsewhere): `vap_order_fix=1`.**
The committed vap-order lane moves the whole create group (vap_add → set_mac → set_mode →
state_syn) to **after** `desc_table → dfs_mode → ap_chan`. That makes the step-3 message run after
the band publish/bind, i.e. against band 0 for a 2.4 fire. Use it if that lane's artifact is the
one loaded; verify S0's `bandobject`/`published` lines after the reorder.

Do **not** "fix" this by sending the 5 GHz bit to band 0 (body `{10,0,...}` on the 5 GHz object) —
the band byte and the bound band must agree; a mismatched pair is exactly the current failure.

---

## 5. The one-shot host RMW instrument (case C only; causal test, not the fix)

Only after S1 shows both tables clear and S0 shows the mode landed. Device-IO register write,
same class as the bench-proven chain-A host writes (`0x403FA0EC/F4` in
`../wifi-vapmac-fire`), power-cycle reversible; **page golden / mask 0 before and after, one
attempt, record everything**.

1. Save the 16 band-0 words (S1.2) and the control word `0x40438800`.
2. For each `i`:
   `w = bar0read4 (0x403FC054+0x40*i)`;
   `bar0write4 (0x403FC054+0x40*i) ((w & 0xF9FFFFFF) | 0x04000000)`.
3. Control bit: `c = bar0read4 0x40438800`; `bar0write4 0x40438800 (c & 0xFFFFFFFE)` (band-0
   target bit 0 = 0).
4. Re-read all 17 words. **Readback result is the datum:**
   * bits 26 stick → the field is host-writable and now set → go to S3. If the auth then arrives,
     the field is proven to be the gate; make it permanent with FIX-B1 (message, not the write).
   * bits 26 do not stick (readback unchanged) → the register masks host writes to bits 25/26
     (same class of masking the bench already saw on `0x403FA054`); **stop writing**, record the
     readback, and use FIX-B1.

Do not attempt the 5 GHz table in this fire unless the fire is a 5 GHz one (bit 25, control bit 0
set, `0x4041C054+0x40*i`).

---

## 6. S3 — the auth stimulus and the PASS

With the field confirmed set (S1 or the instrument), run the existing forced-auth stimulus
(`tools/apstart-guard.sh` path: AP-ENABLED, host client forced to the posted BSSID
`02:00:68:69:35:01`, channel 6, `ap_scan=0`; beaconing boot required).

**PASS = all three:**

1. **the field**: band-0 words `0x403FC054+0x40*i` show bit 26 set (S1.2 / after the instrument);
2. **the counters**: `0x4082D8B0` producer byte moves across the auth attempt (and, ideally, the
   descriptor byte follows);
3. **the auth arrives**: a `g1 id13` frame with the client's auth (hdr subtype `0x0b`) or an
   `rx_parse … delivered (cfg80211_rx_mgmt) subtype 0x0b` line.

**Clean negatives are information, not failures to re-roll:** if (1) holds and (2)/(3) do not,
record the boot as "RX-mode field set, admission still closed" — that falsifies the field's role
as the admission gate and redirects to the SMAC-internal residual (REPORT.md §8). If (1) fails,
apply S2/FIX-B and re-fire; do not stack more writes on a boot where the first instrument failed.

---

## 7. Rollback / restore

* Host RMW write (S5): restore the pre-write values captured in step 1 (`bar0write4` the saved
  words) if the fire ends without the instrument being adopted; otherwise a power cycle restores
  the boot state.
* Firmware messages are not persistent; a power cycle restores the boot state.
* Any exception (`mask != 0`), failed gate or wedge: power-cycle (RESET-hold recovery if needed),
  then analyse offline. Never re-send in the same boot.

---

## 8. What this recipe deliberately does NOT do

* It does not write `0x403FA054`/`0x403FA050` — those are the first block's status words; the
  earlier "accept-all" idea is a red herring and the writes were hardware-masked.
* It does not add a new firmware message: the vendor's key-0x0069 body `{10,0,0,0}` is already
  posted (REPORT.md §6 shows it is vendor-consistent).
* It does not relax any AP-start gate; the plan is the current F1-closed line.
* It does not read the RC misc window and never touches CA `0x400392F0`.
