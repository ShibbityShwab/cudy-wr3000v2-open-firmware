# REPORT - the two highest-value SoC-port gaps and what advanced

<!-- SPDX-License-Identifier: GPL-2.0-only -->

**Lane:** `socport` (host-only build lane), 2026-11-28.
**Status:** two upstream-review-blocking gaps advanced with host-built patches; **no hardware
was touched and no behaviour is claimed on silicon.** The kernel patches apply on top of the L0
bench series (`patches-6.18/001`-`067`), the DTS patch updates the board source, and all three
are build-verified (full kernel compile and a complete `make world` target-image build,
section 4).

---

## 0. The answer in one screen

The upstream checklist's only **BLOCKED** driver item is
`docs/upstream/SUBMISSION-STATUS.md` item 21: *"PIE/GEMAC/LSW data path ... redesign the
PIE/GEMAC split before netdev review"*. That item decomposes into exactly the two SoC-port gaps
this lane advanced:

1. **The internal LSW switch has no port-object model.** `LSW-SPEC.md` section 9.4 requires one
   switch core with per-port netdevs and a switchdev-ready port binding; the driver validated the
   devicetree port model but never bound a port netdev, and readiness was a file-scope singleton
   (`luofu_switch_state` + exported `luofu_switch_ready()`), with no devicetree relationship
   between a MAC and the switch it egresses through.
2. **The PIE/GEMAC interface is a process-global singleton, not a device-model contract.**
   `PIE-DATAPATH.md` section 11.1 specifies an internal interface between the engine (rings, DMA,
   NAPI) and the MAC (netdev, phylink); the implementation exported singleton predicates
   (`luofu_pie_armed()/probed()/xmit()/rx_register()`) around a global `luofu_pie_ctrl`, so the
   MAC/engine relation was implicit and probe-order dependent.

This lane implements the software half that is safely implementable without hardware - the
device-model links, the port binding and the bindings/DTS nodes - and leaves every unverified
register write, gate and sequence exactly as it was. Hardware-only residue is in section 6.

| item | before | after |
| --- | --- | --- |
| MAC -> PIE relation | global `luofu_pie_ctrl`; `luofu_pie_armed()` polled by every MAC | `hisilicon,pie` phandle resolved per MAC; per-instance `struct luofu_pie_backend`; probe-defer vs fail-closed decided from the named instance |
| MAC -> switch relation | global `luofu_switch_ready()`; no DT relation | `hisilicon,switch` phandle resolved per MAC; per-instance `struct luofu_switch_backend` |
| switch -> port netdev | none (the switch log said "switchdev registration deferred") | port bind/unbind API called by the MAC; switch core records hardware-port <-> netdev and validates it against the DT port model |
| exported ABI | 9 exported symbols, all singleton-shaped | 12 exported symbols, all instance-shaped (PIE 6, switch 6); no global state left |
| global mutable state | `luofu_pie_ctrl`, `luofu_pie_state`, `luofu_switch_state` | none (registries keyed by `struct device`) |
| bindings / DT | none naming the providers | `hisilicon,pie` and `hisilicon,switch` properties documented and present on all five MAC nodes |

Build status: **kernel zImage RC=0; `make world` target image RC=0** (section 4). Nothing was
booted; the arm gates and all register writes are untouched.

---

## 1. Method and evidence base

Read for this lane (as instructed): `opensource/docs/REMAINING-DRIVERS.md`,
`LSW-SPEC.md`, `PIE-DATAPATH.md`, `opensource/target-skeleton/` (board DTS, target tree,
patch stack, port notes), the **current** L0 driver sources
(`drivers/net/ethernet/hisilicon/luofu-{pie,gmac,switch}.c` with their headers and bindings),
plus the current status pages `docs/upstream/SUBMISSION-STATUS.md` section 3 item 21,
`docs/incoming/upstream-blockers/05-driver-yaml-review.md` and
`docs/incoming/upstream-v4/VERIFY-COMPILE.md`.

Two facts shaped the choice:

