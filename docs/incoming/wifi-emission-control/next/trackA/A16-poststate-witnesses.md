# A16 - poststate W1/W2 witness rows (fmt_stamp, user0 b3d, full band0/band1 cc block)

STATUS: host-only Phase-5 addendum deliverable of lane wifi-emission-control, TrackA. The
read-only `poststate` attribute (A13 patch 0006, extended by A15 patch 0007) gets the remaining
read-only witnesses the decoder identified after the log-store witness turned out unusable on
this image/boot: the 0xBD738 formatter stamp (W2), the A8/A11 user0 u8[+0x3D] byte (does the
id20 local report exist at all), and the full band0/band1 `cc` counter block (W1 proxy). New
tracked patch 0008; patches 0004-0007 unchanged. No device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

## 1. Why: the log-store read-only witness is dead on this image/boot

The Phase-5 decoder's log-store read plan was executed on the still-up no-entry boot and the
firmware log store is **EMPTY**: the list head and tail are both the sentinel `0x001181B4` and
the current chunk is 0 (phys 0x407D01B4/B8/BC). The RX log filter is also **OFF** (u8 at phys
0x407C4120 = 0x00) while the other enable words at 0x4082A000/0x4082A001/0x4082A03B are set -
so the pre-SPLIT gate records were never stored. There is no read-only way to name an individual
pre-SPLIT gate on this image.

What remains readable, and what this patch adds:

* **W2** - the 0xBD738 local-report formatter/rate-limit stamp (a change across the auth window
  proves the local-report path ran; compare with the lastauth ts/1000 scale);
* **user0 u8[+0x3D]** - the A8/A11 user-table byte that is 3 when the id20 local report is
  disabled (so an item20/21 delta of 0 does not by itself exclude the split-8 route);
* **W1** - the band0/band1 0xCC0 counter block as narrow pre/post deltas: cc0/cc1 are the
  only counters that move for a decoded pre-SPLIT drop (A14 sec. 11.3), and the block also
  carries the failure counters cc5/cc6/ccC/ccD/ccE.

## 2. What was added (hi5622_cfg80211.c only; every existing row kept)

| row | read | extraction | expected / meaning |
| --- | --- | --- | --- |
| `fmt_stamp` | CA 0x171FFC (phys 0x40829FFC), u32 | - | the 0xBD738 local-report formatter/rate-limit stamp. **0 = formatter never ran**; a change across the auth window (vs lastauth ts/1000) = **W2-positive** |
| `user0` | A8/A11 user table exactly like the rx_attrib authuser probe: count CA 0x171510 (chip+0x6E8), stride +4, base +0x14; bitmap CA 0x171518 (chip+0x6F0) count + ptr at +8. user id 0: obj = base + stride*0; read u32 at obj+0x3C | byte1 = `(w>>8)&0xff` = u8[user0+0x3D] | **==3 disables the id20 local report**; bitmap bit0 = alloc. Bounds: stride 1..0x800, base/bitmap ptr in [0x100000,0x217FF0), obj+0x40 <= 0x217FF0 - else `SKIPPED` and no deref |
| `cc band0` | CA 0x1758B0 (rxctx 0x174BF0 + 0xCC0; phys 0x4082D8B0), 4 aligned u32 words | bytes cc0..ccF | full 0xCC0-0xCCF counter block as labelled bytes. W1 proxy: cc0 = SMAC producer (PPDU posted), cc1 = decoder (descriptor into CRX builder); cc5 = G8 length cap, cc6 = forward-prep limiter, ccC = forward-prep failure, ccD = wrapper-alloc failure, ccE = g2/id3 post failure |
| `cc band1` | CA 0x1766D8 (rxctx 0x175A18 + 0xCC0), 4 aligned u32 words | bytes cc0..ccF | band1 mirror of the same block (informational) |

