# A7 — the PHASE2 read-only RX attribution instrument + the pair-B constant fix + the g1-id13 size census

**Agent:** i1-rxattrib (implementer), shared task **task-18**. **Date:** 2026-12-02 (repo clock).
**Mode:** HOST-ONLY (no device contact of any kind: no rsh/rscp/ping/UART/TFTP/fire; no git).
**Write scope:** `/home/shibbityshwab/stockparity/tree` (sole writer) + this lane's files under
`next/trackA/`. **Pre-edit baseline copy:** `/home/shibbityshwab/stockparity/tree.phase2base`
(copied with `cp -a` BEFORE the first edit; its module pin is the A5 accepted line
`65137ebd…`, 1,850,040 B, 93 params).
**Sources read first:** `next/MASS-ULTRAWORK-OPERATION.md`, `TOOLING.md`,
`next/FIRE-QUEUE.md` (Q1/Q2/Q3), `next/trackB/B1-mac-filter.md`,
`next/verification/V-B1.md`, `next/verification/V-B2.md`, `next/trackC/C1-writer.md` §7,
`next/trackA/A5-stock-setmac-once.md`, and for this revision
**`next/verification/V-ADDR.md`** (all 12 warnings W1-W12 / corrections C1-C9), and for the final revision
**`next/verification/V-I1.md`** (its publish-blocking C1 slot-row placement and C2 stale-comment
corrections are applied here; its C3/C4 items are Lead-owned doc/pin updates).

Grades: **[V]** re-derived this operation from a named local artifact/source with a command;
**[V\*]** a committed lane/bench datum cited, not re-derived here; **[I]** inference;
**[U]** needs a device read / a fire.

---

## 0. THE ANSWER (one paragraph)

Three host-only changes are implemented, built, host-tested and packaged as the tracked
text-only patch `0002-rx-attrib-instrument.patch` (`74eae4e8…`, 41,660 B, 8 files):
(1) the pair-B readback bug is fixed by two explicit constants
`HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA=0x400420F4` / `…_B1_CA=0x400620F4` (the old code added
`+0xF4` to a chain base that already ends in `+0xEC`, reading the FALSE word
`0x400421E0`/`0x400621E0`); the probe now logs pairA and pairB, word0 and word1, for both
bands, and the `set_mac_twice` pair-A read stays `base+0x04`; (2) a new read-only
`DEVICE_ATTR_RO(rx_attrib)` puts the whole Q3 attribution pass into ONE `cat` with the
V-ADDR + V-I1 corrections applied (the band-object **head word is a list head, not a pointer** and
carries no expectation; the only 0x174BF0 expectation is `rxctx@+0x1A00`; the device control
**register** is printed without an expectation while the **pointer** word
`u32[rxctx+0x2CC]` keeps the 0x40080800/0x400B0800 expectation; the counter ladder is derived
from `rxctx+0xCC0`, not hardcoded; slot/table loops run only on the exact decoded bases;
the last-auth snapshot is read ts→fields→ts and flagged if it changed mid-read; a
`windows_programmed` guard, no writes, no lock, bounded loops); (3) the free g1-id13 RX-size
census — after the V-ADDR blocker fix — runs at the **TOP of `hi5622_hcc_deliver()`**
(`hcc.c`) **before the ap_mlme/mgmt dispatch**, so it counts **every** id13 frame on the
accepted `AP_MLME=1` fire line (the MLME claims management MPDUs and
`hi5622_mgmt_deliver()` is never reached for them); it prints `id13_events / auth30 /
probe191 / frame-length buckets / min/max wire_len` in the existing `mgmt:` line of
`cfg80211_status`. The pure logic (size classifier, bucket histogram, last-auth snapshot
decode + MAC format, pair-B constant assertions) lives in `hi5622_mgmt_logic.c/.h` and is
host-KAT-covered (**85/85**); the accepted-line KAT is unchanged (**116/116**) and the A5 KAT
passes (**75/75**). The build is clean and deterministic (**CC=63, 0 warnings, params=93**;
module `c7ca788a…`, 1,866,360 B; strip-debug `f854311c…`, 536,000 B) and the patch applies
cleanly to a fresh `tree.phase2base` and reproduces the built sources exactly. Nothing was
written to any device by this work; the live values the instrument will show remain **[U]**
until the attended fire.

### 0.1 V-ADDR audit compliance (every demanded item)

