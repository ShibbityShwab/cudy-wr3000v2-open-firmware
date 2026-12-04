# A11 - the read-only "authclass" class-state probe (the A9 R1 probe, one boot)

STATUS: host-only Phase-3 addendum deliverable of lane wifi-emission-control, TrackA. A new
read-only sysfs attribute `authclass` beside `rx_attrib` (same tree, same style/guards) exposes
the CPU0 class/interface objects so the next attended fire can confirm or falsify the A9 R1
predicate in one boot. New tracked patch 0005; patch 0004 is unchanged and NOT folded into.
No device contact, no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

## 1. Why: A9's R1 predicate

A9 (`A9-post-snapshot-decode.md`, sec. 0/5/6.2) decoded the CPU0 management-forward block
`FUN_8F77C`: the unicast 30-B authentication (FC byte0 = 0xB0) reaches the function's last tail
gate at CA 0x9148C-0x9149C, and that gate evaluates

```
class_obj[+4] == 2  &&  class_obj[+0xE] == 0     -> flag = 0 -> the node is freed, nothing appended
```

on the per-CLASS/interface object the frame's CRX dispatch selected (`FUN_914CC` ->
`FUN_FE578`: `class_obj(class) = u32[chip + 0x630 + 4*class] + u16[chip + 0x6DC]`,
class 0..0x12). The A8 observations fit: the id13 host event is missing while the auth block ran
and the user table is untouched. A9 sec. 6.2 defines the decisive read-only probe: dump the two
bytes (+ the supporting fields) for every class object; the R1 expectation is that the class
carrying the driver mgmt bitmap `+0x188 == 0x2810` has `type == 2, state == 0`. This attribute
realizes that probe.

## 2. What was added (hi5622_cfg80211.c only)

A new `DEVICE_ATTR_RO(authclass)` + `authclass_show()`, registered in the same
`hi5622_cfg11_attrs[]` array right after `rx_attrib`. Same guards as `rx_attrib`: fail-closed
`!ctx || !ctx->windows_programmed` -> print and no device read; `pci_get_drvdata(to_pci_dev(dev))`;
`sysfs_emit_at()`; no writes, no lock, no /dev/mem, no new module parameter. The chip instance CA
base 0x170E28 is written as a local define pair plus offsets:

```c
#define HI5622_RX_ATTRIB_CHIP_CPU      0x170e28u   /* chip instance CA base */
#define HI5622_RX_ATTRIB_CLASS51C_OFF  0x51cu      /* CA 0x171344; byte0 = 0x9003A sub-mode */
#define HI5622_RX_ATTRIB_CLASS4F2_OFF  0x4f0u      /* word CA 0x171318; byte2 = chip+0x4F2 */
#define HI5622_RX_ATTRIB_CLASS6DC_OFF  0x6dcu      /* CA 0x171504; low u16 = obj base offset */
#define HI5622_RX_ATTRIB_CLASSTAB_OFF  0x630u      /* CA 0x171458; 19 per-class pointers */
#define HI5622_RX_ATTRIB_CLASS_COUNT   19u         /* class ids 0..0x12 */
```

The exact reads (host phys = CA + 0x406B8000; `hi5622_fw_ram_read()` takes the CPU/CA address
AS-IS and is range-checked; every access below is an ALIGNED u32 read, bytes/u16 extracted by
shifts - never an unaligned read):

| field | CA | word offset from CA | extraction | what |
| --- | --- | --- | --- | --- |
| chip+0x51C | 0x171344 | +0 | `w & 0xff` | the 0x9003A sub-mode selector |
| chip+0x4F2 | 0x171318 | +0 (byte at 0x17131A) | `(w >> 16) & 0xff` | bits 4/0 drive the 0x9006C/0x900C0 paths |
| chip+0x6DC | 0x171504 | +0 | `w & 0xffff` | class-object base offset added to every table entry |
| class ptr table | 0x171458 + 4*i | +0 | `u32` x19 (i=0..0x12) | per-class object pointer table (FUN_FE578 table) |
| class_obj+0x00 | ptr + base | `obj+0x000` | `w & 0xff` | class index |
| class_obj+0x04 | = u16[chip+0x6DC] + ptr | `obj+0x004` | `w & 0xff` | **R1 type byte** |
| class_obj+0x0E | obj = ptr + base | `obj+0x00C` | `(w >> 16) & 0xff` | **R1 state byte** (0=never inited, 1=ready, 2=started) |
| class_obj+0x188 | | `obj+0x188` | `w & 0xffff` | driver 0x02EA mgmt bitmap (expect 0x2810) |
| class_obj+0x470/0x472 | | `obj+0x470` | `w & 0xff` / `(w >> 16) & 0xffff` | 0x8F0CC fallback mgmt filter (f470 byte, f472 u16; the u16 at +0x472 is the high half of the aligned word at +0x470) |
| class_obj+0x832/0x833 | | `obj+0x830` | `(w >> 16) & 0xff` / `(w >> 24) & 0xff` | last-seen-auth / last-seen-assoc flags |
| class_obj+0x4B8 | | `obj+0x4B8` | u32 | band object (must equal live band0 CA 0x0015CA08) |

