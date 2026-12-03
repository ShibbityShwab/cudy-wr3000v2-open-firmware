# Track B-1 - the MAC address-filter mechanism and the programmed-state reconciliation

**Agent:** b1-mac-filter (Task B-1, task-3). **Date:** 2026-12-02. **Mode:** HOST-ONLY
static analysis; no device contact, no fire, no build, no git.
**Scope:** the state that gates delivery of a received UNICAST management frame to the
firmware's host-mgmt producer, versus the BROADCAST probe path; the per-chain address
entry pair A (+0xEC/+0xF0) / pair B (+0xF4/+0xF8), the block mode words (+0x50/+0x54),
any other address-filter/enable word in the device block, the firmware writers/encoders
CA 0xBD038 / CA 0xBC830 and their callers, the g0 id1 key 0x0000 set_mac worker
CA 0x840B4, and the reconciliation of all bench readbacks.
**Also answers the Lead's cross-feed addendum:** CA 0xF4EF4 / CA 0xF4DEC, the rxctx
identity, the 16-entry table at u32[rxctx+0x2A4], its default state and host-phys read
addresses, and the 0xB9D1E rxinfo[0x15] route-bit source as far as statically derivable.

**Artifact pins.**
| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`; CA = file offset + 0x40000 |
| firmware decompile | `/home/shibbityshwab/fwruntime/dump.c` (1,820 functions) + per-function Ghidra re-dumps in the evidence table |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` sha256 `de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521`; decompile `/home/shibbityshwab/vendorassoc/ko25-dump.c` |
| our driver source (the deployed module) | `/home/shibbityshwab/stockparity/tree`; artifact `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko` = 521,360 B sha256 `c6536119...0514e243` = the round-245/246/247 module [V*] |
| KAT (this lane) | `b1_mac_filter_kat.py` - **113/113 PASS** |

Grades: **[V]** re-derived this operation from the pinned artifact by the KAT or a named
command; **[V*]** committed lane/bench datum (cited, not re-derived); **[I]** inference;
**[U]** unknown / needs a device read.

---

## 0. THE ANSWER (one paragraph)

The unicast admission state is the MAC hardware's per-chain address entry: the 16-slot block
at `u32[bandctx+0x2A0]` (band0 device `0x40042000` / host phys `0x403FA000`, band1
`0x40062000` / `0x4041A000`), slot = base + idx*0x80, pair A at +0xEC/+0xF0 written by
CA 0xBD038 and pair B at +0xF4/+0xF8 written by CA 0xBC830. **The prior lane's decisive claim -
"pair B is never written in our flow, so a zero pair B is the drop cause" - fails
re-derivation and is hereby retracted for the current default line.** The current default
line is `vap_add_body6=0` (mode byte = 0) with either one key-0x0000 set_mac post
(`set_mac_twice=0`, default) or the first of two (`set_mac_twice=1`, all round-242/245/246
fires); with mode byte 0 the worker CA 0x840B4 takes the chain-A branch (`0x840E4` bne) and
for an AP-type VAP (type byte `u8[mctx+4]==2`) writes pair A **and** pair B
(`0x8416E` / `0x8417C`), at the helper's (band,idx). The bench's own direct `bar0read3` on
the round-86 boot (`build/linux-kbuild/waves/round86-macadmit-probe/probe-190523.txt`) read
**both pairs present** at band0 idx0 = `0x00000200`/`0x68693501`, while the same boot's
driver dmesg printed pair B = 0. That dmesg word is a **tooling bug**: the deployed probe
reads `CA 0x400420EC + 0xF4 = 0x400421E0` instead of the pair-B word0 `CA 0x400420F4` (the
constant `HI5622_VAP_SET_MAC_SMAC_CHAIN_B0` is already the +0xEC word; the struct comment
names `0x400420F4`; the same probe reads pair A correctly at `0x400420EC`) - so this is
**not** a missing +0x3B8000 device->host translation, which the ledger's round-87 diagnosis
claims; the driver's CA translation is correct. **Pair B was present on the decisive boots
and the auth still timed out** (the 2026-11-28 19:45 pair-B test / EV-417, the PD18 fire, and
the round-245 set_mac_twice=1 line): pair B presence is therefore **not exonerating and not
the gate**; its necessity remains **[U]** because no clean boot exists with pair B absent
*and* a valid client stimulus (round-247 used `set_mac_twice=0`, but with the body6=0 default
the single post still takes the chain branch, so pair B was written there too). After
subtraction the surviving explanations are, in order: (i) the received auth's MAC-stamped
class/route fields (raw descriptor `+0x2A` route bits, class nibble) are not what our RX
configuration produces - i.e. the firmware's RX-mode / per-VAP-start state (CA 0xF4EF4,
CA 0x971D8) is not at the stock value on the decisive boots, which is Track A/B-2 territory;
(ii) the band-block mode words +0x50/+0x54 (never read on the decisive boots; our boot values
`0xF3BD027B`/`0x00000002` are not any known vendor literal, but no CPU0 consumer exists, so
any effect would be inside the MAC); (iii) the per-slot RX-mode word at
`0x40044000 + idx*0x40 + 0x54` (band bits 25/26 were measured set once; the same word
carries bit0, bits 8-15 and bit27 written by non-AP-bring-up paths); (iv) the MAC hardware
comparator itself (not resolvable host-side); and **before any of those, [U] the client's
auth may never have reached the box at all** - the round-87 on-air precondition ("capture
`DA=02:00:68:69:35:01 subtype 0x0b` before interpreting box-side silence") was never met, and
no round 242-247 box log contains a received frame with `addr2` = the client's MAC. The staged
fix is therefore **a read-only, fail-closed self-verifying field pack** (no pair write, no
mode-word write) plus the corrected probe constants - detailed in sec. 9.

---

## 1. The established bench facts used (and their limits)

| datum | grade | source |
| --- | --- | --- |
| The AP starts and radiates; the client selects the pinned BSSID `02:00:68:69:35:01`; its unicast auth to that DA is not delivered while probes are | [V*] op brief | `MASS-ULTRAWORK-OPERATION.md` "established failure" |
| The mode-B failure survives: stock-parity AP plan (round 242), the invented 0x02EA filter on/off (round 246), the vendor-parity single set_mac (round 247, a class-A variance), the pd18/pair-B boots | [V*] | `round242-stockparity`..`round247-setmaconce`, `mem-entries.md` 2026-12-02 |
| the round-245 line is `set_mac_twice=1`; round-247 is `set_mac_twice=0`; `vap_add_body6` is not in the line = default 0 | [V] | `round245-pinned/fire.log:3`, `round247-setmaconce/fire.log:3`; `vapstart_frames.c:28` |
| **the round-87 precondition is UNMET**: no lane has captured the client's unicast auth ON AIR; the fire is invalid without an observer frame `DA=02:00:68:69:35:01 SA=<client> subtype 0x0b` | [V*] | `mem-entries.md` 2026-11-30 02:10 item (4) |
| on the decisive Dec-2 boots, no box log contains a received frame with `addr2` = the client MAC `[client-mac-redacted]` (the MAC appears only in the supplicant logs) | [V] re-grep of `round24x/*` | `build/linux-kbuild/waves/round245-pinned` etc. |
| the box's RX is alive in those windows: a neighbour's probe is received and delivered; the producer counter is not frozen | [V*] | `round245-pinned/box-out.log:272` (`rx_delivered=6 tx_posted=12`), round-89/95 ledger |

**Limit.** The delivery story currently rests on "probes delivered"; on rounds 242-247 the
delivered probes cannot be tied to the client SA. The strongest direct datum for the MAC
receiving *the client's* frames is the 2026-11-29 campaign (the host's probes delivered at
-32..-39 dBm). That is why sec. 9 keeps the on-air observer as a hard gate.

