# MANIFEST - the pinned firepack modules for the next bench block

**Lane:** `firepack` (host-only preparation lane), **2026-11-28** (repo clock; host
2026-11-27). Every module below was **rebuilt on this host from the committed
patch/build tooling**, and every documented lane pin (sha256 / size / parameter count)
was reproduced before the artifact was staged. No device contact, no network, no flash.

* Durable location: **`/home/shibbityshwab/firepack/`** (the artifacts - never in the
  repo; the repo stores pins and logs only).
* Per-artifact detail: `<firepack>/<name>/PIN.txt` + `parms.txt` + the build log.
* Offline verification: `sh /home/shibbityshwab/firepack/verify.sh`
  (2026-11-28 run: **18/18 match, 0 drift**).
* The commanded sequence: [FIRE-ORDER.md](FIRE-ORDER.md).
* Build provenance: [README.md](README.md) sec. Rebuild; logs in [evidence/](evidence/).

Host: Linux workstation, 16 cores; toolchain **OpenWrt GCC 14.4.0 musl-eabi
arm_cortex-a9** under `/home/shibbityshwab/openwrt-lab-upstream-target`;
KDIR `.../linux-hisilicon_luofu/linux-6.18.60`; vermagic of every module
`6.18.60 SMP mod_unload ARMv7 p2v8`, depends `cfg80211`, license GPL.
Every build: **0 warnings / 0 errors**.

## 1. Fire artifacts (one module = one boot; only one can be loaded at a time)

| # | name | lane / delta | fire file | sha256 | size (B) | params | `.text` sha256 | rung |
| ---: | --- | --- | --- | --- | ---: | ---: | --- | --- |
| 1 | `w3knob` | wifi-rx-class-gate, `0004-w3-class-field.patch` | `hi5622_wifi.ko` | `0e237c620f47bd693b94e12eeb879650dc645dff29a7c3f5ad16b41de319d2ae` | 388,724 | 68 | `cff0754577a188df69095589d85ba3b5cf1019aba03191e2fc14369f4b754b80` | RX gateway W3 (the knob) |
| 2 | `beaconfix3` | wifi-beacon-fix-0065, patches 0001-0003 | `hi5622_wifi.ko` | `32b1655c822642f7edc10a033ce411b639937d3ba99072b3948e295e6486fc06` | 386,308 | 68 | `8254ed43ef8a6f7c3c8fae05eb3bd5dc47b8b9e72598113f5fb6840f1f57897b` | 5 GHz beacon H2/H3 |
| 3 | `dfs160b` | dfs160b, `0001-dfs160b.patch` | `hi5622_wifi.ko` | `006a94cf6bcb6f53887c83aa4ad3a0f057358301d9a350a139ae178acac0a183` | 383,020 | 68 | `5e14008fab4707afdf55ab3ea864129abfc65979c3e4b0b2e572f6593ead5faa` | 160 MHz R1a / legacy R1b |
| 4 | `monitor2` | monitor2, `0001-monitor-mirror.patch` (543 lines) | `hi5622_wifi.ko` | `8e7974170ca125eec3a06ac564c8c9810c14a1094aa95b551d2aff783e94832a` | 1,471,772 | 65 | `538e31bb35b9f64dbef91e58909a62f26eca5c581320e03babe2e84f17c6ea40` | monitor R1 (metadata) |
| 5 | `ba-tx` | wifi-ba-tx-impl, `0001-ba-tx-impl.patch` | `hi5622_wifi.ko` | `234b3d4b961037e1a5465cc4cc38ab4603b2c71c451d06ac5ba7212b0104d841` | 406,168 | 66 | `702591233a117f0ccf7db2c6ce75ea0ee81c1e4307c10769bda4b7e2d20ec8fc` | BA B2 (armed, no peer) |
| 6 | `ba-skeleton` | wifi-ba-agg, `0001-ba-skeleton.patch` | `hi5622_wifi.ko` | `784608410b4dd8e4c74be9b923d62465d4c397d12e84ee2ce58710efcc33de02` | 359,992 | 58 | `37ceaaca657c19b83a6e64990ae3f26005a75ac07b1e9ec8a1a438abf9cf8b83` | BA B1 / B2 inert |
| 7 | `rc2` | wifi-rc-impl-2, `0001-rate-ctl-2.patch` | `hi5622_wifi.activity.ko` | `3d43a3cd261d28245e47a964161a0d605caae97a70baa81bea1eee630e294536` | 401,884 | 67 | `ba81e4b38b4a965143b7a7689c9639525e9af9852e05c968c9da65ff42ab7839` | RC-2 R1 (corrected C2) |
| 8 | `twt` | wifi-ax-twt-impl, `0001-twt-enable.patch` | `hi5622_wifi.installed.ko` | `ed13145a99a4b5dacc3b043abccddec333d51e8d129410c1c869d94544c01f93` | 362,540 | 65 | `1d7d6ddae70a9044c917381c52a124fed6adf6546489fece2b0ab6de9f5eb8e4` | TWT H1-H5 |
| 9 | `app-ie` | app-ie-image3, `0001-app-ie-image3.patch` | `hi5622_wifi.ko` | `2a2fff3508bdbffad4a23d04c31c17ef91f7ce46ae190fdae090119bcb6263e2` | 364,516 | 66 | `c1ad137974b6866bbc7cdc1971288ade203bf9dfcca6421b73343ef3d50b9417` | app-IE H1-H3 |