- **The planning documents are behind the code.** `REMAINING-DRIVERS.md` (2026-11-18) describes
  blocks D/E as "no driver"; the real state is ~7.8k lines of host-built drivers (PIE 2031,
  GEMAC 966, switch 4143) implementing every decoded init sequence of
  `LSW-SPEC.md` section 7 (W3-W22) and `PIE-DATAPATH.md` sections 3-6 (rings, NAPI, RX decode,
  TX descriptor), all behind attended arm gates. So the remaining "missing code" is not another
  register sequence - it is the **integration layer** the upstream checklist names, plus the
  `[U]` table/format work that hardware or GPL source must supply.
- **The verification cost is the limiting factor.** A new driver feature that cannot be
  hardware-exercised is not mergeable; a device-model contract, a binding and a DT node can be
  reviewed and compile-validated without silicon, and they are prerequisites for any later
  hardware campaign to be reviewable. That is why these two gaps are the highest value host-only
  work left.

---

## 2. Gap 1 - the internal LSW switch: port-object model and MAC binding

### 2.1 What the spec says

- `LSW-SPEC.md` section 9.3: "**one switch core platform device with N port netdevs**, a
  switchdev notifier on those ports, and (later) a standard `swdev` attribute set. DSA can only be
  revisited if a future GPL source or bench trace reveals a tag format."
- Section 9.4 (clean-room driver shape): "The port netdev stays owned by the GEMAC driver; ...
  The switch driver validates its resources and **registers the switchdev notifier**; it must not
  change any register in probe until the D1 campaign has verified the write set"; "switch <-> PIE
  coupling is a small in-kernel API ... not DT phandles for every queue".
- Section 6.6 (how our driver should represent ports) and section 9.5 (D1): the switch is a queue/
  egress engine fronted by per-port MACs; D2 (offload) needs the L2/VLAN/ACL table formats, which
  section 8 marks **[U]**.
- The upstream checklist item 21 and the blocker review P1/P2 items (option `hisilicon,*`
  properties must be part of a reviewed binding, not driver-only; nodes stay disabled in upstream
  DTS) apply here.

### 2.2 What the driver did before this lane

`luofu-switch.c` (4143 lines) is a careful bench instrument: it validates 17 windows (15 MMIO +
2 DDR), the CRG clocks/resets and the `ethernet-ports` model, resolves each port's owning
platform device, and implements the W3-W22 write stages behind nine module parameters. But:

- `struct luofu_switch_port` had no `netdev` field - the port netdev was resolved only to a
  `struct platform_device`;
- the probe log said it literally: *"port netdevs: owned by the GEMAC front end; switchdev
  registration deferred"* (file header: "no netdev and no switchdev notifier");
- readiness was published through `static enum luofu_switch_state` +
  `EXPORT_SYMBOL_GPL(luofu_switch_ready/probed)`, a process-global with no identity;
- a MAC reached the switch through that global: `if (!luofu_switch_ready()) return
  dev_err_probe(...)`.

### 2.3 Exact missing code (spec vs driver)

1. A **per-instance backend** the MAC can resolve, replacing the singleton predicates.
2. A **port-netdev binding**: a `struct net_device *` per switch port, a bind/unbind API with
   hardware-port validation against the DT port model, and a call from the MAC when its netdev is
   registered/unregistered.
3. A **devicetree-visible MAC -> switch relation** (`hisilicon,switch` phandle), the matching
   binding property, and the board DTS phandles - so the topology the driver assumes is described
   where reviewers expect it, not inferred from node order.
4. A **switchdev-ready object identity**: with the port binding in place, a future
   `switchdev_bridge_port_offload()` call has the objects it needs. (The object *handlers* remain
   out of reach: the L2/VLAN/ACL table formats are `[U]`, section 8 of `LSW-SPEC.md`.)

### 2.4 What this lane implemented (patch `0002`, switch half)

- `luofu-switch.h`: new opaque `struct luofu_switch_backend` and six documented functions
  `luofu_switch_backend_{get,probed,ready,cpu_mirror_link_up,port_register,port_unregister}`;
  the old `luofu_switch_{probed,ready,cpu_mirror_link_up}` declarations are gone.
