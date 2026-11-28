# REPORT - the unicast admission: two address pairs per chain slot, and the branch that writes the second one

**Lane:** `wifi-macrx-admit`, 2026-11-30 (repo-ledger clock). **HOST-ONLY** static
decode of the pinned vendor firmware; no device contact, no writes, no build.
Every `[V]` row is re-derived by [tools/kat_macrx_admit.py](tools/kat_macrx_admit.py)
(**88/88 PASS**); the instruction dump is [evidence/decode.txt](evidence/decode.txt).

## 1. The question and the bench state

The only unanswered question on the 2.4 GHz path: **what makes the MAC accept the
client's unicast AUTH frame?** The bench state (Lead, `mem-entries.md`):

* the client transmits the auth 3x and reports "authentication timed out" - i.e.
  **no ACK**, so the frame is not even recognised as addressed to us **[V\*]**;
* the box's `rx_parse` sees only subtype `0x04` (the broadcast probes, delivered)
  and never a `0x0b` - no `g1 id13`, no refused lines **[V\***];
* the band0 RX counters `+0xCC0` (producer) and `+0xCC1` (descriptor stage) do not
  move across the auth -> the frame never reaches the firmware **[V\***];
* the 12-byte "admission record" **was present** (`0x02000009`, the AP MAC) on the
  decisive PD5C boot and the auth still vanished **[V\***];
* the PD5C class stamp (vendor class 1 at CA `0xB99CC`) did not help **[V\***];
* the host's chain-A write `0x403FA0EC = 0x00000200`, `0x403FA0F0 = 0x68693501`
  verified on an earlier boot and the auth still failed **[V\***].

The mission asked for a decode of three families: (a) more chain-A fields,
(b) the per-user table `0x00416480 + 0x118*idx`, (c) a firmware RX enable/mode
state. The answer is a variant of (a) that the earlier fires did not separate:
**the chain entry holds two address pairs, and only one of them is ever written
in our flow.**

## 2. What sits in front of the host-delivery path (why the drop cannot be firmware)

The delivery chain is already decoded by the sibling lanes and is re-confirmed
here: the hard MAC writes per-frame RX descriptors into PKTRAM; the firmware's
producer CA `0xB53C4` counts them at `perlink+0xCC0`; the CRX consumer
(`0xBBC9C` -> `0xBA1C8`) turns them into per-frame records and the builder
`0xB9780` applies the class/len/dest gates; only a frame that survives the
host-list enqueue `0x914CC` (CA `0xBA092`) reaches the per-frame loop `0xBA0A0`
that emits `g1 id13` and posts it via `0x102760` to q0.

Every gate in that chain has a **counter or a log id**, and the bench measured
neither for the auth: the producer counter did not move. The drop is therefore
**upstream of the firmware**, i.e. in the hard MAC's receive filtering. That is
the "case-C MAC-level wall", and it is consistent with the missing ACK: a MAC
that does not match the RA does not acknowledge. This lane therefore looks for
the address-match surface, not for another parser gate.

## 3. The decode: two 6-byte addresses per chain slot

Both chain encoders take the same inputs - `r0 = helper = u32[mctx+0x4AC]`,
`r1 = the 6-byte MAC buffer` - and both resolve the same base:

```
idx  = u8[helper+2]                       (0..0xF)
base = u32[ctx+0x2A0]                     ctx = F4F48(u8[helper], u8[helper+1])
slot = base + idx*0x80
```

with `ctx` the band context returned by CA `0xF4F48`, which is exactly
`CA 0x00174BF0` (band0) / `CA 0x00175A18` (band1, stride `0xE28`) **[V]**.

Then:

| encoder | gate | stores |
| --- | --- | --- |
| CA `0xBD038` | helper != 0; `u8[helper+3] != 5`; `u8[helper+2] <= 0xF`; ctx != 0 | **pair A**: `+0xEC = rev16(mac[0..1])`, `+0xF0 = rev16(mac[2..3])<<16 \| mac[4]<<8 \| mac[5]` |
| CA `0xBC830` | `u8[helper+3] != 5`; `u8[helper+2] <= 0xF`; ctx != 0 (no NULL-helper test) | **pair B**: the same two words at `+0xF4` / `+0xF8` |

For the bench MAC `02:00:68:69:35:01` both pairs are `0x00000200` / `0x68693501`
**[V]**. The two words before slot 0 (`+0xE4`/`+0xE8`) are written by the band
start/timer code, not by either encoder, and are not part of the identity **[V]**.

The pair distinction is corroborated by the other callers:

* `0xBD038` (pair A) is called by the **create path** at CA `0x4516A` from
  `u32[mctx+0x190]` (the VAP identity), by the STA-join path at `0x5E1C6`/
  `0x5E244` from the join message's peer MAC, and by set_mac;
* `0xBC830` (pair B) is called only by the **runtime "set MAC" paths** (which
  then set `u8[mctx+0x52E] = 1`, the "peer programmed" flag: CA `0x5E2CA`,
  `0x62F5A`), by **set_mac**, and by the release path (which clears `+0x52E`:
  CA `0x93A6E`).

