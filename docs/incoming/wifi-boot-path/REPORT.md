# REPORT — the boot/bring-up delta that gates the MAC's unicast ACK: the SMAC response handshake

**Lane:** `wifi-boot-path`, 2026-11-28. **HOST-ONLY**: static decode of the pinned local
artifacts plus the project's own lane records. No router contact, no image built, no device
write, no UART, no git. No vendor bytes are reproduced: every value below is derived
annotation (addresses, offsets, mnemonics, decoded structure). Writes: this lane directory
and `/home/shibbityshwab/bootpath/` only.

**Inputs (read in place, never copied):**
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B,
sha256 `7fc87e20…311b`, CA = file + 0x40000), `hi5622v100_plat.ko` / `hi5622v100_wifi.ko`
(rootfs 2.5.24, 364,660 B / 3,564,728 B), our driver tree
`/home/shibbityshwab/stockparity/tree`, and the committed lanes
`../wifi-smac-rev/`, `../wifi-mgmt-carrier/`, `../wifi-fw-runtime/`, `../wifi-chip-reset/`,
`../wifi-transport-port/`, `../wifi-ete-init/`, `../wifi-boot-kick/`, `../wifi-dp-txrx/`,
`../wifi-ap-mlme/` (cited, not re-derived).

Grades: **[V]** re-derived here from the pinned artifact by
[`tools/kat_bootpath.py`](tools/kat_bootpath.py) (run it before trusting any row);
**[V\*]** a lane/bench datum quoted from the named record; **[I]** inference; **[U]** needs a
device read. Tooling: capstone 5.0.7 linear decode (TOOLING.md), rizin 0.8.2 for the
function caller graph; the local scratch helpers are `/home/shibbityshwab/bootpath/`.

---

## 0. THE ANSWER (one page)

**The gate is a CPU0-firmware TX handshake, not a boot constant — and the vendor firmware
DOES clear it. The host driver writes neither byte. Our boot never runs the CPU0 path that
opens it, because our stack never transmits a host-originated frame before the client's auth.**

1. The SMAC's response builder (`FUN_00004DA0`, the only code that turns a received frame whose
   MAC-status type is 8 into a transmitted response/ACK) requires
   **`u8[entry+0x115] == 0`** and **`u32[entry+0x40] != 0`**. On the decisive stock_parity boot
   the F1 probe read `+0x115 = 1` and `+0x40 = 0` (and `+0x48 = 0x0201D1A8`, the beacon path is
   fine) **[V\*]**.
2. The previous lane concluded "the boot leaves `+0x115 = 1` and no writer of 0 exists, so the
   gate can never open; the stock must be hardware auto-ACK". **That conclusion is refuted.**
   The byte is written **indirectly through the per-link object slot `+0x6D8`**
   (`&entry+0x115`, published by the SMAC per-link boot init at CA `0xD3C0A` (the `+0x40` slot at CA `0xD3BFA`)):
   * CPU0 CA `0xD3BF2`: boot init `strh 0x0100` at `entry+0x114` → `+0x114=0, +0x115=1`;
   * CPU0 CA `0x5308A`: the frame-submit function CA `0x52FB4` sets `+0x115 = 1` while it
     stages a frame;
   * CPU0 CA `0x531B0`: the same function's success path stores **0** through the same
     pointer, right after publishing the submit result — **the missing writer of 0** **[V]**.
3. `u32[entry+0x40]` is staged by the same CPU0 transmit path: function CA `0x97CA8` writes the
   descriptor's **device address** into `*(per-link+0x6C8) = &entry+0x40` at CA `0x9810A` **[V]**.
   The CPU0 firmware owns the SMAC DTCM; the vendor host modules never reference those
   addresses or the host-phys TCM window (word census: only the endpoint-iATU region-1 table in
   `plat.ko`; exact CA/phys words absent) **[V]**.