| V-ADDR item | fix in this revision | evidence |
| --- | --- | --- |
| **W1/C3 (BLOCKER)** census starved at AP_MLME=1 | census helper moved into `hi5622_mgmt.c/.h` and called ONCE at the TOP of `hi5622_hcc_deliver()` (hcc.c) before `hi5622_ap_mlme_deliver()`/`hi5622_mgmt_deliver()`; the old `hi5622_mgmt_deliver()` call was removed (single authoritative site, no double count) | `evidence/A7-census-wiring.txt`; KAT source-order checks (85/85) |
| C1 band0 head-word expectation | band0/band1 print `head=0x… (band-VAP list head; not a pointer)` with no expectation; only `rxctx@+0x1a00` expects 0x00174BF0 (band1 0x00175A18 [I]) | `hi5622_cfg80211.c` show; module strings; report §2.3 |
| C2 control-word expectation | the per-band line prints `ctrl reg 0x40080800=0x… (control register; value not the pointer)` with no expectation; the POINTER word `u32[rxctx+0x2CC]` keeps the 0x40080800/0x400B0800 expectation on the band row | same; report §2.3 |
| C4 stale CPU-offset plan wording | no subtraction wording remains in the report/claims/code comments: firmware-CPU addresses are passed to `hi5622_fw_ram_read()` AS-IS (host phys = 0x40000000+0x6b8000+cpu) | report §2.2; grep over A7 files |
| W6 counter ladder | resolved from `rxctx+0xCC0/0xCC4/0xCCC`, only when `rxctx == 0x174BF0` (band0) / `0x175A18` (band1 [I]); aligned words only | module strings; report §2.3 |
| W7 exact bases | slot/table loops run ONLY for `chain in {0x40042000,0x40062000}` and `table in {0x40044000,0x40064000}`; another nonzero base prints `UNEXPECTED … - no reads`; zero prints `SKIPPED` | module strings; code §2.1 |
| W8 non-atomic snapshot | ts is read before and after seq/SA/dur; mismatch flags `SNAPSHOT CHANGED during read - NOT trustworthy` | module strings; code §2.1 |
| W11/W12 labelling | `auth30` documented as an **auth-shaped 30-B class counter** (also a 30-B auth response / canned keepalive), `probe191` as a **sample** not the probe class; on-air observer + `KEEPALIVE_MS=0` preconditions explicitly retained; no "proof of delivery" wording in A7 | report §3.2/§6 |
| W2-W5, W9, W10 | head expectation removed (W2), control fixed (W3), CPU-as-is (W4), aligned-word extraction kept for gate/ladder/snapshot (W5), read-only/no-lock/no-param/no-file kept (W9), band1 kept `[informational]/[U]` (W10) | KAT source checks + module strings |

| **V-I1 C1** (publish-blocking output) | slot rows are printed ONLY inside the `chain_ok[band]` branch and RX-mode rows ONLY inside the `rxtab_ok[band]` branch; a SKIPPED/UNEXPECTED base emits its explanatory line and NO zero-filled data rows (output otherwise identical) | show function; report §2.3 |
| **V-I1 C2** (publish-blocking stale comment) | `hi5622_mgmt_logic.h` §2d reworded to the verified facts: 24 distinct id13 wire totals; `wire_len = 60 + 802.11 frame_len`; a 30-B frame (wire 90) is AUTH-SHAPED only (also a 30-B auth response / canned keepalive); the census is a localiser not proof; on-air observer + `KEEPALIVE_MS=0` apply; A7/claims wording harmonised | header source; report §3.2 |
| FIRE-QUEUE conflation wording | the Lead's re-integrated `FIRE-QUEUE.md` (mtime 18:11) no longer contains the band-object "expect 0x174BF0" conflation; **I left that shared doc untouched** (Lead-owned) | report §5 note |

---

## 1. PART 1 — the pair-B constant fix (read-only evidence line)

### 1.1 The bug (`[V]` source re-read)

`hi5622_vap_set_mac.h` defines the chain block base (the pair-A word0 CA)
`HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 = 0x400420ecu` (`_B1 = 0x400620ecu`) and the old offset
`SMAC_IDX0_HI_OFF = 0x00f4u`. The post-set_mac probe read pair B as
`CHAIN_B0 + 0x00f4 = 0x400421E0` (band1 `0x400621E0`) — a wrong word — because `+0xF4` is
the pair-B offset **inside the slot**, not from the `+0xEC` base (TrackB-1 §3.2, V-B1 claim 3,
re-confirmed by V-ADDR §5). That wrong word read 0 and printed the FALSE `pair B=0` on every
round-242..247 boot.

### 1.2 The fix (`[V]`; source line numbers of the patched tree)

| item | before | after |
| --- | --- | --- |
| constants | `SMAC_CHAIN_B0=0x400420ec`, `SMAC_IDX0_HI_OFF=0x00f4` | `PAIR_B0_CA=0x400420f4`, `PAIR_B1_CA=0x400620f4`, `PAIR_B_W1_OFF=0x0004`; `HI_OFF=0x0004` (pair-A word1) — `hi5622_vap_set_mac.h:123-135` |
| probe pair-A word0/1 | `CHAIN_B0` only | `CHAIN_B0` + `CHAIN_B0+HI_OFF` (= `0x400420F0`), band1 likewise — `hi5622_scan.c:2251-2257` (band1 `:2265-2271`) |
| probe pair-B word0/1 | `CHAIN_B0+0xF4` = 0x400421E0 (wrong) | `PAIR_B0_CA` + `PAIR_B0_CA+PAIR_B_W1_OFF` (= `0x400420F4/0x400420F8`), band1 likewise — `hi5622_scan.c:2258-2271` |
| dmesg label | `smac band%u idx0=… band1=…` | `smac band%u pairA idx0=… pairB idx0=… \| band1 pairA idx0=… pairB idx0=…` — `hi5622_scan.c:2300-2305` and the `set_mac_twice post2` line `hi5622_scan.c:2783-2788` |
| `hi5622_scan_set_mac_twice_obs` | `base + HI5622_SET_MAC_TWICE_SMAC_F0_OFF` (= `base+0x04`) | unchanged semantics (pair-A word1), now defined as `HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF` (`0x04`) with an explicit "NOT pair B" comment — `hi5622_scan.c:2418-2421` + `:2521-2536` |

**Brief correction (V-ADDR C6 agrees).** The task brief's second "pair-B read site"
`hi5622_scan_set_mac_twice_obs` (~2504-2515) is **pair-A word1** (`base + 0x04 =
0x400420F0`), already correct; it was left as pair A. The only mis-addressed site was the
probe. (V-ADDR §5 confirms the pair-B fix constants/read sites are correct.)

