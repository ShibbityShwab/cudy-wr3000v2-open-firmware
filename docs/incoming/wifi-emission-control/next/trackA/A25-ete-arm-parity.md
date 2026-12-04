# A25 - the W1/W2 ETE engine-parity staged experiment (`ete_arm_parity`, default OFF)

STATUS: host-only Phase-A25 deliverable of lane wifi-emission-control, TrackA. Implements the
A21 sec. 4 falsification experiment that A22 ranked as the best remaining host-side fire
candidate for the 64-node D2H stall (expected FAIL, decisive). New tracked patch 0012
(service.c only) on top of the accepted 0002-0011 chain. The module gains ONE param (94 total;
build gate updated, documented below) and one read-only result attribute; with the param at its
default 0 the accepted line's behaviour is unchanged. No device contact, no fire, no
commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

## 1. Why: the two residual vendor host actions and the ranked falsification fire

A21 re-derived the vendor host ETE bring-up and proved the vendor has **no host start write** for
the D2H direction (the per-channel enable, the device-local ring program and the D2H notify are
all firmware/device acts; the host doorbell exists only for H2D/SR). Comparing the vendor writes
with our arm path leaves exactly two deltas:

* **W1** - the vendor's init-only glue **channel-resource RMW**, CA 0x400392E8 `&= 0xFFFFFC20`,
  after the ring programs and before release. It is the *only known-missing vendor write* in our
  arm; its cleared-bit semantics are [U].
* **W2** - the vendor ISR's **completion-status ack**: status CA 0x40039510 & 0x001F0707 is
  OR-written into the clear register CA 0x4003950C. Our `ete_intr_ack` attr reads/writes the
  *clear* register, so it always logged 0 - a missing service, not a start.

A22 then proved the actual D2H stall is the firmware deposit task's progress never being
commanded, ranked **W1 first** and **expected FAIL**: if neither W1 nor W2 moves the direct reader
past 64 nodes within an auth window, the "host can start/repair the engine" hypothesis is
refuted and the remaining levers are firmware-side. This patch makes that single yes/no fire
possible with a default-off, read-back-verified, bounded, abort-on-anomaly experiment.

## 2. What was added (service.c only; one new function + param + attr)

`hi5622_ete_arm_parity_try(ctx)` is called once from `hcc_arm_rings()` after the existing
ring-program readbacks pass and **before `h->armed = true`** (the release) - the vendor order is
intr RMW -> rings -> glue chn_res, before release. Re-arm is already refused, and the function
also guards a single attempt per load.

**Param** (0644, default 0; param count 93 -> 94, unavoidable and documented):

| value | behaviour |
| --- | --- |
| **0 (default)** | accepted line behaviour unchanged: the try function's FIRST statement is `if (!hi5622_ete_arm_parity) return;` - no read, no write, no gate evaluation |
| 1 | W1 only: glue chn_res RMW |
| 2 | W1 + W2: additionally the completion-status ack service |

**Hard fail-closed gates (all checked before any write; any failure = SKIP, zero writes):**
`windows_programmed`; `hi5622_boot_complete()`; ETE block id `readl(ETE_BAR0+0)` == 0x0000010A;
intr word CA 0x40039508 == 0x3F201818; all 7 channel enables (SR0-2, DR0-3) == 1; the existing
direct-reader record self-check `rd.ch[0..3].layout_ok`. W1 additionally requires the glue
pre-read to be exactly the vendor pre-state 0x000003FF (0x20 already = INVALID/inconclusive;
anything else = SKIP). Every read returning 0xFFFFFFFF aborts.

**Exact writes** (32-bit MMIO; BAR0 offset = 0x3B8000 + (CA - 0x40000000)):

| ID | level | CA (BAR0) | write | expected readback |
| --- | --- | --- | --- | --- |
| W1 | >= 1 | 0x400392E8 (0x3F12E8) glue chn_res | `v & 0xFFFFFC20` after pre-read 0x3FF | == post; vendor pre 0x3FF -> **0x20** (vendor live) |
| W2 | >= 2 | status 0x40039510 (0x3F1510), ack 0x4003950C (0x3F150C) | `read(ack) | bits`, bits = status & 0x001F0707; **never when bits == 0**; max 4 writes | readback == ack|bits; intr word unchanged |

Never written: channel enables (+0x00, firmware-owned), +0x28/+0x48, DR A-side registers,
CA 0x400392F0 (out[5]), RC misc 0x10161000, PKTRAM/device RAM/firmware image, PCI config, no
mailbox/H2D message. Nothing persists across a power-cycle.

**Abort = no further writes, reason logged and visible in the attr:** gate failure/unexpected
pre-state (SKIP), read 0xFFFFFFFF, readback mismatch, firmware exception mask (CA 0x00040008)
change, intr word change under W2, or a DR transfer-done bit appearing in the status (capture,
do not ack). SR-error status bits are recorded, not acked. The driver tracks no PCIe AER/page
state of its own, so AER/SError STOP is observed from dmesg by the fire operator (A21 4.3).

