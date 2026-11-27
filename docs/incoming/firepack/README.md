# firepack - the pinned, rebuildable module set for the next bench block

**Lane:** `firepack` (host-only preparation lane), **2026-11-28** (repo clock; host
2026-11-27). **HOST-ONLY:** no device contact (never 192.168.1.1 / 192.168.10.1), no
network downloads, no flash. This lane rebuilds and pins every module the next bench
block needs so the bench time is pure firing.

The **artifacts themselves live outside the repo** in the durable firepack
`/home/shibbityshwab/firepack/` (a `/tmp` wipe has cost the bench a whole artifact set
once; `/tmp` is not evidence). This directory holds the **pins, the manifest, the fire
order and the build logs** - never a `.ko`, never vendor/firmware bytes, never a
secret.

## What is here

| file | content |
| --- | --- |
| [MANIFEST.md](MANIFEST.md) | the table of fire artifacts + controls: sha256 / size / params / vermagic / `.text` / lineage / rung |
| [FIRE-ORDER.md](FIRE-ORDER.md) | the exact commanded sequence for the next bench block: rung, module, load line, AP, expected PASS, ledger prior, rollback, never-do list |
| [evidence/](evidence/) | the build logs + the offline verify transcript + the machine-readable pin table |

## The artifacts (durable location: `/home/shibbityshwab/firepack/`)

One subdir per artifact with the fireable `.ko`, a `PIN.txt`
(sha256/size/param count/vermagic/`.text`/source lineage/build command/fire doc/PASS),
`parms.txt`, and the build log. Nine fire artifacts - `w3knob`, `beaconfix3`,
`dfs160b`, `monitor2`, `ba-tx`, `ba-skeleton`, `rc2`, `twt`, `app-ie` - plus nine
`_controls/` (the shipped image module and the lineage control gates) and the
`_basetrees/` scratch-tree mirror that makes the rebuild possible without `/tmp`.

    ls /home/shibbityshwab/firepack/
    sh /home/shibbityshwab/firepack/verify.sh      # 18/18 match, 0 drift (2026-11-28)

## Rebuild (what this lane did; reproducible)

The committed lane build scripts are the source of truth; this lane ran them from the
pinned base trees and reproduced **every documented artifact pin**. The chain:

    # 1. the fireprep R5-on-merged port + the beaconfix lineage + the knob
    sh opensource/docs/incoming/wifi-beacon-fix-0065/tools/build-beaconfix2.sh
    sh opensource/docs/incoming/wifi-beacon-fix-0065/tools/build-beaconfix3.sh
    sh opensource/docs/incoming/wifi-rx-class-gate/tools/build-w3knob.sh

    # 2. the feature rungs (each on its own base lineage)
    sh opensource/docs/incoming/dfs160b/tools/build-dfs160b.sh        # after wifi-5g-dfs-relax build
    WORK=/tmp/monitor2-work/src bash opensource/docs/incoming/monitor2/tools/build-monitor.sh
    sh opensource/docs/incoming/wifi-ba-tx-impl/tools/build-ba-tx.sh
    sh opensource/docs/incoming/wifi-ba-agg/tools/build-ba-skeleton.sh
    sh opensource/docs/incoming/wifi-rc-impl-2/tools/build-rc2.sh      # run from a /tmp copy (it writes its lane evidence)
    sh opensource/docs/incoming/wifi-ax-twt-impl/tools/build-twt-impl.sh
    sh opensource/docs/incoming/app-ie-image3/tools/build-app-ie-image3.sh

Every script discovers the OpenWrt 6.18.60 kernel tree + the GCC 14.4.0 toolchain under
`/home/shibbityshwab/openwrt-lab-*` and **fails closed on any source/artifact sha
drift**. The base trees are mirrored in `/home/shibbityshwab/firepack/_basetrees/`
(per-tree `MANIFEST.sha256`; restore a tree to its script's expected `/tmp` path before
rebuilding - the whole-file shas of `monitor2`/`ba-tx` are build-path dependent, see
MANIFEST.md sec. 5). The full rebuild runbook is
`/home/shibbityshwab/firepack/REBUILD.md`.

**Result:** 9/9 fire artifacts + 9/9 controls rebuilt, **all documented pins
reproduced**, 0 warnings / 0 errors, every lane's host suite re-run by its build
script (C/Python contract tests: 623 beaconfix3 checks incl. 1977 w3knob model checks,
269 dfs160b, 34 monitor2, 211+225 BA-tx, 183 BA skeleton, 67-param rc2 suites, twt
xcheck, 55 app-IE - the per-lane counts are in `evidence/builds/`).

## Artifact policy (why the `.ko` is not in the repo)

The published `opensource/` half must never contain vendor `.o`/`.ko`, firmware blobs,
calibration data or extracted DTS (`PUBLISH.md`, `AGENTS.md`). This lane therefore
writes only text into the repo (pins + logs) and keeps the built modules in the
durable local firepack. Build logs are text; they are committed as evidence.

## Scope discipline

* Writes only under `opensource/docs/incoming/firepack/` and
  `/home/shibbityshwab/firepack/`; no other lane's directory, no `mem-entries.md`, no
  `STATUS.md`, no repo tooling, no `git add`/`commit`/`push` (the Lead reviews and
  commits).
* `rc2`'s build script writes its lane `evidence/build-module.txt`; the lane ran it
  from a `/tmp/rc2-lane` copy so no other lane directory was touched.
* The base trees and the `.ko` files are local evidence only; nothing vendor-derived
  entered tracked text.

## Inputs

* the committed lane docs/tools: `wifi-fire-prep/`, `wifi-beacon-fix-0065/`,
  `wifi-rx-class-gate/`, `dfs160b/`, `monitor2/`, `wifi-ba-tx-impl/`, `wifi-ba-agg/`,
  `wifi-rc-impl-2/`, `wifi-ax-twt-impl/`, `app-ie-image3/`, `wifi-5g-dfs-relax/`,
  `wifi-5g-dfs-order/`, `wifi-5g-dfs-set/`;
* the newest ledger entries (`mem-entries.md` 2026-11-28) and `STATUS.md` sec. 4 for
  the block's prior state (the two gate rungs are already closed host-side).