**Expected bench values (`[V\*]` TrackB-1 §2.1/§3.1 + the round-86 direct read).** For the
bench MAC `02:00:68:69:35:01` the encoding is pair word0 `rev16(mac[0..1])=0x00000200`,
word1 `rev16(mac[2..3])<<16|mac[4]<<8|mac[5]=0x68693501`; the round-86 direct `bar0read3`
read both pairs present at band0 idx0 as `0x00000200/0x68693501`. The fixed line therefore
must print `pairB idx0=0x00000200/0x68693501` on a correct boot, not `0x00000000`.

**Default-path impact:** the probe is the existing read-only post-set_mac evidence path (it
runs only after the key-0x0000 post that the accepted line already sends); it now performs 8
device reads instead of 4 and the log text changed — no wire byte, no firmware-RAM write, no
new frame. `hi5622_scan.c` still has the accepted line's **12** `hi5622_fw_ram_write()` and
**29** `hi5622_frame_post()` call sites (`[V]` `evidence/A7-readonly-source.txt`; also
enforced by the unchanged A5 KAT).

---

## 2. PART 2 — `DEVICE_ATTR_RO(rx_attrib)`: the one-cat Q3 attribution pass (V-ADDR-corrected)

### 2.1 What was added (`[V]`)

| item | value |
| --- | --- |
| attribute | `rx_attrib` (read-only), registered once in `hi5622_cfg11_attrs[]` beside `cfg80211_status` — `hi5622_cfg80211.c` attr list |
| show function | `rx_attrib_show()` (`hi5622_cfg80211.c`; ~250 lines); `DEVICE_ATTR_RO(rx_attrib)` |
| new .c files | **none** (CC stays 63) |
| new module params | **none** (params stay 93) |
| writes | **none**: the show region contains 0 `writel(`/`writeb(`/`writew(`/`hi5622_fw_ram_write(`/`hi5622_reg_write` tokens (KAT-enforced) |
| locks | **none**: 0 `mutex_lock(` in the region; the attribute cannot deadlock the AP/scan lock |
| guard | `if (!ctx \|\| !ctx->windows_programmed) return sysfs_emit(buf, "rx_attrib: windows not programmed; no reads\n");` — no device read is attempted |
| bounds | 2 band iterations × {1 head + 1 published + 1 chain + 1 table + 1 ctrl-pointer + 4 snapshot + 1 snapshot-ts-recheck = 10 reads}; slot loop 16×4 reads/band and RX-mode 16 reads/band, each **only** on the exact decoded base; counter ladder 3 reads/band only when rxctx matches exactly; all counts compile-time constants |
| address policy | reads go through `hi5622_fw_ram_read()` (firmware-RAM region 5, range-checked) and `hi5622_reg_read_ca()` (six inbound regions, range-checked); the fixed band-control register reads are the only raw device CAs and are decoded constants; **no /dev/mem** |

### 2.2 Address convention (V-ADDR C4/W4) (`[V]`)

Firmware-CPU addresses are passed to `hi5622_fw_ram_read()` **as-is**; that helper maps
`bar0 + 0x6b8000 + cpu` (`transport.c`), i.e. **host phys = 0x40000000 + 0x6b8000 + cpu**.
This is the only convention used in the code and in this report; no CPU-offset subtraction
exists in the implementation. Un-4-byte-aligned u8/u16 fields are read through their enclosing aligned
u32 (Device memory must not be accessed unaligned): the auth-gate byte `0x171329` = byte 1 of
the word at `0x171328`; the counter ladder bytes = bytes of the aligned words at
`rxctx+0xCC0/0xCC4/0xCCC` (`0x1758B0/0x1758B4/0x1758BC` for band0); the last-auth SA is
re-assembled from the aligned words at `bandobj+0x1AC8` and `+0x1ACC` (byte fields
0x15E4D2..0x15E4D7).

### 2.3 Exact output (format strings from the built module, `[V]`; expected values `[V\*]/[I]`)

`cat /sys/bus/pci/devices/0000:00:00.0/rx_attrib` prints (line breaks added for readability;
the device output is one long conventions line + one line per row, slot rows wrap 4 slots):