- `luofu-switch.c`:
  - a registry `luofu_switch_backends[LUOFU_SWITCH_MAX_INSTANCES]` keyed by `struct device *`,
    protected by a mutex; every probe reserves its slot (`backend_bind`), and every exit path
    publishes it (`backend_update`): `-EPROBE_DEFER` leaves it unpublished (consumer defers),
    a hard error publishes "probed, not ready", success publishes the switch pointer and ready;
  - `struct luofu_switch_port` gains `struct net_device *ndev`; bind/unbind write it with
    `READ_ONCE`/`WRITE_ONCE`, validate the hardware port exists in the DT model, reject a second
    owner with `-EBUSY`, and log the binding;
  - `luofu_switch_backend_cpu_mirror_link_up()` keeps the bench mirror re-latch but takes the
    backend instead of reading the internal `luofu_switch_instance` global;
  - the header/comment prose now states exactly what is and is not implemented.
- `luofu-gmac.c` (switch half, patch `0002`): resolves `hisilicon,switch`, defers until the
  switch probe ran, refuses with the same diagnostic as before when the named switch is not
  ready, binds the port netdev after `register_netdev()` and unbinds it in `.remove()`.

### 2.5 What remains for the LSW (hardware-only, section 6)

The switchdev **object handlers** (`port_obj_add/del`, bridge/VLAN attributes): the L2, VLAN,
IFC/ACL, table-38 scheduler and VP-class formats are `[U]` (`LSW-SPEC.md` sections 8, 7.9-7.11)
and the W22 NAPT init is the only forwarding-relevant sequence proven on the bench. A handler
that programs guessed tables is a bench hazard, not a feature. The port binding delivered here is
the object foundation for that later work.

---

## 3. Gap 2 - the PIE packet engine and the GEMAC front end: per-instance backend

### 3.1 What the spec says

- `PIE-DATAPATH.md` section 2: the vendor split is `GEMAC port (phylink MAC, config only) <->
  internal LSW <-> PIE (rings/DMA/NAPI) <-> netdev`; the MAC owns the netdev/phylink and
  tail-calls the engine; the engine owns everything DMA.
- Section 11.1 (shape decision): "**in one new module (or two modules linked by
  `EXPORT_SYMBOL_GPL`)** - the MAC checks that it is armed before registering a netdev and then
  forwards its transmit path to it"; "the vendor `desc8` becomes our documented resource".
- Section 11.2 P4/P6: probe builds the netdev, checks the PIE backend armed **and** the LSW egress
  map ready, registers; P6 splits the upstream series. The interface is an *internal* contract,
  not an ABI.
- The upstream checklist item 21 explicitly names this split as review-blocking; the blocker
  review P3 item 14 adds that upstream drivers should not rely on ordering accidents.

### 3.2 What the driver did before this lane

`luofu-pie.c` published a singleton: `static struct luofu_pie *luofu_pie_ctrl` plus
`static enum luofu_pie_state`, with `EXPORT_SYMBOL_GPL(luofu_pie_armed)`,
`luofu_pie_probed()`, `luofu_pie_xmit(skb, ndev, port)`,
`luofu_pie_rx_register(port, ndev)`/`rx_unregister()`. `luofu-gmac.c` polled the globals in
probe (`if (!luofu_pie_armed()) { if (luofu_pie_probed()) ... }`) and called the singleton
functions. There was no devicetree relation between a MAC node and the PIE node; the header
comment documented the assumption "there is exactly one PIE instance on this SoC".

### 3.3 Exact missing code (spec vs driver)

1. A **per-instance backend object** owned by the engine, published on successful arm (and a
   "probed but refused" state so consumers fail closed instead of deferring forever).
2. A **devicetree-visible MAC -> engine link** (`hisilicon,pie`), binding property and board DTS
   phandles, plus a documented probe-defer contract.
3. **Backend-based operations** for the three calls the MAC makes: xmit, RX port register,
   RX port unregister - with the same drop/refusal semantics as the singleton version.
4. **Removal of the globals** (`luofu_pie_ctrl`, `luofu_pie_state`), which is what a reviewer
   objects to in a per-port netdev driver: two MACs must never observe another instance's state.

### 3.4 What this lane implemented (patch `0002`, PIE/GEMAC half)

- `luofu-pie.h`: new opaque `struct luofu_pie_backend`, and
  `luofu_pie_backend_{get,probed,armed,xmit,rx_register,rx_unregister}`; the singleton
  declarations are gone.