---

## 2. The address-filter surface, re-derived

### 2.1 Layout and encoders [V]

```
helper = u32[mctx+0x4AC]            ; helper[0] must be 0; helper[1] = band (0/1); helper[2] = idx (0..15); helper[3] != 5
bandctx = 0xF4F48(helper[0], helper[1]) = 0x174BF0 + 0xE28*band
base    = u32[bandctx+0x2A0]        ; band0 0x40042000, band1 0x40062000
slot    = base + idx*0x80
pair A  = slot+0xEC (word0), slot+0xF0 (word1)   ; CA 0xBD038, stores 0xBD0AC / 0xBD0B0
pair B  = slot+0xF4 (word0), slot+0xF8 (word1)   ; CA 0xBC830, stores 0xBC8A2 / 0xBC8A6
```

Encoding of the 6-byte MAC (re-derived from the instruction windows): word0 =
rev16(u16(mac[0..1])), word1 = rev16(u16(mac[2..3])) << 16 | mac[4] << 8 | mac[5];
for `02:00:68:69:35:01`: `0x00000200` / `0x68693501` [V]. The pair-A encoder has a
NULL-helper test (`0xBD03E cbnz`); the pair-B encoder does not. Both test
`u8[helper+3] != 5`, `u8[helper+2] <= 0xF`, and a non-zero band context.

### 2.2 Writers and callers [V] (capstone `bl` scan; the same sets re-derived by `rizin axtj`)

| callee | call sites (byte-identical from both tools) | containing path |
| --- | --- | --- |
| CA 0xBD038 (pair A) | 0x44988, **0x4516A**, 0x5E1C6, 0x5E244, 0x6483C, **0x8416E** | create worker (from u32[mctx+0x190], i.e. the VAP identity buffer = band-object factory MAC before set_mac), STA join, set_mac chain branch |
| CA 0xBC830 (pair B) | **0x5E2CA** (user key 0x10), **0x62F5A** (user key 0x0F connect), **0x8417C** + **0x84192** (set_mac), **0x93A6E** (release: writes the same MAC, not zero) | set_mac + station-family runtime paths only |
| CA 0xF4744 (12-byte record add) | 0x84164 (set_mac record branch), 0x989F4 | record DB |

There is **no** 0xBC830 call in the create worker range 0x449E4..0x45300, so pair B is never
written at create time [V].

### 2.3 Does the CPU0 firmware ever read the pairs? [V, method-limited]

The block census (every `ldr.w rX,[rY,#0x2A0]` site, 100-instruction window, one-register
`mov` aliases; 148 base-load sites in this KAT's run vs the sibling lane's 133-site count
with a tighter window) finds:

* pair A/B words: exactly one store site each (the four stores above) and **zero load
  through the chain base at +0xEC/+0xF0/+0xF4/+0xF8**;
* no writer at +0x40/+0x44 (the "TX descriptor pointer" hypothesis has no programming site);
* other block words written: +0x50 (band start save/-1 at 0x4DEA0, restore 0x4DF68, user
  connect OR at 0x62FD4/0x62FE0/0x631A4/0x63202, an internal worker's two fixed literals at
  0xAE942/0xAE99E), +0x54 (band start -1 0x4DEA6 / restore 0x4DF72 / key-0x017D bit0
  0x43ACA), +0xC0 bit0 (0x43ABC), +0xE4/+0xE8 (band start/stop snapshots: 0x4B6EE/0x4B6FA,
  0x4B814/0x4B824, 0x4DF0E/0x4DF20, 0x4DFAE/0x4DFBA), +0x60 (17 stores, band start/timer),
  +0x8EC/0x8F0/0x8FC, +0x91C (a single 32-bit bitfield register programmed field-by-field,
  ending at `0x3000012C` - not a 16-entry array; the macadmit-final "74-store array" label is
  wrong).

**Caveat:** the census is a window heuristic; a reader that computes the pair address with
an explicit `add` or passes it through a helper would be missed. The SMAC core's own
firmware (the second ARM image in the blob) was decoded by `../wifi-smac-rev` with the same
negative (no byte-swaps, no address-block constants, no comparator), and TrackC-1
(`next/trackC/C1-writer.md`) confirms the SMAC RX ISR never reads the frame address; the
SMAC ACK/response builder is a different gate (below). **Conclusion [I, strong]: the pairs
are consumed by the MAC hardware address filter, not by CPU0 firmware.**

### 2.4 The ACK side (cross-feed from TrackC-1, not re-derived here) [V*]

`next/trackC/C1-writer.md`: the SMAC response/ACK builder FUN_00004DA0 is gated by
`u8[per-link+0x115]==1` (boot value 1, no writer of 0 found in either image) and
`u32[per-link+0x40]!=0` (never written). Consequence for this track: **the client's
"authentication timed out" datum cannot distinguish "the MAC did not admit the frame" from
"the MAC admitted it but the ACK builder is gated".** The prior reasoning "no ACK => no
address match" is therefore unsupported; the direct readbacks (pair presence, producer
counters, host delivery counters) remain the only valid discriminators.

---

## 3. THE RECONCILIATION (the critical section)

### 3.1 What the bench actually read