So pair A is the slot's link/identity copy that many paths maintain, while pair
B is the "peer address this chain serves" register, programmed only by an
explicit MAC set. For an AP VAP the two coincide (both are the AP MAC = the
BSSID that clients address); for a STA VAP they differ (pair A becomes the
joined BSSID, pair B the own MAC) - which is why the type-1 branch tests
`u8[mctx+0x52E]` before programming pair B **[I]**.

## 4. The mechanism: our set_mac never reaches the chain-A branch

The `g0 id1 key 0x0000` set_mac worker CA `0x840B4` has two mutually exclusive
halves **[V]**:

```
0x840DE  ldrb.w r3,[r5,#0x3e9]      ; the mode byte
0x840E2  cmp   r3,#2
0x840E4  bne   #0x8416A             ; mode != 2  ->  CHAIN-A BRANCH (both pairs)
        ; mode == 2 -> the 22-byte record:
0x84164  bl    #0xF4744             ;   the 12-byte address table (a firmware DB)
0x84168  b     #0x84156             ;   RETURN - the chain-A branch is skipped
0x8416A  mov   r1,r4 / mov r0,r6
0x8416E  bl    #0xBD038             ;   pair A
0x84172  cmp   [r5,#4],#2
0x8417C  bl    #0xBC830             ;   pair B for the AP type (unconditional)
0x84186  ldrb.w r3,[r5,#0x52e]      ;   type 1 (STA)...
0x84192  bl    #0xBC830             ;   ... pair B when the peer flag is 0
```

The bench's D1 line forces `u8[mctx+0x3E9] = 2` (a host FW-RAM poke at
`0x407D1B41`) precisely so the record is built. The consequence, which the
earlier lanes did not separate from the record question: **the same mode byte
selects the record branch, so the set_mac that builds the record can never
program the chain entry.** On those boots pair A exists only because the create
path wrote it (CA `0x4516A`) and/or because a host write patched it
(`0x403FA0EC/F0`); **pair B is never written** - its only reachable writers are
the set_mac chain branch (skipped) and two runtime MAC-set paths our flow does
not use. A 0 at `+0xF4` has indeed been read on earlier boots
(`../wifi-beacon-chain` T8 R3: "has read 0 before") **[V\*]**.

The bench's own readout matches this exactly. On the clean PD4 boot of the
PD13R probe the driver printed

```
cfg80211: vap_set_mac post: vap=0x01010f18 fw_mac=02:00:68:69:35:01
          ctx494=0x00000000 gate3e9=0
          smac band0 idx0=0x00000200/0x00000000  band1=0x00000605/0x00000000  (match)
```

i.e. at the driver's fixed `idx0` read **pair A holds the AP MAC and pair B reads
0** (`+0xEC = 0x200`, `+0xF4 = 0`) **[V\***]. So the address entry is
**half-programmed** on a real boot - and this is the hole.

There is a second, sharper reading of the same datum: when the mode byte is 0 the
set_mac *does* enter the chain-A branch, but the branch's slot is chosen by
`band = u8[helper+1]`, `idx = u8[helper+2]` (helper = `u32[mctx+0x4AC]`), and the
bench has already observed that write landing on **band 1** while band 0 stayed
unwritten (`mem-entries.md` 14:15, the `ctx_create_band=1` boot) and that the
2.4 VAP list's entry sits at **4**, not 0 (`mem-entries.md` 23:00) **[V\***].
So pair B may be written at a slot the driver's `idx0` line does not show. Both
readings give the same fix: **complete pair B at the AP's own `(band, idx)`
slot** - and the probe pack reads all 16 slots of both bands and the helper bytes
so the slot is known, not guessed (P2/P4/P5).

That is the whole asymmetry: the beacon and every TX identity are correct (the
VAP identity drives them: the beacon header MAC is built from `u32[mctx+0x190]`
at CA `0xA3A9C`), but the hard MAC's receive-address entry lacks the pair that
tells it "frames addressed to this MAC are mine". Hence: no ACK, no producer
count, no delivery for unicast; broadcast probes unaffected.

## 5. What the vendor stock sets that we do not

Per `../wifi-vendor-order` T1/T5: the stock's VAP add is userspace `vap add`
(cmd `0x0064`, **body[6] = 0**) followed immediately by one `key 0x0000`
set_mac per VAP. Mode byte **0** -> the set_mac takes the **chain-A branch** ->
pair A **and** pair B for every AP VAP **[V]** (T4: `0x8416E` + `0x8417C`).
The stock does **not** build the 12-byte record and does **not** touch the
per-link byte - and it works. Our D1 configuration is the mirror image: it builds
the record and skips the chain entry. **The vendor never needed the record; the
record was a bench artifact of the D1 workaround.** That is the cleanest reading
of the whole case-C story and it is the state the "Vendor-parity" fix restores.

## 6. The demoted candidates (and why)

