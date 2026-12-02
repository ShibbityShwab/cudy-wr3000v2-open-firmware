# V-ADDR - adversarial address/mapping audit of the PHASE-2 read-only rx_attrib instrument

**Verifier:** v-addr (independent; adversarial). **Date:** 2026-12-02 (repo clock), host-only.
**Target:** the PHASE-2 read-only attribution instrument (driver `sysfs rx_attrib`) and its
planned read set: task-18's spec + shared task task-19 (this audit) + the Q3 read pack of
`../FIRE-QUEUE.md`. **Mode:** HOST-ONLY - no device contact, no build, no fire, no git, no
writes outside `next/verification/`.
**Pins re-checked in place:** FIRMWARE.bin 928,920 B sha256
`7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` (CA = file offset + 0x40000).
Driver tree `/home/shibbityshwab/stockparity/tree` as of the audit snapshot:
`hi5622_cfg80211.c` 75,198 B sha256 `7814be7a377e69a5f156...` (mtime 18:06:53),
`hi5622_scan.c` 300,864 B sha256 `3ce03e2345192b0a1935...` (18:01:53),
`hi5622_vap_set_mac.h` 11,190 B sha256 `902e6e673dbe80a11a28...` (18:01:39),
`hi5622_mgmt.c` 22,560 B sha256 `383460752bf677a91673...` (18:02:44),
`hi5622_mgmt_logic.c/.h` (18:02:25/18:02:14), `hcc.c` (historic), `hi5622_ap_mlme.c`
(historic), `hi5622_bind_cycle.h` (historic), `hi5622_driver.h`, `hi5622_contract.h`,
`transport.c`.
**NOTE:** the tree is being edited by the PHASE-2 implementer (task-18) while this audit ran;
this report grades the plan + the implementation state at the snapshot above. The two
instrument defects and the census-wiring defect below are expected to be fixed by task-18
before the record; the audit's regression script re-checks them.

**Independent tool:** `tools/v_addr_re.py` - my own mapping mirror, capstone decode of the
pinned image, source greps and the log census - prints **275 PASS / 3 FAIL**; the 3 FAILs are
the three defects flagged in sections 7/8 (band0 head-word expectation, control-word
expectation, census wiring). It turns green when those are fixed.

---

## 0. THE ANSWER (decisive)

**The planned read set is address-safe and inside mapped, read-only windows: every one of the
43 fixed CA entries plus the two 16-slot loops maps into region 3 (device IO) or region 5
(firmware RAM), every access is 4-byte aligned after the required word-extraction, no target is
the forbidden CA `0x400392f0`, the RC-misc window `0x10160000..0x1016FFFF` (no planned phys
is in it) or the intc `0x40160000` (not host-visible; the helper refuses it), and every access
goes through the committed read-only helpers (`hi5622_fw_ram_read`, `hi5622_reg_read_ca`;
the `rx_attrib` function contains no write path).** The mapping rules re-derive exactly:
firmware-RAM `host phys = 0x406B8000 + CPU_CA` (BAR0 offset `0x6B8000 + CPU`, region 5 CA
`0x01200000..0x01417FFF`), device IO `host phys = CA + 0x3B8000` (region 3 CA
`0x40000000..0x4011FFFF`). Every lane-documented phys value cross-checks (band object
`0x40814A08`, snapshot `0x408164CC/D0/D2/D8`, gate `0x40829329`, ladder
`0x4082D8B0/B1/BC/BD/B5/BE`, RX-mode `0x403FC054+0x40i`, controls `0x40438800/0x40468800`,
chain/mode block `0x403FA000`, band1 `0x40818034/38/3A/40`).

**But three things must be corrected before the record.** (1) The instrument's band0 line
labels the **band-object head word0** as `(expect 0x174BF0)` - wrong: `0x174BF0` is the
*published per-link* word at `bandobj+0x1A00` (phys `0x40816408`), while `u32[0x15CA08+0]`
is the band-VAP list head; the same line's `rxctx@+0x1a00` expectation is the correct one.
(2) The per-band line labels the **device control word at CA `0x40080800`** as
`(expect 0x40080800)` - wrong: that register read `0x0` on the committed 2026-11-28 15:45 boot
(B1 sec. 4); it is the *pointer word* `u32[rxctx+0x2CC]` that must equal `0x40080800`.
(3) **The g1-id13 size census is wired into `hi5622_mgmt_deliver()`, but the accepted fire line
runs `AP_MLME=1`** (`build/lineA-box.sh:41/56`): `hi5622_ap_mlme_deliver()` claims every
management g1-id13 frame (`hap.rx_queued++` / `return 1`) before `hi5622_mgmt_deliver()` is
called, so the census would read **0** for exactly the probe/auth events Q2/T2 measures. Move
the census hook to `hi5622_hcc_deliver()` (before the ap_mlme dispatch) or call it from both
paths. Also retire the stale plan text `fw_ram_read(0x15CA08-0x100000)`: the helper takes the
CPU CA **as-is**; subtracting `HI5622_FW_RAM_CPU_LO` reads phys `0x40714A08` instead of
`0x40814A08` (silently wrong data, no fault).

**Grades:** mapping rule + all fixed CAs **[V]** (re-derived here); lane phys values **[V\*]**
(committed bench/doc values, cited); band0 band object live **[V\*]** (A7 classifier +
machine-sampler boot read); band1 band object live **[I]/[U]** (never observed - all decisive
boots are band0-bound); band1 snapshot / RX-mode / mode words / control / pair-B idx0 **[U]**
(never bench-read). The g1-id13 size arithmetic `wire_len = 60 + frame_len` is **[V]** and
`90 -> 30 B`, `251 -> 191 B` are **[V]**, but the probe class is **variable** (24 distinct
g1-id13 totals in the archive) and a 30-B frame is only "auth-shaped", not proof of the client's
auth - keep the on-air observer and `KEEPALIVE_MS=0` preconditions.