**Indirect-pointer rule (before ANY dereference):** for each of the 19 table entries, a zero entry
prints SKIPPED; otherwise `obj = ptr + (u16)(chip+0x6DC)` must satisfy
`0x00100000 <= obj <= 0x0217FD0`, else SKIPPED. Only then are the object words read. No blind
dereference, ever.

## 3. New attr output format (bounded; header + 19 lines)

`cat /sys/bus/pci/devices/0000:00:00.0/authclass` prints:

```
authclass: READ-ONLY CPU0 class-state probe (chip 0x170e28; no writes). chip51C=0x%02x chip4F2=0x%02x chip6DC=0x%04x class-count=19
class %02u ptr=0x%08x obj=0x%08x idx=%u type=%u state=%u bmp=0x%04x f470=0x%02x f472=0x%04x b832=%u b833=%u band=0x%08x
class %02u ptr=0x%08x SKIPPED (zero/out-of-range; no deref)
```

i.e. one header line, then one line per class 0..0x12 (19 max; SKIPPED instead of the field list
when the entry is zero/out-of-range). Worst-case content is ~3 KB, inside PAGE_SIZE; when the
windows are not programmed the attribute prints only
`authclass: windows not programmed; no reads` and performs no device read.

## 4. Read-only / bounded proof (why this is safe)

* only `hi5622_fw_ram_read()` calls (range-checked firmware-RAM window); there is no
  `hi5622_fw_ram_write`/`hi5622_reg_write`/frame post in `authclass_show()` - the read-only
  source property can be grepped exactly and no lock or /dev/mem is used;
* fixed read budget: 3 header words + 19 table words + at most 7 aligned words per NONZERO,
  BOUNDS-CHECKED object = 155 words max; every indirect object is checked BEFORE any read (see
  the rule above);
* all fields are extracted from aligned u32 reads by shifts (the u8 at +0x4F2/+0x0E/+0x832/+0x833
  and u16 at +0x472 are pieces of aligned words), so no unaligned access is ever issued;
* no module parameter is added (93 before/after) and no KAT change is needed (the attribute is a
  read-only emit; the three KAT blocks are untouched and still pass 116/116, 87/87, 85/85);
* guard first: no iATU windows -> print and return (no read at all).