**Read-only result attr** `ete_parity`: one line with param, attempted/abort/why/gates, W1
pre/post/readback, the four W2 status/ack/readback triples and the exception mask before/after -
so the fire read is a single `cat`, and the show path performs no device access.

## 3. Default-off proof (the accepted line is unchanged)

* the param is declared with no initializer -> 0;
* the try function's first statement returns when it is 0, before any `readl`/`writel`; the only
  two `writel()` sites added by patch 0012 are inside the W1/W2 bodies beyond the gates;
* patch 0012 is additions only (5 hunks, 1 file); no existing arm read/write is modified;
* a default boot therefore behaves exactly like the accepted REV2b line (one extra call that
  immediately returns).

## 4. PASS / FAIL / INVALID / STOP (A21 4.3, adapted)

**PASS (any one, within ~10 s of a client auth attempt):** `rd_status` nodes advances past 64
and keeps advancing; or `hcc_events` id3 (ETE transfer done) becomes > 0; or
`mgmt rx_delivered` / `ap_mlme rx queued` becomes > 0. On PASS record which W moved it (W1 vs W2)
and promote that write out of the experiment param.

**FAIL (expected):** W1 and W2 logged with matching readbacks (`ete_parity` shows OK), boot
complete, a client auth attempt inside the window, and after >= 10 s `rd_status` nodes still 64,
`hcc_events` id3 == 0 and `mgmt rx_delivered` == 0. This confirms A21/A22: the host cannot
start/repair the D2H engine.

**INVALID (no verdict; do not retry in-session):** W1 pre-read already 0x20 (abort=7) or any
readback mismatch; an arm readback MISMATCH; boot not complete; no client auth attempt in the
window; a boot class that never starts the AP; unstable status across two reads without a write.

**STOP (capture, power-cycle, do not retry):** any ETE/glue read 0xFFFFFFFF; PCIe AER/fatal or
SError in dmesg; firmware exception mask changes; device heartbeat/g4 id4 stops; a channel
enable reads back 0; panic. Recovery = standard power-off + armed recovery door; MMIO-only, no
flash, no persistence, no firmware patch.

## 5. The fire step (one attended fire)

1. Recovery door armed (`tools/recovery-card.sh` READY), bench link PASS, fresh cold boot, AP up,
   client staged.
2. Load the module with the param **0** (default) - this is the accepted line; verify
   `cat /sys/module/hi5622_wifi/parameters/ete_arm_parity` -> 0.
3. If the zero-write precondition is wanted first: read the glue pre-state via a zero-write boot
   (A21 5.A); if it is already 0x20, W1 is INVALID and the question is closed without a write.
4. Otherwise `echo 1 > /sys/module/hi5622_wifi/parameters/ete_arm_parity` (0644; must be set
   before arm), then `echo 1 > .../hcc_arm`; read `cat .../ete_parity` immediately - expect
   W1 pre 0x000003ff, post/readback 0x00000020, abort=0.
5. Client auth attempt in the window; after ~10 s read `rd_status` / `hcc_events` /
   `mgmt rx_delivered`. Expected: FAIL (host-start hypothesis refuted, decode line closed).
6. Only if W1 alone was clean and a follow-up run is justified: repeat with level 2 (W1+W2).
7. Any STOP condition -> power-cycle via the recovery door; retain dmesg + the `ete_parity` cat.