---

## 1. The mapping rule (committed) and the per-read audit

### 1.1 The committed contract (re-read from source, not memory)

```
hi5622_regions[6] (transport.c:45-60)        bar_base   bar_limit  ca_target
  region 0 ROM_WRAM                        0x0000000  0x001bffff 0x00000000
  region 1 TCM_NOACP                       0x001c000  0x001d7fff 0x00400000
  region 2 PKTRAM_NOACP                    0x001d800  0x003b7fff 0x01000000
  region 3 IO (registers/ETE/mailbox)      0x03b8000  0x04d7fff  0x40000000
  region 4 ACP                             0x04d8000  0x06b7fff  0x02000000
  region 5 firmware RAM                    0x06b8000  0x08cffff  0x01200000
hi5622_ca_to_bar0(ca): first region with ca in [ca_target, ca_target+size) -> bar_base+delta
hi5622_fw_ram_bar0(cpu): 0x6b8000 + cpu, refused when cpu > HI-LO = 0x207ffff
```

* **Firmware-RAM (CPU) rule:** `host phys = 0x40000000 + 0x6B8000 + CPU_CA = 0x406B8000 + CPU`;
valid mapped CPU window **0x00000000..0x0217FFF** (region 5 size 0x218000) - the plan's CAs are
all in `0x15CA08..0x17D50C`.
* **Device-IO rule:** `host phys = 0x40000000 + 0x3B8000 + (CA - 0x40000000) =
  0x403B8000 + CA - 0x40000000 = CA + 0x3B8000`; valid CA window **0x40000000..0x4011FFFF** -
  the plan's device CAs are all in `0x40042000..0x400B0800`.
* **Helper convention (load-bearing):** `hi5622_fw_ram_read(ctx, cpu)` takes the **firmware CPU
  address as-is** (it adds 0x6b8000 internally). It is **not** a "CA minus 0x100000" helper. A
  `- 0x100000` would hit phys `0x40714A08` for `0x15CA08` - a mapped, plausible, **wrong**
  read (verified: script check "the '-0x100000' plan text would read the WRONG phys").
* **Alignment:** the helpers perform **u32 reads**; every u8/u16 field in the plan is reached by
  reading the containing aligned word and extracting the byte/halfword (the driver's own
  `gate3e9` pattern). All planned u32 targets are 4-byte aligned (checked below).

### 1.2 Every planned read (fixed CAs)

Legend: mapping = FW (firmware-RAM rule) / DEV (device-IO rule); "mapped?" = inside the mapped
window; expected/lane record = the committed value/claim; grade = per the operation's evidence
rules; verdict = PASS (address safe, value claim supported), PASS-ADDR (address safe, value
never observed = [U]/[I]), CORRECTED/FAIL (see sections 7/8).

