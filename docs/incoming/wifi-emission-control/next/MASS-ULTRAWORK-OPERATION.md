# MASS-ULTRAWORK OPERATION - the unicast-auth decode (2026-12-02, HOST-ONLY)

**Operator:** the Lead (root agent). **Mode:** mass parallel fan-out over subagents; adversarial
cross-verification; every round lands committed evidence.

**MISSION (one line).** The Cudy WR3000 v2.0 (Hi5622V100, luofu v2) bench AP radiates and its MAC
receives the client's frames, but the firmware delivers BROADCAST probe requests (subtype 0x04) to
the host while the client's UNICAST authentication (subtype 0x0B, DA = the AP's MAC) is never
delivered. "Mode B" is confirmed and the host-side parameter space is exhausted. Find the
host-side / firmware-side decode answer - no bench cycles in this operation.

## THE ESTABLISHED FAILURE (do not re-litigate; cite these as [V*])

* The AP starts and radiates; the client sees BSS `02:00:68:69:35:01` at -36/-42 dBm and selects it
  when its BSSID is pinned.
* Probes (broadcast) are delivered to the host; the unicast auth is not: the driver's counters show
  `mgmt RX delivered` for subtype 0x04 only; `ap_mlme wire: auth_rsp_tx=0 rx queued=0`.
* Exonerated by attended fires (do not repeat): the stock-parity AP-setup plan (round 242), the
  invented 0x02EA mgmt filter on/off (round 246), the phantom zero-BSSID beacon (Mode A; fixed
  host-side by the BSSID pin, round 245), the vendor-parity single set_mac (round 247 was a
  class-A variance - **not a valid test**).
* Round 246/247 evidence: `build/linux-kbuild/waves/round24{2..7}-*/box-out.log` and
  `supplicant.log`; lane `opensource/docs/incoming/wifi-emission-control/REPORT.md` §266-§268;
  `next/DECODE-PLAN.md`; ledger tail (mem-entries.md, entries 2026-12-02 15:38..16:41).

## CORRECTIONS TO THE OLD NARRATIVE (carry these; they change the search)

1. **`fw_mac=06:05:04:03:02:01` is a DRIVER-PROBE ARTIFACT, not a firmware value.**
   Ledger 2026-11-30 02:10: the driver's dmesg post-read lines were mis-addressed (missing the
   +0x3B8000 device->host translation); direct `bar0read3` reads showed the correct BSSID at the
   VAP object, mctx+0x494, and BOTH chain pairs (`0x403FA0EC/F0` and `0x403FA0F4/F8` =
   `0x200/0x68693501`). 06:05:04:03:02:01 is the module self-test sentinel. Do not treat "the
   firmware user MAC is wrong" as proven; it is not.
2. **The vendor driver is a FULL-OFFLOAD AP with an in-driver MLME**: auth and assoc are answered
   inside `hi5622v100_wifi.ko` (`hmac_ap_up_rx_mgmt` etc.), NOT by hostapd. The firmware->driver
   `g1 id 0x0d` received-mgmt event is the FSM's only input. So "the same firmware works with the
   vendor driver" means the firmware DOES deliver the unicast auth to the vendor driver in the
   stock configuration - the difference is a host-side state, not an MLME difference.
   Prior lane: `opensource/docs/incoming/wifi-vendor-mlme/` (REPORT §0, MESSAGE-CATALOG.md,
   GAPS.md; /home/shibbityshwab/vendormlme/).
3. **The SMAC core's own firmware is decoded** (`opensource/docs/incoming/wifi-smac-rev/`):
   the RX-complete ISRs are ITCM+0x2A98 (2.4) / +0x2980 (5G); the SMAC has NO address comparator
   and never reads a frame address; the accept/ACK decision is the **MAC hardware address filter**
   (chain/address block device 0x40042000 band0, 0x40062000 band1; pair A at +0xEC/+0xF0, pair B at
   +0xF4/+0xF8, mode words +0x50/+0x54); the SMAC response/ACK builder is gated by
   `u8[per-link+0x115]==1` and `u32[per-link+0x40]`.
4. **The per-chain address entry was observed half-programmed once and both-pairs-present later**:
   lane `wifi-macrx-admit` (2026-11-30) reported pair B = 0; the 2026-11-30 02:10 direct read has
   both pairs present. Resolve this contradiction with evidence (which boot, which read, which
   writer); do not assume.

## THE THREE TRACKS (mission order)

**Track A (highest value) - the vendor driver's own H2D runtime sequence.** The same firmware works
with the stock driver. Enumerate what `hi5622v100_wifi.ko` actually posts (group/id/key, body, when)
across the AP lifecycle - add_interface -> set_mac -> key/beacon config -> start_ap -> post-start
runtime - and diff it against our driver. The missing message (or the missing BODY BYTES of a
message we already post) is the target. Deliverable: the vendor post-AP-start H2D key list with body
layouts; the exact gap vs our driver; a fail-closed driver change (param) + the attended fire recipe.

**Track B - the firmware/MAC unicast address-match path.** Where is a received unicast frame's DA
matched, what state does it use, and is that state correct/zero in our flow? Reconcile all bench
readbacks; decode the set_mac worker, the address-entry writers, and the mode/filter words
(+0x50/+0x54), and (if it exists) the CPU0-side DA/VAP lookup in the RX path. Deliverable: the
mechanism, the state of the programmed MAC/filter (wrong/zero/correct), and the driver-or-message fix.