- `luofu-pie.c`:
  - registry `luofu_pie_backends[LUOFU_PIE_MAX_INSTANCES]` keyed by `struct device *` with a
    mutex; `_publish(dev, pie)` on success, `_publish(dev, NULL)` on refusal and in the devm
    disarm action (so a MAC that still holds the backend drops frames instead of dereferencing a
    torn-down engine - same net effect as the old `luofu_pie_ctrl = NULL` but per instance);
  - `luofu_pie_backend_xmit()` resolves the engine through the backend and keeps every ring/
    descriptor/doorbell byte identical to the singleton version;
  - `luofu_pie_backend_rx_register/unregister()` take the backend and keep the same
    `-EOPNOTSUPP`/`-EINVAL`/`-EBUSY` semantics.
- `luofu-gmac.c` (PIE half): `struct luofu_gmac` holds `pie`/`lsw` backend pointers; a small
  `luofu_gmac_phandle_device()` helper turns `hisilicon,pie`/`hisilicon,switch` into the named
  platform device (missing property = hard `-ENODEV`, node present but not created yet =
  `-EPROBE_DEFER`); probe resolves both, defers while a named backend has not probed, and fails
  closed with the same diagnostics when the named backend refused.
- The file-header comments of all three drivers now describe the phandle contract instead of the
  singleton contract.

### 3.5 What remains for PIE/GEMAC (hardware-only, section 6)

The data path itself is unchanged and still arm-gated. Review-blocking `[U]` items remain: RX
checksum/VLAN flag semantics, TSO descriptors, WoC/GRO rings, ACP coherency, the LSW per-port
queue handle, and any traffic claim. The upstream series still must decide how the arm gates
retire once the bench campaign validates them (blocker P3 item 14).

---

## 4. Build evidence (host-only)

Scratch environment: a reflink copy of the lab target tree under
`/home/shibbityshwab/socport/image-tree`; the current L0 series (66 patches copied from
`target-skeleton/target/linux/hisilicon/patches-6.18/`) plus the lane patches as new entries
`068-dt-bindings-net-luofu-gmac-backend-phandles.patch` and
`069-net-luofu-gmac-backend-phandles.patch`, and the board DTS with the new phandles.

| gate | command | result | evidence |
| --- | --- | --- | --- |
| changed-file compile | `make ARCH=arm CROSS_COMPILE=...- W=1 drivers/net/ethernet/hisilicon/{luofu-pie,luofu-gmac,luofu-switch}.o` | **RC=0**; no warnings from `luofu-pie.c`/`luofu-gmac.c`; `luofu-switch.c` shows only the 11 **pre-existing L0 kernel-doc** struct-member warnings (the v2 compose layer already documents 6 of them; none is introduced by this lane) | `evidence/kernel-w1-objects.log` |
| full kernel, `W=1`, verbatim config | `make ... W=1 zImage` | RC=2 from **pristine core** `-Werror` format-family warnings only (`security/keys/proc.c`, `arch/arm/kernel/bios32.c`, `net/8021q/vlan.c`, `kernel/bpf/helpers.c` - the same class documented in `upstream-v4/VERIFY-COMPILE.md` run A); none is a luofu file | `evidence/kernel-zimage.log` |
| target image | `make target/linux/clean && make -j16 world` | **RC=0** on the third attempt: the first two attempts failed in the *copied* build tree's host-package rebuild (`package/system/apk`), because the reflink copy kept host pkg-config `.pc` files with the source clone's absolute prefix (two include dirs with the same compat `endian.h`, its include guard suppressed the system header). The scratch copy's `.pc` prefixes were fixed; the final run rebuilt the kernel, all packages and the image with **RC=0**, producing `openwrt-hisilicon-luofu-cudy_wr3000-v2-squashfs-sysupgrade.bin` (6,267,199 B, sha256 `5f3876747d3f1bb7b1e740736ff56ddefe3d93e22aab00279b60d59fb026dec3`, container `8cf92158...`). The earlier `target/install`-only run had already produced the **same image hash**, i.e. the image is deterministic for this state | `evidence/image-world3.log`, `evidence/image-target-install.log`, `evidence/image-sha256.txt` |
| built kernel content | `System.map`/zImage of the scratch tree | new symbols linked: `T luofu_pie_backend_get/armed/xmit`, `T luofu_switch_backend_get/ready/port_register` (and their `__ksymtab_` entries); zImage 3,346,920 B sha256 `0d55736f...`; `.config` = `CONFIG_LUOFU_{PIE,GMAC,SWITCH}=y` | `/home/shibbityshwab/socport/image-tree/build_dir/.../linux-6.18.60/System.map` (values recorded below) |
| board DTS | kernel `dtc` on the new board DTS | RC=0, stderr empty; DTB 13,071 B sha256 `fe728565...`; decompiled DTB carries `hisilicon,pie=<>` / `hisilicon,switch=<>` on all five GMAC nodes | `evidence/luofu-r116.dtb`, `evidence/dts-cpp.err`, `evidence/dts-dtc.err` |