| read | boot / file | value | grade |
| --- | --- | --- | --- |
| direct `bar0read3` pair A word0/1 at 0x403FA0EC/F0 | round-86 boot, `probe-190523.txt` "P1-P8" | `0x00000200` / `0x68693501` | [V*] |
| direct `bar0read3` pair B word0/1 at 0x403FA0F4/F8 | same file, same pack | `0x00000200` / `0x68693501` | [V*] |
| direct band1 pair A word0 at 0x4041A0EC | same pack | `0x00000605` = the band-object factory MAC `06:05:04:03:02:01` encoding (written by the create path at band1 idx0, not our AP MAC) | [V*] + [I] attribution |
| block mode words | `baseline-p0-p20-190922.txt` | 0x403FA050 = `0xF3BD027B`, 0x403FA054 = `0x00000002` | [V*] |
| the driver's own dmesg "smac band0 idx0=0x00000200/0x00000000 band1=0x00000605/0x00000000" | same boot, `vapid-191133.txt` | pair B field = 0 | [V*] |
| 2026-11-28 19:45 pair-B test (EV-417): both pairs present + firmware-parity boot + beacon + record, client's auth still timed out | ledger 2026-11-28 19:45 | pair B present, auth dropped | [V*] |
| PD18 fire: firmware wrote both pairs (band0 +0xEC/F0 **and** +0xF4/F8), record + beacon on air; host auth timed out | ledger 2026-11-28 11:45 | same | [V*] |
| the client's auth was never captured on air on any of these boots | ledger round-87 precondition | - | [V*] |

### 3.2 The deployed pair-B dmesg probe is mis-addressed [V]

Deployed source (`/home/shibbityshwab/stockparity/tree`):

```
hi5622_vap_set_mac.h:124  #define HI5622_VAP_SET_MAC_SMAC_CHAIN_B0   0x400420ECu  /* band0: +0xEC/+0xF4 */
hi5622_vap_set_mac.h:127  #define HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF 0x00F4u
hi5622_scan.c:2194-2195   p->smac_b0_f4 = hi5622_reg_read_ca(ctx, HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 + HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF);
```

The constant is already the +0xEC word, so adding +0xF4 addresses `0x400421E0` - not the
pair-B word0 `0x400420F4` that the struct comment on the same field names
("`smac_b0_f4; /* CA 0x400420F4 */`"). Band1 does the same: `0x400620EC+0xF4 = 0x400621E0`.
Pair A is read correctly at `0x400420EC`, which is why the line prints `0x00000200`.

**This corrects the ledger's round-87 diagnosis.** The CA->BAR0 translation is not missing:
`hi5622_ca_to_bar0()` walks the six inbound regions (`transport.c:45-60`; region 3 = BAR0
offset `0x3B8000` targeting CA `0x40000000`, region 2 = `0x1D8000` targeting `0x01000000`),
so device CA `0x400420EC` -> host phys `0x403FA0EC` and PKTRAM CA `0x01010F18` -> host phys
`0x401E8F18` are both correct. The pair-B field is wrong only because of the `+0xF4` applied
to a constant that already contains `+0xEC` (a +0xEC arithmetic slip). The
`fw_mac=06:05:04:03:02:01` in the same line is the band object's factory MAC
(`u32[mctx+0x190]` before the set_mac worker updated it; PKTRAM is write-back cached, so a
same-instant read can also be stale - see `../wifi-vapmac-fire/REPORT.md` sec. 9.1); the
`band1=0x00000605` is the *correct* read of band1 pair A, i.e. the boot-C2/create
factory-MAC encoding, not an error.

### 3.3 Which writer writes pair B, and when [V] + [V*]

| configuration (deployed driver) | mode byte u8[mctx+0x3E9] at the key-0x0000 worker | set_mac branch | pair A | pair B |
| --- | --- | --- | --- | --- |
| `vap_add_body6=0` (default) + `set_mac_twice=0` (default) + one key-0x0000 post | 0 (create continuation writes body[6]; the initial value is 0 too) | chain-A (`0x840E4 bne` taken) | written (0x8416E) | **written for type 2 (AP)** at 0x8417C; for type 1 when `u8[mctx+0x52E]==0` at 0x84192 |
| `vap_add_body6=0` + `set_mac_twice=1` (rounds 242/245/246) | 0 for the FIRST post; the driver then writes 2 and re-posts | 1st post = chain-A (both pairs); 2nd post = record branch, chain skipped at 0x84168 | written at the first post | **written at the first post** |
| `vap_add_body6=2` (non-default) | 2 | record branch only | not by set_mac (pair A only via create at that point) | **not written** - the only configuration where the old "half-programmed entry" story holds |
| release path CA 0x93A6E | - | - | - | writes the *same* MAC again from u32[mctx+0x190] (0x93A66-0x93A6E), clears u8[mctx+0x52E]; it does not zero pair B |

The driver **refuses** `set_mac_twice=1` unless `u8[mctx+0x3E9]==0` before the first frame
("expected 0 = the chain-A/beacon configuration") - so the set_mac_twice=1 line guarantees the
first post takes the chain branch [V, `hi5622_scan.c:2451`]. The round-86 dmesg shows the two
posts and the `gate3e9` values; the boot's direct read shows both pairs at band0 idx0 [V*].
Therefore:

* **on every recent decisive fire (rounds 242/245/246/247) the firmware wrote both pairs at
  the AP's chain slot**; the ackpath lane's 2026-11-28 "pair B never written" was true only
  for the body6=2 configuration that existed *before* `vap_add_body6=0` became the default;
* the macrx-admit lane's 2026-11-30 resurrection of that theory rests on the mis-addressed
  dmesg probe (sec. 3.2) and is **refuted**;
* the AP's `(band, idx)` is not directly measured (helper bytes never read live, [U]); the
  direct read (band0 idx0 pair values = our MAC encoding) is consistent with helper band 0 /
  idx 0, and inconsistent with a band-1 target (band1 pair A still holds the create-path
  factory MAC, which a set_mac chain write would have overwritten).

### 3.4 Pair B present: necessary? sufficient? [V*] / [U]

* **Sufficient: NO.** EV-417 (both pairs present, auth still timed out), PD18 (both pairs,
  auth timed out), round 245 (set_mac_twice=1, pair B written; 4 auth timeouts). The "pair B
  missing is the drop cause" theory is falsified.
* **Necessary: [U].** No clean boot combines pair B absent (body6=2) with a valid on-air
  client stimulus; the body6=2 boot also kills the beacon (the record/beacon trade-off), so
  the client could not have found the AP. A future discriminating test must program the pair
  entries directly in a beaconing body6=0 boot - but since they are *already written* in
  that boot, no such test exists without a new artificial removal (not recommended).

---

## 4. The state of every filter/address slot (one table)

