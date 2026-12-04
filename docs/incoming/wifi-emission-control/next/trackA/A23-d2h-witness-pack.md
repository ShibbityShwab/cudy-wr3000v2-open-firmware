# A23 - the N1 D2H deposit-stop witness pack (A22 sec. 7, zero writes)

STATUS: host-only Phase-N1 deliverable of lane wifi-emission-control, TrackA. The read-only
attributes grow the A22 sec. 7 witness pack: four added groups in `ete_dump` (hi5622_cfg80211.c)
and one new read-only attribute `rd_dep` (d2h.c). It observes the firmware D2H deposit-stop
predicates so the next boot can name the stop mechanism with zero device writes. New tracked
patch 0011 on top of the accepted 0002-0010 chain; no new module parameter; no device contact,
no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

**REV 2 (this revision).** The independent verifier (build/audit/n1-verify.md) found a BLOCKER
in REV 1: the ete_dump DR send-word row read `ETE_BAR0 + 0xAC00` (BAR0 0x3FCC00 = CA
0x40044C00, a 2G-MAC block) instead of the ETE send words at `ETE_BAR0 + HI5622_ETE_SEND_DR0`
(0xC00 -> BAR0 0x3F2C00+4i = CA 0x4003AC00+4i). REV 2 fixes that read and label, adds the
hardening the verifier asked for (rd_dep re-checks `(c->base_ca & 3)` before the node word1
read and fails closed), fixes this report's ch3 record-CA typo (0x10FCB4, not 0x10FCF4), and
tightens the splice-drop decision row (in-window delta + g1/id13 movement required). REV 1 pins
(patch `087ae32c...`, module `ddacac45...`, deploy `bf5eb480...`) are superseded by REV 2b (this
file's pins), whose only change over REV 2 is the literal `= 0x3f2c00+4i` in the send-word label
(additions-only diff; same reads).

## 1. Why: A22's deposit wall

The firmware D2H deposit worker (CA 0xC63C0) moves host-bound HCC messages from the per-channel
DR send list into the device PKTRAM source ring. Its deposit window is
`min(pending messages, free ring window)`, where the free window is the packed distance from the
channel's producer (record+0xC) to a free frontier (record+0x18), and the frontier may only
advance up to the channel's **progress** (record+0x10). Progress is advanced **only** by the
sending trigger 0xC625A, which is invoked **only** by the ETE event-0x2E handler 0x4624C when the
hardware-authored status word CA 0x4003A874 raises bits 24-28. In our boot that status word, the
per-channel DR send words CA 0x4003AC00+4i and the trigger counter (record+0x344) are all zero,
so the engine copy is never commanded and progress never moves: at boot the window yields a
single blind lap of the depth-32 ring, the producer wraps, the frontier stays 0 => pending = 0,
and every later host-bound message (including the accepted g1/id13 auth posts) stays parked in
the DR send list record+0x60. A transport-splice drop is the alternative the witness separates.
Host-writable leverage does not exist (A22 sec. 5).

The next experiment is therefore **read-only**: confirm on the next boot that the stop is the
window wall and normalise any later W1 (glue chn_res) / E1a (DR +0x38) falsification fire.

## 2. What was added

**a) `ete_dump` (hi5622_cfg80211.c)** - same read-only BAR0 mapping the attribute already uses
(ETE_BAR0 = 0x3F2000), four new labelled groups:

| CA | BAR0 offset | expected / diagnostic meaning |
| --- | --- | --- |
| 0x4003A86C | ETE_BAR0+0x86C | ETE status/control (init-masked 0xE0E0F8F8, bits 12/29 cleared; informational) |
| 0x4003A870 | ETE_BAR0+0x870 | ETE ack (a nonzero residual = an ack-path issue) |
| **0x4003A874** | ETE_BAR0+0x874 | **ETE STATUS: bits 24-28 = per-DR-channel service events; ALL ZERO = the hardware never raised the DR service** (the only path that commands the engine copy / the 0xC625A trigger) - the predicted stop |
| 0x4003AC00+4i, i=0..3 | **ETE_BAR0+HI5622_ETE_SEND_DR0 (=0xC00)+4i** = BAR0 **0x3F2C00+4i** | DR send words {hi16 target, lo16 progress}: **0 = the engine side never ran**; vendor live DR0 0x041E041E, DR3 0x00050005 (nonzero = the device/engine path ran). The contract defines `HI5622_ETE_SEND_DR0 = 0xC00` and the accepted hcc_rings service.c reads the same words at +0xC00 |