| candidate | verdict |
| --- | --- |
| **the 12-byte "admission record"** at PKTRAM `0x4023F260` | **demoted [V]**: it is a firmware hash DB (add CA `0xF4744`, lookup/remove CA `0xB2B1A`, 128 slots via `0xB073A`; exactly two literal loads; no RX-path reader). It is a peer/address database, not a hardware filter; the bench agrees (record present, auth absent). |
| **the per-user table** `0x00416480 + 0x118*idx` | **kept as secondary [V]**: 16 device pointers per band, written by CA `0xB524C` from the user-start path (CA `0x5F576`, slot `u8[helper+2]`, object `u32[mctx+0x4A0]`, base `u32[mctx+0x4B0]+0x6B0`). Not proven missing on our boots; probe P7 reads it so the two candidates are separated in one pass. |
| **the class/route (PD5C)** | **downstream [V]**: the class gate CA `0xB9864` is inside the builder, which only runs for frames the hard MAC already accepted. |
| **`+0xE4`/`+0xE8` chain fields** | **refuted as identity [V]**: the band-start/timer code writes them (`0x4B6EE`, `0x4B81C`, `0x4DF0E`, `0x4DFBA`); neither encoder touches them. |
| **a firmware RX enable/mode state** | **not found**: the RX enable at the hard MAC is not a host-message surface we lack; the address entry is the state. |

## 7. The host-phys mapping (settled by the bench's own readout)

The encoders use `u32[ctx+0x2A0]` with `ctx` = `CA 0x00174BF0` (band0) ->
host phys `0x4082CE90`. The static image also contains a second candidate device
base (`0x40083000`, built into `ctx+0x2A0` by the CA `0xD20FC` init), but the
bench resolves it: the PD13R readout observed pair A at host `0x403FA0EC`
(`= 0x403B8000 + (0x40042000 - 0x40000000) + 0xEC`), so the **band0 chain base
is `0x40042000`** and band1 is `0x40062000` **[V\***]. The candidate-B field is
another context's register pointer and is not the address entry.

The probe still reads `u32 phys 0x4082CE90` (P2) and the helper bytes (P5): the
read confirms the base and, more importantly, yields the real `(band, idx)` slot
- the one thing the bench's `idx0`-only line cannot see.

## 8. The fix (in order of preference)

**(a) Host write - pair B, no flash, no patch (preferred).**
Read `u32 phys 0x4082CE90` (the chain base). Translate it to a host phys
(`0x403B8000 + base - 0x40000000`). Find the slot whose `+0xEC/+0xF0` already
hold the AP MAC (`0x00000200` / `0x68693501`); if none does, use the slot at
`idx = u8[helper+2]` (P5). Write `+0xF4 = 0x00000200`, `+0xF8 = 0x68693501`
(two u32) into that slot, read them back, then run the auth stimulus. This
mirrors byte-for-byte what the vendor's set_mac does for an AP (CA `0xBC830`)
and follows the precedent of the proven `0x403FA0EC/F0` host write. Do it after
the AP is up (the release path `0x93A6E` clears pair B) and before the stimulus.

**(b) Vendor parity - no write at all.**
Use `vap_add_body6=0` (mode byte 0) + one `vap_set_mac` (the module's
`vap_set_mac=1` plan step, already built) and **no** role write: the firmware
then writes both pairs itself, exactly as the stock does. This is the
`../wifi-vendor-order` V1 line; the record becomes unnecessary. If (a) PASSes
this is the durable configuration.

**(c) Firmware fallback - 2 bytes.**
CA `0x84168` `f5 e7` (`b #0x84156`) -> `ff e7` (`b #0x8416A`): the record branch
then **falls through into the chain-A branch**, so the single set_mac programs
the record *and* both address pairs. This is exactly **PD16 window 3 alone**
(built and KAT'd by `../wifi-beacon-chain`); PD16 as a whole failed on its other
two windows (the gate nop + the role patch), so this one-window variant is the
only firmware form worth re-testing. It is inert on any boot whose mode byte is
not 2 (the stock/boot path), i.e. boot-safe by construction; if an arm gate is
wanted, the arm cell can steer the branch instead of a bare `b`.

## 9. What would falsify this report

* Probe P4 reads pair B **non-zero and equal to the AP MAC**, and the auth is
  still not ACKed -> the entry is not the gate; the next suspects are the
  per-user pointer (P7) and the `0x00416480` control block (`+0x114/+0x115`).
* The chain-base read (P2) is `0` or not `0x40042000`/`0x40062000` -> the base
  is built at runtime; stop and record the value (the recipe then uses it).
* Pair B written and verified at the AP's own slot, and the producer counter
  still does not move -> the hard MAC match is elsewhere; read the slot back
  (if it reads 0 the register has a different read view - the classgate lesson),
  report the value and do not patch further.
* The auth arrives (g1 id13 / parse line) but the client still times out ->
  the wall moves to the host ack path (a different lane), and this report's
  mechanism is confirmed for RX.

## 10. Limits

* Host-only static decode; the hardware match step is **[I]** - the decode proves
  the registers, the writers and the missing branch, not the silicon comparator.
* The chain-base object ambiguity (section 7) is resolved by the probe, not here.
* The "two pairs = link partner / own address" reading is **[I]**; the AP case
  makes both equal, so the fix does not depend on the distinction.
* No vendor bytes are reproduced; only addresses, mnemonics and derived values.