Note: the brief said "12 bytes" but named `cc0..ccF`; A14 sec. 11.3's census block is
0xCC0-0xCCF (16 bytes) and the failure counters ccC/ccD/ccE live at 0xCCC-0xCCE, so the probe
prints the **full 16-byte block** (cc0..ccF) rather than cutting it at 12 bytes. The bytes are
u8 counters that **wrap** and are **not family-specific** (a beacon/probe moves them exactly like
a dropped auth) - only narrow pre/post deltas, on a quiet window, mean anything.

The header line now also names the A16 witnesses; output is one header + 15 fixed rows,
~2.5 KB, well inside PAGE_SIZE. Rows print `SKIPPED (… no deref)` if a pointer is
zero/unexpected/out-of-window; when the windows are not programmed the attribute prints only
`poststate: windows not programmed; no reads`.

## 3. New output rows

```
fmt_stamp: 0x171ffc=0x%08x(0xBD738 local-report formatter/rate stamp; 0 = never ran; change across the auth window vs lastauth ts/1000 = W2-positive)
user0: obj=0x%08x alloc=%u(bitmap bit0) b3d=%u(==3 disables the id20 local report) [table 0x171510 count=0x%04x stride=0x%08x base=0x%08x bmap_meta=0x%08x]
cc band0 0x1758b0: cc0=0x%02x cc1=0x%02x … ccF=0x%02x (W1 proxy; wraps, not family-specific)
cc band1 0x1766d8: cc0=0x%02x cc1=0x%02x … ccF=0x%02x (W1 proxy; wraps, not family-specific)
```

## 4. W1/W2 decision lines (read poststate pre-burst and post-burst, same boot, short quiet window)

| observation | verdict / next |
| --- | --- |
| **fmt_stamp changes** across the auth window (and is on the same scale as the band0 lastauth ts/1000) | **W2-positive**: the 0xBD738 local-report formatter ran. With item20/21 delta > 0 -> **A14 R1 confirmed** (split-8 local report). With item20/21 delta 0 -> read user0 b3d: ==3 means the report is disabled (R1 still possible, D2 path); !=3 means the route was not 8 for the auth (back to R2/R3) |
| fmt_stamp **0** and item20/21 delta 0 and band0 snapshot delta 0 and cc0/cc1 delta **0** | nothing after the MAC/decoder moved: pre-SPLIT drop (A14 R3) or a MAC-level loss (**W1 evidence**). The log store is empty, so no read-only way to name the gate -> counter cave (A14 sec. 6.2) |
| fmt_stamp 0 / item20/21 0 / snapshot 0 but **cc0 or cc1 delta > 0** (short window) | the MAC delivered at least one PPDU and the decoder ran, so a total MAC-level drop is excluded; the increment is not attributable to the auth (background 2.4 GHz traffic) - do not over-read it |
| **user0 b3d == 3** | the id20 local report is disabled: an item20/21 delta of 0 does **not** exclude the split-8 route - qualify any R1 exclusion with this row |
| ccC/ccD/ccE or cc5/cc6 deltas | the decoder forward-prep / wrapper-alloc / g2-id3 post-failure / G8 length-cap counters moved: attribute the failure stage before suspecting the SPLIT |
| authgate (existing row) == 0x00 | the A14 R2 witness-gate bypass - the snapshot never wrote; force bit1 and re-run (existing column) |

Remember: all cc bytes wrap; on a long-uptime box only the delta across a narrow window is
meaningful. Pair every read with the existing rows (item13/20/21, lastauth, authgate, queue0,
D2H latch/shadow, out1) so one capture carries the whole decision.