| surface | device / host phys (band0) | writer | bench value | verdict |
| --- | --- | --- | --- | --- |
| chain pair A word0/1 | CA 0x400420EC/F0 -> phys 0x403FA0EC/F0 | CA 0xBD038 (create/STA-join/set_mac) | 0x00000200 / 0x68693501 (present) | correct [V*]; not the gate by itself |
| chain pair B word0/1 | CA 0x400420F4/F8 -> phys 0x403FA0F4/F8 | CA 0xBC830 (set_mac chain branch; station paths; release) | 0x00000200 / 0x68693501 (present, round-86 read) | **present; not the gate** (EV-417/PD18/round245) |
| block mode word +0x50 | CA 0x40042050 -> 0x403FA050 | band start save/-1 0x4DEA0; restore 0x4DF68; user connect OR 0x62FD4/0x62FE0/0x631A4/0x63202; internal worker fixed literals 0xAE942/0xAE99E | 0xF3BD027B on the round-86 boot; all-ones write reads back 0xF3FF03FF; the D2 fire wrote 0xF3FF03FF | **survives as candidate** [U]; never read on a stock boot; no CPU0 reader; hardware-masked bits [V*] |
| block mode word +0x54 | CA 0x40042054 -> 0x403FA054 | band start 0x4DEA6; restore 0x4DF72; key-0x017D bit0 0x43ACA | 0x00000002 (round-86 boot); all-ones write reads 0x000001FF | candidate [U]; bit0 = proxysta switch (the stock AP bring-up never sends 0x017D: census T3) |
| block word +0xC0 | CA 0x400420C0 -> 0x403FA0C0 | key-0x017D bit0 0x43ABC | not read | not a pre-auth lever (0x017D absent from the stock AP-start census) |
| +0xE4/+0xE8 | 0x403FA0E4/E8 | band start/stop snapshot words (0x4B6EE/0x4DF0E/0x4DF20/0x4DFAE...) | 0x00000008 / 0xC6000002 on round-86 | start/stop/timer words, not identity [V] |
| +0x8EC/+0x8F0/+0x8FC | 0x403FA8EC/8F0/8FC | band start/timer | not read | not identity |
| +0x91C bitfield | CA 0x4004291C -> 0x403FA91C | one internal worker (0x5C062..0x5C13C) field-by-field | ends at 0x3000012C (derived) | a config register, not an address table; the macadmit-final "array" label is wrong [V] |
| per-slot RX-mode word | CA 0x40044054 + 0x40*i -> 0x403FC054 + 0x40*i (band1 0x4041C054) | CA 0xF4EF4 (bits 25/26 from the band byte; from 0x0069/0x83A66 or the channel path 0x5FB5E); bit0 by user key 0x12 handler 0x5DEFE and an internal all-16 loop; bits 8-15 by the 0x6A3xx region; bit27 by key 0x13D1 handler 0x81A88 | 0x14000809 measured on the 2026-11-28 15:45 boot (bit26 set) | band bits correct on that boot [V*]; other fields are non-AP-start messages; no proof of admission role |
| control word | CA 0x40080800 -> phys 0x40438800 (band1 0x400B0800 -> 0x40468800) | CA 0xF4EF4 bit0 (band select) | 0x0 on the 15:45 boot | band select, not an RX enable [V*]/[I] |
| "mgmt RX filter" g0-id1 key 0x02EA | - | **no handler exists**: neither firmware dispatch table (198 g0-id1 keys + 24 user-family keys) contains key 0x02EA [V] | driver posted it on rounds 245/246 | **structurally a no-op**; round-246 on/off identical has a mechanical explanation, not just a bench one |
| admission record (PKTRAM 0x4023F260) | - | CA 0xF4744 (set_mac record branch) | row 0x02000009 / MAC present | peer DB, not an RX filter (prior lanes [V*]) |
| per-user table 0x00416480 + 0x118*idx (SMAC DTCM) | - | CA 0xB524C (VAP start 0x5F450) | not read | not a CPU0 filter; b2 owns |
| SMAC per-link ACK gate +0x115 / +0x40 | SMAC DTCM (0x401C0000+local) | CPU0 boot/staging + submit success (TrackC-1 says no 0-writer) | +0x115=1, +0x40=0 on the 2026-11-28 probe | cross-feed [V*]; explains "no ACK" independently of admission |

**Other block words:** the census lists no other writer at a pair-identity offset; the
+0x260/+0x2A0 writes (0x4B6C0 / 0xBE552) are object-pointer fields, not filters.

---

## 5. Surviving mechanism candidates, ranked

1. **[I, high] The MAC's RX classification is not the stock's: the per-slot RX-mode word /
   per-VAP-start state that drives the class/route stamp.** The RX builder admits nothing; it
   only branches on MAC-stamped fields (class nibble `rxinfo[8]` high nibble, route bits
   `rxinfo[0x15]&0xC`, D2 `rxinfo[0x15]&0x70`). The only host messages that configure the
   MAC's RX mode are key 0x0069 (CA 0x839B4 -> CA 0xF4EF4) and key 0x0073 state 4
   (-> CA 0x971D8); if either went to the WRONG BAND's table/rxctx (the `ctx_create_band` /
   band-binding question) the AP's slot keeps a non-vendor RX mode and the unicast
   classification can differ from the stock's. A read-only probe of the band-0/1 field words
   + control words on a decisive boot decides this without a write. (b2 owns the
   classification decode; this lane only supplies the register surface.)
2. **[I, medium] The band-block mode words +0x50/+0x54.** They are hardware-facing registers
   with no CPU0 consumer; our boot value is not any known vendor literal (0xF3B5037B /
   0xF3BF037B are the only literals in the image, written by an internal worker, and the
   stock AP-start census (26 keys) contains neither the coex key 0x0104 nor the proxysta key
   0x017D). The D2 fire wrote 0xF3FF03FF/0x1FF - *not* a vendor value - and its result is
   confounded (client TX unverified). This remains open [U]: it needs a read-only comparison
   against a stock boot, or a write of the *vendor literal* with save/restore (only after a
   read proves a difference).
3. **[I, low-medium] The per-slot RX-mode word's other fields** (bit0/bits8-15/bit27) at the
   AP's slot: they are written by non-AP-bring-up messages (user key 0x12, key 0x13D1
   Multi-AP cert switch, the 0x6A3xx region). The stock's captured AP start does not contain
   them, so they are unlikely to be the missing pre-auth state.
4. **[U] The MAC hardware comparator itself**, including the correct interpretation of pair A
   vs pair B (own address vs BSSID/peer), endianness and any hidden per-entry valid bit. Not
   resolvable host-side: there is no CPU0/SMAC address consumer to inspect.
5. **[U, must be closed first] The client's unicast auth may never have reached the box** on
   the decisive boots (round-87 precondition unmet; no `addr2` = client MAC in any
   round-242..247 box log). Until an on-air observer captures the auth to
   `02:00:68:69:35:01`, no box-side silence may be attributed to the MAC.

