# A10 - the stock_setmac_once role byte: TRUE per-link dereference + LOG-ONLY interlock (the round258 false positive removed)

STATUS: host-only Phase-3 deliverable of lane wifi-emission-control, TrackA. The stock identity
rung's read-only probe now reads the TRUE per-link role byte - byte 1 of the word AT the per-link
pointer (the phase-2 observer passed the pointer word itself) - and never refuses the AP start on
it: the byte is printed and classified informational. The real refusals stay: an unreadable/zero
runtime mctx and a nonzero create-mode byte u8[mctx+0x3E9] (plus the pre-post
VAP-object-unresolvable safety check, which is not the role-byte condition). This document is a
phase report; the lane REPORT/EVIDENCE-INDEX/STATUS/ledger are integrated by the Lead. No
device contact, no fire, no commit/push happened in this phase.

## 1. Why (round258) and the observation defect fixed in the same patch

round258-phase2-stockonce armed `stock_setmac_once=1` and the interlock REFUSED the AP start
before the ONE key-0x0000 set_mac post, so no AP existed and the run is INVALID (it cannot be
read as an emission negative). The raw box log
(`build/linux-kbuild/waves/round258-phase2-stockonce/box-out.log:53-58`, also quoted in
`A8-bench-session.md` sec. 2) is:

```
cfg80211: stock_setmac_once: entry probe mctx=0x00119758 vap=0x00000000 gate3e9=0 per-link[+1]=0 (clean ...) - pass
cfg80211: stock_setmac_once: pre-post probe mctx=0x00119758 vap=0x01010f18 gate3e9=0 per-link[+1]=75 (dirty: ...) - REFUSED
cfg80211: start_ap REFUSED - stock_setmac_once=1: the read-only pre-post probe cannot prove the chain-A state (-5: dirty byte or unreadable mctx) - ...
```

The entry probe read 0 and the DEFINITIVE pre-post probe - after the key-0x0064 create, with the
VAP object resolved (0x01010f18) and the create-mode byte 0 - read 75 (0x4B), and the old
classifier refused (-EIO) on it. But that 75 was **not the role byte**: the phase-2 observer
assigned `obs->perlink_word = hi5622_fw_ram_read(ctx, mctx + 0x4B0)`, i.e. the PER-LINK
POINTER WORD, while the pure extractor reads bits 8..15 of that word as "the role byte". The
round258 boot classifier shows the pointer was 0x00174bf0, so the logged value is exactly
`(0x00174bf0 >> 8) & 0xff = 0x4B` - the pointer's own address bits. **The role byte was never
actually read**; the refusal was a false positive on garbage.

Phase 3 does BOTH:

1. **Fixes the observation** (`hi5622_scan_stock_setmac_once_observe()`): it still reads the
   per-link pointer u32[mctx+0x4B0] (kept in the new `obs->perlink_ptr`, printed in the dmesg
   line), and - only when that pointer is nonzero and inside the driver's firmware-RAM CPU
   window (the driver's own `hi5622_fw_ram_bar0()` range check) - does ONE additional read-only
   word `hi5622_fw_ram_read(ctx, perlink)`, stored as `obs->perlink_word`. The pure extractor
   then really sees byte 1 of the word AT the per-link (= `u8[perlink+1]`). A zero or
   out-of-window pointer leaves `perlink_word = 0`: the role byte is then "not observable", a
   plain logged pass, never guessed (the previous behaviour for that case is kept).
2. **Keeps the true role byte LOG-ONLY**: a nonzero true byte is a PASS with the explicit
   `informational` marker and is never a refusal. Rationale: a bench boot cannot be required to
   prove the byte either way - the old refusal was based on the pointer's bits, and the true
   byte's cleanliness has not been observed on any boot. The logged value is informational
   only.

The observer now reads (all read-only, armed path only): the module-table slot0/base, the
gate word u32[mctx+0x3E8], the VAP object u32[mctx+0x190], the per-link pointer
u32[mctx+0x4B0], and - conditionally - the word AT the per-link. No write, no new frame, no
posted-byte change.

## 2. What changed

| file | change |
| --- | --- |
| `hi5622_stock_setmac_once.h` | the observation contract: `struct hi5622_stock_setmac_once_obs` now carries `perlink_ptr` (the u32[mctx+0x4B0] pointer, dmesg only) and `perlink_word` (the u32 AT the per-link pointer; byte 1 = the role byte; 0 = not observable); the probe contract documents that the role byte is LOG-ONLY/informational and that its read is one bounded extra word; new `struct hi5622_stock_setmac_once_probe_result { int rc; unsigned int informational; }`; `hi5622_stock_setmac_once_probe()` takes that out-parameter. plan()/status-line contracts unchanged. |
| `hi5622_stock_setmac_once.c` | probe(): the nonzero per-link role byte sets `out->informational = 1` and returns 0 instead of -EIO; the refusals (NULL/unknown -EINVAL, mctx/VAP -ENODEV, gate3e9 != 0 -EIO) are unchanged. The probe verdict names an informational pass instead of "dirty role byte"; the armed-plan verdict says the role byte is log-only. Comments now state the true word-AT-the-per-link contract. |
| `hi5622_scan.c` | the observer dereferences the per-link pointer (ONE extra read-only word, only when nonzero and addressable) so the pure probe sees the TRUE role byte; the dmesg gate line prints both `per-link=0x%08x` and `per-link[+1]=%u`; a nonzero true byte logs `- PASS (the per-link role byte is informational-only on this firmware and is NOT a refusal)`; the pre-post and entry start_ap REFUSED messages name only the remaining conditions (create-mode byte / unreadable mctx / unresolvable VAP object) and say the role byte is never a refusal. The plan call and the sysfs status line are unchanged. |
| `next/trackA/tools/stockparity_kat_stock_setmac_once.c` | TrackA-5 KAT (A10 semantics): role byte 0x4B at PRE_POST -> rc 0 + INFO marker (the round258 case); entry role byte -> rc 0 + INFO marker (same condition); gate3e9=2 and gate3e9=1 -> -EIO (any nonzero create-mode refuses); mctx=0 -> -ENODEV; zero-output entry -> -ENODEV; VAP-object-zero -> -ENODEV; zero per-link word -> pass without INFO; NULL observation/result and unknown stage -> -EINVAL; verdict/log-contract checks. Count assertion 74 -> 86 core checks (87 total). **Unchanged by the dereference fix** (the pure helper/classifier is untouched and the KAT only zero-initialises the obs struct). |
| `stockparity/tools/run-kat.sh` (host tool) | the pinned message now says "the pinned 86 core checks + the count assertion" so the host tool and the KAT's own count assertion agree. Unchanged by the dereference fix. |
| `next/trackA/patches/0004-interlock-rolebyte-logonly.patch` | the tracked patch carries the COMPLETE A10 change (log-only semantics + true dereference) against the documented phase-2 pre-edit snapshot: `patch -p1` clean and reproduces the corrected tree byte-for-byte (A10-patch-verify.txt). |

The armed probe's dmesg now has these honest forms (the pointer and the byte are always printed):
```
... pre-post probe mctx=... vap=... gate3e9=0 per-link=0x00174bf0 per-link[+1]=0 (clean (create-mode 0, per-link role byte 0)) - pass
... pre-post probe mctx=... vap=... gate3e9=0 per-link=0x00174bf0 per-link[+1]=75 (informational (the per-link role byte is nonzero: LOG-ONLY on this firmware - it is NOT a chain-A discriminator and NEVER a refusal)) - PASS (the per-link role byte is informational-only on this firmware and is NOT a refusal)
... pre-post probe ... (dirty: u8[mctx+0x3E9] (the create-mode byte) is not 0) - REFUSED
```

## 3. The new semantics (pinned by the KAT)

| condition | stage | phase 2 | phase 3 |
| --- | --- | --- | --- |
| **observation: which word feeds the "role byte"** | both | pointer word u32[mctx+0x4B0] (wrong: bits 8..15 of the pointer; round258's 0x4B) | **word AT the per-link pointer (correct); ONE extra read-only word, only when pointer nonzero + in firmware-RAM window (CHANGED/fixed)** |
| runtime mctx == 0 / firmware-RAM window unreadable | both | -ENODEV refuse | **-ENODEV refuse (UNCHANGED)** |
| PRE_POST VAP object u32[mctx+0x190] == 0 | PRE_POST | -ENODEV refuse | **-ENODEV refuse (UNCHANGED)** - the key-0x0000 worker dereferences it with no NULL test; not the role-byte condition |
| u8[mctx+0x3E9] (create-mode) != 0 | both | -EIO refuse | **-EIO refuse (UNCHANGED)** - the set_mac worker's branch byte |
| per-link role byte (true u8[perlink+1]) != 0 | PRE_POST | -EIO refuse (on the pointer's bits) | **PASS + `informational` marker; byte printed; NEVER refuses (CHANGED)** |
| per-link role byte (true) != 0 | ENTRY | -EIO refuse (on the pointer's bits) | **PASS + `informational` marker (CHANGED)** - same single condition |
| per-link pointer word == 0 or out of window | both | pass, logged | pass, logged (`informational == 0`; role byte not observable) (UNCHANGED) |
| stock_setmac_once == 0 (default) | - | rung off | rung off (UNCHANGED; no extra device access) |
| stock_setmac_once > 1 / flow mismatch | - | -EINVAL before any frame | -EINVAL before any frame (UNCHANGED) |

## 4. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh` (EXPECT_CC=63, EXPECT_PARAMS=94) on
the pinned OpenWrt 6.18.60 luofu kernel tree; the toolchain is the pinned
`arm-openwrt-linux-muslgnueabi-` cross gcc.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, params=94, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE after the fix; module sha256 identical both times (`dfcf02b6...`); the saved build-1/build-2 modules are byte-identical (`cmp`). The shared module artifact was later rebuilt by A11 (read-only `authclass`), A13 (`poststate`), A15 (poststate item/stat extension), A16 (poststate W1/W2 witness rows), A18 (SMAC/mask witness rows), A19 (SMAC state-machine rows/corrections) and N1 (D2H witness pack); the current artifact pins are in the artifact rows below, while A10's own two-build record is `dfcf02b6...` / 1,869,984 B (evidence/A10-pins.txt) |
| tree module `tree/hi5622_wifi.ko` | **1,917,024 B, sha256 `17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25`** (shared post-A25 build; the A10-round build was 1,869,984 B / `dfcf02b6...`) |
| unstripped deploy artifact | same 1,915,556 B / sha256 as the tree module (build.sh copy, shared post-A25 build) |
| **strip-debug deploy artifact** (the fire wrapper's file) `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko` | **564,392 B, sha256 `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`** (shared post-A25 build; A10-round 538,056 B / `917ea716...`, A11-round 539,380 B / `19936416...`, A13-round 543,224 B / `0a8fc835...`, A15-round 544,604 B / `96c8eb2b...`, A16-round 546,660 B / `01f1cc6a...`, A18-round 549,496 B / `a6cfcafa...`, A19-round 550,692 B / `b1f4790d...`), 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| module param set | 93 (unchanged); `parm: stock_setmac_once:uint` (name/type/default 0 unchanged) |
| patch `patches/0004-interlock-rolebyte-logonly.patch` | sha256 `d15adc9a392bad6c29c6b5fc517469ff4bba1f323a8059cd781ec129c5e92065`, 27,970 B, 446 lines, 17 hunks, 3 files |
| patch base (documented phase-2 pre-edit snapshot) | scan.c `3ce03e23...`, setmac_once.c `def3a124...`, setmac_once.h `955049b4...` (full values in A10-pins.txt) |
| immediate pre-fix snapshot (A10-v1, before the dereference fix) | scan.c `590e2c1d...`, setmac_once.c `1ab843ab...`, setmac_once.h `1c2096d6...` (the fix delta alone: 10 hunks, 222 lines, sha256 `199ae574...`) |
| corrected tree sources | scan.c `2e8bd9b9...`, setmac_once.c `ec8a38b4...`, setmac_once.h `e80b45b3...` |
| TrackA-5 KAT source (tracked; compiled by run-kat.sh; UNCHANGED by the dereference fix) | `next/trackA/tools/stockparity_kat_stock_setmac_once.c` sha256 `95499e6af244758c61efec9fa3ff36b05a592c31e13bbca07ef0c669617a102d` |
| rx-attrib KAT source (unchanged) | `cc0733a49b0b44f7cc601919ba5f25c5f483ac106a294b7a3eb2b9c332292168` |
| stock-parity KAT source (unchanged, tracked copy == host copy) | `d7c3ff04aeae17054da5a2f6b15a19242eff3c5efd394db6b1ea25bcb7d65f28` |

KAT (all three blocks, `bash /home/shibbityshwab/stockparity/tools/run-kat.sh`) - **counts
identical to the accepted A10 run** (the pure helper is unchanged by the dereference fix):
```
wifi-stock-parity host KAT:          116 passed, 0 failed, 116 total   (UNCHANGED)
TrackA-5 stock_setmac_once host KAT:  87 passed, 0 failed,  87 total   (86 pinned core checks + the count assertion; unchanged)
PHASE2 rx-attrib host KAT:            85 passed, 0 failed,  85 total   (UNCHANGED)
```
The other two blocks were not weakened: their sources are untouched and still pass at 116/116
and 85/85.

## 5. Default-off identity (stock_setmac_once = 0, the default)

For the default parameter 0 the device-access and wire behaviour is unchanged: the observer,
probe and gate run only behind the two `== HI5622_SSO_PARM_MAX` (param==1) guards; the pure
plan() and status_line() functions have no patch hunk; the plan call and sysfs status line are
untouched; there is no new write, no new frame and no posted byte, and the module param set is
still 93. The dereference fix adds exactly ONE read-only word, inside observe(), which is
reached only through the armed gate - so it too is behind `stock_setmac_once==1`. Only the
armed observer/probe, the armed refusal strings, comments and the PARM_DESC differ. Evidence:
`evidence/A10-default-identity.txt` (diff reading + the source-level KAT pins).

## 6. Regeneration commands

```sh
# 0. the patch base: the phase-2 (pre-A10) driver-tree state.  It must be a copy of the
#    three sources taken BEFORE the A10 edit; the A10 round kept it at /tmp/a10/snapshot,
#    and this follow-up re-copied it fresh and hash-verified it:
mkdir -p /tmp/a10b/base-phase2
cp -p /tmp/a10/snapshot/hi5622_scan.c /tmp/a10/snapshot/hi5622_stock_setmac_once.c \
      /tmp/a10/snapshot/hi5622_stock_setmac_once.h /tmp/a10b/base-phase2/
sha256sum /tmp/a10b/base-phase2/*      # 3ce03e23... / def3a124... / 955049b4...
#    (the A10-v1 pre-fix state, for the follow-up delta sanity check, was snapshotted to
#     /tmp/a10b/snapshot before editing: 590e2c1d... / 1ab843ab... / 1c2096d6...)

# 1. clean build TWICE (each overwrites the tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a10b/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a10b/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: dfcf02b6... and 917ea716...

# 2. host KAT (all three blocks; the TrackA-5 source is the tracked repo file)
OUT=/tmp/a10b bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87 (86 core + count), 85/85

# 3. regenerate the tracked patch from the phase-2 base + the corrected tree
cd /tmp/a10b
for f in hi5622_scan.c hi5622_stock_setmac_once.c hi5622_stock_setmac_once.h; do
  diff -u --label a/$f --label b/$f base-phase2/$f /home/shibbityshwab/stockparity/tree/$f
done > 0004-interlock-rolebyte-logonly.patch
sha256sum 0004-interlock-rolebyte-logonly.patch   # d15adc9a...
cp 0004-interlock-rolebyte-logonly.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 4. verify the patch applies cleanly to the base snapshot and reproduces the tree
rm -rf /tmp/a10b/verify && cp -a /tmp/a10b/base-phase2 /tmp/a10b/verify
cd /tmp/a10b/verify && patch -p1 < ../0004-interlock-rolebyte-logonly.patch
for f in hi5622_scan.c hi5622_stock_setmac_once.c hi5622_stock_setmac_once.h; do
  cmp /tmp/a10b/verify/$f /home/shibbityshwab/stockparity/tree/$f && echo "IDENTICAL $f"
done
```

## 7. Evidence map

* `evidence/A10-build-gates.txt` - the two clean-build gate outputs (both pass, identical shas)
* `evidence/A10-build-determinism.txt` - identical module shas; saved build-1 vs build-2 modules `cmp` IDENTICAL
* `evidence/A10-build1.log`, `A10-build2.log`, `A10-build1-gates.out`, `A10-build2-gates.out` - raw build logs
* `evidence/A10-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A10-patch-verify.txt` - patch dry-run/apply + byte-for-byte source comparison + the follow-up delta audit
* `evidence/A10-pins.txt` - every sha/size above (module, artifacts, patch, snapshots, KAT sources, host tools)
* `evidence/A10-default-identity.txt` - the default-off diff reading (incl. the one extra read being gated)
* local (gitignored) build evidence: `build/linux-kbuild/a10b/` (build dirs, module copies, kat-final.txt)

## 8. Not changed / not touched

* default-off wire/device behaviour - including the follow-up's one extra read, which is behind
  the `stock_setmac_once==1` gate (sec. 5);
* the accepted-line and phase-2 KAT blocks (sources untouched, 116/116 and 85/85);
* the role-byte DECISION: it stays log-only; the follow-up only makes the observed byte the
  true `u8[perlink+1]` and prints both pointer and byte (no write, no new frame, no refusal
  added or removed by the fix);
* `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md`, `mem-entries.md`/ledger - the Lead integrates
  them; no commit/push was performed; no device contact, no fire.
