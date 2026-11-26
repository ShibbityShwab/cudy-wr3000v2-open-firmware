# wifi-fire-prep - the EDCA payload fix (TASK 1) + the R5-on-merged port (TASK 2) for the IMAGE #3 merged module lineage

**Lane:** `wifi-fire-prep` (fire-preparation lane, host-only), 2026-11-28.
**HOST-ONLY:** no bench contact, no device write, no flash, no commit. Both
deliverables live under this lane directory; the built `.ko` files are local
evidence only (`/tmp/fireprep-edca-art/`, `/tmp/fireprep-r5merged-art/`) and
are never committed. The Lead reviews and commits.

## TASK 1 (priority, done first) - the EDCA payload fix

**What.** The merged module's `h2d_build_g0_id1d_edca_opt()` (h2d_frames.c)
zeroes the whole 60-byte payload; the STOCK `hmac_edca_opt_timeout_fn` payload
is **20 x 00 then 40 x ff** (wifi-f1-from-capture/FIRE-RECIPE sec. 1, the
capture's g0 id29 EDCA timeout family). The fix is that one tail write:

```c
memset(f->payload + 20u, 0xff, 40u);	/* payload_len stays 0x3c, frame total 72 */
```

No other change (the header builder already emits group 0 / id 0x1d / token 0 /
field A 0 / field B 4 / field C 0). The grammar token stays `echo edca >
$D/h2d_send`. One stale comment is documented, not edited: the merged
`h2d_send_logic.h` enum line still says "exact 0x3c-byte zero payload" - the
recipe's "no other change" rule leaves it; the KAT and this README supersede it.

**Build.** `tools/build-edca.sh` (the app-ie-image3 lane's toolchain/env:
KDIR openwrt-lab-upstream-target linux-6.18.60, CROSS
arm-openwrt-linux-muslgnueabi-, OpenWrt strip-kmod.sh NO_RENAME=1). It first
re-proves the base control build (the pinned `/tmp/wifi-image-3-module`
reproduces the shipped a717c86d module exactly), then builds the patched
module. **Pins:**

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **358,568 B** sha256 **`fc674e57d2c5d2d365c1ab534998560eabdbc90f1fb65496f35f775f230293f7`** |
| `.text` | 160,608 B sha256 **`b1bb89a08ba057d6a376b1c2b9680a908e9cfe9882da9f8f02c6cd530b81878e`** |
| params | **64** (the IMAGE #3 base set, unchanged - no parameter added; NOTE: the shipped a717c86d module has 64 params, not 66 - 66 is the app-ie-rebase count) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build log | 0 warnings, 0 errors |

Patch: `patches/0001-edca-payload-tail.patch` (one hunk, +4 lines),
sha256 `802b0604ec180f72d18e43afb05fc20c2531b579cc1611f78e4569411ac99a84`;
base h2d_frames.c `f6b6da91...` -> patched `c23c043b...` (round-trip proven).

**Host tests** (`tools/run-host-tests.sh`, all device-free):

* L1 `tools/edca-payload-selftest.c` - **16 checks, 0 failures**: the builder
  succeeds, payload_len stays 0x3c, payload = 20 x 0x00 then 40 x 0xff, the
  encoded wire image is 72 bytes with the exact header
  `00 01 00 04 48 00 1d 00 00 00 5a 5a` (compiled against the PATCHED merged
  tree, sha-pinned).
* L2 `tools/merged-edca-logic-selftest.c` - **17 checks, 0 failures**: the
  merged lineage's EDCA case end-to-end (grammar parse, h2d_msg_build
  dispatch, 72-byte wire image, emit plan node_len==72/pad 0x00,
  READY_TXQ_SYNC/ACTIVE gates, budget) - the wifi-h2d-send
  h2d_logic_selftest EDCA case adapted to the merged tree.
* L3 the wifi-h2d-send lane baseline suite (unchanged lane tree):
  h2d_logic_selftest.c **301/301** + selftest.py **251/251**.
* L4 the app-ie-image3 lane host KAT: **55 checks, 0 failures**.

Module KAT: `tools/kat-edca.sh` - **20/20 PASS** (artifact pins, param count,
vermagic, `.text`, witness strings, patch pin, base manifest, the host suite).

**Fire:** `RUNBOOK-EDCA.md` - fresh power cycle, scp the module, the exact
merged-lineage insmod line (image #3 packaged defaults + he_caps=1 as the last
session used + the box's current values incl. ap_chan_wait_ms=0), the endpoint
0000 ladder (h2d_ctx_create=3 / h2d_txq_sync72=1), the 2.4 GHz open HE AP, the
RX baseline, F-A (`echo edca > $D/h2d_send`), F-A2 (budget=11 -> exactly 10
posts ~0.4 s apart), PASS/FAIL/STOP rules from wifi-f1-from-capture sec. 3.

## TASK 2 (time-boxed) - the R5-on-merged port assessment **and port**

**Assessment verdict: TRACTABLE - and ported, built and tested in this lane.**

The band1 lineage's final state (gates-inverted + R5 order, `/tmp/r5-build`)
was compared with the merged tree (`/tmp/wifi-image-3-module`):

* the merged tree lacks **exactly**: the four files
  `hi5622_vap_start_g0.{c,h}` (the 0x0065 VAP start + G1..G13/G12 gates) and
  `hi5622_band_start.{c,h}` (the 0x0242 band start); the `vap_add_index`
  parameter + fail-closed index wiring in hi5622_vapscan_provider.c; the
  `vap_start_g0`/`band_start`/`band_start_fallback` parameters, the two plan
  steps (R5 enum: SSID=5 AP_CFG=6 VAP_START_G0=7 BAND_START=8 VAP_START=9),
  the plan-fill + post sites (the R5 phase-A AP-config-before-0x0065 order,
  the phase-B trailing carrier VAP start, the post_ap_seq_frames refactor),
  and the status lines;
* the merged tree keeps (untouched, verified byte-identical after the port):
  `hi5622_he_caps.{c,h}`, `hi5622_ba.{c,h}`, hi5622_cfg80211.c, the
  desc_table/dfs_mode/band5g/beacon5g chain, and every one of its 64
  parameters.

**Port.** The five committed patches (see `evidence/` pins; each applies with
zero fuzz and the whole series reproduces the ported tree source-for-source,
round-trip proven):

| patch | content |
| --- | --- |
| `patches/0001-r5merged-new-files.patch` | the four band1 files at the final R5 state (gate-inverted + R5 headers), from the R5 lineage |
| `patches/0002-r5merged-scan.patch` | hi5622_scan.c: includes, extern vap_add index, the three band1 params + outcome statics, read-state snapshot helpers, the R5 phase-A/B plan + post sites, the post_ap_seq_frames refactor, status lines |
| `patches/0003-r5merged-scan-logic.patch` | plan enum (R5 order), plan signature (+vap_start_g0/+band_start), plan fill, step names |
| `patches/0004-r5merged-kbuild.patch` | + `hi5622_band_start.o` + `hi5622_vap_start_g0.o` (he_caps.o/ba.o stay) |
| `patches/0005-r5merged-vap-add-index.patch` | the `vap_add_index` param + fail-closed module/field-B/parent wiring |

The honest conflict that surfaced during the first build: the merged tree has
no `hi5622_vap_add_index` symbol (the band1 lineage defines it in
hi5622_vapscan_provider.c) - modpost caught it, patch 0005 resolves it. The
ported `hi5622_scan.c`, `hi5622_scan_logic.{c,h}`, `hi5622_vap_start_g0.{c,h}`,
`hi5622_band_start.{c,h}` and `hi5622_vapscan_provider.c` are **byte-identical
to the R5 lineage's** files (sha-pinned); the merged-only files are untouched.

**Build.** `tools/build-r5merged.sh` (same toolchain/env, base control
re-verified). **Pins:**

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **376,556 B** sha256 **`e0f3a2dfce96bd9974bf0f4f962eec9196adf8730dba435fba3b1e686c7a450a`** |
| `.text` | 166,048 B sha256 **`289a94b6c2681232d36ba2ca4fbaa240689c538a05ac1bc1e95cfd7ec364ff66`** |
| params | **68** (the merged 64 + `vap_add_index` + `vap_start_g0` + `band_start` + `band_start_fallback`; he_caps/ba_enable/band5g/desc_table/dfs_mode/ap_chan_wait_ms all remain) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build log | 0 warnings, 0 errors |

**Host tests** (`tools/run-r5-host-tests.sh`, the lane's 405-check suite
adapted to the merged lineage):

* L1 the R5 C selftest (send-4 source + gates 0002 + R5 0002 on a throwaway
  copy, compiled against THIS lane's ported tree): **295 checks, 0 failures**;
* L2 the R5 Python order test (`../wifi-band1-start-send-5/tools/r5_order_frame_test.py`
  against the ported tree): **110 checks, 0 failures**;
* L3 `tools/r5merged_extra_test.py` (the merged-specific adaptation: he_caps/
  BA Kbuild objects, merged files untouched by the port, 68 params incl. all
  merged knobs): **37 checks, 0 failures**.

Module KAT: `tools/kat-r5merged.sh` - **37/37 PASS** (artifact pins, 68
params, vermagic, `.text`, the R5 + he_caps witness strings, the ported-file
byte identity, the base manifest, the adapted host suite).

**Fire:** `RUNBOOK-R5.md` - fresh power cycle, scp, the merged-lineage insmod
line (image #3 defaults + R5 recipe R1 knobs: band5g=1 vap5g=1
ap_chan_wait_ms=300 desc_table=1 dfs_mode=1 band_start=1 band_start_fallback=0
+ vap_add_index=0 vap_start_g0=1 + he_caps=1/ba_enable=0 as the last session
used; the merged lineage has no app_ie params), the endpoint 0000 boot ladder
+ C2 pair, the ch40 AP procedure (ssid cudy-ap-test-5g40, channel=40), the
expected 9-step plan dmesg order, the R3 probe pack (P1 0x404C4220 = 0x1029,
P9 state, P12 RF image, P13 on-air 5200 beacon, P14 optional), and the
verdict/abort rules.

## Files

| file | content |
| --- | --- |
| `RUNBOOK-EDCA.md` | TASK 1 fire recipe (merged lineage) |
| `RUNBOOK-R5.md` | TASK 2 fire recipe (merged lineage, R5 order) |
| `patches/0001-edca-payload-tail.patch` | the EDCA delta (one hunk) |
| `patches/0001..0005-r5merged-*.patch` | the R5-on-merged port series |
| `tools/build-edca.sh`, `tools/kat-edca.sh`, `tools/run-host-tests.sh` | TASK 1 build / KAT / host suite |
| `tools/edca-payload-selftest.c`, `tools/merged-edca-logic-selftest.c` | TASK 1 device-free EDCA checks |
| `tools/build-r5merged.sh`, `tools/kat-r5merged.sh`, `tools/run-r5-host-tests.sh` | TASK 2 build / KAT / adapted host suite |
| `tools/r5merged_extra_test.py` | TASK 2 merged-lineage adaptation checks |
| `evidence/` | base control, builds, KATs, host tests, source pins (all reproducible) |

## Reproduce

    tools/build-edca.sh && tools/kat-edca.sh                  # TASK 1
    tools/build-r5merged.sh && tools/kat-r5merged.sh          # TASK 2