---

## 6. What CANNOT be determined host-side

* whether pair B is *necessary* (no clean absent + stimulus boot; and body6=2 removes the
  beacon, so the client cannot find the AP);
* the actual run-time helper bytes `u32[mctx+0x4AC]` -> (band, idx) (never read live);
* the MAC comparator's semantics and hidden valid bits (no firmware consumer; hardware-only);
* the stock/working value of the block mode words +0x50/+0x54 (never read on a stock boot;
  the two in-image literals are from a non-AP-bring-up worker);
* whether the client's auth ever reached the antenna on the decisive boots;
* the meaning of the per-slot RX-mode word's fields other than the band bits 25/26;
* why the vendor driver works: this lane found no host-message difference on the *address*
  axis; the difference, if any, is on the RX-classification axis (Track A/B-2).

---

## 7. Is there any host-written MAC register left that could gate unicast admit?

Direct host writes to the chain block are **not our interface**: the block is programmed by
firmware workers from H2D messages. Enumerating every pre-auth host message that reaches the
block (dispatch tables A/B; [V]):

| message | block/table effect | happens pre-auth in the stock? |
| --- | --- | --- |
| g0 id1 key 0x0000 set_mac | pair A + pair B (mode byte != 2) | yes (4x in the stock capture; after vap_add) |
| g0 id1 key 0x0069 set_mode | CA 0xF4EF4: control bit0 + 16 field words bits 25/26 | yes (9x in the stock capture) |
| g0 id1 key 0x0073 state-syn | state 4: CA 0x971D8 per-VAP start (no direct block write decoded) | yes (11x) |
| g0 id1 key 0x017D proxysta | +0x54 bit0, +0xC0 bit0 | **no** (absent from the 26-key stock AP-start capture) |
| g0 id1 key 0x0104 2040-coext | +0x50 fixed literals | **no** (absent from the capture) |
| g0 id1 key 0x13D1 multi-AP cert | per-slot +0x54 bit27 | **no** (absent) |
| user key 0x12 / 0x0F / 0x10 | per-slot bit0 for all 16 / pair B / +0x50 OR bits | station-family, post-assoc (cannot be pre-auth) |
| g0 id1 key 0x02EA ("mgmt filter") | **no handler** | our invented message; a no-op |

**Answer:** no additional pre-auth host-written accept/filter register exists beyond the
pair entries (already correct) and what 0x0069/0x0073 configure (the RX-mode field and the
per-VAP start). The remaining levers on this axis are Track A's message diff and Track B-2's
classification decode - not more pair writes.

---

## 8. The Lead's addendum: CA 0xF4EF4 / CA 0xF4DEC, the rxctx, the 16-entry table, and 0xB9D1E

### 8.1 CA 0xF4EF4 (the per-slot RX-mode program) [V]

```
FUN_000f4ef4(rxctx, band):
  band==0: u32[rxctx+0x2CC] bit0 := 0
           for i in 0..15: w = u32[ u32[rxctx+0x2A4] + i*0x40 + 0x54 ];
                           u32[...] = (w & 0xF9FFFFFF) | 0x04000000      ; bits25:26 = 0b10 (bit26)
  band==1: u32[rxctx+0x2CC] bit0 := 1
           for i in 0..15: w = ...; u32[...] = (w & 0xF9FFFFFF) | 0x02000000 ; bits25:26 = 0b01 (bit25)
  other band: no write at all
```
Call sites (re-derived, whole-image `bl` scan): **0x83A66** (the g0-id1 key-0x0069 worker
CA 0x839B4 tail) and **0x5FB5E** (the channel/RF path CA 0x5FB18). Both pass
`r0 = u32[bandobj+0x1A00]` (the rxctx) and `r1 = the band byte` (body[1] / plan[1]).

### 8.2 The rxctx identity and the per-band device-base chain [V]

* `bandobj = u32[mctx+0x4B8]` (band0 object CA 0x0015CA08 on the bench; published per-link
  CA 0x00174BF0);
* `rxctx = u32[bandobj+0x1A00] = 0x00174BF0 (band0) / 0x00175A18 (band1, +0xE28)`; the
  accessor CA 0xF4F48 returns `0x174BF0 + 0xE28*band` (literal at CA 0xF4F60);
* the boot SMAC init CA 0xD1B68 stores the per-band device-base chain at `bandobj+0x2A0`:
  band0 `0x40042000` (chain/address block), `+0x2A4 = 0x40044000` (the 16-entry RX-mode
  table), `+0x2A8 = 0x40046000`, ...; band1 the same +0x20000; the control blocks at
  `bandobj+0x2CC`: band0 `0x40080800`, band1 `0x400B0800`;
* hence `u32[perlink+0x2A0]` is a firmware-RAM word at phys `0x4082CE90`; the RX-mode table
  pointer word `u32[perlink+0x2A4]` is at phys `0x4082CE94`.

### 8.3 The 16-entry table - what it is, defaults, host-phys read addresses [V]/[I]

It is the MAC's **per-slot RX-mode word** table (16 user slots, stride 0x40, field at +0x54).
Bits 25:26 = band select (written only by CA 0xF4EF4). The same word carries other fields
written by other paths: bit0 (user-family key 0x12 handler CA 0x5DE7C, all 16 entries; plus
an internal all-16 loop at 0x490A0), bits 8-15 (an internal per-user path in the 0x6A3xx
region, value 8/9 for entry 0), bit27 (g0-id1 key 0x13D1 = Multi-AP cert switch, handler
CA 0x81A88/0x81AC8, `(body[0]&1)<<27` for entry `body[1]` of band `body[2]`). **None of those
non-band fields is in the stock's captured AP-start key set**; the band bits are the ones our
0x0069 path writes.

Read-only bench addresses (host phys, one coherent AP boot; no writes):

| what | band 0 | band 1 |
| --- | --- | --- |
| field word i (i=0..15) | `0x403FC054 + 0x40*i` (ends 0x403FC414) | `0x4041C054 + 0x40*i` |
| control word (bit0 = band select) | `0x40438800` | `0x40468800` |
| table pointer word | `0x4082CE94` (expect 0x40044000) | `0x4082DCBC` (0x175A18+0x2A4 -> 0x406B8000+0x175CBC) |
| chain block base word | `0x4082CE90` (expect 0x40042000) | `0x4082DCB8` |