**Track C - the frame-record / per-frame `info[+6]` forward-flag writer.** The RX chain is decoded
from the MAC to the CRX builder 0xB9780 (gate at 0xBA0FC/0xBA134); the writer of the per-frame
forward flag is the last layer - it may be the SMAC RX ISR path or a CPU0 RX consumer. Deliverable:
the writer identified, or the decisive next technique with its exact entry points (intc/vector
registration; qemu trace; region-reference analysis).

## ARTIFACTS AND PINS (host local; read in place, never copy vendor bytes into tracked text)

| artifact | path / pin |
| --- | --- |
| pinned vendor firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`; **CA = file offset + 0x40000** |
| firmware decompile dump | `/home/shibbityshwab/fwruntime/dump.c` (122,708 lines; Ghidra output) + `/home/shibbityshwab/vendorassoc/fw-dump.c` |
| vendor host module 2.5.24 | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` 3,564,728 B sha256 `de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521` (symbols present; ET_REL - Ghidra address = module addr + 0x10000) |
| vendor module decompile dump | `/home/shibbityshwab/vendorassoc/ko25-dump.c` (246,775 lines) |
| vendor platform module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_plat.ko` |
| our driver tree (buildable) | `/home/shibbityshwab/stockparity/tree` (92-param stockparity module; build: `bash /home/shibbityshwab/stockparity/tools/build.sh`; deploy artifact `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko`) |
| our driver tracked patch | `opensource/docs/incoming/wifi-stock-parity/patches/0001-wifi-stock-parity.patch` (14 files; base=`/home/shibbityshwab/apmlme/tree`) |
| fire wrapper / rung | `build/assoc-final-fire-lineA.sh`, `build/lineA-box.sh` (tracked copies under `opensource/docs/incoming/wifi-emission-control/tools/`) |
| TOOLING | `TOOLING.md` - Ghidra 12.2 + JDK25 (`ghidra-headless`), rizin, qemu-system-arm, `.provision-venv/bin/python` (capstone/pyelftools) |

## PRIOR-LANE READING MAP (read before re-deriving anything)

* Track A: `wifi-vendor-mlme/` (AP FSM + message catalog + GAPS), `wifi-vendor-cmds/`
  (vendor H2D surface vs our start_ap), `wifi-vendor-order/`, `wifi-stock-parity/` (captured
  values, the 17-step plan), `wifi-stock-h2d-census/` (the stock pairing capture census),
  `wifi-h2d-catalog/`, `opensource/docs/phase16..27/`, `wifi-driver-re/` (H2D/D2H service).
* Track B: `wifi-macrx-admit/` (the pair-A/B decode + probes + fire recipe), `wifi-macadmit-final/`,
  `wifi-beacon-chain/`, `wifi-vendor-order/`, `wifi-5g-smac-keys/`, `wifi-smac-rev/`
  (the SMAC negatives), `wifi-5g-tbtt/`, `wifi-double-setmac/`, `wifi-setmac-order/`.
* Track C: `rxdisp2/`, `wifi-rx-crx-gating/`, `wifi-rx-smac-complete/`, `wifi-rx-mac-delivery/`,
  `wifi-rx-completion-phase/`, `wifi-smac-rev/`, `wifi-rx-frame-filter/`, `wifi-f1-rx-dispatch/`.
* Bench evidence: `build/linux-kbuild/waves/round242-stockparity` .. `round247-setmaconce`;
  earlier: `round228..round232`, `round211-lineA-fixed-fire`; read-only probes in
  `wifi-class-route/FIRE-RECIPE.md`.

## EVIDENCE RULES (non-negotiable)

* Every claim gets a grade: **[V]** re-derived this operation from a named local artifact with a
  regeneration command; **[V\*]** a committed lane/bench datum (cite file+section; do not
  re-assume); **[I]** inference; **[U]** unknown/needs a device read.
* No fabrication, no "probably" presented as fact. If a prior lane's claim fails re-derivation,
  say so explicitly with the failing address/bytes.
* **No vendor binary bytes in tracked text**: addresses, offsets, mnemonics, ids and derived
  values only - never hex dumps of code/data regions longer than a couple of instruction windows.
* No secrets. No device contact of any kind in this operation: no `tools/rsh.sh`/`rscp.sh`, no
  ping/ssh to 192.168.10.1, no UART, no TFTP, no firmware flash. **HOST-ONLY static analysis.**
* Never write CA `0x400392f0`; never read the RC misc window `0x10161000` (irrelevant but absolute).
* Do not run `git commit`/`git push`; the Lead integrates and publishes.
* Stay inside your assigned write scope. Other agents are working in parallel on disjoint tracks.
  Never modify another track's files; never modify the shared docs (SESSION-HANDOVER.md, STATUS.md,
  lane REPORT.md, EVIDENCE-INDEX.md, mem-entries.md) - the Lead does that.

## REQUIRED OUTPUT PER AGENT

1. Your report file(s) under `opensource/docs/incoming/wifi-emission-control/next/<track>/`
   (markdown): header (agent, date, scope, artifact pins), **THE ANSWER** (one paragraph), evidence
   tables with grades, the exact entry points/addresses, what this changes for the bench, limits,
   and a "Regeneration" section with exact commands.
2. A machine-readable `claims.json` next to it: a JSON array of
   `{"id","claim","grade","evidence","regen","confidence"}` - the verifier agents will re-derive
   every [V] claim from these.
3. A final message to the Lead: the one-paragraph answer, the 3-5 most important addresses/ids,
   the gap list, the proposed driver/firmware change (if any), and what remains [U].