```
rx_attrib: READ-ONLY RX attribution (hi5622_cfg80211.c; no writes, no /dev/mem; no lock).
  CA: dev=IO CA (host phys=CA+0x3b8000); cpu=fw-RAM CA
  (host phys=0x40000000+0x6b8000+cpu; hi5622_fw_ram_read takes cpu AS-IS).
  ZERO/OUT-OF-RANGE => window/boot state WRONG, never data. pairB consts=OK|WRONG
band0 bandobj cpu=0x0015ca08 head=<w> (band-VAP list head; not a pointer)
  rxctx@+0x1a00=<w> (expect 0x00174bf0) ctlptr@+0x2cc=<w> (expect 0x40080800)
band1 bandobj cpu=0x0015e570 head=<w> (band-VAP list head; not a pointer)
  rxctx@+0x1a00=<w> (expect 0x00175a18 [I]) ctlptr@+0x2cc=<w> (expect 0x400b0800 [I]) [informational]
band0 lastauth (cpu ts 0x15e4cc / seq 0x15e4d0 / SA 0x15e4d2 / dur 0x15e4d8):
  ts=<u32> seq=<u16> sa=<mac> dur=<u16> [stable] | [SNAPSHOT CHANGED during read - NOT trustworthy]
band1 lastauth (cpu ts 0x160034 / seq 0x160038 / SA 0x16003a / dur 0x160040; informational):
  ts=<u32> seq=<u16> sa=<mac> dur=<u16> [stable] | [SNAPSHOT CHANGED during read - NOT trustworthy]
authgate chip+0x501 cpu 0x171329=<u8> (expect 0x02)
b0 ctr rxctx+0xcc0 (cpu 0x1758b0/0xcc4/0xccc): cc0=<u> cc1=<u> ccc=<u> ccd=<u> cc5=<u> cce=<u>
b1 ctr rxctx+0xcc0 ... [informational]   (or "SKIPPED (rxctx != expected [I])")
c2 regs cpu 0x17d398=<w> (expect 0x00000060) 0x17d4f4=<w> (expect 0x000b54c9)
  0x17d50c=<w> (expect 0x000b54bd)
b<0|1> chain dev base=<w> (expect 0x40042000|0x40062000) mode+0x50=<w> mode+0x54=<w>
  ctrl reg 0x40080800|0x400b0800=<w> (control register; value not the pointer)
  | "UNEXPECTED (expected …; NOT the decoded chain base) - no slot/mode reads"
b<0|1> slot 00..03 A0/A1/B0/B1: 00=<a0>/<a1>/<b0>/<b1> …  (4 lines/band, 16 slots)
b<0|1> rxmode table=<w> (expect 0x40044000|0x40064000) words +0x54:+0x40*i: <16 u32>
rx_attrib: END (read-only; 2 bands, slot loops bounded to 16)
```

(Measured worst-case length by simulating the exact format strings with maximal values:
**3,818 B** < one PAGE_SIZE — the sysfs read is never truncated in normal operation.
`[V]`)

**V-I1 C1 output placement:** the slot rows are emitted ONLY inside the `chain_ok[band]`
branch and the RX-mode rows ONLY inside the `rxtab_ok[band]` branch; a `SKIPPED` or
`UNEXPECTED` base prints just its explanatory line — never zero-filled rows that could be
misread as data. On a valid base the output is unchanged.

| field | live source (convention) | expected value / interpretation |
| --- | --- | --- |
| band0 band object HEAD | fw cpu `0x15CA08` (phys 0x40814A08) | **no expectation**: this is the band-VAP **list head** (count byte `u8[+0x12]`, module entries) — a nonzero value is not evidence of anything (V-ADDR C1/C5/C8) |
| band0 published per-link (rxctx) | fw cpu `bandobj+0x1A00` = `0x15E408` (phys 0x40816408) | **0x00174BF0** (`[V\*]`; V-ADDR §1 row 2) |
| band0 ctlptr (pointer) | fw cpu `rxctx+0x2CC` = `0x174EBC` (phys 0x4082CEBC) | **0x40080800** (`[V]`; V-ADDR §1 row 17) |
| band1 band object HEAD / rxctx / ctlptr | fw cpu `0x15E570` / `0x15FF70` / `rxctx+0x2CC` = `0x175CE4` (phys 0x4082DCE4) | head informational; rxctx **0x00175A18** and ctlptr **0x400B0800** are decode-derived **[I]** (never bench-read) |
| band0 lastauth ts/seq/SA/dur | fw words `0x15E4CC` (u32 ts), `0x15E4D0` (u16 seq + SA[0..1]), `0x15E4D4` (SA[2..5]), `0x15E4D8` (u16 dur); CA byte start 0x15E4D2 | **SA == client MAC + recent ts + [stable]** => the auth reached the host-route mgmt processor 0x8F77C; zero/stale => it never did; a `SNAPSHOT CHANGED` flag voids the SA conclusion for that read (V-B2 corrected pack + V-ADDR W8) |
| band1 lastauth | fw words `0x160034/0x160038/0x16003C/0x160040` | informational; never bench-read **[U]** |
| chip auth gate | u8 at fw cpu `0x171329` (byte 1 of word `0x171328`) | **0x02** = the auth dup/rate block was armed at boot (V-B2; V-ADDR row 10) |
| counter ladder | aligned words at `rxctx+0xCC0/+0xCC4/+0xCCC` = band0 CPU `0x1758B0/0x1758B4/0x1758BC`; only when rxctx is exactly 0x174BF0 (band0) / 0x175A18 (band1 [I]) | C1 §7 decision ladder: +CC0 only => record/descriptor never reached 0xBA1C8; +CC1 with CC5/CCC/CCD zero => builder/forwarding decision; +CCE => producer post failure (V-ADDR W6) |
| chain base | fw cpu `rxctx+0x2A0` (band0 CPU 0x174E90, phys 0x4082CE90) | **0x40042000** (`[V\*]` bench pair-A at 0x403FA0EC) / band1 **0x40062000** [I]; a nonzero other value makes the row print UNEXPECTED and skips the slot/mode loops (W7) |
| mode words | dev CA `chain+0x50`, `chain+0x54` | bench band0: **0xF3BD027B / 0x00000002** (`[V\*]` round-86 descriptors, not expectations); band1 never read **[U]** |
| 16 slots × 4 words | dev CA `chain + idx*0x80 + {0xEC,0xF0,0xF4,0xF8}`, idx 0..15 | bench band0 idx0 pairA/pairB word0/1 = **0x00000200/0x68693501** (`[V\*]` round-86); band1 idx0 pair-A **word0 = 0x00000605** factory-MAC encoding (`[V\*]`), everything else band1 **[U]** |
| 16 RX-mode words | dev CA `table + 0x54 + i*0x40`, table = fw cpu `rxctx+0x2A4` | band0 table **0x40044000** (`[V\*]` bench word 0x14000809 at 0x403FC054); band1 **0x40064000** [I], never read **[U]** |
| band control REGISTER | dev CA `0x40080800` (band0) / `0x400B0800` (band1) | **no expectation** (C2): band0 read **0x0** on the committed 2026-11-28 15:45 boot (`[V\*]`; band-select, not RX enable); band1 never read **[U]** |
| C2 registration words | fw cpu `0x17D398`, `0x17D4F4`, `0x17D50C` | **0x00000060**, **0x000B54C9**, **0x000B54BD** (FIRE-QUEUE Q3.5; live **[U]**) |