**Default value if CA 0xF4EF4 never runs:** the field keeps whatever the boot/other writers
left; the two band-select bits would stay 0 (= no band selected) - a plausible
mis-classification state. On the 2026-11-28 15:45 probe the band-0 field read `0x14000809`
(bit 26 set), i.e. 0xF4EF4 **had** run on that boot; the decisive round-242..247 boots were
never read back, so their table state is [U]. The band-binding condition (rxctx =
u32[bandobj+0x1A00] selected by the message's band byte vs the module binding
`ctx_create_band`) is the discriminator: if the 0x0069 wrote band1's table with band0's bit,
band0 is never configured.

CA 0xF4DEC (the channel-timing program) stores, re-derived: `[u32[rxctx+0x2CC]+0xC]`
(0xF4E08), `[u32[rxctx+0x2D8]+0x2FC]` (0xF4E46), `[u32[rxctx+0x2DC]+0x38]` (0xF4E5A),
`[u32[rxctx+0x2CC]+0x598]` bit0 for band1 (0xF4E74); it is a timing/RF program, not an RX
enable - it does not touch the chain pairs or the 16-entry table.

### 8.4 0xB9D1E and the rxinfo[0x15] route bits [V mechanism] / [I source]

* `0xB9D16 ldrh.w r3,[r5,#0x15]; 0xB9D1A and r3,r3,#0xC; 0xB9D1E cmp r3,#8;
  0xB9D20 bne.w 0xB9EAA` - the split: route bits 2:3 == 8 -> the firmware-local
  management-report route (g1 id 0x14/0x15); otherwise the host route (g1 id13).
* `rxinfo[0x15]` is the **normalized copy** of the raw RX descriptor u16 at
  `slotbase+0x2A`: the early route normalization at `0xB9A04 ldrh ip,[r0,#-0x12]`
  (r0 = slotbase+0x3C) / `0xB9A26 strh.w ip,[sp,#0x45]` performs the same
  `and #0xC; cmp #8` split (`0xB9A24-0xB9A2A`) before the builder proper.
* No CPU0 writer of the raw descriptor `+0x2A` word exists in the RX builder; the field is
  **MAC-stamped** (the hard MAC/CRX writes the RX slot; the firmware only copies and consumes
  it). The host-reachable controls over what the MAC stamps are the per-slot RX-mode word and
  the per-VAP start state - sec. 8.1-8.3. This is therefore a Track B-2 decode, not a
  filter-register write.

---

## 9. The staged host fix (read-only, fail-closed) and why NOT to write pair B

**Do not write pair B or the pairs.** They are already written by the firmware on every
default boot (sec. 3.3); the PD18/EV-417/round-245 data show presence does not fix the auth;
and writing them would only re-test a hypothesis that is already falsified. The correct next
step is to make the state **visible** and the boot **self-verifying**, then re-run the
observer-gated auth test.

### 9.1 Driver change (the deployed tree; fail-closed params)

1. **Correct the probe constants (mandatory, no behaviour change):**
   `HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF` is applied to a constant that already contains
   `+0xEC`. Define `..._SMAC_PAIRB_B0 0x400420F4u` / `..._SMAC_PAIRB_B1 0x400620F4u` and read
   those (the struct comment already names 0x400420F4). This removes the last misleading
   evidence line in the campaign.
2. **`mac_filter_probe=1` (read-only; default 0 = no behaviour change):** after the
   key-0x0000 set_mac step completes (i.e. after the index-0 chain write), read and log:
   * `u32[mctx+0x4AC]` at phys `0x407D1C04` (expect a firmware-RAM CA) and then the helper
     bytes `helper[0..3]` (expect 0 / band / idx / != 5) translated with
     `phys = 0x406B8000 + helper`;
   * all 16 slots of band0 and band1: `0x403FA000+0x80*i+0xEC/F0/F4/F8` and
     `0x4041A000+0x80*i+0xEC/F0/F4/F8`; log the slot/list whose +0xEC/F0 encode the netdev
     MAC (`0x00000200/0x68693501` for the bench MAC) and whose +0xF4/F8 match;
   * the block mode words `0x403FA050/54` and `0x4041A050/54`;
   * the RX-mode field: `0x403FC054+0x40*i` (16) and `0x4041C054+0x40*i`, and the control
     words `0x40438800` / `0x40468800`;
   * the rxctx words `0x4082CE90/94` (band0) and `0x4082DCB8/BC` (band1).
   **Fail-closed:** if no slot's +0xEC/F0 encodes the netdev MAC, `start_ap` refuses (`-EIO`)
   *before* any AP frame - a future fire cannot silently test an unprogrammed AP. If a slot
   matches at a different `(band,idx)` than helper[1]/[2] says, log it and refuse: that is
   the (band,idx) [U] being closed.
3. **`rxmode_probe=1` (read-only; optional, same pack):** log the 16 band-0/1 field words
   *before* the 0x0069 post and *after* the 0x0124/0x0069/0x0073 chain, so the band-binding
   question (sec. 8.3) is answered in the same boot. No write.
4. **`mode_words_probe=1` (read-only):** log the four mode words pre/post; do **not** write
   them (the earlier D2 write used a non-vendor value; if a write is ever attempted it must
   be the in-image literal 0xF3B5037B or 0xF3BF037B with a save/restore, and only after a
   read shows a difference from the stock).

### 9.2 Fire recipe (one attended boot; observer-gated; read-only)

Preconditions, all mandatory:
1. **On-air observer on ch6** (the staged `tools/auth-sniff.py` or `client-test.sh`): the
   boot is **invalid** unless the observer captures a frame
   `DA=02:00:68:69:35:01, subtype 0x0b (AUTH), SA=<client MAC>` and the box's parse/counter
   shows it (producer `0x4082D8B0` moves). This closes the round-87 [U].
2. a beaconing boot (the client can scan the BSSID) - the start burst is acceptable.
3. `mac_filter_probe=1 rxmode_probe=1 mode_words_probe=1`; `set_mac_twice=1` (the current
   line); `vap_add_body6=0`; `pairb=0` (no host writes at all).

Read pack (read-only, record verbatim): helper word+bytes; the 16-slot pair list for both
bands; the 4 mode words; the 16+16 RX-mode field words + 2 control words; the rxctx words;
plus the round-87 P0-P20 baseline (`wifi-class-route/FIRE-RECIPE.md`) and the counters
(P8/P9).

Decision table:

| finding | verdict | action |
| --- | --- | --- |
| no slot encodes the AP MAC | the set_mac chain write did not land where expected | the (band,idx) bug is the cause; fix the create/band binding, re-run - do **not** write the pairs |
| slot OK, RX-mode band bits clear (band0 bit26 = 0) | the 0x0069 write went to the wrong band's table / rxctx | Track A ordering/binding fix (0x0073 after 0x0065 etc.); no pair write |
| slot OK, band bits set, mode words = 0xF3BD027B/0x2, and the observer captured the auth | the MAC accepted the frame but the delivery/classification is wrong | go to Track B-2 with the raw descriptor class/route bytes as the next discriminator; the filter state is exonerated |
| observer captured no auth at all | the client TX is the gap, not the MAC | stop; do not fire further on this axis (the protocol was never on air) |