| # | item | CA | host phys | mapping | mapped? | expected / lane record | grade | verdict |
|---: | --- | ---: | ---: | --- | :---: | --- | :---: | --- |
| 1 | band0 band object (anchor; **head word0 is not a pointer**) | 0x15CA08 | 0x40814A08 | FW: 0x406B8000+CA (region 5) | yes | band object base; A7 classifier line + machine sampler read it live; boot-zeroed 0x4852E | [V] decode / [V\*] live | PASS |
| 2 | band0 published per-link (**= the 0x174BF0 read**) | 0x15E408 | 0x40816408 | FW | yes | u32 = 0x00174BF0 | [V] decode / [V\*] expected | PASS |
| 3 | band1 band object | 0x15E570 | 0x40816570 | FW | yes | 0x15CA08+0x1B68; A7 expectation string only | [V] / [U] live | PASS-ADDR |
| 4 | band1 published per-link | 0x15FF70 | 0x40817F70 | FW | yes | u32 = 0x00175A18 | [V] decode / [I] value | PASS-ADDR |
| 5 | band0 last-auth ts (+0x1AC4, u32) | 0x15E4CC | 0x408164CC | FW | yes | ms timer; written by CA 0x8F77C before dup/rate drop | [V] writer / [V\*] pack | PASS |
| 6 | band0 last-auth seq (+0x1AC8, u16) | 0x15E4D0 | 0x408164D0 | FW | yes | word also carries SA[0..1] in bits 31:16 | [V] | PASS |
| 7 | band0 last-auth SA (+0x1ACA..+0x1ACF) | 0x15E4D2 (word-extract at 0x15E4D0/0x15E4D4) | 0x408164D2 | FW | yes | 6 B addresses; +0x1ACC word = SA[2..5] | [V] | PASS |
| 8 | band0 last-auth dur (+0x1AD0, u16) | 0x15E4D8 | 0x408164D8 | FW | yes | MPDU+0x18 | [V] | PASS |
| 9 | band1 last-auth ts/seq/SA/dur | 0x160034/0x160038/0x16003A/0x160040 (words 0x160038/0x16003C) | 0x40818034/38/3A/40 | FW | yes | same writer 0x8F77C on bandobj1; never read live | [V] arith / [U] value | PASS-ADDR |
| 10 | chip auth-attack gate chip+0x501 (u8) | 0x171329 (word 0x171328) | 0x40829329 (word 0x40829328) | FW | yes | 0x02 (bit1 armed at boot); **byte CA is UNALIGNED - word-extract only** | [V] decode / [V\*] expected | PASS |
| 11 | RX counter ladder CC0/CC1 (+0xCC0/CC1) | 0x1758B0 | 0x4082D8B0 | FW | yes | u8 pair; producer invocations / CRX decode started | [V] decode / [V\*] P8/R237 read | PASS |
| 12 | ladder CC4/CC5 (+0xCC4/CC5) | 0x1758B4 | 0x4082D8B4 | FW | yes | byte1 = +0xCC5 (G8 length-cap drop) | [V] decode / [V\*] P5 read | PASS |
| 13 | ladder CCC/CCD/CCE (+0xCCC/CD/CE) | 0x1758BC | 0x4082D8BC | FW | yes | bytes 0/1/2 of the word | [V] decode | PASS |
| 14 | band0 per-link / rxctx | 0x174BF0 | 0x4082CBF0 | FW | yes | accessor CA 0xF4F48 = 0x174BF0+0xE28*band (re-derived) | [V] | PASS |
| 15 | band0 chain-base word (rxctx+0x2A0) | 0x174E90 | 0x4082CE90 | FW | yes | 0x40042000 | [V] decode / [V\*] bench pair-A | PASS |
| 16 | band0 RX-mode table word (rxctx+0x2A4) | 0x174E94 | 0x4082CE94 | FW | yes | 0x40044000 | [V] decode | PASS |
| 17 | band0 control ptr word (rxctx+0x2CC) | 0x174EBC | 0x4082CEBC | FW | yes | 0x40080800 | [V] decode | PASS |
| 18 | band1 rxctx | 0x175A18 | 0x4082DA18 | FW | yes | 0x174BF0+0xE28 | [V] arith / [U] live | PASS-ADDR |
| 19 | band1 chain-base word | 0x175CB8 | 0x4082DCB8 | FW | yes | 0x40062000 (same init +0x20000) | [V] arith / [I] value | PASS-ADDR |
| 20 | band1 RX-mode table word | 0x175CBC | 0x4082DCBC | FW | yes | 0x40064000 | [V] arith / [I] value | PASS-ADDR |
| 21 | C2 handler-table count word | 0x17D398 | 0x40835398 | FW | yes | 0x60 | [V] decode / [U] live | PASS-ADDR |
| 22 | C2 per-band RX slot id 0x31 | 0x17D4F4 | 0x408354F4 | FW | yes | 0x000B54C9 | [V] decode / [U] live | PASS-ADDR |
| 23 | C2 per-band RX slot id 0x37 | 0x17D50C | 0x4083550C | FW | yes | 0x000B54BD | [V] decode / [U] live | PASS-ADDR |
| 24 | chain/address block band0 (base) | 0x40042000 | 0x403FA000 | DEV: CA+0x3B8000 (region 3) | yes | bench pair-A word at 0x403FA0EC | [V\*] | PASS |
| 25 | chain/address block band1 (base) | 0x40062000 | 0x4041A000 | DEV | yes | bench pair-A word at 0x4041A0EC (0x00000605) | [V\*] | PASS |
| 26 | pair A band0 word0/word1 | 0x400420EC / 0x400420F0 | 0x403FA0EC / 0x403FA0F0 | DEV | yes | 0x00000200 / 0x68693501 on the AP boots | [V\*] | PASS |
| 27 | pair B band0 word0/word1 | 0x400420F4 / 0x400420F8 | 0x403FA0F4 / 0x403FA0F8 | DEV | yes | 0x00000200 / 0x68693501 (round-86 direct read) | [V\*] | PASS |
| 28 | pair A band1 word0 | 0x400620EC | 0x4041A0EC | DEV | yes | 0x00000605 (factory-MAC encoding) | [V\*] | PASS |
| 29 | pair B band1 word0/word1 | 0x400620F4 / 0x400620F8 | 0x4041A0F4 / 0x4041A0F8 | DEV | yes | never read | [U] | PASS-ADDR |
| 30 | mode words band0 +0x50/+0x54 | 0x40042050 / 0x40042054 | 0x403FA050 / 0x403FA054 | DEV | yes | bench 0xF3BD027B / 0x00000002 (descriptors, not expectations) | [V\*] | PASS |
| 31 | mode words band1 +0x50/+0x54 | 0x40062050 / 0x40062054 | 0x4041A050 / 0x4041A054 | DEV | yes | never read | [U] | PASS-ADDR |
| 32 | band0 control/band-select word | 0x40080800 | 0x40438800 | DEV | yes | 0x0 on the 2026-11-28 15:45 boot; band select, not RX enable | [V\*] | PASS |
| 33 | band1 control/band-select word | 0x400B0800 | 0x40468800 | DEV | yes | never read | [I] addr / [U] value | PASS-ADDR |
| 34 | 16 slots x 4 pair words, band0 | 0x40042000+idx*0x80+{0xEC,0xF0,0xF4,0xF8} | 0x403FA000+idx*0x80+{...} | DEV | yes | idx0+pair values [V\*]; idx1..15 unread | [V] arith | PASS |
| 35 | 16 slots x 4 pair words, band1 | 0x40062000+idx*0x80+{0xEC,0xF0,0xF4,0xF8} | 0x4041A000+idx*0x80+{...} | DEV | yes | only idx0 pair A read [V\*] | [V] arith | PASS-ADDR |
| 36 | RX-mode words band0 (16) | 0x40044054+0x40*i | 0x403FC054+0x40*i | DEV | yes | bench word 0x14000809 (bit26 set) at 0x403FC054 | [V] decode / [V\*] | PASS |
| 37 | RX-mode words band1 (16) | 0x40064054+0x40*i | 0x4041C054+0x40*i | DEV | yes | never read | [I] addr / [U] value | PASS-ADDR |
| 38 | pair-B fix constants (readback + instrument) | 0x400420F4 / 0x400620F4 | 0x403FA0F4 / 0x4041A0F4 | DEV | yes | explicit pair-B word0 CAs | [V] | PASS |
| 39 | loop bounds worst case band0 | 0x40042878 | 0x403FA878 | DEV | yes | last slot idx15 word1 | [V] | PASS |
| 40 | loop bounds worst case band1 | 0x40062878 | 0x4041A878 | DEV | yes | last slot idx15 word1 | [V] | PASS |
| 41 | RX-mode last band0 | 0x40044414 | 0x403FC414 | DEV | yes | i=15 | [V] | PASS |
| 42 | RX-mode last band1 | 0x40064414 | 0x4041C414 | DEV | yes | i=15 | [V] | PASS |
| 43 | forbidden CA 0x400392F0 | (not read) | 0x403F92F0 if read | DEV | mapped | never write it; reads are allowed but none is planned | [V] | PASS (absent) |