## 5. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh` (EXPECT_CC=63, EXPECT_PARAMS=94),
pinned OpenWrt 6.18.60 luofu kernel + pinned cross gcc.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, params=94, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE; module sha256 identical both times; saved build-1/build-2 modules byte-identical (`cmp`). The shared artifact was later rebuilt by A18 (SMAC/mask witness rows), A19 (SMAC state-machine rows/corrections) and N1 (D2H witness pack): current pins are in the artifact rows below, while the A16-round record is 1,884,088 B / `241d3c95...` (evidence/A16-pins.txt) |
| tree module `tree/hi5622_wifi.ko` | **1,917,024 B, sha256 `17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25`** (shared post-A25 build; A16-round was 1,884,088 B / `241d3c95...`) |
| unstripped deploy artifact | same 1,915,556 B / sha256 as the tree module (build.sh copy, shared post-A25 build) |
| **strip-debug deploy artifact** (the fire wrapper's file) | **564,392 B, sha256 `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`** (shared post-A25 build; A16-round 546,660 B / `01f1cc6a...`, A18-round 549,496 B / `a6cfcafa...`, A19-round 550,692 B / `b1f4790d...`), 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| new patch `patches/0008-poststate-witnesses.patch` | sha256 `e3acf1b13bbcdf08be567a35515e1770892523d37d5ad6a65dad07cbd9fd1c7e`, 10,553 B, 189 lines, 6 hunks, 1 file |
| patch base (fresh pre-edit `hi5622_cfg80211.c`, the A15 state) | sha256 `7fc92dc000f85253bba04644197d53abc1428df0799f8f762843aed0fa862a7b` (105,719 B) |
| edited `hi5622_cfg80211.c` | sha256 `bb1f745943bb0da6a9d0b1a153ba75f567c968cea0e9d049054f5b6e6fdc44cb` |
| patches 0004-0007 | UNCHANGED (`d15adc9a...`, `673096c6...`, `c1906708...`, `09640764...`) |
| KAT sources (unchanged) | sso `95499e6a...` (87/87), rx-attrib `cc0733a4...` (85/85), stock-parity `d7c3ff04...` (116/116) |

Host-side artifact check: `strings` on the strip-debug deploy artifact shows the new
fmt_stamp/user0/cc-band0/cc-band1 rows; `nm` shows `poststate_show`/`dev_attr_poststate`; 93
params.

## 6. Regeneration commands

```sh
# 0. pre-edit copy of the only changed file
mkdir -p /tmp/a16/snapshot
cp -p /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c /tmp/a16/snapshot/
sha256sum /tmp/a16/snapshot/hi5622_cfg80211.c   # 7fc92dc0...

# 1. clean build TWICE (both overwrite tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a16/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a16/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: 241d3c95... and 01f1cc6a...

# 2. host KAT (all three blocks; unchanged)
OUT=/tmp/a16 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87, 85/85

# 3. regenerate the tracked patch from the pre-edit copy + the edited tree
cd /tmp/a16
diff -u --label a/hi5622_cfg80211.c --label b/hi5622_cfg80211.c \
     snapshot/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
     > 0008-poststate-witnesses.patch
sha256sum 0008-poststate-witnesses.patch   # e3acf1b1...
cp 0008-poststate-witnesses.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 4. verify the patch applies cleanly to the pre-edit copy and reproduces the tree
rm -rf /tmp/a16/verify && cp -a /tmp/a16/snapshot /tmp/a16/verify
cd /tmp/a16/verify && patch -p1 < ../0008-poststate-witnesses.patch
cmp /tmp/a16/verify/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
    && echo "IDENTICAL hi5622_cfg80211.c"
```

## 7. Evidence map / constraints

* `evidence/A16-build-gates.txt`, `A16-build-determinism.txt`, `A16-build1/2.log`,
  `A16-build1/2-gates.out` - the two clean builds and their identical shas
* `evidence/A16-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A16-patch-verify.txt` - patch dry-run/apply + byte-for-byte source comparison
* `evidence/A16-pins.txt` - every sha/size above + the new read addresses and the log-store
  dead-end facts
* local (gitignored) build evidence: `build/linux-kbuild/a16/`
* A14 was already frozen and is not edited; the A10/A11/A13/A15 reports' shared-artifact pin
  rows were updated to the post-A16 module/deploy values (their round records stay in
  evidence/A10-*.txt, A11-*.txt, A13-*.txt, A15-*.txt).
* host-only: no router/SSH/fire/bench contact; `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md`
  and the ledger were not touched; nothing committed or pushed.