## 6. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh`; the build gate was updated for the
new param (EXPECT_PARAMS 93 -> **94**; EXPECT_CC stays 63): build.sh sha256
`bb8c42153e8521e9e5fabbeeeb766550cd569c2496359063e24d56e7f1879bb9`. This is the only pin outside
the tree that changed, and it is documented here and in `evidence/A25-pins.txt`.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, **params=94**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE; module sha256 identical both times; saved build-1/build-2 modules byte-identical (`cmp`) |
| tree module `tree/hi5622_wifi.ko` | **1,911,572 B, sha256 `4eacba7427e13a090b0e8e3480590d144defef3bc340503e3c2482b3328a594c`** |
| unstripped deploy artifact | 1,911,572 B, same sha256 |
| **strip-debug deploy artifact** (the fire wrapper's file) | **560,912 B, sha256 `451a52f55f85032840641702414c6c3f606b8e534f8920df3d15452c7e60e639`**, 94 params, .symtab/.strtab kept |
| new patch `patches/0012-ete-arm-parity.patch` | sha256 `ddc6845cae31e88ad6cf7009c1950a488680cf33bfabdc5cf5c57d7ce03d6150`, 13,777 B, 340 lines, 5 hunks, 1 file (service.c) |
| patch base (fresh pre-edit copies, REV2b tree) | service.c `9522c9cc...` (unchanged by 0004-0011); cfg80211.c `b0d18337...`; d2h.c `cb04f88e...` (both unchanged by 0012) |
| edited source | service.c `29fac5a9...` |
| patches 0002-0011 | UNCHANGED |
| KAT sources (unchanged) | sso `95499e6a...` (87/87), rx-attrib `cc0733a4...` (85/85), stock-parity `d7c3ff04...` (116/116) |

Host-side artifact check: `modinfo` shows `ete_arm_parity:uint`; `nm` shows
`hi5622_ete_arm_parity`, `hi5622_ete_parity`, `ete_parity_show`, `dev_attr_ete_parity`;
`strings` shows the `ete_parity:` row and the W1/W2 logs; params=94.

## 7. Regeneration commands

```sh
# 0. pre-edit copies of the changed file + the base refs (REV2b tree)
mkdir -p /tmp/a25/snapshot
cp -p /home/shibbityshwab/stockparity/tree/service.c \
      /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
      /home/shibbityshwab/stockparity/tree/d2h.c /tmp/a25/snapshot/
sha256sum /tmp/a25/snapshot/*   # service.c 9522c9cc...; cfg80211 b0d18337...; d2h cb04f88e...

# 1. build gate for the 94-param module (one-time edit, pinned in A25-pins.txt)
#    tools/build.sh: EXPECT_PARAMS=94   (was 93); sha256 bb8c4215...

# 2. clean build TWICE (both overwrite tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a25/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a25/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: 4eacba74... and 451a52f5...

# 3. host KAT (all three blocks; unchanged sources)
OUT=/tmp/a25 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87, 85/85

# 4. regenerate the tracked patch from the pre-edit copy + the edited tree
cd /tmp/a25
diff -u --label a/service.c --label b/service.c \
     snapshot/service.c /home/shibbityshwab/stockparity/tree/service.c \
     > 0012-ete-arm-parity.patch
sha256sum 0012-ete-arm-parity.patch   # ddc6845c...
cp 0012-ete-arm-parity.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 5. verify forward + reverse
rm -rf /tmp/a25/fwd && cp -a /tmp/a25/snapshot /tmp/a25/fwd
cd /tmp/a25/fwd && patch -p1 < ../0012-ete-arm-parity.patch
cmp /tmp/a25/fwd/service.c /home/shibbityshwab/stockparity/tree/service.c
rm -rf /tmp/a25/rev && mkdir -p /tmp/a25/rev
cp -p /home/shibbityshwab/stockparity/tree/service.c /tmp/a25/rev/
cd /tmp/a25/rev && patch -p1 -R < ../0012-ete-arm-parity.patch
cmp /tmp/a25/rev/service.c /tmp/a25/snapshot/service.c

# 6. default-off proof
sed -n '/static void hi5622_ete_arm_parity_try/,/st->attempted = true;/p' \
    /home/shibbityshwab/stockparity/tree/service.c   # first statement returns when 0
grep -n 'writel' /home/shibbityshwab/stockparity/tree/service.c  # only W1/W2 sites in the function
```

## 8. Risks (fire plan must account for these)

1. **W1 is a device-IO write to glue CA 0x400392E8** (the vendor's chn_res RMW). The cleared bits
   are a glue channel-resource reset whose semantics are [U]; a bad value could wedge the
   glue/ETE path. One write per load, MMIO-only, reverted by a power-cycle (no flash/firmware/
   PCI-config persistence).
2. **W2 writes the ETE intr clear register CA 0x4003950C** (write-1-to-clear OR of the status
   bits). At most 4 writes, never with a zero mask, never on SR-error bits or a DR-done bit.
3. A bad write can wedge the ETE/PCIe path: the fire must have the **recovery door armed** and a
   power-cycle at hand; abort/STOP on any anomaly (readback mismatch, 0xFFFFFFFF window,
   exception-mask change, AER/SError in dmesg, heartbeat stop).
4. Default-off: with `ete_arm_parity=0` there is no read and no write from this experiment; the
   default boot is the accepted line.
5. No new host memory, no DMA, no firmware-RAM write, no mailbox write, no rmmod.

## 9. Evidence map / constraints

* `evidence/A25-build-gates.txt`, `A25-build-determinism.txt`, `A25-build1/2.log`,
  `A25-build1/2-gates.out` - the two clean builds and their identical shas (params=94)
* `evidence/A25-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A25-patch-verify.txt` - forward+reverse apply and the default-off proof
* `evidence/A25-pins.txt` - every sha/size, the param/gates/writes table, abort states and risks
* local (gitignored) build evidence: `build/linux-kbuild/a25/`
* A21/A22 were not edited. The A10/A11/A13/A15/A16/A18/A19/A23 reports' shared-artifact pin rows
  were updated to the post-A25 module/deploy values (their round records stay in their own
  `A*-pins.txt`).
* host-only: no router/SSH/fire/bench contact; `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md`
  and the ledger were not touched; nothing committed or pushed.