**Interpretation rule (fail-closed, printed in the attribute):** a ZERO or out-of-range value
means the iATU windows or the boot state are wrong — it is **never data**. A zero chain/table
base prints `SKIPPED` and skips the loops; a nonzero-but-different one prints `UNEXPECTED`
and skips them; a zero band object/rxctx means the probe is not looking at a programmed boot.

---

## 3. PART 3 — the free g1-id13 RX-size census (dispatch-independent after V-ADDR W1/C3)

### 3.1 Where it runs (`[V]`; the blocker fix)

At the **TOP of `hi5622_hcc_deliver()`** (`hcc.c`, immediately after the `ctx->hcc` check
and **before** `hi5622_scan_deliver()`, `hi5622_ap_mlme_deliver()` and
`hi5622_mgmt_deliver()`). The helper `hi5622_mgmt_id13_census(hdr, wire_len)` is exported
from `hi5622_mgmt.c/.h`; it filters `(hdr[0] & 0x0F) == HIMG_RX_GROUP (1)` and
`hg_get16(hdr+6) == HIMG_RX_ID (13)` itself and only updates counters. It has **exactly one
call site** and the old `hi5622_mgmt_deliver()` call was removed, so every id13 frame is
counted exactly once.

**Why this is the only correct site (`[V]` source read; V-ADDR C3):** the accepted fire line
runs **`AP_MLME=1`** (`build/lineA-box.sh`, `build/assoc-final-fire-lineA.sh`).
`hi5622_hcc_deliver()` calls `hi5622_ap_mlme_deliver()` first; that function checks
group/id and then, for a management MPDU, does `hap.rx_queued++` and `return 1` — the
legacy hooks (including `hi5622_mgmt_deliver()`) are **not called** for it. A census living
in `hi5622_mgmt_deliver()` would therefore read **0** on the decisive AP_MLME=1 boot
(exactly the Q2/T2 events). Both receive paths (`d2h.c:364`, `service.c:307`, plus
`hi5622_dp_txrx.c:1509`) call `hi5622_hcc_deliver()`, so the top of that function sees
every frame. Full evidence: **`evidence/A7-census-wiring.txt`** (hcc dispatch excerpt,
`hap.rx_queued++`/`return 1` excerpt, single-call-site census, both receive-path callers).
This is a **source-level** proof; the live "id13_events moves during a probe burst at
AP_MLME=1" confirmation is **[U]** until the attended fire.

### 3.2 Classification (`[V]`; pure functions in `hi5622_mgmt_logic.c`)

`wire_len = 60 + 802.11 frame_len` (equivalently `frame_len = wire_len - 60`; the 60-byte
HCC prefix is the 12-byte header + 48-byte RX info, `HIMG_RX_FRAME_OFF`). Guard:
`wire_len < 60` or `wire_len > 0xffff` (the HCC total is a
u16) is refused and counted as `b_other`; `wire_len == 60` is allowed and gives
`frame_len == 0` -> `b_other`.

- `auth30`: exactly 30-byte frames — the **auth-shaped** 30-B class. V-ADDR W11: a 30-B
  frame is auth-shaped in **both** directions (a 30-B auth response and the historic canned
  keepalive are also 30 B), so this is a **counter/localiser, not proof of delivery**. The
  on-air observer and `KEEPALIVE_MS=0` fire preconditions stay in the fire queue.
- `probe191`: exactly 191-byte frames = wire_len 251 — a **sample**, not the probe class:
  the archive has 24 distinct g1-id13 totals (probe size varies with the IEs); the bucket
  histogram is the class instrument (V-ADDR §4/W12).
- frame-length bucket histogram: `b24_39` (24-39 B, includes the 30-B auth),
  `b40_79`, `b80_159`, `b160_511` (includes 191 B), `b_other` (<24, >511, or guard);
- `min_wire` / `max_wire` over all id13 events.

A **correction to the Lead refinement's KAT example (`[V]` arithmetic):** "frame_len 191 ->
B80_159" is impossible with the stated ranges; 191 falls in `b160_511`. The KAT asserts
`191 -> B160_511` (and the 251-B wire node is still counted by the dedicated `probe191`
sample counter). All other requested cases are exact: 30 -> AUTH30, 42 -> B40_79,
24 -> B24_39, 600 -> b_other, wire 60 -> frame 0 -> b_other, wire 59 -> guard,
wire > 0xffff -> guard.

### 3.3 Exposure in the existing status line (`[V]`)

`hi5622_mgmt_status()` (printed by `cfg80211_status`) appends to the `mgmt: …` line:

