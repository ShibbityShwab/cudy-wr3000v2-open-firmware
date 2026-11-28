# REPORT — the 2.4 GHz unicast-auth drop: the MAC-stamped class/route, the RX-path entry, and what the stamp really depends on

**Lane:** `wifi-class-route` (host-only, bounded). **Written:** 2026-11-28 (repo clock).
**HOST-ONLY:** no router contact, no network, no build, no write outside this lane and
`/home/shibbityshwab/classroute/`. No vendor binary/byte is committed: only CAs, host-phys
addresses, mnemonics and derived values.

Inputs (local, read in place — never copied into the repo):

| artifact | value |
| --- | --- |
| vendor firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…c3ef311b`, **CA = file offset + 0x40000** |
| decompiler | Ghidra 12.2 headless dump `/tmp/ghfw/dump.c` (1,820 functions, `-loader-baseAddr 0x40000`); functions the dump misses (the IRQ bodies, the set_mac worker, the record apply) decoded instruction-by-instruction with **rizin** `-m 0x40000`, `asm.bits=16`, re-checked with **capstone** |
| prior lanes | `../wifi-rx-smac-complete`, `../wifi-rx-frame-filter`, `../wifi-vendor-assoc`, `../wifi-rxmode`, `../wifi-macadmit-final`, `../wifi-macrx-admit`, `../wifi-5g-tbtt`, `../wifi-mgmt-carrier`, `../wifi-rx-payload2` |

Address conventions (committed): device-IO **phys = CA + 0x3B8000**; firmware-RAM
**phys = CA + 0x406B8000**; PKTRAM **phys = 0x40000000 + 0x1D8000 + (CA − 0x01000000)**
(equivalently CA + 0x40000000 − 0x00E28000). Grades: **[V]** re-derived here from the pinned
image; **[V\*]** committed bench/lane datum; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (decisive, one paragraph)

**The class/route fields are not an admission gate; they are the MAC's verdict.** The firmware
producer returns early on the SMAC status word and can only *drop* afterwards; the only stage
that can make a frame vanish with **no completion, no ACK and no counter movement** is the
SMAC's **per-address receive admission**, and that check is *unicast-only*: a frame whose RA is
a **broadcast/multicast** address (the client's PROBE) takes the default management
classification — class nibble `1`, route bits `0`, D2 `0x40` — and is stamped/delivered; a frame
whose RA is a **unicast** address (the client's AUTH to the AP BSSID) must resolve `RA`→an
admission entry, and only on a match does the MAC stamp a class/route at all. Our bench has
never seen the auth's class/route (there is no descriptor to stamp), so the drop is **before the
stamp**: the hardware's address admission. Every host-visible structure the earlier lanes set
(chain pairs, record, staging, RX-mode, control bit) is either *not* the admission surface or
*written correctly*; of the four mission candidates, three are now **refuted by instruction-level
evidence** and the fourth (the pair/address state) is **two distinct tables**, one of which was
never read as a set. This report separates the two address surfaces — the earlier lanes'
"chain pairs" are a **chain/identity** block (bench-proven insufficient: PD18 set both pairs and
the auth still vanished), while the per-address receive table the MAC must hash against is a
16-slot, 512-bucket MAC hash table in PKTRAM at host phys **`0x4023F260`**, hash = *(sum of the
6 MAC bytes) & 0x1FF*, entry = `{next, flags, MAC}`, written by the set_mac worker through
`CA 0xF4744` — and hands the Lead a one-boot probe pack that reads that table **as a hash table**
(slot + bucket link + bitmap + flags) at auth time, plus two conditional host-repair writes. If the table reads
perfect at auth time and the auth still has no completion, the admission is inside the SMAC
(no further CPU-writable register exists) and the fix is the *ordering/identity* class, not a
poke — the fire recipe separates the two in a single boot.

---

## 1. THE RX-PATH ENTRY: the SMAC interrupt body and its three drop points [V]

### 1.1 The entry chain (already pinned by the sibling lane, re-verified)

| stage | CA | fact |
| --- | ---: | --- |
| ARM vector | `0x40064` | `sub lr,lr,#4; srsdb; blx 0xC2EFC` |
| dispatcher | `0xC2EFC` | `id = [0x4016010C] & 0x3FF`; `handler = [0x17D398+0x98+4*id]` |
| band-0 wrapper | `0xB54C8` | `r0 = [0x180814+8]` = band object **CA `0x174BF0`** |
| **producer body** | **`0xB53A4`** | the PPDU-completion → g2/id3 message (this is the *only* place the RX entry counter moves) |