Each artifact dir also carries the alternate build forms where the lane produced them
(`hi5622_wifi.unstripped.ko`, `rc2/hi5622_wifi.unstripped.ko`,
`twt/hi5622_wifi.activity.ko`). **The fire file is the one named above** (the other
forms are identity/reference only; their `sha256` is not the fire pin).

## 2. Controls (provenance/rollback; never a fire artifact of this block)

All rebuilt and pin-verified; staged under `/home/shibbityshwab/firepack/_controls/`.

| control | sha256 | size (B) | params | role |
| --- | --- | ---: | ---: | --- |
| `image3-a717c86d` | `a717c86db2b974cfa4c5560648508cbb589f67b47393a48993ee8eb939321fed` | 358,544 | 64 | the shipped IMAGE #3 module (the rollback module on disk; the base of the 0001/0004 chains) |
| `r5-24f7221b` | `24f7221bfc4c79971ce1a0aa93cfdc2c0293261226c24111037c094ab13fa70c` | 383,240 | 65 | the R5 chain fire artifact (the base of ba-tx and the dfs chain) |
| `r5merged-e0f3a2df` | `e0f3a2dfce96bd9974bf0f4f962eec9196adf8730dba435fba3b1e686c7a450a` | 376,556 | 68 | wifi-fire-prep TASK 2 R5-on-merged fire artifact (beaconfix3 control gate) |
| `beaconfix-e23b4fd9` | `e23b4fd98cd8112b057a0abbb78b36aa46a8f2e119127fde33788c3510993e47` | 381,972 | 68 | beaconfix 0001 (fired 01:15 - G15 refused, expected) |
| `beaconfix2-99b6677a` | `99b6677ac8460b77963e1be0e16c75d662e6e53532ba4f69ef3be2724bf7e00a` | 385,484 | 68 | beaconfix2 0002 (fired 01:45) |
| `dfs-set-1b47f0da` | `1b47f0daff7e2e48d0ac6dcbc34b4135872f6a16088e8d20b88c71d47c684acb` | 391,388 | 66 | dfs160b lineage: 0x07E7 DFS-SET |
| `dfs-order-a5ec150c` | `a5ec150cfc7d7b8df1b87bd59f5847f0e720b772e69524c76f2d26620babdb7e` | 391,408 | 66 | dfs160b lineage: ARM before dfs_mode |
| `dfs-relax-6c50d796` | `6c50d796a80b4afd1bb008ce89d0c51d25d642eb2a35101f16dc584790d27948` | 392,868 | 66 | dfs160b base (the A-rung lineage tip) |
| `5ghz-ready-13366151` | `1336615135113113d7dd57ba81f9433ac6bb0332482be019adbe242464892d53` | 351,008 | 57 | ba-skeleton base |

## 3. Source lineage (the chain the artifacts chain from)