```
| id13_events=<u> auth30=<u> probe191=<u> b24_39=<u> b40_79=<u> b80_159=<u>
  b160_511=<u> b_other=<u> min_wire=<u> max_wire=<u>
```

Kernel counter names: `rx_id13_events`, `rx_id13_auth30`, `rx_id13_probe191`,
`rx_id13_b24_39`, `rx_id13_b40_79`, `rx_id13_b80_159`, `rx_id13_b160_511`,
`rx_id13_other`, `rx_id13_min_wire`, `rx_id13_max_wire` (`hi5622_mgmt.c` state).
Interpretation (V-ADDR W11/W12): a nonzero `auth30` means the firmware delivered an
**auth-shaped 30-B mgmt frame** to the host path; it does not by itself prove the client's
auth (direction/keepalive ambiguity). The delivery/subtype lines
(`mgmt RX delivered (subtype 0x0b …)`, `rx_events/delivered`) and the on-air observer
disambiguate; the census localises where to look.

---

## 4. Build, KAT, patch — final pins and verification (`[V]`)

### 4.1 Build (clean, deterministic; `bash tools/build.sh <dir>` twice)

| pin | value |
| --- | --- |
| build counts | **CC=63, warnings=0, errors=0, params=93** (no new .c; no new param) |
| module (kbuild output `tree/hi5622_wifi.ko`) | **sha256 `c7ca788a2bc9706b8bbdbfebbeaee8555657cc3d3621a9dc1abdc49e6a05e5a6`, 1,866,360 B**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| unstripped deploy artifact `artifacts/hi5622_wifi.stockparity.ko` | same sha256, 1,866,360 B |
| **strip-debug artifact** `artifacts/hi5622_wifi.stockparity.strip-debug.ko` | **sha256 `f854311cebcb5a5ba890e9c036d477bf84b16d1543cad53e9d19d808bdf79a40`, 536,000 B**, symtab 3,639 symbols, 93 params, `.symtab/.strtab` kept |
| determinism | two independent clean builds to separate log dirs gave **identical** module + strip-debug sha256 — `evidence/A7-build-determinism.txt` |
| pre-edit baseline | `tree.phase2base/hi5622_wifi.ko` = `65137ebd…` (A5 accepted build), 93 params |
| symbols in the module | `rx_attrib_show` (t), `dev_attr_rx_attrib` (d), `hi5622_mgmt_id13_census`, `himg_id13_size_class`, `himg_auth_snapshot_decode`, `himg_mac_to_str`, `himg_vap_set_mac_pairb_constants_ok` (T) — `evidence/A7-pins.txt` |

`tools/build.sh` was **not** changed (EXPECT_CC=63/EXPECT_PARAMS=93 remain correct).

### 4.2 Host KAT — `bash tools/run-kat.sh` (`[V]`)

```
stockparity host KAT:               116 passed, 0 failed  (accepted line, UNCHANGED)
stock_setmac_once host KAT:          75 passed, 0 failed  (TrackA-5, PASS)
PHASE2 rx-attrib host KAT:           85 passed, 0 failed  (NEW; 84 behaviour checks + the pinned count assertion)
KAT compile: PASS (0 warnings)   TrackA-5 compile: PASS   PHASE2 compile: PASS
```

The new KAT source is tracked: `next/trackA/tools/stockparity_kat_rx_attrib.c`. It compiles
the SAME portable source the module compiles (`hi5622_mgmt_logic.c`) with
`-Wall -Wextra -Werror` and asserts: the pair-B constants (including that the historic
`+0xF4` arithmetic is `0x400421E0/0x400621E0` and is NOT the pair-B CA), the classifier and
bucket cases, the last-auth snapshot decode/re-assembly and MAC formatting, the read-only
source property of `rx_attrib_show()` (no write/lock tokens; guard and bounded-loop
constants), **the V-ADDR C3/W1 census wiring (census call in `hcc.c` exists once and precedes
`hi5622_ap_mlme_deliver()` and `hi5622_mgmt_deliver()`; `hi5622_mgmt.c` has only the
definition; the helper is declared in `hi5622_mgmt.h`)**, every status counter name, the
pair-B read-site wiring, and the "no `rx_attrib` module param" property. The `run-kat.sh`
third block is a LOCAL lane-tool change (untracked, same convention as A5); the tracked
deliverables are the patch and the KAT source.

### 4.3 Tracked text-only patch (`[V]`)

| field | value |
| --- | --- |
| path | `next/trackA/patches/0002-rx-attrib-instrument.patch` |
| sha256 | **`74eae4e87d41485e7875d59dff5eefa7518764c1950fb32ab5ac36a3c4cfd149`** |
| size / lines | 41,660 B / 893 lines, text only (no binary hunks) |
| files | `hcc.c`, `hi5622_cfg80211.c`, `hi5622_mgmt.c`, `hi5622_mgmt.h`, `hi5622_mgmt_logic.c`, `hi5622_mgmt_logic.h`, `hi5622_scan.c`, `hi5622_vap_set_mac.h` (8; no new files) |
| generation | `diff -Nur` of `tree.phase2base` -> `tree` excluding build products (`*.o .*.cmd *.ko *.mod *.mod.c *.mod.o modules.order Module.symvers .tmp_versions`), normalised to `a/`/`b/`, raw diff command lines dropped |
| verification | `patch -p1 --dry-run` **clean on a fresh copy of `tree.phase2base`** (all 8 files OK); a real apply + full source comparison against the built tree reports **SOURCE-DIFF LINES = 0 (SOURCES_IDENTICAL)**; both sides' source sha256 in `evidence/A7-patch-verify.txt` |