Full log files and hashes are in `EVIDENCE.md`. The **W=1 verbatim-config RC=2 is expected and
pre-existing**: the repo documents that pristine core files warn under `W=1` with
`CONFIG_WERROR=y`, which is why the v2 acceptance uses documented `-Wno-error=` demotions for
those families (the lane's own files are `W=1` clean). The authoritative target-build gate here is
`make world` with the OpenWrt build flags, which is **RC=0** after the scratch-copy host-package
fix described above (the fix is to the *copy*'s stale absolute `.pc` prefixes, not to the tree
under test or to the lane patches).

---

## 5. Integration: exact next steps

1. **Apply the three patches** in the opensource repository (paths in `README.md`):
   binding first, then the driver patch to the kernel tree, then the board DTS. For the lab
   target build, add the two kernel patches after L0 `067` (as `068`/`069`) and update
   `target/linux/hisilicon/dts/luofu-r116.dts`.
2. **Fold into the upstream v2 review form** (the form is generated; do not edit it by hand):
   the binding hunk belongs to the `net: gmac` entry (v2 `0009`); the driver change splits
   naturally into two review entries - `luofu-pie` (PIE backend + MAC resolution) after v2
   `0024`, and `luofu-switch` (port model + MAC binding) after v2 `0029`. Add the composition
   descriptors in `opensource/upstream/compose/`, refresh the commit messages, then
   `gen-series.py --v2` and `compose.py --check` (expect 10/10 -> 12/12 descriptors).
3. **Re-run the v2-form acceptance** exactly as `docs/incoming/upstream-v4/VERIFY-COMPILE.md`
   step 2-3: 30/30 (now 32/32) apply on pristine `linux-6.18.60`, `make -j16 W=1 zImage` with
   the three documented pristine-core demotions, `dt_binding_check DT_SCHEMA_FILES="hisilicon,luofu-"`,
   board DTS compile, and the compose/`gen-series --check` drift check.
4. **Close the still-open v2-form image chain** (`VERIFY-COMPILE.md` "Remaining list" item 1):
   a clone whose `target/linux/hisilicon/patches-6.18/` is the generated v2 series + DTS-0001,
   then `make target/linux/clean && make -j16 world`.
5. **One attended boot** of the active-DTS change (recovery armed) - the `hisilicon,pie`/
   `hisilicon,switch` properties change probe paths, so it is an active DTS/kernel change even
   though no register write is added. Expected on a normal boot: PIE probe refuses with the
   existing `luofu_pie.arm=1` message, switch probe refuses with the existing gate messages, and
   every GMAC defers (no netdev) - no MMIO write is reachable.
6. **Then the hardware campaigns** (section 6): the LSW table-format RE/capture and the PIE
   traffic decode, followed by the attended forwarding matrix; only after those do the arm gates
   come out of the review form.

### 5.1 Small review follow-ups in the fold

- **Provider lifetime**: the backend registries store the provider `struct device *` without
  taking a reference. On this SoC the PIE and switch devices are fixed DT nodes that are never
  removed while a consumer is bound, so this is correct today; if provider unbind is ever
  possible, the registry should take `get_device()`/`put_device()` references or use
  `device_link_add()`. The review-form commit message should state the assumption.
- **Binding requiredness**: `hisilicon,pie`/`hisilicon,switch` are documented as required for a
  functional port but are listed as optional properties so the existing binding examples keep
  validating. A `required:` entry needs the GMAC example to grow a minimal pie/switch provider
  node (or a second example); do this in the same fold that splits the bindings.
- **Review split**: the one driver patch covers both gaps because `struct luofu_gmac` holds both
  backends. The fold can split the gmac hunks by dependency: PIE half with the `luofu-pie` entry,
  switch half with the `luofu-switch` entry.
- **Pre-existing L0 kernel-doc**: `luofu-switch.c` still has 11 undescribed struct members under
  `W=1`; five of them (`mirror_*`) are not in the v2 compose layer's current fix list, so the
  compose 0028/0029 insert/authoring rules need a one-line extension, or a follow-up L0 patch
  should document them.

---

## 6. Hardware-only prerequisites (why the gaps are "advanced", not "closed")

### 6.1 LSW / switchdev
- **L2/VLAN/ACL/IFC table formats** (`LSW-SPEC.md` section 8): `[U]`. Needed to implement
  `switchdev` object offloads; obtainable from a stock-vs-ours traffic capture campaign
  (`incoming/lsw-forwarding/` tooling) or the vendor GPL source request (`GPL-REQUEST.md`).
- **Per-frame egress selection** (`LSW-SPEC.md` section 7.8): whether the PIE descriptor port tag
  selects egress directly or through the EQM queue tables is `[U]`; table 38 (scheduler) and the
  ports 40..47 VP class are deliberately excluded pending hardware.
- **Attended campaign**: W22 NAPT init is bench-proven for one port; a full per-port forwarding
  matrix (M1b/`incoming/lsw-forwarding/m1b/`) is required before any offload or multi-port claim.

### 6.2 PIE / GEMAC
- RX checksum/VLAN flag semantics (`PIE-DATAPATH.md` sections 5.2, 10) `[U]`; TSO descriptor
  path `[U]`; WoC/GRO channels `[U]`; ACP coherency for hwver 0x250 `[U]`.
- The LSW per-port queue handle the engine forwards (`PIE-DATAPATH.md` section 7) `[U]`.
- Traffic validation with the now phandle-bound path, and the removal of the attended arm gates,
  both need recovery-armed bench boots.

### 6.3 Both
- Nothing in this lane may be presented as a working Ethernet data path: the hardware behaviour of
  every register sequence remains exactly as documented in the port notes (host-built, never
  executed).
- The board DTS is now inconsistent with any older kernel/driver copy that lacks the phandles:
  the new MAC driver defers until the named backends probe, so the binding, driver and DTS
  patches travel together (they are three patches by review convention, one change in practice).

---

## 7. Change statistics

| file | added lines | removed lines | hunks |
| --- | --- | --- | --- |
| `luofu-pie.h` | 42 | 13 | 1 |
| `luofu-pie.c` | 116 | 44 | 12 |
| `luofu-gmac.c` | 82 | 28 | 11 |
| `luofu-switch.h` | 45 | 10 | 1 |
| `luofu-switch.c` | 181 | 33 | 13 |
| `hisilicon,luofu-gmac.yaml` | 16 | 0 | 1 |
| board DTS | 10 | 0 | 5 |

Driver patch as one file: 38 hunks, 5 files. The two gap-specific halves map to: gap 2 =
`luofu-pie.h` + `luofu-pie.c` + the PIE hunks of `luofu-gmac.c`; gap 1 = `luofu-switch.h` +
`luofu-switch.c` + the switch/port hunks of `luofu-gmac.c` (the gmac file carries both because a
single `struct luofu_gmac` holds both backends; the fold into the v2 form can split by hunk).

---

## 8. Honest limits

- **No hardware, no boot.** Nothing here has run on the unit; no register value, timing, gate or
  sequence was changed, so the existing bench behaviour is preserved by construction, not by
  measurement.
- **The image chain used the current L0 bench series + the lane patches**, not the generated v2
  review form; the v2-form image chain is still open (section 5 step 4).
- **The `W=1` verbatim-config kernel run is RC=2** from four pristine core files - the same
  pre-existing class the repo documents; the changed objects themselves compile `W=1` clean, and
  the product build (`make world`, OpenWrt flags) is RC=0.
- **Pre-existing L0 kernel-doc warnings in `luofu-switch.c`** (11, of which the v2 compose layer
  already covers 6) are not introduced by this lane and were not touched to keep the diff
  reviewable; a follow-up can document the remaining five in L0 or let the compose-layer fix
  cover them.
- The lane worked in `/home/shibbityshwab/socport/`; no file outside the lane directory and that
  scratch tree was written, and no git command was used on the repository.