## 5. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh` (EXPECT_CC=63, EXPECT_PARAMS=94),
pinned OpenWrt 6.18.60 luofu kernel + pinned cross gcc.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, params=94, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE; module sha256 identical both times; saved build-1/build-2 modules byte-identical (`cmp`). The shared artifact was later rebuilt by A13 (read-only `poststate`), A15 (poststate item/stat extension), A16 (W1/W2 witness rows), A18 (SMAC/mask witness rows), A19 (SMAC state-machine rows/corrections) and N1 (D2H witness pack): current pins are in the artifact rows below; the A11-round record is 1,872,628 B / `1b347abf...` (evidence/A11-pins.txt) |
| tree module `tree/hi5622_wifi.ko` | **1,917,024 B, sha256 `17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25`** (shared post-A25 build; A11-round was 1,872,628 B / `1b347abf...`) |
| unstripped deploy artifact | same 1,915,556 B / sha256 as the tree module (build.sh copy, shared post-A25 build) |
| **strip-debug deploy artifact** (the fire wrapper's file) | **564,392 B, sha256 `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`** (shared post-A25 build; A11-round 539,380 B / `19936416...`, A13-round 543,224 B / `0a8fc835...`, A15-round 544,604 B / `96c8eb2b...`, A16-round 546,660 B / `01f1cc6a...`, A18-round 549,496 B / `a6cfcafa...`, A19-round 550,692 B / `b1f4790d...`), 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| new patch `patches/0005-authclass-probe.patch` | sha256 `673096c60d111b91f164218fe742b2a0340949660d2d181d7a9197e3173fa8a2`, 7,157 B, 151 lines, 2 hunks, 1 file |
| patch base (fresh pre-edit `hi5622_cfg80211.c`) | sha256 `cd7bc4ea995ec0984f7558fe4c31b44827e7d5e9feec570dfcdd2ca27444e0f9` (81,400 B) |
| edited `hi5622_cfg80211.c` | sha256 `f93094d1d32fadf8242b206fdacff783ead8fe520275e415c3365997e19d9470` |
| A10 patch 0004 | sha256 `d15adc9a...` UNCHANGED (the module artifact is shared; the A10 report pin rows are updated, see below) |
| KAT sources (unchanged) | sso `95499e6a...` (87/87), rx-attrib `cc0733a4...` (85/85), stock-parity `d7c3ff04...` (116/116) |

Host-side artifact check: `nm` on the strip-debug deploy artifact shows `authclass_show` and
`dev_attr_authclass`, and `strings` shows the new output header, so the attribute really is in
the fire artifact (not just in the source).

Note: the build artifact is shared with A10, so the A10 report's artifact pin rows were updated to
the post-A11 module/deploy shas above (A10's own two-build record stays in `evidence/A10-*.txt`).

## 6. What the next attended fire should read (one boot)

1. Boot the stock-cleanroom config, run the client auth burst (the A8 sequence).
2. `cat /sys/bus/pci/devices/0000:00:00.0/authclass` (read-only; no rung, no writes needed).
3. Decide R1: find the class line with `bmp=0x2810`.
   * `type=2 state=0` -> **R1 confirmed**; the append is skipped by the tail gate, next lever is
     the class-state write (A9 L2/L3).
   * `state=1` or `state=2` -> R1 falsified; look at the pre-gate clears (A9 R3) or the
     multi-class dispatch (A9 R2).
4. Cross-checks: `band` must equal live band0 CA `0x0015ca08` (else the class object is not the
   band0-bound one); `b832/b833` show the last-seen auth/assoc flags; `f470/f472` is the
   0x8F0CC fallback filter (rescue bit = `(f472 >> (FCbyte0>>4)) & 1` when `f470 == 1`);
   `chip51C`/`chip4F2` show which 0x9003A/0x9006C/0x900C0 sub-path this boot is in.

## 7. Regeneration commands

```sh
# 0. pre-edit copy of the only changed file
mkdir -p /tmp/a11/snapshot
cp -p /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c /tmp/a11/snapshot/
sha256sum /tmp/a11/snapshot/hi5622_cfg80211.c   # cd7bc4ea...

# 1. clean build TWICE (both overwrite tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a11/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a11/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: 1b347abf... and 19936416...

# 2. host KAT (all three blocks; unchanged)
OUT=/tmp/a11 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87, 85/85

# 3. regenerate the tracked patch from the pre-edit copy + the edited tree
cd /tmp/a11
diff -u --label a/hi5622_cfg80211.c --label b/hi5622_cfg80211.c \
     snapshot/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
     > 0005-authclass-probe.patch
sha256sum 0005-authclass-probe.patch   # 673096c6...
cp 0005-authclass-probe.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 4. verify the patch applies cleanly to the pre-edit copy and reproduces the tree
rm -rf /tmp/a11/verify && cp -a /tmp/a11/snapshot /tmp/a11/verify
cd /tmp/a11/verify && patch -p1 < ../0005-authclass-probe.patch
cmp /tmp/a11/verify/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
    && echo "IDENTICAL hi5622_cfg80211.c"
```

## 8. Evidence map / constraints

* `evidence/A11-build-gates.txt`, `A11-build-determinism.txt`, `A11-build1/2.log`,
  `A11-build1/2-gates.out` - the two clean builds and their identical shas
* `evidence/A11-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A11-patch-verify.txt` - patch dry-run/apply + byte-for-byte source comparison
* `evidence/A11-pins.txt` - every sha/size above
* local (gitignored) build evidence: `build/linux-kbuild/a11/`
* host-only: no router/SSH/fire contact; `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md` and the
  ledger were not touched; nothing committed or pushed.

## 5. FIRST BENCH ATTEMPT (2026-12-02 21:42-21:56; rounds 264/265/266)

Three attended VALID runs (all CLASS C) captured the table. Observed on every read: class 00 =
the MODULE CTX (ptr=0x00119758, type=2 state=1 bmp=0x3c15 band=0x0015ca08), class 04
type=1 state=0 (band1), class 18 type=0 state=0 (band0), all others type=0 state=0,
chip51C=0x00 chip4F2=0x03 chip6DC=0x0000. Two refinements from live data: the census's
filter_bitmap=0x2810 is the driver's own last post while the class object's +0x188 holds 0x3c15
(the ap_mlme post - the firmware field keeps the last of the two), and on these boots NO object
satisfies the drop predicate type==2 && state==0. All three class-C runs had the last-auth
snapshot ZERO (auth30=0) while probes were delivered, i.e. the class-C variance sits EARLIER
than the tail gate; the R1 confirmation therefore requires a class-A boot (the class-A
bench-session runs 259/262 did enter the block). If class0 reads state=0 on an A boot, R1 is
confirmed; if 1/2, it is falsified and the next instrument is a forward-flag trace. No write and
no firmware patch was made.

## 6. BENCH RESULT (round268, 2026-12-02 22:15): R1 FALSIFIED

With the entry witness present (lastauth = client MAC), class 00 read `type=2 state=1` - the
tail-gate predicate (`type==2 && state==0`) was FALSE and the auth was still not delivered. So the
A9 tail gate is not the drop; the L1 instrument did its job by falsifying the hypothesis in one
boot. See lane REPORT 279.5 and the A9 section 11 note.