Edited source pins: `hcc.c 0d893fbe…`, `hi5622_cfg80211.c de38f1ae…`, `hi5622_mgmt.c
c38b4205…`, `hi5622_mgmt.h 8ebd5e76…`, `hi5622_mgmt_logic.c 399ab5fa…` (unchanged),
`hi5622_mgmt_logic.h 1f3ba796…`, `hi5622_scan.c 3ce03e23…`, `hi5622_vap_set_mac.h
902e6e67…` (full hashes in `evidence/A7-pins.txt`).

---

## 5. How this feeds FIRE-QUEUE Q1/Q3 (`[I]` on the queue bookkeeping; `[V]` on the fields)

**Q3 becomes ONE sysfs read.** After this patch the entire read-only Q3 attribution pass is:

```
cat /sys/bus/pci/devices/0000:00:00.0/rx_attrib
cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status      # + the new id13 census line
```

| old Q3 item | now provided by | bar0read helper still needed? |
| --- | --- | --- |
| Q3.1 B2 last-auth snapshot (both bands) + auth-gate byte `0x40829329` | `rx_attrib` `band0/band1 lastauth` + `authgate` rows (stability-flagged) | **No** |
| Q3.2 B1 mac-filter probe pack: band object head/published word, both bands' 16 slots × `+0xEC/F0/F4/F8`, mode words `+0x50/54`, 16-word RX-mode tables, controls, rxctx/ctlptr words | `rx_attrib` `b0/b1 chain`, `slots`, `rxmode`, `ctrl reg` rows (exact-base guarded) | **No** |
| Q3.3 C1 counter ladder `+0xCC0/CC1/CCC/CCD/CC5/CCE` | `rx_attrib` `b0/b1 ctr` rows (resolved from rxctx+0xCC0) | **No** |
| Q3.4 firmware log ring during the auth burst | **NOT replaced** — still the UART/ring drain; the census line is the counter-side echo of the same events | n/a (not a bar0read item) |
| Q3.5 C2 registration words `0x40835398 / 0x408354F4 / 0x4083550C` | `rx_attrib` `c2 regs` row | **No** |

So: **no Q3 item still needs the bar0read helper**; Q3.4 still needs the UART log (unchanged
precondition). The T2 free size census is now the driver's `cfg80211_status` counters
(dispatch-independent after the W1/C3 fix), with the UART grep as an optional cross-check.
**V-ADDR C1/C5:** the band-object head is a list head, not the `0x174BF0` pointer; the only
0x174BF0 datum is the published per-link word at `0x15E408` (phys `0x40816408`). The Lead's
re-integrated `FIRE-QUEUE.md` already dropped the old conflation wording; I did
not edit that shared (Lead-owned) doc. The Lead may also want its Q2 sentence for `auth30` to use
the same W11 wording ("auth-shaped counter; on-air observer + KEEPALIVE_MS=0 preconditions
decide"), since the archive has 24 distinct id13 wire totals and a 30-B frame is auth-shaped
only.

**Q1.** The Q1 PASS criteria include the post-read band0 chain pairs
`0x403FA0EC/F0/F4/F8 = 0x200/0x68693501`. The dmesg line now prints exactly those fields
correctly as `pairA idx0=… pairB idx0=…` (word0/word1), and `rx_attrib` can re-read the same
four words at every slot in the same boot without the bar0read helper. **Note for the Lead:**
this artifact (`c7ca788a…`, 93 params) supersedes the A5 artifact pin in FIRE-QUEUE Q1
(`138553e8…`); it contains the A5 rung unchanged plus this instrument, so the Q1 env line
(`STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=1`) still applies — the
Lead should update the Q1 pin and deploy this artifact for the next attended fire.

---

## 6. Limits and what remains [U]

1. **No device contact in this task:** every "expected value" above is a committed-lane datum
   (`[V\*]`) or a source-derived address mapping/arithmetic (`[V]`/`[I]`); the live values of
   `rx_attrib` and the id13 census are **[U]** until the attended fire.
2. The instrument is **diagnostics only**: a zero/out-of-range read means the windows/boot
   state are wrong and must not be interpreted as data (the rule is printed in the output).
   Non-exact chain/table bases are never read (UNEXPECTED/SKIPPED).
3. **Census semantics (V-ADDR W11/W12):** `auth30` is an auth-shaped 30-B class counter, not
   proof that the client's auth was delivered (a 30-B auth response / canned keepalive have
   the same size); `probe191` is a sample, not the probe class. The on-air observer
   (`DA=02:00:68:69:35:01`, subtype 0x0b) and `KEEPALIVE_MS=0` preconditions are unchanged
   and mandatory for interpretation.
4. **Census wiring is verified at the source level** (hcc dispatch before ap_mlme/mgmt, single
   call site, both receive paths call `hi5622_hcc_deliver()`). The live AP_MLME=1 check
   ("`id13_events` moves during a probe burst") remains **[U]** until the fire.
5. The **last-auth snapshot is non-atomic**: a torn read is flagged
   (`SNAPSHOT CHANGED during read`); a stable read with SA == client MAC + recent ts is the
   trustworthy witness, but the read is still a diagnostic, not a wire proof.
