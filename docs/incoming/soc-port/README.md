# incoming/soc-port - SoC-port driver advance: PIE/LSW backend links (host-only)

**Lane:** `socport` (host-only build lane). **Date:** 2026-11-28 (repo clock; host clock
2026-11-26). **Status: HOST-ONLY, BUILD-VERIFIED PATCHES - NOTHING RUN ON HARDWARE.**
No router contact of any kind (no SSH, UART, TFTP, flash or bench network); no vendor binary,
blob, DTB or calibration data is contained in this directory. Publication status of the parent
repository is unchanged.

## What this lane is

A bounded advance of the two SoC-port blocks that the upstream checklist marks **BLOCKED**
(`docs/upstream/SUBMISSION-STATUS.md` item 21: "PIE/GEMAC/LSW data path ... redesign the
PIE/GEMAC split before netdev review"):

| gap | block | what was missing (spec vs driver) | what this lane delivered |
| --- | --- | --- | --- |
| 1 | internal LSW switch + MAC ports | the spec requires one switch core with per-port netdevs and a switchdev notifier; the driver validated the DT port model but registered no port binding, and readiness was a file-scope singleton | per-instance backend registry keyed by `struct device`, `hisilicon,switch` phandle in the MAC binding + DTS, port-netdev bind/unbind API, switch core records the hardware-port <-> netdev map |
| 2 | PIE packet engine + GEMAC front end | the spec's interface is an internal per-instance contract; the driver used process-global `luofu_pie_ctrl`/`luofu_pie_state` and exported singleton predicates (`luofu_pie_armed/probed/xmit/...`), so the MAC/engine relation was implicit and order-dependent | `hisilicon,pie` phandle in the MAC binding + DTS, per-instance backend published by the engine, backend-based xmit/RX-register APIs, probe-defer/refuse decided from the named instance, all global state removed |

No register value, write ordering, clock/reset sequence, ring geometry, arm gate or kernel
command-line gate is changed. The bench-armed behaviour is preserved: when the named engine is
armed and the named switch is ready the MAC registers exactly as before; when they are not, the
MAC refuses exactly as before.

## Deliverables

| file | content | sha256 |
| --- | --- | --- |
| `patches/0001-dt-bindings-net-luofu-gmac-backend-phandles.patch` | `hisilicon,pie` / `hisilicon,switch` properties for the GMAC binding (provider semantics documented) | `ff1bd4d187cf10738a7adb0f26a37fc9a4769a9df2dbfd5a82e71310295ced3c` |
| `patches/0002-net-luofu-gmac-backend-phandles.patch` | the driver change: PIE backend registry + LSW backend/port model + GMAC phandle resolution (5 files, 38 hunks) | `e9b52caa18f67b263a8ea172064eecdd9b203aaab31f324108cc8736026e761f` |
| `patches/0003-arm-dts-luofu-gmac-backend-phandles.patch` | board DTS: `hisilicon,pie`/`hisilicon,switch` on the five GMAC nodes (applies to the opensource repo `target-skeleton/dts/luofu-r116.dts`; the target-tree copy is the same file at `target/linux/hisilicon/dts/luofu-r116.dts`) | `00099cc444376f2579bf1dccef5687b23ad01fc8503cc8353296072c89d3a28f` |
| `REPORT.md` | the gap analysis, what is implemented, the build evidence, the exact next steps and the hardware-only prerequisites | - |
| `EVIDENCE.md` | claim -> artifact map (build logs under `evidence/`) | - |
| `evidence/` | kernel compile, W=1 changed-object compile, `make world` image build logs and hashes (no binaries) | - |

## Apply

`0001` and `0002` are **kernel-tree** patches (`a/drivers/...`, `a/Documentation/...`); `0003`
is the **board DTS source of truth** in the opensource repository. Concretely:

```
# kernel tree (or copy into target-skeleton/target/linux/hisilicon/patches-6.18/
# as 068-*/069-* after 067, which is how the validation lane did it)
cd <openwrt>/build_dir/target-*/linux-*/linux-6.18.60
patch -p1 -i <lane>/patches/0001-dt-bindings-net-luofu-gmac-backend-phandles.patch
patch -p1 -i <lane>/patches/0002-net-luofu-gmac-backend-phandles.patch

# opensource repository root
git apply docs/incoming/soc-port/patches/0003-arm-dts-luofu-gmac-backend-phandles.patch
# and apply the same change to the target-tree copy the image build uses:
#   target/linux/hisilicon/dts/luofu-r116.dts
```

The board DTS patch also changes the *target tree* copy of the same file
(`target/linux/hisilicon/dts/luofu-r116.dts`); in the validation lane that copy was replaced
directly and the image build used it. Full build commands and results: `REPORT.md` section 4.

## Safety and publication constraints honoured

- Host-only: no device command, no bench link, no UART/TFTP/flash; no network access.
- Write scope respected: only `opensource/docs/incoming/soc-port/` and the scratch tree under
  `/home/shibbityshwab/socport/` were written.
- No vendor bytes: the patches contain our own GPL-2.0 sources only; no vendor object, blob,
  extracted DTS, calibration/EFUSE data or per-unit MAC/serial appears.
- The bench arm gates (`luofu_pie.arm=1`, `luofu_switch.arm=1 ...`) and the disabled-by-default
  register writes are untouched: a normal boot still refuses before the first MMIO write.