All 43 rows: 4-byte aligned after word-extraction (verified), inside the mapped window
(verified), not in the RC-misc phys window (verified for every computed phys).

### 1.3 Cross-check against the lane-documented host-phys values

| lane-documented phys | planned item | computed here | verdict |
| --- | --- | ---: | :---: |
| band0 object 0x40814A08 (A7/fire scripts; fw-desc-pool probes) | band0 bandobj | 0x40814A08 | PASS |
| snapshot 0x408164CC/D0/D2/D8 (V-B2, FIRE-QUEUE Q3) | band0 snapshot | 0x408164CC/D0/D2/D8 (SA words 0x408164D0/D4 extract) | PASS |
| gate 0x40829329 (V-B2) | chip+0x501 byte | 0x40829329 (word 0x40829328) | PASS |
| ladder 0x4082D8B0/B1/BC/BD/B5/BE (C1 sec.7, PROBES P5, Q3) | ladder | 0x4082D8B0/B1/BC/BD/B5/BE via words 0x4082D8B0/B4/BC | PASS |
| RX-mode 0x403FC054+0x40i (B1 sec.8.3, Q3) | RX-mode band0 | 0x403FC054+0x40i | PASS |
| controls 0x40438800 / 0x40468800 (B1 sec.8.3, Q3) | control words | 0x40438800 / 0x40468800 | PASS |
| chain/mode block 0x403FA000 (B1 sec.2/4, Q3) | chain block band0 | 0x403FA000 | PASS |
| "band object 0x40814A08 (expect 0x174BF0)" (V-B1 sec.2 table, Q3 item 2) | - | **CORRECTED**: 0x174BF0 is u32 at 0x40816408; the head word at 0x40814A08 is the band-VAP list head | CORRECTED |
| band1 snapshot 0x40818034/38/3A/40 (V-B2) | band1 snapshot | 0x40818034/38/3A/40 | PASS |

The three unresolved *value* expectations in the instrument (band1 publish 0x175A18, band1
chain base 0x40062000, band1 RX-mode table 0x40064000) are decode arithmetic, **never
bench-observed**; treat a mismatch as "[U] band1 was never bound", not as a boot failure.

---

## 2. Safety verdict (forbidden targets / windows / read-only / helpers)

| demand | result | evidence |
| --- | :---: | --- |
| no target is the forbidden CA 0x400392F0 | **PASS** | none of the 43 fixed CAs equals it (script asserts); the instrument never writes anywhere |
| no target is the RC misc window 0x10160000..0x1016FFFF | **PASS** | it is a host-physical window of another IP block, not reachable through BAR0's six inbound regions; every computed phys checked (script) |
| no target is the intc 0x40160000 | **PASS** | 0x40160000 is outside every committed region (region 3 ends 0x4011FFFF); `hi5622_ca_to_bar0(0x40160000)==0` and `hi5622_reg_read_ca()` refuses with a warning (verified) |
| every target inside a mapped window | **PASS** | region 5 for all CPU CAs (max 0x17D50C < 0x218000); region 3 for all device CAs (0x40042000..0x400B0800 < 0x4011FFFF) |
| all reads are plain readl through the existing helpers | **PASS** | `rx_attrib_show()` uses only `hi5622_fw_ram_read` / `hi5622_reg_read_ca`; script asserts the function body contains no `hi5622_fw_ram_write`, no `hi5622_write32`, no `writel(` |
| never writes | **PASS** | same; the only other writers in the same file are separate `*_store` attributes (wheel_arm, tb4b_gate, ...) - the new attribute is `DEVICE_ATTR_RO` |
| fail-closed guard | **PASS (with a hardening note)** | `windows_programmed` guard first (no read before iATU programming); computed bases are skipped when `hi5622_ca_to_bar0()` returns 0 - **but** that only proves "some mapped region", and PKTRAM/IO are also mapped, so a corrupted base such as 0x0100xxxx would be read as if it were a chain. Recommend exact-match guards for `chain in {0x40042000,0x40062000}` and `rxtab in {0x40044000,0x40064000}` before the loops (defect-free but data-quality hardening; see W7) |
| alignment | **PASS** | all planned u32 reads aligned; the u8/u16 fields are reached by aligned-word extraction: gate word 0x171328 (`>>8`), ladder words 0x1758B0/B4/BC, snapshot words 0x15E4D0/D4 (SA = high half + next word). The raw byte CAs 0x171329, 0x1758B1/BD/B5/BE and 0x15E4D2 must never be readl'd (Device memory, unaligned) |

---

## 3. Band-object constants (boot-constant audit)