4. Therefore the boot state `+0x115=1, +0x40=0` is **normal at boot** — and it is **opened by
   the first CPU0 frame submission**, i.e. by the host transmitting a frame through the
   device-facing path. In the stock AP this happens *before* the client's auth: hostapd
   answers the client's probe request with a **probe response**, posted as the vendor's raw
   HCC **group 0 / id 6** management-TX control message (12-B header + 48-B TX control block +
   inline 802.11 frame; decoded in `../wifi-mgmt-carrier/`). That transmit path runs the CPU0
   frame submission → `+0x40` staged, `+0x115` cleared → the SMAC can ACK the subsequent
   unicast auth **[V for the mechanism, I for the end-to-end stock sequence]**.
5. Our clean-room stack never performs that first host TX before the auth: the stock_parity
   module ran with `.mgmt_tx` fail-closed (`mgmt_tx=0`) and the in-driver AP MLME deliberately
   **drops probe responses** (it forwards probe requests to cfg80211 and relies on a hostapd
   that is not answering through a driver that refuses channel-less mgmt TX). So `+0x115`
   stays at its boot value and `+0x40` stays NULL — the probe's exact reading — and the
   response builder aborts for every unicast frame.
6. **No boot register write is missing.** The boot/PCIe/firmware-load compare (T6 in
   [TABLES.md](TABLES.md)) found real differences (no PERST pulse, no device IRQ, no RF-cali
   DMA loads, a different 0xCECE gate service), but none of them touches the response gate.
   The missing step is the **TX prime**: one management frame through the device-facing
   g0/id6 carrier before the client's auth. The direct alternative — host-writing the SMAC
   DTCM — is **not safe**: the 2026-11-28 F2 fire wrote that window at runtime and faulted
   the SMAC (golden 0, mask `0x3db50010`) **[V\*]**.

**The fix in one line:** after AP start (and before expecting client auth), transmit one
management frame — the probe response to the client's probe request is the stock-parity
one — through the existing corrected `.mgmt_tx` g0/id6 carrier; then verify read-only that
`entry0+0x40 != 0` and `entry0+0x115 == 0`; from then on the SMAC's response builder is open
and the client's unicast auth is answered.

---

## 1. Method and reproduction

1. Decompiled whole-image disassembly of the pinned firmware with capstone 5.0.7 (Thumb-2,
   CA = file+0x40000) in the windows of the boot init (`0xD3B40..0xD3C80`), the frame-submit
   function (`0x52FB4..0x531F4`), the +0x40 staging function (`0x97CA8..0x98324`) and the
   callers. The local helper is `/home/shibbityshwab/bootpath/fwdis.py`; the same windows can
   be produced with the committed `tools/kat_bootpath.py` (capstone is a project dependency,
   `.provision-venv/bin/python`).
2. Function/caller graph on the firmware with rizin 0.8.2 (`aaa`, `afij`, `axtj`); the +0x40
   staging function resolves to the 1,660-byte function at CA `0x97CA8` with two callers
   (CA `0x4547E`, CA `0x98586`).
3. Negative census on the two vendor host modules: every 4-byte-aligned word tested against
   the SMAC-DTCM CA windows and the host-phys TCM window; plus exact-word searches for
   `0x00416480/0x004164C0/0x00416595/0x401D6480/0x401D6595` (all absent). The only
   TCM-window values in `plat.ko` are the endpoint-iATU region-1 table entries.
4. Cross-check against the project's own records for everything the bench already measured
   (F1 probe values, the F2 fault, the mgmt-carrier probe-scale PASS, the AP MLME policy).

`tools/kat_bootpath.py` re-derives every [V] row from the local artifacts (the pinned
firmware and the two vendor modules, read in place) — boot-init stores, pointer slots, the
set/clear/check instructions, the staging store, the writer-table/callers, and the negative
census. It is read-only and takes no arguments (paths can be overridden by env).

---

## 2. The ordered vendor boot/bring-up vs ours, and the delta that matters

Full table with sources and grades: [TABLES.md](TABLES.md) **T6**. Short form:

| # | step | stock vendor 5.10 | ours 6.18 | ACK-gate relevance |
| ---: | --- | --- | --- | --- |
| 1 | chip reset | `hi_pcie.ko` PERST/power GPIO pulse (pins 20/21/28) before LTSSM | DT GPIO hog, static high, no pulse | none observed (we enumerate + boot) **[I]** |
| 2 | PCIe/iATU | 6 inbound viewports via endpoint BAR2 | same 6, vendor order, verified | none (H2D/D2H work) |
| 3 | ETE | intr-mask RMW + per-SR/DR depth/ctrl RMW | same RMW (integrated) | none |
| 4 | firmware load | image → CA `0x1240000`; platform block `0x1B2800` + Wi-Fi block `0x1B2860`; RF-cali DMA files per band | image + both blocks (word-verified); no RF-cali DMA load found | RF-quality only **[I]** |
| 5 | release/gate | `0x5A5A` release, `0xCECE` gate served during the boot spin | `0x5A5A`; `0xCECE` guarded post-latch only; boot completes | none (ready + beacon work) |
| 6 | device IRQ | PCI IRQ enabled; D2H serviced by IRQ | poll-only (no IRQ in the driver) | none proven; latency topology **[I]** |
| 7 | H2D boot ladder | hmac/wal init (stock capture) | replayed stock_parity 17-step plan | none (body-for-body) |
| 8 | AP start | 0x0065 VAP start + beacon template → beacon on air | same; beacon on air | none |
| 9 | **first host frame TX** | **hostapd probe response via the g0/id6 carrier → CPU0 frame submit → `+0x40` staged / `+0x115` cleared** | **never happens before the client's auth** (mgmt_tx=0, AP MLME drops probe responses) | **THE GATE** |
| 10 | auth RX | SMAC response builder runs (gates open) → ACK → D2H g1 id13 → host MLME answers | builder aborts (`+0x115=1` / `+0x40=0`) → no ACK | the failure |

## 3. Ranked delta list (by likelihood of gating the auth ACK)

1. **DECISIVE — no host-originated frame before the auth, so the CPU0 response handshake is
   never opened.** Evidence: the five boot/open writes/closes in T2/T3; the F1 probe
   (`+0x40=0`, `+0x115=1`); the stock's probe-response flow. Fix = the TX prime (section 4).
2. **CO-GATE — the firmware management-subtype RX filter is not programmed in our boots.**
   The device ORs the u16 subtype bitmap (g0 id1 key `0x02EA`) into VAP `+0x188`; the host-list
   enqueue tests `(filter >> subtype) & 1`. Our driver posts it only with `mgmt_filter=1`
   (default 0), while the stock vendor userspace sets it (a private ioctl; the cfg80211
   registration is a log-only stub) **[V\*]**. With the filter off, even an ACKed/delivered
   auth is dropped before the host sees it. Fix = `mgmt_filter=1` (builder exists).
3. **ENABLER — our `.mgmt_tx` was fail-closed and refused channel-less requests**
   (`mgmt_tx=0` default; the old op returned `-EINVAL` on `params->chan == NULL`). Without
   this carrier there is no way to transmit the TX-prime frame. The corrected carrier and the
   channel fix are committed in `../wifi-mgmt-carrier/`; deploy that module.
4. **NOT THE GATE — the boot-level differences (1,2,4,5,6 in section 2).** They are real
   boot/bring-up deltas and were the mission's question; none of them can explain a
   state where the MAC admits frames but the SMAC response builder is blocked, because the
   builder's inputs are the two CPU0-owned bytes. Keep them in the boot-parity ledger; do not
   spend a fire on them for this failure. The one worth a read-only look on the next boot is
   the device IRQ/D2H-latency topology (step 6) because it can starve the host MLME's response
   time — but it cannot open `+0x115`.
5. **FORBIDDEN — direct host writes to the SMAC DTCM.** The F2 fire proved the window is not a
   safe runtime write area (SMAC fault). The only safe lever is the CPU0's own submission.

## 4. The exact fix: the TX prime (which message to add to the bring-up)