**b) New attribute `rd_dep` (d2h.c)** - "D2H deposit witness": header + one row per DR channel
ch=0..3 (record CA 0x0010F2B8 + 0x354*ch; record CAs 0x10F2B8/0x10F60C/0x10F960/**0x10FCB4**):

* producer +0xC (packed), **progress +0x10** (the deposit-window bound; advances only via the
  0xC625A sending trigger), free frontier +0x18, **pending count +0x68** (DR send-list pending;
  >0 after the auth burst = messages parked);
* counters +0x338 (in), +0x33C (deposited), +0x340 (notify), **+0x344 (trigger invocations)**,
  +0x34C (released), +0x350 (freed);
* **node word1** at the producer index through the existing PKTRAM window
  (`rd_pktram_va(ctx, base_ca + (producer & 0x3FF)*8 + 4)`), after re-checking
  `(c->base_ca & 3)` like `rd_poll_chan` (REV 2 hardening: an unaligned cached base fails
  closed to SKIPPED instead of reaching an unaligned readl): for a committed node the
  flags field (low 16 bits) is 0x6D2B, i.e. low-13 bits 0xD2B - the busy/committed
  pattern (word1 = len<<16 | flags) - the emit copy never released it; 0 = free slot.

Record plausibility: the record CA is exact-matched against the A22 formula and the record is
self-checked by the existing `rd_chan_layout()` (chan/send CA + cfg pointer + depth) BEFORE any
read; a non-plausible record prints SKIPPED and is never read. The node read is bounds-checked by
`rd_pktram_va()` and preceded by the `(c->base_ca & 3)` alignment re-check. (Note: A22 sec. 7's
V5-V9 BAR0 column is arithmetically off - do NOT use those BAR0 numbers; the CA column is what
the code uses, and the independent verifier re-derived the record offsets against A22 sec. 2.3
and the pinned FIRMWARE.bin.)

## 3. Output contract (new rows)

```
  ete status/control/ack CA 0x4003a86c/70/74 (BAR0 0x3f2000+0x86c): +86c=0x%08x +870=0x%08x +874=0x%08x
  DR send words CA 0x4003ac00+4i (BAR0 0x3f2000+0xc00 / ETE_BAR0+HI5622_ETE_SEND_DR0=0xc00): dr0=0x%08x dr1=0x%08x dr2=0x%08x dr3=0x%08x
  (status 0x4003a874 bits 24-28 = per-DR-channel service events; all 0 = the hardware never raised DR service; ...)
  (send word = {hi16 target, lo16 progress}: 0 = the engine side never ran; vendor live DR0 0x041e041e, DR3 0x00050005 ...)
```
and for `rd_dep` (read-only; `cat /sys/bus/pci/devices/0000:00:00.0/rd_dep`):
```
D2H deposit witness (READ-ONLY, zero writes; record CA 0x0010f2b8 + 0x354*ch; progress=0 = the sending trigger 0xC625A never advanced it)
dr0 dep: prod(+0xc)=0x%08x prog(+0x10)=0x%08x front(+0x18)=0x%08x pend(+0x68)=%u | in(+0x338)=%u deposited(+0x33c)=%u notify(+0x340)=%u trigger(+0x344)=%u released(+0x34c)=%u freed(+0x350)=%u | node idx=%u ca=0x%06x w1=%s
dr0 node word1=0x%08x (low13=0x%03x: 0xD2B/0x6D2B = committed/busy - the emit copy never released it; 0 = free slot)
expected (A22 7): progress 0 + trigger 0 + status 0x4003a874 bits24-28 == 0 + pend>0 = the window wall; ...
```
Output budgets (independent-verifier worst case incl. loop multipliers and the max of the
mutually exclusive SKIPPED/dep branches): **ete_dump 1,975 B** and **rd_dep 2,088 B**, both
< PAGE_SIZE (4096); A23 REV 1's ~2,311/~2,199 were safe overestimates. When the iATU windows are not programmed `rd_dep` prints one line and reads nothing;
`ete_dump` keeps its existing `!ctx || !ctx->bar0` guard.

## 4. Read-only proof

* `ete_dump` additions are fixed-CA `readl()` words inside the BAR0 mapping the attribute already
  uses (the send words are read at `HI5622_ETE_BAR0 + HI5622_ETE_SEND_DR0 + 4i`, the same
  contract constant the accepted hcc_rings service.c uses); no writes.
* `rd_dep` performs only `rd_fw_u32()` (firmware-RAM window) and one bounded `rd_pktram_va()`
  read; **no** write helper, no register write, no frame post, no /dev/mem, no new module
  parameter (94-param pin); it runs only when catted, so no behavioural path.
* It takes the existing `rd->lock` (same as `rd_status`), fails closed on
  `!ctx->windows_programmed`, exact-matches the record CA and self-checks the record layout
  before reading, re-checks `(c->base_ca & 3)` and bounds-checks the PKTRAM node address; a bad
  block prints SKIPPED.
* KATs untouched (no pure helper in a KAT-compiled source): 116/116 + 87/87 + 85/85.

## 5. One-boot decision matrix (A22 sec. 7; read `ete_dump` + `rd_dep` before and after the auth burst)

| status 0x4003A874 bits24-28 | trigger +0x344 | progress +0x10 | pending +0x68 | node w1 low13 | verdict / next |
| --- | --- | --- | --- | --- | --- |
| **0** | **0** | **0** | **>0** | 0xD2B/0x6D2B | **WINDOW WALL (predicted)**: the hardware never raised the DR service; the engine copy is never commanded; messages park in record+0x60. Next: the staged W1 glue chn_res parity write (falsification fire) |
| any bit 24-28 set | any | any | any | any | **firmware EVENT-DELIVERY GAP**: the hardware raised the event but the firmware 0x2E handler/registration did not run it - the ETE/event-enable side is the lever, not the deposit loop |
| 0 | **>0** | 0 | >0 | 0xD2B/0x6D2B | **engine-copies / trigger ran but the copy did not**: the trigger executed and the deposit still did not move; inspect the send words (target/progress) |
| 0 | 0 | 0 | **0** and **in(+0x338) has NOT risen across the auth window** while the g1/id13 delivery counters DID move | any | **TRANSPORT SPLICE DROP (0xC6364)** (in-window test only): the batch never reached this record (check its type / DR-record / list filters) - the alternative to the window wall. `in(+0x338)` is already 64 after the boot blind lap, so a bare `in > 0` proves nothing |
| 0 | 0 | **>0** | 0 | 0 | the deposit ran normally in this window (a control boot; do not over-read the auth timings) |

Normalisation: record the DR send words and the ETE status/ack words in the same capture. The
predicted no-entry boot has the status bits zero, the window counter pending > 0 **after** the
auth burst (the boot lap leaves idle pending 0, so the pre/during/post sequence is required),
and the node word1 committed/busy at the producer index. The splice-drop row is only meaningful
as an **in-window delta**: `in(+0x338)` is 64 after the boot lap, so pair the unchanged pending
with the g1/id13 delivery counters moving in the same window. This pack is the zero-write
reference for the staged W1/E1a falsification fires.

## 6. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh` (EXPECT_CC=63, EXPECT_PARAMS=94),
pinned OpenWrt 6.18.60 luofu kernel + pinned cross gcc.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, params=94, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE; module sha256 identical both times; saved build-1/build-2 modules byte-identical (`cmp`) |
| tree module `tree/hi5622_wifi.ko` | 1,917,024 B, sha256 `17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25` |
| unstripped deploy artifact | 1,915,556 B, same sha256 |
| **strip-debug deploy artifact** (the fire wrapper's file) | **564,392 B, sha256 `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`**, 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| new patch `patches/0011-d2h-witness-pack.patch` (REV 2b) | sha256 `69cbfe8f063a79e30b348d2e9d33038f087446c62b754727e249626495a649ab`, 8,181 B, 170 lines, 4 hunks, 2 files (hi5622_cfg80211.c, d2h.c) |
| patch base (fresh accepted-A19 copies) | cfg80211.c `09e7cef2...` (123,615 B), d2h.c `3734bea5...` (36,642 B) |
| edited sources (REV 2b) | cfg80211.c `b0d18337...`, d2h.c `cb04f88e...` |
| **superseded REV 1** | patch `087ae32c...` / module `ddacac45...` / deploy `bf5eb480...` (rejected by the verifier: wrong DR send-word read) - do NOT fire |
| patches 0002-0010 | UNCHANGED |

Host-side artifact check: `strings` on the strip-debug deploy artifact shows the new
`ete status/control/ack`, `DR send words` and `D2H deposit witness` rows; `nm` shows
`ete_dump_show`/`rd_dep_show` and `dev_attr_rd_dep`; 95 params (A28 tree: +mgmt_ctl_parity).

## 7. Regeneration commands

```sh
# 0. pre-edit copies of the two changed files (accepted A19 state)
mkdir -p /tmp/a23/snapshot
cp -p /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
      /home/shibbityshwab/stockparity/tree/d2h.c /tmp/a23/snapshot/
sha256sum /tmp/a23/snapshot/*   # 09e7cef2... / 3734bea5...

# 1. clean build TWICE (both overwrite tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a23fix2/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a23fix2/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: 4eacba74... and 451a52f5... (A25 module; 0012 added the param)

# 2. host KAT (all three blocks; unchanged)
OUT=/tmp/a23fix2 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87, 85/85

# 3. regenerate the tracked patch from the pre-edit copies + the edited tree
cd /tmp/a23
for f in hi5622_cfg80211.c d2h.c; do
  diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f
done > 0011-d2h-witness-pack.patch
sha256sum 0011-d2h-witness-pack.patch   # 69cbfe8f... (REV 2b: send words via HI5622_ETE_SEND_DR0, label spells out 0x3f2c00+4i; rd_dep base_ca alignment check)
cp 0011-d2h-witness-pack.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 4. verify forward + reverse
rm -rf /tmp/a23/fwd && cp -a /tmp/a23/snapshot /tmp/a23/fwd
cd /tmp/a23/fwd && patch -p1 < ../0011-d2h-witness-pack.patch
cmp /tmp/a23/fwd/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c
cmp /tmp/a23/fwd/d2h.c /home/shibbityshwab/stockparity/tree/d2h.c
rm -rf /tmp/a23/rev && mkdir -p /tmp/a23/rev
cp -p /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
      /home/shibbityshwab/stockparity/tree/d2h.c /tmp/a23/rev/
cd /tmp/a23/rev && patch -p1 -R < ../0011-d2h-witness-pack.patch
cmp /tmp/a23/rev/hi5622_cfg80211.c /tmp/a23/snapshot/hi5622_cfg80211.c
cmp /tmp/a23/rev/d2h.c /tmp/a23/snapshot/d2h.c
```

## 8. Evidence map / constraints

* `evidence/A23-build-gates.txt`, `A23-build-determinism.txt`, `A23-build1/2.log`,
  `A23-build1/2-gates.out` - the two clean builds and their identical shas
* `evidence/A23-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A23-patch-verify.txt` - forward + reverse apply, both byte-for-byte identical
* `evidence/A25-pins.txt` - every sha/size above + the read addresses, expected values, decision
  matrix and the output-budget arithmetic
* local (gitignored) build evidence: `build/linux-kbuild/a23fix2/` (REV 2; the REV 1 `a23/` logs are
  superseded)
* the independent verifier finding this revision fixes: `build/audit/n1-verify.md` (gitignored)
* A22 was not edited (decoder doc, no artifact pins). The A10/A11/A13/A15/A16/A18/A19 reports'
  shared-artifact pin rows were updated to the post-N1 module/deploy values (their round records
  stay in their own `A*-pins.txt`).
* host-only: no router/SSH/fire/bench contact; `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md`
  and the ledger were not touched; nothing committed or pushed.