No device writes are needed for this recipe; all parameters default-inert.

---

## 10. What would falsify this report

* A read of the helper bytes showing the AP slot is at a different `(band,idx)` than
  band0/idx0 - then sec. 3.3's attribution of the bench pair writes is incomplete (but pair
  B would still be present somewhere the firmware chose).
* A boot with a directly verified pair B absent and a valid on-air auth capture - then the
  necessity question re-opens (this cannot occur with `vap_add_body6=0`).
* A stock-boot read showing the mode words equal to ours - then candidate 2 weakens; a
  stock-boot read showing 0xF3B5037B/0xF3BF037B - then candidate 2 strengthens.
* An on-air observer capturing the auth while the box's producer counter does not move -
  then the MAC receive/drop is real and the RX-mode/classification track is the one.

---

## 11. Re-derivation vs the prior lanes (what changed)

| prior claim | verdict here |
| --- | --- |
| `wifi-macrx-admit`: "pair B is never written in our flow; a 0 at +0xF4 is the drop cause; the set_mac record branch skips the chain entry" | **partially refuted**: the *record* post skips the chain, but the *first* key-0x0000 post (mode 0, body6=0 default) writes both pairs, and the bench direct read shows pair B present. The "pair B=0" dmesg datum is a probe bug. Presence is proven non-sufficient. |
| `mem-entries.md` round 87: "the driver's probe lines are mis-addressed (missing the +0x3B8000 device->host translation)" | **the diagnosis is wrong**: the CA translation is correct; the bug is `CHAIN_B0(+0xEC) + 0xF4` = +0xEC arithmetic. Graded [V] on the source + region table. |
| `wifi-macadmit-final`: "+0x54 has 4 writers incl. 0xF4F18; expect +0x50/+0x54 = 0xFFFFFFFF" | **corrected**: 0xF4F18 is the RX-mode table (u32[rxctx+0x2A4]+i*0x40+0x54), a different table; the block +0x54 owners are 0x4DEA6/0x4DF72/0x43ACA. The `0xFFFFFFFF` expectation was never observed (bench: 0xF3BD027B/0x02) and no stock read exists. |
| `wifi-macadmit-final`: "+0x91C array (74 stores)" | **corrected**: one bitfield register programmed field-by-field (ends 0x3000012C), not a 16-entry array. |
| `wifi-vendor-cmds`/vapmac-fire: "the pair probe should read +0xEC/+0xF0/+0xF4" | **confirmed**: that is exactly what the deployed probe gets wrong for +0xF4. |
| `wifi-vendor-assoc`: "the RX builder admits nothing; the MAC stamps class/route; the host lever is 0x0069/0x0073" | **re-confirmed** on the register side; the decisive open item is the band-binding readback (sec. 8.3). |
| `wifi-smac-rev` + TrackC-1: the SMAC has no address comparator; the ACK builder is gated | **cross-feed adopted**: no-ACK does not prove no-admit (sec. 2.4). |

---

## 12. Regeneration

```bash
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2

# this lane's KAT (113 checks; pins, encoders, worker, censuses, mode words, F4EF4,
# the SPLIT, host-phys, and the reconciliation source/bench checks)
.provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/trackB/b1_mac_filter_kat.py

# sibling KATs re-run as cross-checks (both PASS)
.provision-venv/bin/python opensource/docs/incoming/wifi-macrx-admit/tools/kat_macrx_admit.py --selftest      # 88/88
.provision-venv/bin/python opensource/docs/incoming/wifi-macadmit-final/tools/macadmit_final_re.py --selftest  # 8/8

# independent disassembly of any function quoted here (Thumb mode)
rizin -q -b 16 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true \
  -c 's 0x840b4; pd 40; echo ---; s 0xf4ef4; pd 24; echo ---; s 0xb9d0e; pd 14' \
  -m 0x40000 /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin

# the pre-built firmware decompile (function bodies)
sed -n '/FUN_000f4ef4 @/,/^$/p' /home/shibbityshwab/fwruntime/dump.c
```

**Evidence files re-read (committed bench):**

* `build/linux-kbuild/waves/round86-macadmit-probe/probe-190523.txt` - the direct read (both
  pairs present; mode words)
* `build/linux-kbuild/waves/round86-macadmit-probe/vapid-191133.txt` - the same boot's dmesg
  with the mis-addressed pair-B field and `fw_mac=06:05:04:03:02:01`
* `build/linux-kbuild/waves/round86-macadmit-probe/baseline-p0-p20-190922.txt` - the round-87
  P0-P20 pack
* `build/linux-kbuild/waves/round245-pinned/fire.log` (+ `round247-setmaconce/fire.log`) - the
  decisive line's `set_mac_twice` values
* `mem-entries.md` 2026-11-28 11:45 / 19:20 / 19:45 and 2026-11-30 02:10
* `opensource/docs/incoming/wifi-vapmac-fire/REPORT.md` sec. 9.1 (factory-MAC provenance)

**Limits.** Host-only static decode; the MAC comparator step is [I], not silicon-proof. The
block/reader census is a window heuristic (full statement in sec. 2.3). No vendor bytes are
reproduced; only addresses, offsets, mnemonics and derived values.

---

## 13. The class-byte lead (Lead cross-feed): verification status and what it settles

The Lead's cross-feed from the historical `wifi-rx-class-gate` lane is a strong candidate for
the *silent* unicast drop, because the two class gates die without moving any counter. This
section re-derives its load-bearing claims independently and states where it is decisive and
where it is not.

### 13.1 The descriptor-class source: both packer paths re-derived [V]

The SMAC RX-descriptor template packer (head `0x46F84`) sets `r2 = literal 0x40000280` (the
RC config block base) and `r1 = literal 0x16FBB8` (the template record), then calls the
chip-class getter `FUN_00040D60`. The getter reads `u8[u32[0x40000280]+0x28]` and maps:
2 or 0x34 -> 1, 5 or 0x85 -> 2, anything else -> 3. The packer compares that class with
`sl = 1` (`mov.w sl,1` at 0x46EC8) at 0x470B4:

* **getter == 1 (main path, 0x470BA..0x4712A):** `template[+0x1F] = ubfx(u32[0x400002C4], 12, 4)`
  (0x4710A-0x47110, the class byte); `template[+0x1B] = ubfx(u32[0x400002C8], 0, 4)`
  (0x47112-0x47118).