**Add one transmit through the device-facing management-TX path, before the client's auth:**

* **Message:** raw HCC **group 0 / id 6** control message — 12-byte HCC header + 48-byte TX
  control block + the 802.11 frame inline. Our driver already builds it
  (`hi5622_mgmt_logic.c` `himg_build_hcc_mgmt_tx()`, the corrected `.mgmt_tx` op) and
  `hi5622_frame_post()` validates/posts it. Nothing vendor-derived has to be added.
* **Frame:** the stock-parity one is the **probe response** to the client's probe request
  (broadcast probe requests already reach the host — the bench's `rx_parse` sees subtype
  `0x04`). The in-driver AP MLME currently forwards probe requests to cfg80211 and drops
  probe responses; either let hostapd answer (deploy the combined mgmt-carrier module with
  `mgmt_tx=1`, `mgmt_filter=1`) or add a minimal probe-response builder to the AP MLME
  (`hap_tx_mgmt()` path). Any successful mgmt frame TX works; a probe response is what the
  stock does before an auth.
* **Then** the client's auth is ACKed/answered by the SMAC response builder (`+0x115=0`,
  `+0x40` staged), delivered to the host (with `mgmt_filter` including subtype `0x0b`), and
  the in-driver MLME answers it normally.

**Do not** add a boot-time host write of the SMAC DTCM: (a) the boot init re-writes
`+0x114/+0x115` itself, (b) the window is not safe at runtime, (c) the CPU0 owns the pointers.

## 5. Fire recipe (attended; one rung at a time)

Full stop/abort/go conditions and the probe pack: [FIRE-RECIPE.md](FIRE-RECIPE.md).
Short version:

* **R0 (read-only):** on the stock_parity boot read `entry0 +0x40/+0x48/+0x114/+0x115/+0x116`
  and `entry1` `+0x115` through the existing region-1 mapping
  (`hi5622_reg_read_ca`; a 3-word read-only `smac_gate` attribute is enough). Expect the F1
  values: `+0x40 = 0`, `+0x48 = 0x0201D1A8`, `+0x114 = 0`, `+0x115 = 1`.
* **R1 (the prime):** deploy the corrected combined module with `mgmt_tx=1`, `mgmt_filter=1`,
  `ap_mlme=1`, `rx_parse=2`, `stock_parity=1`; have the client scan. The probe requests
  already reach the host; answer one with a probe response (hostapd or the MLME probe-response
  builder). Read the gates again: **`+0x40 != 0` and `+0x115 == 0` is the decisive
  confirmation**; `+0x115` may be transiently 1 during the TX, so sample a few times.
* **R2:** the client's auth. Expected: the client gets its ACK (no "authentication timed out"),
  the D2H mgmt event (`g1 id13`, subtype `0x0b`) arrives, the MLME posts the 30-byte auth
  response, and `hostapd: IEEE 802.11: authenticated` appears.
* **If R1's gates do not open after the probe response:** the g0/id6 carrier bypassed the CPU0
  submission in that build; prime through the **data TX ring** instead (one `dp_tx_frame`
  null-data/QoS-null to the client's MAC after `dp_setup` + `dp_txq_sync`), re-read the gates.
  Only if both fail is the [U] "device IRQ / boot-environment" item worth a fire (section 3.4).
* Recovery door armed before any rung (BENCH-FACTS/RUNBOOK); do not write the SMAC DTCM; do not
  re-run the boot ladder on a booted chip.

## 6. What changes in the project's story

* The `wifi-smac-rev` "F1: host must clear `+0x115`, nothing does" is corrected: the CPU0
  firmware clears it on every completed frame submission. The F1 host-write recipe
  (`0x401D6595 = 0`, stage `0x401D64C0`) is **withdrawn** as unsafe (F2 fault) and unnecessary.
* The stock working state is explained without invoking a hardware-auto-ACK assumption: the
  stock AP's probe-response TX opens the response builder before the client's auth, and the
  stock vendor userspace's mgmt-subtype filter then lets the auth reach the host MLME.
* The remaining work is host-side: the TX prime + the mgmt filter in our bring-up ladder. Both
  mechanisms were already decoded by earlier lanes; this lane supplies the missing causal
  link, the read-only gate probe and the stop rules.

## 7. Open items

1. [U] Does the raw HCC g0/id6 management-TX message reach the CPU0 frame submission that
   stages `+0x40`/clears `+0x115`? The R1 gate read settles it (the probe-scale fire proves
   the frames go on air, not the submission path).
2. [U] The stock AP's own `+0x40/+0x115` before its first host TX (read-only stock probe if a
   stock boot is ever instrumented; not required — the firmware code is unambiguous).