6. `band1` values are **informational/[U]**: the AP binds band0 on every decisive boot
   (`mctx+0x4B8 = 0x15CA08` `[V\*]`); a zero band1 read means "band1 not bound", not a fault
   (V-ADDR §6/W10). Band1 expectations 0x175A18/0x40062000/0x40064000/0x400B0800 are
   decode-derived [I], never bench-read.
7. The **required 30-B auth-frame on-air observer precondition** of the Q1/Q3 fire is
   unchanged and outside this patch; a fire without it is invalid (B1 §9, FIRE-QUEUE
   standing precondition).
8. **Optional item 4 (the `rx_audit=1` raw id13 audit, T3) was NOT implemented**, as the Lead
   permitted: params stay 93 for the Q1 fire, and the free census already localises the
   question. The V-ADDR report additionally suggests (optional) FC/SA capture for the auth30
   class — a candidate for that next-round default-off rung, not part of this patch.
9. Driver-hygiene note carried from V-ADDR C9: `HI5622_FW_RAM_CPU_HI` = 0x0217FFFF is larger
   than the region-5 window; the planned read set is unaffected (all CPUs <= 0x17D50C), but
   the helper bound is a latent driver issue, not fixed here.

---

## 7. Regeneration commands (host-only; no device)

```bash
# 1. build (pins + gates; run twice and compare sha256)
bash /home/shibbityshwab/stockparity/tools/build.sh build/linux-kbuild/waves/a7-verify/build-a
bash /home/shibbityshwab/stockparity/tools/build.sh build/linux-kbuild/waves/a7-verify/build-b
#    expect: CC=63 warnings=0 errors=0, params=93, ALL GATES PASS,
#            module sha256 c7ca788a… (1,866,360 B), strip-debug sha256 f854311c… (536,000 B)

# 2. host KAT (accepted 116 + A5 75 + PHASE2 85)
bash /home/shibbityshwab/stockparity/tools/run-kat.sh

# 3. patch regeneration + verification
cd /home/shibbityshwab/stockparity
diff -Nur -x '*.o' -x '.*.cmd' -x '*.ko' -x '*.mod' -x '*.mod.c' -x '*.mod.o' \
  -x 'modules.order' -x 'Module.symvers' -x '.tmp_versions' tree.phase2base tree > build/linux-kbuild/waves/a7-verify/raw.patch
# normalize to a/ b/ (drop 'diff -Nur' lines; '--- tree.phase2base/' -> '--- a/',
# '+++ tree/' -> '+++ b/') -> next/trackA/patches/0002-rx-attrib-instrument.patch
rm -rf build/linux-kbuild/waves/a7-verify/patch-base && cp -a tree.phase2base build/linux-kbuild/waves/a7-verify/patch-base
cd build/linux-kbuild/waves/a7-verify/patch-base
patch -p1 --dry-run < .../next/trackA/patches/0002-rx-attrib-instrument.patch
patch -p1 < .../next/trackA/patches/0002-rx-attrib-instrument.patch
diff -Nur -x '*.o' -x '.*.cmd' -x '*.ko' -x '*.mod' -x '*.mod.c' -x '*.mod.o' \
  -x 'modules.order' -x 'Module.symvers' -x '.tmp_versions' . ../../../..  # 0 lines

# 4. census-wiring proof (source level, the V-ADDR C3/W1 fix)
grep -n -B6 -A2 'hi5622_mgmt_id13_census(hdr, wire_len);' /home/shibbityshwab/stockparity/tree/hcc.c
grep -n 'if (!hi5622_ap_mlme_deliver(ctx, hdr, payload' /home/shibbityshwab/stockparity/tree/hcc.c

# 5. the fire readout (attended; outside this task)
cat /sys/bus/pci/devices/0000:00:00.0/rx_attrib
cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status
# plus the on-air observer and the firmware log ring (Q3.4) as before.
```

---

## 8. Artifacts written

| path | content |
| --- | --- |
| `next/trackA/patches/0002-rx-attrib-instrument.patch` | the tracked text-only driver patch (`74eae4e8…`, 8 files) |
| `next/trackA/tools/stockparity_kat_rx_attrib.c` | the tracked PHASE2 host KAT (85 checks incl. the pinned count) |
| `next/trackA/evidence/A7-build{10,11}-gates.txt`, `A7-build{10,11}.log`, `A7-build{10,11}.err` | the two final clean builds' stdout / make log |
| `next/trackA/evidence/A7-build-determinism.txt` | the two identical build pins |
| `next/trackA/evidence/A7-kat.txt` | the full host KAT run (116/75/85) |
| `next/trackA/evidence/A7-pins.txt` | module/artifact/patch/source/KAT-binary pins + module symbol/string proof |
| `next/trackA/evidence/A7-patch-verify.txt` | patch dry-run/apply + SOURCES_IDENTICAL + source shas |
| `next/trackA/evidence/A7-readonly-source.txt` | the read-only/no-lock token census of `rx_attrib_show()`, pure-module device-access count 0, scan.c write/post counts 12/29, params 93 |
| `next/trackA/evidence/A7-census-wiring.txt` | the V-ADDR C3/W1 proof: census call site before ap_mlme/mgmt, single call site, both receive paths, `hap.rx_queued++`/`return 1` excerpt |
| `next/trackA/A7-rx-attrib-instrument.md` | this report |
| `next/trackA/A7-claims.json` | machine-readable claims |
| local (untracked) | `/home/shibbityshwab/stockparity/tree.phase2base` (patch baseline), `tools/run-kat.sh` third-KAT block, `tools/host_kat_rx_attrib` |