The producer's first four instructions (capstone-verified, `0xB53A4`):

```
B53A4  push.w {r0..r8,lr}
B53A8  ldr.w r3,[r0,#0x2a0]      ; r3 = u32[band_object+0x2A0] = SMAC block base (0x40042000 band0)
B53AE  ldr.w r3,[r3,#0xe8]       ; r3 = SMAC status/mask word
B53B2  lsls  r3,r3,#0x1d         ; bit2 -> N
B53B4  bmi   #0xB53FC            ; *** bit2 SET -> RETURN, before any counter ***
B53BE  ldrb.w r3,[r0,#0xcc0]     ; entry counter low byte ...
B53C4  strb.w r3,[r0,#0xcc0]     ; ... +0xCC0++  (the "RX counter" that does not move for the auth)
```

So the **first** place a frame can disappear with no counter is
`u32[0x400420E8]` **bit 2**. Everything after (dequeue `0xB084C`, frame chain `0xB0C88`,
g2/id3 post `0x102760`) is downstream and cannot be reached if bit2 is set.

### 1.2 What `+0xE8` is: the SMAC event **mask**, not a status — decoded from the band start [V]

The band start (key `0x0242`, the transient at CA `0x4DE60–0x4DFBA`) saves and rewrites the
block; the sub-sequence around the two SMAC words is unambiguous (rizin):

```
4DE80  ldr.w r2,[r8,#0x2a0]      ; SMAC base
4DE88  ldr   r1,[r2,#0x50]       ; save +0x50
4DE92  ldr   r1,[r2,#0x54]       ; save +0x54
4DE9C  mov.w r3,#-1
4DEA0  str   r3,[r2,#0x50]       ; +0x50 = 0xFFFFFFFF   (permissive transient)
4DEA6  str   r3,[r2,#0x54]       ; +0x54 = 0xFFFFFFFF
...
4DEF0  bfc   r3,#0x10,#0x10 ; str [r2,#0x60]   ; +0x60 hi half cleared
4DEFC  bfc   r3,#0x00,#0x10 ; str [r2,#0x60]   ; +0x60 lo half cleared
4DF06  mov.w r2,#-1
4DF0A  str   r2,[r3,#0xe4]       ; +0xE4 = 0xFFFFFFFF   (event-clear / W1C)
4DF0E  ldr.w r3,[r8,#0x2a0]
4DF12  ldr.w r2,[r3,#0xe8]       ; save the mask
4DF1A  movs  r2,#0x3b            ; 0b0011_1011
4DF20  str   r2,[r3,#0xe8]       ; *** +0xE8 = 0x3B : mask bits 0,1,3,4,5 ***
```