3. [U] The exact stock mgmt-subtype bitmap value (the vendor userspace's private ioctl); our
   builder takes the cfg80211 registration bitmap, which is a superset.
4. [I] The device-IRQ / D2H latency effect on host-MLME response timing (not the gate).

## 8. Files

| file | contents |
| --- | --- |
| [README.md](README.md) | lane metadata, scope, artifacts, reproduction |
| [REPORT.md](REPORT.md) | this document: the answer, the settlement, the ranked deltas, the fix, the fire recipe |
| [TABLES.md](TABLES.md) | T1 gate fields, T2 the complete `+0x115` writer set, T3 the CPU0 submit path, T4 the per-link pointer map, T5 the negative host-module census, T6 boot/bring-up checkpoints, T7 bench anchors |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | R0/R1/R2 rungs, probe pack, pass/fail/stop rules, recovery preconditions |
| [tools/kat_bootpath.py](tools/kat_bootpath.py) | the self-test that re-derives every [V] row from the pinned local artifacts |
| [evidence/README.md](evidence/README.md) | how the evidence is regenerated; the derived-only notes |

---

## BENCH UPDATE (2026-11-29, rounds 38-48) - the TX-prime causal claim is REFUTED; the staging is firmware-side

**This lane never fired; the Lead did. The bench result changes the lane's central claim.**

1. **The `smac_gate` probe was built and reads the lever table** (a read-only DEVICE_ATTR in the
   stock-parity tree; the baseline matches this lane's F1 values: `entry0 +0x40=0`,
   `+0x48=0x0201d1a8`, `+0x115=0x01`).
2. **The corrected `g0/id6` mgmt carrier posts the probe response - and the gate does NOT move.**
   Three 152-B probe responses posted (`cfg80211: mgmt TX posted subtype 0x05 ... corrected g0
   id6 carrier`) left `+0x40` at 0 and `+0x115` at 1.
3. **The data-path prime does not move it either**: `dp_probe -> dp_setup -> dp_txq_sync ->
   data_tx_probe` posts a real frame (`posts=1 probes=1`) and the in-path sampler (six CA reads
   over ~60 ms inside the TX store) shows `+0x40=0 / +0x115=1` throughout.
4. **The staging lives in the firmware's RX handler, not on any host path.** Ghidra xref chain:
   `FUN_000974c0` (stages `+0x40` at CA `0x9810A`) <- `FUN_0008f77c` (2 sites) <-
   `FUN_000914cc` <- `FUN_000b9780` (the firmware RX handler that builds the g1 id13 CRX event).
   The two staging call sites are (a) any valid received frame and (b) `(FC & 0xf0) == 0x50`;
   `FUN_00052fb4` (whose indirect store at CA `0x531B0` clears `+0x115`) has no direct callers -
   it is dispatched via the 8-entry table at CA `0x5D5C0`.
5. **And the decisive on-air result**: a monitor-mode raw capture on the client (ch 6, 60
   neighbour frames) found **zero** frames with our BSSID/SSID - the box radiates nothing on
   this stack. The failure is at the **MAC transmit stage**, not the host posting.

**Therefore:** the "host frame submission opens the SMAC response handshake" model is withdrawn.
The lever table is written from inside the firmware's own frame-submission path; the remaining
gate is the firmware-side arm/transmit that host posts do not reach.