* **getter != 1 (variant path at 0x4752C):** `template[+0x1F] = ubfx(u32[0x400002CC], 9, 4)`
  (0x47586-0x4758C, the class byte); `template[+0x1D] = ubfx(u32[0x400002CC], 1, 4)`
  (0x475C4-0x475CA); `template[+0x1E] = ubfx(u32[0x400002CC], 5, 4)` (0x475CC-0x475D2);
  bits 1-4/5-8/9-12 of the same word feed template+0x21/+0x22/+0x23.

So the Lead's mapping (class = `u32[0x400002CC]` bits 9-12) is the **non-type-1 path**, and
the sibling lane's mapping (class = `u32[0x400002C4]` bits 12-15) is the **type-1 path**: both
decodes are right about their own path; which path our chip takes depends on the chip-class
byte `u8[0x400002A8]` (host BAR0 offset 0x3B82A8 - the driver already exposes this word as
`dev_status:efuse_chip_id`). The Lead's "efuse 0x186 -> type 3, variant at 0x4752C" would
select the 0x2CC variant path; that is **[V*]/[I]** (the efuse value is a prior-lane datum,
the getter mapping is [V]). The one read that settles it: `u32 0x403B82A8` -> `u8 & 0xFF` in
{2,0x34} => type-1 path, else variant path.

### 13.2 The live class/fwd nibbles at frame time: delivered probes carry class 1 [V]/[V*], and that contradicts a uniform template class [I]

* The **delivered broadcast probes** on the bench carried class nibble **1** at frame time. Two
  independent derivations: (1) the mgmt gate `0xB9CFE` requires `rxinfo[8]&0xF0 == 0x10`
  (exactly class 1) and the frames were delivered; (2) the driver's own g1 id13 line printed
  `class=1` (decoded from the info block's class byte).
* The historical register read at host phys `0x403B82CC` (= device `0x400002CC`) is `0x4F2E`:
  bits 9-12 = **7** (class field of the variant path), bits 1-4 = **7** (the variant path's
  +0x1D nibble). If the template class were the uniform per-frame class, every mgmt frame -
  probes included - would die at `0xB9CFE`, which they did not.
* Therefore **the template word is not a uniform per-frame class source**: either the MAC
  derives the descriptor class per frame (and the template is a fallback/config for other
  frames), or the config state differed on the probe-delivery boots. The historical "class
  nibble 7" datum is the config register, not a measured frame class; the 2026-11-28 RMW of
  bits 9-12 was on 0x400002CC, which is the correct source register **only** on the non-type-1
  path.
* **What is still missing: the class of the AUTH frames.** No auth was ever captured, so the
  auth's class nibble is [U]. If it is 0/3 -> dies at Gclass (log `0xA6A`); if 2 -> dies at the
  mgmt gate (log `0x984`); if 1 -> it should be delivered, so the drop would be elsewhere. Both
  gates are silent (no counter), so the bench's zero-counter signature is **consistent** with
  the class mechanism - but so is "never received".

### 13.3 The pre-release write: preconditions and honest status [I]/[U]

* Static: the packer only **reads** `0x40000280`..`0x400002CF` in the decoded window; the
  sibling lane's negative census (no store into the RC-misc family, no vendor-host literal)
  agrees. So the reset value of the class field is set by the chip's boot/ROM (or a vendor
  boot-stage the clean-room host does not run), not by our firmware.
* Bench: the 2026-11-28 runtime RMW of `0x403B82CC` (both via /dev/mem and the iATU window)
  left the read view at `0x4F2E` [V*]. That admits three explanations: (i) the register is
  read-only/masked; (ii) the field is not at bits 9-12 (wrong path - see 13.1); (iii) the
  firmware re-writes it. (iii) is excluded by the read-only census; (i) vs (ii) is undecided.
* **The C6 experiment (never tried) - pre-release write**, staged read-only first:
  1. fresh cold boot, recovery armed; run the transport to *after* the endpoint reset pulse but
     *before* upload/release (the chip is in ROM, our firmware not running);
  2. read `u32 0x403B82A8` (chip-class byte -> selects the path) and `u32 0x403B82C4` /
     `0x403B82CC` (the two class-source candidates; save the values);
  3. only if the path is unambiguous, write the class field (=1) to the correct register and
     read it back; if the readback does not take, **stop** (the register is read-only from the
     host - that closes the pre-release-write idea for good);
  4. upload/release, let the SMAC RX init run, then read the template byte at fw `0x16FBB8`
     (host phys `0x4082BBB8`; the class byte is at +0x1F) and the register again;
  5. fire the AP + the observer-gated auth test. PASS = the template class byte is 1 and the
     auth arrives.
  Fail-closed: no write unless step 2 names the path; save/restore; if the readback fails, no
  second write.

### 13.4 Does the class explain the probe-vs-auth asymmetry? Verdict

* **As a drop mechanism, yes** - a class nibble of 0/3 (Gclass `0xB9864`, log 0xA6A) or 2 (mgmt
  gate `0xB9CFE`, log 0x984) kills the frame whole, with no counter, before any host delivery.
  That is exactly the round-242..247 signature.
* **As the cause of a per-frame difference between broadcast probe (delivered, class 1) and
  unicast auth (dropped), it is not yet proven**: the template/config class cannot be uniform
  (probes pass) and no static decoder of the per-frame class derivation was found (the MAC
  stamps the descriptor; the CPU0 normalize only preserves the nibble).
* **Ranking update (supersedes sec. 5's item 1):** the class-gate path becomes the #1 surviving
  mechanism candidate for the silent unicast drop, tied with the RX-mode/classification state;
  the decisive, read-only datum is the firmware log ring during the auth stimulus: log id
  `0xA6A` (Gclass drop, class 0/3) vs `0x984` (mgmt-gate drop, class != 1) vs neither (frame
  never reached the builder). The existing bench tools already drain the firmware OAM log
  (hcc_events / oam lines, rd_decode); capturing the ring across the auth burst requires no
  write and no firmware patch.

**Bottom line for the Lead:** (a) the class source decode is confirmed with the path branch
made explicit - 0x2C4 bits 12-15 (type-1 path) vs 0x2CC bits 9-12 (other types), selected by
`u8[0x40000280+0x28]`; (b) the live *frame* class is [U] for the auth; the probes are class 1
and the config read is class 7, so the "template = uniform frame class" reading is incomplete;
(c) a pre-release write is testable but its writability is [U] (runtime RMW failed; the C6
recipe above closes it read-only-first); (d) the class gate is the best explanation of the
*silent* drop signature, but the probe-vs-auth asymmetry remains [U] until the log ring is
captured or the pre-release class write is proven effective.