The committed lanes' patches chain `wifi-dp-air/src` -> the R5 chain -> the IMAGE #3
merged tree; the reconstruction recipe that worked is
`wifi-fire-prep/README.md` (TASK 2) + `wifi-beacon-fix-0065/W3-KNOB.md` sec.
Regenerate. Reproduced here, artifact by artifact:

    IMAGE #3 merged module tree (a717c86d source, 64 params, 97 files)
      = F2 5 GHz chain (r1-band + desc_table + dfs_mode + field-B)
        + wifi-rx-watermark + wifi-ba-agg skeleton + wifi-ax-he-caps
      |-> fireprep EDCA  fc674e57 (not in this firepack; the EDCA rung is closed)
      |-> fireprep R5-merged e0f3a2df  +0001 e23b4fd9 +0002 99b6677a +0003 32b1655c
      |     |-> w3knob 0e237c62                    (+0004-w3-class-field.patch)
      |-> monitor2 8e797417, rc2 3d43a3cd, twt ed13145a, app-ie 2a2fff35
      R5 byte-exact chain tip 24f7221b
        |-> ba-tx 234b3d4b
        |-> dfs-set 1b47f0da -> dfs-order a5ec150c -> dfs-relax 6c50d796 -> dfs160b 006a94cf
      5 GHz ready base 13366151
        |-> ba-skeleton 78460841

The base trees (scratch, vendor-derived, **never committed**) are mirrored in
`/home/shibbityshwab/firepack/_basetrees/` with per-tree `MANIFEST.sha256`:
`wifi-image-3-module` (100 source files), `fireprep-r5merged` (104), `beaconfix-tree` (104),
`beaconfix2-build` (104), `beaconfix3-build` (104), `r5-build` (98),
`wifi-5ghz-ready-build` (88), `dfs-relax-build` (100).

## 4. Build evidence (in [evidence/](evidence/))

| file | content |
| --- | --- |
| `evidence/builds/` | every build log of this lane (chain cascade, beaconfix3, w3knob, dfs relax+160b, monitor2, rc2, twt, app-ie, ba-tx, ba-skeleton) |
| `evidence/VERIFY.txt` | the offline `verify.sh` transcript (18/18) |
| `evidence/MANIFEST.tsv` | the machine-readable pin table (same rows as sec. 1-2) |
| `evidence/host-tools-selftests.txt` | per-lane host-suite results recorded in the build logs |

## 5. Honesty notes / gaps

1. **Every artifact is a whole driver.** The feature artifacts each carry *their own*
   base lineage (see sec. 3) - there is **no committed module that combines the
   beaconfix3 gates with a feature rung**, so a feature rung cannot also claim the 5 GHz
   beacon or the RX gate. The one exception is `w3knob`, which is the beaconfix3
   artifact + the knob (it carries the beaconfix gates).
2. **monitor2 has no committed insmod line.** Its lane gives the module
   (`monitor=0/1`) but no parameter line; FIRE-ORDER.md R3 uses the accepted
   IMAGE #3 64-parameter profile + `monitor=0/1` and marks it **derived**. The
   lane's R1 also assumes an in-boot rmmod/reload, which the project's
   never-rmmod-after-release rule forbids - FIRE-ORDER splits it into two fresh boots.
3. **monitor2 and ba-tx whole-file shas are build-path dependent** (debug/build-id
   strings). They are pinned at the lane's default build path and reproduced exactly:
   monitor2 at `WORK=/tmp/monitor2-work/src`, ba-tx at `/tmp/ba-tx-build` +
   `/tmp/batx-artifact`. The `.text` sha is the path-independent identity.
4. **`rc2` and `twt` fire forms are not the "installed" strip-kmod forms** - `rc2`
   fires the activity strip (`hi5622_wifi.activity.ko`), `twt` fires the OpenWrt
   installed form (`hi5622_wifi.installed.ko`); both are the exact files their lane
   FIRE-RECIPEs deploy.
5. **`app-ie`'s slot readback will likely still be empty** (classes 3/4/9 are
   provably not stored by the AP-start posting; the vendor path is the WEXT
   `mac_vap_save_app_ie` mirror-before-post). The fire proves the frame pipeline
   only; do not claim an on-air 0xDD element.
6. **The dfs160b base is the A-rung lineage, not the image #3 lineage**; its 5 GHz
   on-air PASS (D14) stays gated on the firmware band-1 emission (G2 of its recipe).
7. The two gate rungs (`w3knob`, `beaconfix3`) were already fired on 2026-11-28 with
   closed/host-complete verdicts (ledger); they are in this block as clean-boot
   re-confirmations of the rebuilt artifacts - see FIRE-ORDER.md sec. R1/R2.