| claim | re-derived evidence | grade | verdict |
| --- | --- | :---: | :---: |
| band0 CA 0x15CA08 | accessor CA 0xA4FC8: `movw r1,#0x1b68`, literal at CA 0xA4FF4 = **0x15CA08**, `mla r0,r1,r3,r0` (capstone, this audit) | [V] | PASS |
| band1 CA 0x15E570 | 0x15CA08 + 0x1B68 = 0x15E570 (same decode) | [V] | PASS |
| accessor CA 0xF4F48 = 0x174BF0+0xE28*band | `movw r0,#0xE28`, literal CA 0xF4F60 = **0x174BF0**, `mla` (this audit) | [V] | PASS |
| boot-constant (not per-boot allocated) | the boot task zeroes the two-object array at CA 0x15CA08 (0x36D0 = 2 x 0x1B68) - wifi-boot-gate REPORT sec.6 row 11 / sec.3; the per-VAP list is appended at `bandobj+0x12`/`bandobj+0` | [V\*] | PASS |
| band0 live on the decisive boots | A7 classifier line in `build/linux-kbuild/waves/round245-pinned/box-out.log:59` and `round247-setmaconce/box-out.log:59`: `A7 mctx+0x4B8 band object = 0x0015ca08 (expect 0x0015ca08 = band0; 0x0015e570 = band1!)`; fire-script machine sampler `MACH=0x40814A08` reads it live (`build/lineA-box.sh`) | [V\*] | PASS |
| band1 live | never observed: every committed A7 line reads band0; the band1 CA exists only as the classifier's expectation | [U] | PASS-ADDR (address sound, value unverified) |
| band1 + 0x1AC4 = 0x160034 -> phys 0x40818034 | 0x15E570+0x1AC4 = 0x160034; +0x6B8000 -> phys 0x40818034 | [V] | PASS |
| snapshot offsets on band1 | the writer CA 0x8F77C stores the same fixed offsets for any band object (fp = band object); capstone at 0x8F880-0x8F968 shows `movw` 0x1AC4/0x1AC8/0x1ACA..0x1ACF/0x1AD0 | [V] | PASS |