and the stop path restores both (`0x4DFA6/0x4DFAE` write `-1` to `+0xE4`, `0x4DFB2–0x4DFBA`
restore the saved `+0xE8`). The IRQ bodies' guards are all `if (mask bit set) return;` — body 47
checks bit0 (`0xAEC74: lsls #31; bmi return`), the producer checks bit2, body 51 bit7, body 52
bit8. Therefore **`+0xE8` is a 1 = masked (event disabled) register, `+0xE4` is the W1C clear
register** (the producer's tail writes `4` to `+0xE4`, i.e. clears its own pending bit). At the
working band start the hardware is left with mask `0x3B` — **bit2 clear = RX-complete unmasked**,
which is why the probes are received at all. A band start that did not complete, or a stop
transient captured at the wrong moment, leaves bit2 set and the producer silently returns —
that is the only *whole-band* way to make the counter stand still. **This is a whole-band gate,
not a per-frame discriminator**, so it cannot explain broadcast-yes/unicast-no **within one boot**
— but it must be probed in the same boot (the auth is a single frame; a transient mask would be
the cheapest explanation and is falsifiable in one read).

### 1.3 The class/route parse is downstream and pass/fail only [V]

Rebuilt from the builder decode (`CA 0xB9780`, sibling lanes) and asserted against the raw
offsets: the MAC descriptor bytes are `slotbase+0x1D` (bit6 = forward flag, bit7 = secondary),
`slotbase+0x1F` (hi nibble = **class**), `slotbase+0x2A` u16 (bits 2–3 = **route**, bits 4–6 =
D2); the normalized `rxinfo` is at `slotbase+0xC`. The builder's gates:

| gate | criterion | failure |
| --- | --- | --- |
| Gsel `0xB981A` | forward flag (slotbase+0x1D bit6) clear → use the MAC class; set → re-stamp `u8[state+7]&0xF0` via `0xB2CF4` | log `0xA5D` |
| Gclass `0xB9864` | class ∉ {0,3} | log `0xA6A`, **no counter** |
| Gmgmt#1 `0xB9CFE` | class == 1 (`rxinfo[8]` hi nibble) | log `0x984` |
| SPLIT `0xB9D1E` | route bits != 8 (delivery), ==8 local report | local path: id20/21 or silent `0x6FC` |

Our delivered probe measures **class=1, route word `0x0040`** (route bits 0, D2 0x40) — the
canonical default management stamp. Everything on that path is *pass/fail on a stamp the MAC
already produced*; no firmware branch can admit a frame the MAC did not admit (builder census:
no gate reads the chain pairs, the per-user table, the mode word or `+0xE8`).

---

## 2. THE CANDIDATES — verdicts [V for the code, grade noted]

### (b) The `0xF4EF4` control bit at `0x40080800` / `0x400B0800` — **REFUTED as an RX accept**

`CA 0xF4EF4` is the **only** writer of `**u32[rxctx+0x2CC]` bit0 in the whole image, and its
argument is the **band byte** (asm-proven by the rxmode lane; the Ghidra body at
`/tmp/ghfw/dump.c:107245` shows `param_2==0` → clear bit0, `param_2==1` → set bit0, no other
taker). Its sibling `CA 0xF4DEC` writes `ctrl+0xC` from the **channel number** and `ctrl+0x598`
from a channel-range test — the block is the **channel/RX-timing config block**, and its word0
bit0 is the **band selector** (2.4 = cleared, 5G = set). Consequences:

* `0x40438800 = 0` for band 0 is the **normal** value, not "disabled";
* if 0 meant "RX off", band 0 could never receive — yet band-0 broadcast probes are received and
  delivered on every successful boot; and band 1's `0x40468800 = 1` would mean "RX on" while the
  5G line is the one that never emits;
* the 16-entry RX-mode field it writes in the same call (`rxmode_base+0x54+0x40*i`, bits 25:26 =
  band) was **already measured set** on the corrected addresses (band0 words `0x14000809`,
  bit26 set). The earlier "field CLEAR" datum was a mis-addressed probe.

**Verdict: bit0 = band select, written correctly; not the unicast gate. Do not poke it.**

### (c) The SMAC per-link block's `+0x114/+0x115` — **REFUTED**

The block is the *per-link (per-band) SMAC hand-off block* at CA `0x00416480` (`+0x118` per
band), not a filter. Boot init `CA 0xD3BF2` writes `u16 0x0100` **identically to both entries**
(state byte 0, valid byte 1); its only consumer is a `==1` state check at CA `0x5307E`; **no H2D
message in either dispatch table writes it** (Table A slot census) and **no RX gate reads it**.
It is band-symmetric, hence cannot separate a band-0 broadcast from a band-0 unicast.

### (d) The per-VAP/per-link staged flag — **REFUTED (measured)**

`[perlink+0x6C4] = 0x10` (record size) and `[perlink+0x6C6] = 1` (staged) on the live read
`0x4082D2B4 = 0x00010010`; the VAP-start staging path (`0x464F2–0x4659A`) is exactly what writes
them, and our `0x0065` line runs it (also corroborated: `[perlink+0x6BC]` non-zero on the
beaconing boots). Staged.

### (a) The address state — **NOT a single surface; the pair is the wrong table**

Two different structures were conflated by the earlier lanes:

1. **The "chain" block at CA `0x40042000`** (`u32[bandobj+0x2A0]`, 0x80 stride, pair A
   `+0xEC/+0xF0`, pair B `+0xF4/+0xF8`). Decoded here, the block's own control surface is the
   band start's saved/restored mode words (`+0x50/+0x54`), the per-user 6-bit word at `+0x100`
   written by the user-message path (`CA 0x52298`), and the SMAC event ack/mask pair
   (`+0xE4/+0xE8`) — i.e. the block is a **chain/identity + interrupt** block whose pair words
   are the set_mac **"chain" identity** (the earlier lanes' chain-A/chain-B, and the value the
   beacon/TX paths key on; `hmac_config_beacon_chain_switch` is the vendor-side name). **[I]**
   The label "TX/beacon chain identity" is inference; the *bench fact* is that PD18 wrote both
   pairs with the AP MAC, the readback persisted, the beacon emitted — and the unicast auth
   still produced no completion. So whatever else it is, **this pair is not sufficient for the
   RX unicast admission**, and the RA matcher must be a different table.
2. **The admission table in PKTRAM** — the real per-address receive table. Decoded below.

---

## 3. THE REAL UNICAST ADMISSION SURFACE: a 16-slot MAC hash table in PKTRAM [V]

### 3.1 Layout and writer (all instruction-level, rizin + capstone)

The set_mac worker `CA 0x840B4` (key `0x0000`, Table A slot `0x10C264`): writes the 6-byte MAC
to `[vap+0x190]`; if `u8[vap+0x3E9] == 2` it builds a 0x16-byte stack record
`{MAC[0..5], u16[vap+0x522], 1, band, 0…}` and, **only if `u32[vap+0x4B0] != 0`**, calls
`CA 0xF4744(bandobject, record)` (else logs fw error `0x25E` and skips).
`CA 0xF4744` (rizin, `0xF4744–0xF48A4`):

```
F475A  ldr r0,=0x1ADA40              ; 16-bit slot bitmap
F475C  bl  0xB073A                   ; find first zero bit -> slot (0..15)
F4764  ; record MAC -> r8 (mac[0..1] as rev16) and r7 (mac[5],mac[4],rev16(mac[2..3]))
F4772  ldr r1,=0x01067260            ; *** THE 16 x 12-BYTE ADMISSION POOL (PKTRAM) ***
F4778  mla r3, 12, slot, r1          ; entry = 0x1067260 + 12*slot
F478C  strh r8,[r3,#6]               ; +6..7  = mac[0..1] in SMAC group-reverse encoding
F4790  str  r7,[r3,#8]               ; +8..11 = mac[5] | mac[4]<<8 | rev16(mac[2..3])<<16
F4792  ldrb r0,[r4,#9]               ; band  (record[9] = u8[bandobject+1])
F4798  bfi  r2,r0,1,2  -> entry+4 bits1..2 = band
F479E  ldrb r0,[r4,#8] (=1)
F47A2  bfi  r2,r0,3,1  -> entry+4 bit3 = 1
F47A6  ldrh r5,[r4,#6]               ; u16[vap+0x522]  (the "role")
F47AE  bfi  r2,r5,4,12 -> entry+4 bits4..15 = role & 0xFFF
F47B6  if record[8] != 0 -> skip the role-table fill (0x01064260, 0x50/entry)
F482A  r0 = 0xB0786(record)          ; *** hash = (mac[0]+..+mac[5]) & 0x1FF ***
F484C  ldr r1,=0x01066A60            ; *** 512-bucket hash head array (PKTRAM) ***
       walk bucket[hash] to the last node; then
F4882  entry = admission_base + 12*slot
F488E  *last = entry                 ; link the entry into the bucket chain
F4890  entry->next = 0
F4894  entry+4 |= 1                  ; *** VALID ***
```

Release path `CA 0xB2B80–0xB2BBE`: `slot = (entry - 0x1067260)/12`, then clear slot bit of
`0x1ADA40`. So the table is `{+0 next, +4..5 flags: bit0 VALID, bits1..2 band, bit3 = 1,
bits4..15 role, +6..11 MAC (group-reverse)}` — the PKTRAM mirror of the MAC/peer admission the
MAC hardware searches for a unicast RA.

Host phys (committed conversions): pool **`0x4023F260`** (12 B × 16), hash heads
**`0x4023EA60`** (4 B × 512), slot bitmap **`0x40863A40`** (u16), role table
**`0x4023C260`** (0x50 × role).

For the bench AP MAC `02:00:68:69:35:01`: hash = `0x02+0x00+0x68+0x69+0x35+0x01 = 0x109`;
bucket address = `0x4023EA60 + 0x109*4 = 0x4023EE84`.

### 3.2 Correcting the earlier readbacks

* The recorded "row0 `+4..5` = `0x0200000B` / `0x02000009`" is a **32-bit read starting at +4**:
  the u16 at +4 is `0x000B` / `0x0009` (**VALID=1, band=1 / band=0, bit3=1, role=0**) and the
  `0x0200` half is the encoded `mac[0..1]` at +6..7. The ledger's "role 1 (bit1)/0x0B" reading is
  a misparse: **the role field was 0 on both fires.**
* The role `u16[vap+0x522]` has exactly **one** code writer, `CA 0x44DDA`, inside the create
  worker's `sl==1` branch; that branch is only entered when `[vap+0x3E9] != 2`, while the store
  additionally requires `[vap+0x3E9] == 2` (`0x44DCC–0x44DD2`) — **no architectural path sets a
  non-zero role**, i.e. role 0 is the stock value and cannot be the discriminator. (This closes
  the role question that the ledger's "role 1" reading had opened.)
* Therefore the *flags* of the entry were nominal on PD14/PD18. What was **never** read is the
  one thing the hardware needs for a hash lookup: **is `bucket[0x109]` actually pointing at the
  AP entry, and is the entry `+0` chain correct?** The pool read alone does not prove the link.

### 3.3 The two residual mechanisms, and why the fire separates them

1. **M1 — hash-link/identity mismatch** (host-repairable): the entry is in the pool but not
   reachable from `bucket[hash]`, or the band/valid flags at auth time differ (e.g. the create's
   band binding flips `bandobj+1`), or the hardware hashes a different 6-byte form than the
   firmware record. Reads: pool entry, bucket[0x109], bitmap, `u32[vap+0x4B0]`, `u8[bandobj+1]`.
   Fix if M1: host write the bucket link + entry flags (PKTRAM is directly host-readable/writable
   in the same window class as the proven `0x403FA0EC` write), or re-post set_mac with the band
   binding fixed.
2. **M2 — SMAC comparator**: everything above nominal and still no completion ⇒ the per-address
   admission is hard-MAC state fed by the record, with no CPU-writable register left (the
   sibling census already proved the only writers). Then the remaining host lever is the
   **ordering of the create/set_mac messages relative to the band start** (the vendor's own
   boot does the pair in a different order), which is a driver change, not a poke.

The one-boot probe pack + fire recipe below decide M1 vs M2 and, for M1, repair it in the same
boot.

---

## 4. FALSIFIERS / LIMITS

* The causal link "the admission table is the RX unicast matcher" is **[I, strong]**: it is the
  only per-address MAC table in PKTRAM, it is hash-indexed by the MAC (exactly what an RA
  lookup needs), and the firmware never reads it back (only the writer/release touch it) — i.e.
  it exists for the hardware. It is still not chip documentation.
* The class/route gate decode is **[V]** and matches the delivered-probe measurement; the claim
  "the MAC stamps only on admission" is **[I]** from the same asymmetry (broadcast bypasses the
  RA lookup in every 802.11 MAC of this class).
* `+0xE8` mask polarity (1 = masked) is **[V] from the band start + body guards**; the live value
  `0x3B` at auth time is **[U]**.
* If the corrected `+0xE8` read is 0x3B and `bucket[0x109]` points at the AP entry with VALID=1,
  band=0, and the auth still produces no `+0xCC0` movement, the hardware verdict stands and no
  further host poke is defensible on this axis (same ceiling as the 5G staging line).

## 5. REPRODUCE

```bash
cd <repo-root>
# IRQ entry + producer gate
rizin -q -b 32 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true -m 0x40000 \
  -c 's 0xB53A4; pd 30' /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
# band start transient (0xE8 mask, 0x50/54 accept windows)
rizin ... -c 's 0x4DE60; pd 140'  <FIRMWARE.bin>
# admission table writer + hash
rizin ... -c 's 0xF4744; pd 60'  <FIRMWARE.bin>
rizin ... -c 's 0xB0786; pd 8'   <FIRMWARE.bin>
# control bit single writer
sed -n '107245,107278p' /tmp/ghfw/dump.c
# the create worker's role assignment (dead path)
rizin ... -c 's 0x44C40; pd 110' <FIRMWARE.bin>
```

Local scratch (not committed): `/home/shibbityshwab/classroute/fw/{setmac.asm,bootinit.asm}`,
`/home/shibbityshwab/classroute/notes.md`.