**Hardening recommendation:** the instrument resolves bandobj solely from the hardcoded
`hi5622_bind_cycle_bandobj(band)`. Also read the live `mctx+0x4B8` (band object pointer; mctx
= module-table slot0 + base low16, the driver's existing derivation) and print/flag a mismatch;
the A7 line is the same cross-check the fire scripts already collect. Likewise resolve the
counter ladder from `rxctx+0xCC0` instead of hardcoding CA 0x1758B0 - on a band1-bound boot the
hardcoded ladder would read band0's stale per-link (see W6).

---

## 4. The g1-id13 size assumption (histogram)

**The arithmetic is [V].** The D2H g1-id13 event is a 12-byte HCC transport header + a 48-byte
RX-info block + the 802.11 MPDU: `HIMG_RX_INFO_LEN = 48` and
`HIMG_RX_FRAME_OFF = HIMG_HCC_HDR_LEN + 48 = 60` (hi5622_mgmt_logic.h; the same 60 in
hi5622_rx_parse_logic.h). The RX-info block itself carries the frame length at `payload+17`
("u16, == wire total - 60", [V]) - so the census can cross-check
`wire_len-60 == u16[payload+17]` at zero cost. Old UART logs confirm it end-to-end:
`D2H DIRECT dr0[27]: ... len=90 hdr g=1 id=13 ... total=0x5a ... payload[78]` ->
90 - 12 = 78 payload = 48 RX-info + **30-byte frame**.

| class | arithmetic | evidence | verdict |
| --- | --- | --- | :---: |
| auth request 30 B -> wire 90 (0x5a) | 24-B MAC header + 6-B auth body = 30 | [V] arithmetic + [V\*] log observation | PASS (as an arithmetic class) |
| probe-class 191 B -> wire 251 (0xfb) | 60+191 | [V] arithmetic; 0xfb observed in the Dec-2 fire logs (48 occurrences archive-wide) | PASS (but a SAMPLE, not the class) |
| wire_len = 60 + frame_len | 12+48 | [V] headers + log | PASS |

**Two cautions must be in the record.**

1. **The probe class is variable [V].** The archive's g1-id13 totals are not two-valued: 24
   distinct totals, e.g. 0x5a(69), 0xfb(48), 0x19d(26, = 353-B frame), 0x91(22, = 85-B),
   0x66(11, = 42-B), 0xb0(10), 0x1a8(7), 0xac/0x6c/0x180(5 each), and frames up to 647 B
   (0x2c3). Probe requests vary with the IEs (SSID, rates, ext caps, HT/VHT caps, vendor IEs),
   and the id-13 event class is not probe-only. The implemented bucket set is
   **exactly what this audit recommends**: the exact `auth30` counter (frame==30), the exact
   `probe191` counter labelled as a sample, plus the frame-length histogram
   24-39 / 40-79 / 80-159 / 160-511 / other and wire min/max. Keep 0xfb as a *sample* label,
   never as "the probe class".
2. **"`0x5a` = the client's auth request" is NOT sound without correlation [V\*].** A 30-B
   frame is auth-shaped in **both** directions (the AP's auth response is also 30 B), the
   historic `keepalive_shape=0` posts a canned 30-B auth-response-class frame (hi5622_keepalive.c),
   and 0x5a appears 69 times in the archive including non-client windows. Q2/T2 must keep
   `KEEPALIVE_MS=0` and the on-air observer precondition; the census only localises. Strongest
   cheap hardening: for the auth30 class also capture the frame's FC byte (`payload[48]`,
   must decode as 0xB0 under the driver's own `himg_parse_rx_mgmt` rules) and its SA
   (`payload[58..63]`, addr2) so the status line says "30-B auth-shaped with SA=X", not just a
   size count.

**Also required for the census to be non-null: the wiring defect in section 7 (C3).**

---

## 5. Pair-B fix audit

**The bug is real and the fix is correct [V].**

* Deployed source (pre-fix): `hi5622_scan.c` read
  `HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 + HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF` with
  `CHAIN_B0 = 0x400420EC` and `IDX0_HI_OFF = 0x00F4` -> **0x400421E0**, and band1 ->
  **0x400621E0**. 0x400421E0 = slot1 (`0x40042100`) + 0xE0, i.e. an unrelated word; that is
  why the dmesg pair-B field printed 0.
* The pair-B encoder CA 0xBC830 (capstone, this audit) does
  `ldr.w r2,[r0,0x2a0]` (chain base word) -> `add.w r2,r2,r7,lsl #7` (slot) ->
  **`str.w r0,[r2,0xf4]` / `str.w r3,[r2,0xf8]`** -> pair B word0/word1 = chain base +
  0xF4/0xF8. The pair-A encoder CA 0xBD038 stores +0xEC/+0xF0. So the correct pair-B word0 CAs
  are **0x400420F4 (band0) / 0x400620F4 (band1)** -> phys **0x403FA0F4 / 0x4041A0F4** [V], matching
  the committed probe pack (P1/P3/P4 -> 0x403FA0EC/F4/F8) [V\*].
* **Census of every pair-B read site in the driver tree:** only
  `hi5622_scan_vap_set_mac_probe()` (the two `+IDX0_HI_OFF` pair-B expressions, now four
  explicit reads) and the two dmesg lines that consume the struct
  (`vap_set_mac post`, `set_mac_twice post2`). `hi5622_scan_set_mac_twice_obs()` reads **pair A
  only** (base +0x00 = 0x400420EC and `HI5622_SET_MAC_TWICE_SMAC_F0_OFF = 0x04` -> 0x400420F0,
  the pair-A word1); **it contains no pair-B arithmetic and must not be changed.**
* **Current tree (task-18 in progress) is correct:** `HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA
  0x400420F4` / `_B1_CA 0x400620F4` + `_PAIR_B_W1_OFF 0x04` added; both bands read explicitly;
  both dmesg lines updated; `himg_vap_set_mac_pairb_constants_ok()` asserts the constants; the
  bug pattern (`0x00f4u`) is gone (script asserts). Conditional PASS: it must still build/KAT.

**Corrections to the task-18 instruction text:** the line range "hi5622_scan.c:2504-2515" is
**mis-aimed** - that block is the pair-A `(ec, f0)` read used by the set_mac_twice bounded wait,
not a pair-B site. The real second site is inside the *same* probe function (lines ~2245-2270),
and both dmesg lines consume it. Also the stale comment `HI5622_VAP_SET_MAC_SMAC_CHAIN_B0
/* band0: +0xEC/+0xF4 */` has been updated to name pair A/pair B separately - keep it that way.

---

## 6. Band1: the full derived list and what was never bench-verified

Band1 object = **CA 0x15E570** (0x15CA08 + 0x1B68), end 0x1600D8. Derived reads:

| item | CA | host phys | status |
| --- | ---: | ---: | --- |
| band1 band object head | 0x15E570 | 0x40816570 | address [V]; **never read live** |
| band1 published per-link (+0x1A00), expect 0x175A18 | 0x15FF70 | 0x40817F70 | address [V]; value [I]/[U] |
| band1 last-auth ts (+0x1AC4) | 0x160034 | 0x40818034 | [V] arith; **never read** |
| band1 last-auth seq/SA01 (+0x1AC8) | 0x160038 | 0x40818038 | [V] arith; **never read** |
| band1 last-auth SA[2..5] (+0x1ACC word; byte start 0x16003A) | 0x160038/0x16003C word | 0x40818038/0x4081803C | [V] arith; **never read** |
| band1 last-auth dur (+0x1AD0) | 0x160040 | 0x40818040 | [V] arith; **never read** |
| band1 rxctx = 0x174BF0+0xE28 | 0x175A18 | 0x4082DA18 | [V] arith; **never read** |
| band1 chain-base word (rxctx+0x2A0), expect 0x40062000 | 0x175CB8 | 0x4082DCB8 | [V] arith; value [I]; **never read** |
| band1 RX-mode table word (rxctx+0x2A4), expect 0x40064000 | 0x175CBC | 0x4082DCBC | [V] arith; value [I]; **never read** |
| band1 chain block base | 0x40062000 | 0x4041A000 | **[V\*]**: round-86 direct read of pair A at phys 0x4041A0EC = 0x00000605 |
| band1 pair A word0/word1 idx0 | 0x400620EC/F0 | 0x4041A0EC/F0 | word0 read [V\*]; word1 [U] |
| band1 pair B word0/word1 idx0 | 0x400620F4/F8 | 0x4041A0F4/F8 | **never read [U]** |
| band1 mode words +0x50/+0x54 | 0x40062050/54 | 0x4041A050/54 | **never read [U]** |
| band1 slots idx1..15 (pair A/B) | 0x40062000+idx*0x80+... | 0x4041A000+... | **never read [U]** |
| band1 RX-mode words (16) | 0x40064054+0x40*i | 0x4041C054+0x40*i | **never read [U]** |
| band1 control/band-select word | 0x400B0800 | 0x40468800 | address [I] (decode: control block band1); **never read [U]** |

On our decisive boots the AP binds band0 (`mctx+0x4B8 = 0x15CA08` [V\*], A7 line), so band1
is expected to be unbound/inert: **interpret a zero band1 read as "band1 not bound", not as a
fault or as evidence about Mode B.** The band1 reads are informational only.

---

## 7. Corrections (each is a change request to the implementer/Lead)

**C1 [CORRECTED] band0 head-word expectation.** The `rx_attrib` band0 line prints
`word0=0x%08x (expect 0x00174bf0) rxctx@+0x1a00=0x%08x (expect 0x00174bf0)`. Both cannot be
right: `u32[0x15CA08+0]` is the band-VAP list head (count byte `u8[+0x12]`, module-id entry
bytes from `+0`), never a pointer; 0x174BF0 is `u32[bandobj+0x1A00]` = CA 0x15E408, phys
**0x40816408**. Remove the head-word expectation (print "band-VAP list head - not a pointer"),
keep the `rxctx` expectation. This is the same conflation that appears in V-B1 sec.2's probe
table ("band object sanity 0x40814A08 expect 0x174BF0") and FIRE-QUEUE Q3 item 2 - fix the
record wording there too.

**C2 [CORRECTED] control-word expectation.** The per-band line prints
`ctrl dev 0x40080800=0x%08x (expect 0x40080800)`: it compares the **device control register** to
its own CA. The register read 0x0 on the committed 2026-11-28 15:45 boot (B1 sec.4; band-select,
not RX enable). The word that must equal 0x40080800 is the **pointer** `u32[rxctx+0x2CC]`
(already printed on `ctlptr@+0x2cc`, correct). Change the device expectation to "0x0 stock /
bit0=band" or drop it.

**C3 [FAIL - must fix before the record] census wiring.** The g1-id13 census is called at the
top of `hi5622_mgmt_deliver()` only. The accepted fire line runs **AP_MLME=1**
(`build/lineA-box.sh:41` `AP_MLME=${AP_MLME:-1}`; `build/assoc-final-fire-lineA.sh:56`), and
`hi5622_hcc_deliver()` calls `hi5622_ap_mlme_deliver()` **first**; that function claims every
management g1-id13 frame (`hap.rx_queued++`, `return 1`) so `hi5622_mgmt_deliver()` - and the
census - is skipped for exactly the probe/auth events Q2/T2 measures. Fix: move the
g1-id13 check + `hi5622_mgmt_id13_census()` into `hi5622_hcc_deliver()` before the
ap_mlme/mgmt/parse dispatch (expose the census function via hi5622_mgmt.h), or call it from
`hi5622_ap_mlme_deliver()` before its type filter as well (no double counting: count once per
event in hcc.c is cleanest). Until then the free Q2/T2 census reads 0 on the decisive line.

**C4 [CORRECTED] the stale "-0x100000" plan text.** Task-18 says
`fw_ram_read(0x15CA08-0x100000)`; the helper takes the CPU CA as-is (its own comment in the
implemented instrument says so too). Passing 0x5CA08 reads BAR0 0x714A08 / phys 0x40714A08 -
mapped, no fault, silently the wrong word. The implemented code is correct (passes 0x15CA08);
retire the plan wording.

**C5 [CORRECTED] the `0x40814A08 expect 0x174BF0` datum.** Same as C1: the sanity read of the
band object must be "the object exists / the published per-link word at 0x40816408 is
0x174BF0". A nonzero head word at 0x40814A08 is not evidence the band object is wrong.

**C6 [CORRECTED] task-18 line-range mis-aim (already covered in sec.5).** `hi5622_scan.c:2504-2515`
is the pair-A `(ec, f0)` read; do not replace it with pair-B constants. The pair-B fix is the
two expressions inside `hi5622_scan_vap_set_mac_probe()` and their two dmesg consumers.

**C7 [I]/[U] band1 "expect" values.** 0x175A18, 0x40062000, 0x40064000, 0x400B0800 are
decode-derived expectations that were never bench-read. Keep them labelled
`[I]/[U]`; a mismatch is a band-binding datum, not a boot failure.

**C8 [CORRECTED] the band-object head is a list, not a pointer.** See C1/sec.3 - document it once.

**C9 [latent, not a blocker] `HI5622_FW_RAM_CPU_HI` = 0x0217FFFF is 16x the region-5 size.**
With `HI5622_FW_RAM_CPU_LO = 0x100000` the helper's bound is `HI-LO = 0x207FFFF`, so CPUs in
0x218000..0x207FFFF are not refused (they would touch BAR0 offsets beyond region 5) and the
lower bound is not enforced either. The documented range is 0..0x217FFF. Every planned CA is
<= 0x17D50C, so the read set is unaffected - flag it for the driver's own hygiene.

---

## 8. WARNINGS the implementer must heed (prioritized)

* **W1 (blocker for Q2/T2).** Fix the census hook (C3): put it where `ap_mlme=1` cannot
  starve it, i.e. `hi5622_hcc_deliver()` before the dispatch. Verify on the bench that
  `id13_events` moves during a probe burst with AP_MLME=1.
* **W2.** Remove the band0 head-word `(expect 0x174bf0)` label and keep the `rxctx` one (C1);
  otherwise every boot flags a false band-object error.
* **W3.** Fix the control-word expectation (C2): device word != its CA; expect 0x0/band-select.
* **W4.** Never subtract `HI5622_FW_RAM_CPU_LO` before `hi5622_fw_ram_read()` (C4); pass raw
  CPU CAs. The helper's BAR0 form is `0x6B8000 + cpu`.
* **W5.** u8/u16 fields must use aligned-word extraction: gate = word 0x171328 >> 8; ladder =
  words 0x1758B0/B4/BC; snapshot SA = word 0x15E4D0 high half + word 0x15E4D4. Never readl the
  byte CAs (Device memory, unaligned). The implemented code follows this - keep it.
* **W6.** Resolve, or at least cross-check, the live band object: `mctx+0x4B8` must equal
  0x15CA08 (A7 does this); resolve the counter ladder as `rxctx+0xCC0` rather than the
  hardcoded 0x1758B0 (on a band1-bound boot the hardcoded read is band0's stale per-link).
* **W7.** Exact-match the computed bases before the loops: `chain in {0x40042000,0x40062000}`,
  `rxtab in {0x40044000,0x40064000}`; `hi5622_ca_to_bar0() != 0` only proves "mapped" (PKTRAM
  and IO are also mapped). Print "SKIPPED/UNEXPECTED" rather than interpreting.
* **W8.** The snapshot is 4 non-atomic u32 reads while the firmware may be writing a new auth
  snapshot (ts/SA/seq/dur from different frames possible). Read the four words twice and only
  report if stable (or report both); the "SA == client MAC" decision must not be made from a
  torn mix.
* **W9.** Keep the attribute read-only: no write helper, no lock, no new module parameter, no
  new file (CC stays 63, params stay 93). The regression script asserts "no write in
  rx_attrib_show".
* **W10.** Band1 values are [U] - do not judge a boot on them; zero = "band1 not bound".
* **W11.** The census is a *localiser*, not proof: run with `KEEPALIVE_MS=0` and the on-air
  observer; a 0x5a alone is auth-shaped, not the client's auth. Prefer adding FC/SA capture for
  the auth30 class (`payload[48]`, `payload[58..63]`).
* **W12.** `probe191` is a sample counter, not the probe class; the bucket histogram is the
  class instrument (C1/sec.4).

---

## 9. The final safe read set (one `cat /sys/.../rx_attrib`, no writes)

All accesses are 4-byte readl through `hi5622_fw_ram_read()` (firmware RAM) or
`hi5622_reg_read_ca()` (device IO); all inside region 5 / region 3; none forbidden. Host phys
= 0x406B8000+CPU for FW, CA+0x3B8000 for device.

**Firmware-RAM (CPU CAs):** band0 obj 0x15CA08 / band1 obj 0x15E570 (anchors, head word is a
list head); published per-link 0x15E408 (expect 0x174BF0) / 0x15FF70 (expect [I] 0x175A18);
band0 snapshot words 0x15E4CC, 0x15E4D0, 0x15E4D4, 0x15E4D8 (ts/seq+SA[0..1]/SA[2..5]/dur);
band1 snapshot words 0x160034, 0x160038, 0x16003C, 0x160040 (informational); auth gate word
0x171328 (byte1 = chip+0x501, expect 0x02); ladder words 0x1758B0 (CC0/CC1), 0x1758B4
(CC4/CC5), 0x1758BC (CCC/CCD/CCE); band0 rxctx 0x174BF0; chain-base word 0x174E90 (expect
0x40042000); RX-mode-table word 0x174E94 (expect 0x40044000); control-ptr word 0x174EBC
(expect 0x40080800); band1 rxctx 0x175A18, chain word 0x175CB8 ([I] 0x40062000), table word
0x175CBC ([I] 0x40064000); C2 count/slots 0x17D398, 0x17D4F4, 0x17D50C.

**Device IO (device CAs):** chain block 0x40042000 and 0x40062000 (base words); 16 slots x
pair A/B 0x40042000+idx*0x80+0xEC/F0/F4/F8 and 0x40062000+idx*0x80+0xEC/F0/F4/F8; mode words
0x40042050/54 and 0x40062050/54; RX-mode table 0x40044054+0x40*i and 0x40064054+0x40*i (16
each); control words 0x40080800 / 0x400B0800.

**Never:** write any CA; CA 0x400392F0 writes; RC-misc window 0x10160000..0x1016FFFF; intc
0x40160000 (unmapped, refused); unaligned readl at 0x171329 / 0x1758B1/BD/B5/BE / 0x15E4D2;
the "`0x400420EC+0xF4`" pair-B arithmetic.

**Fire-line preconditions for interpreting this read set** are unchanged from FIRE-QUEUE:
recovery door READY, bench link PASS, one cold boot, on-air observer captured
DA=02:00:68:69:35:01 subtype 0x0b, AP_MLME per the chosen rung, KEEPALIVE_MS=0.

---

## 10. Regeneration (exact commands)

```bash
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
.provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_addr_re.py
# expected now: "RESULT: 275 PASS / 3 FAIL" + the 5 NOTEs; the 3 FAILs are C1/C2/C3
# (band0 head expectation, control expectation, census wiring) and become PASS when fixed.

# the g1-id13 size census over the archive (the "probe class is variable" datum)
grep -rh 'hdr g=1 id=13' build/uart-logs 2>/dev/null | grep -o 'total=0x[0-9a-f]*' \
  | sort | uniq -c | sort -rn

# the A7 band-object classifier lines on the decisive boots
grep -n 'A7 mctx+0x4B8 band object' \
  build/linux-kbuild/waves/round245-pinned/box-out.log \
  build/linux-kbuild/waves/round247-setmaconce/box-out.log

# the firmware windows used in this report (Thumb; CA = file + 0x40000)
rizin -q -b 16 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true -m 0x40000 \
  -c 's 0xa4fc8; pd 20; echo ---; s 0xf4f48; pd 12; echo ---; s 0xbc870; pd 20; echo ---; s 0x8f880; pd 60; echo ---; s 0x8f7f0; pd 12' \
  /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
# inside rizin: pxw 4 @ 0xa4ff4 (0x15ca08); pxw 4 @ 0xf4f60 (0x174bf0); pxw 4 @ 0x943c8 (0x170e28)
```

## 11. Limits

* Host-only static audit; no device read was made. All live values are [U] until the Q3 pass.
* The driver tree was being edited concurrently by task-18 (files 18:01-18:07); this audit
  grades the plan and the snapshot named in the header. Re-run `tools/v_addr_re.py` after the
  implementer's fixes: the 3 FAILs are the acceptance test.
* Band1 has no bench observation at all; every band1 value claim is [I]/[U].
* The forbidden-write CA 0x400392F0 and the RC-misc window are safety constraints, not address
  candidates; no read targets them.
* The g1-id13 "auth class" is an arithmetic/size class; its semantic attribution to the
  client's auth requires the on-air observer precondition (round-87) - not re-litigated here.
