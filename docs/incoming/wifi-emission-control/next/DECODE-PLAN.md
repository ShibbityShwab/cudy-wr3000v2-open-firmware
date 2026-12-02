# NEXT-SESSION DECODE PLAN (2026-12-02 16:40) - the unicast-auth delivery frontier

**Status:** HOST-ONLY work; no router cycles needed. The bench has proved as much as it can: the
host-side parameter space is exhausted (six attended fires today; Mode B confirmed). This document
is the concrete plan for the next session.

> **RESULT (2026-12-02 ~18:00, the mass-ultrawork decode operation):** this plan has been
> executed host-only and the three tracks answered/documented - see
> [`MASS-ULTRAWORK-OPERATION.md`](MASS-ULTRAWORK-OPERATION.md),
> [`trackA/`](trackA/), [`trackB/`](trackB/), [`trackC/`](trackC/),
> [`verification/`](verification/) and the fire queue
> [`FIRE-QUEUE.md`](FIRE-QUEUE.md). In one paragraph: **Track A is a decisive negative for the
> "missing H2D message" hypothesis** (the vendor config surface is covered; the stock capture has
> no unexplained post-start message; the vendor host writes no MAC accept register). The one
> capture-proven stock path that was never validly fired is the single key-`0x0000` set_mac with
> mode byte 0 - implemented as the fail-closed `stock_setmac_once` param + fire recipe
> (93-param module `65137ebd...`, deploy `138553e8...`, KAT 75/75, patch tracked - **superseded by the
> phase-2 artifact `c7ca788a...`/`f854311c...`**: the `rx_attrib` instrument + g1-id13 census + pair-B
> fix, patch `74eae4e8...`, KAT 116/75/85; see REPORT §276). The
> generic register-write key `0x014D` was decoded and **closed as the missing lever**
> (`trackA/A6-h2d-regwrite.md`): a debug-only `wifi_debug.ko` escape hatch the working vendor AP
> never uses, kept only as a fail-closed bench instrument. **Track B answers the DA-match question**: the match is not a
> software compare; the MAC stamps the descriptor route (SPLIT `0xB9D1E`) and the firmware consumes
> it; pair A/B are written and exonerated as the cause (the old "pair B=0" datum was a probe bug);
> the surviving levers are the class/route state and the CPU0 auth-forward block (`0x8F77C`, gate
> bit host-settable via H2D key `0x02C2`) with a decisive read-only probe. **Track C answers the
> "forward flag" question**: `info[+6]` is the CPU0 builder's destination index, downstream of the
> host-delivery decision (`FUN_000914CC`); the SMAC RX/ACK path is permanently blocked by
> `+0x115==1`/`+0x40==0` (explains the missing ACK, not the host non-delivery); the CPU0
> interrupt/registration path is decoded (`0xC2EFC` dispatcher -> ids `0x31/0x37` -> producer
> `0xB53A4`, qemu-verified). **The old-era "the auth was delivered then" premise is RETRACTED**
> (the 86-B post is a 26-B deauth; auth was never delivered). The next fire is Q1 in
> `FIRE-QUEUE.md` (the stock identity rung + the free g1-id13 size census), then the read-only
> attribution pass. Lane REPORT §269-§275; ledger 2026-12-02 ~18:00 entries; EV-433+.

## The established failure (do not re-litigate)

- The AP starts and RADIATES (client sightings -36/-42 dBm; the client selects the correct BSSID
  `02:00:68:69:35:01` when pinned).
- **Probes (broadcast) are delivered to the host; the unicast AUTH (subtype 0x0B, DA = the AP's
  MAC) is NOT** - the driver's `mgmt RX delivered` counters show `subtype 0x04` only (six
  sequences; the auth never appears), `ap_mlme wire: auth_rsp_tx=0 rx queued=0`.
- The SAME firmware (PD4) works with the VENDOR driver (the stock's associations work) -> the
  firmware's unicast mgmt-RX forwarding is influenced by a host-side state we have not set.
- Exonerated by the fires (do not repeat these): the stock-parity AP-setup plan (the first-ever
  firing of the stock's five band-config messages + forced state + re-posts - the auth still
  drops); the `0x02EA` mgmt filter (on and off identical); the vendor-parity single `set_mac`
  (a class-A variance run; still the same signature); the phantom zero-BSSID beacon (Mode A - a
  separate, host-side-fixed problem: the client is now pinned to the real BSSID).

## Track A - the vendor driver's H2D runtime sequence (the highest-value lead)

The stock's driver runs against the SAME firmware; its post-AP-start H2D sequence must contain the
state that makes the firmware forward unicast mgmt RX to the host. Our stock-parity plan covered
the 17-step AP-start sequence derived from the earlier captures; the missing message is likely a
RUNTIME (post-start) or a per-VAP filter/rx-config message.

Where to look:
* the extracted stock image's own module: `hi5622_wifi.ko` (vendor build; ARM kernel 5.10) - find
  it in the extracted image tree (the extraction recipes: `tools/extract_firmware.py`, the
  `build/` extraction dirs); disassemble with Ghidra (ARM:LE:32:v7, the .ko has symbols in the
  vendor build? check) to recover its H2D post sites: the config-event builder's callers
  (compare the key constants against our driver's `HIMG_CFG_ID_*` values - the missing key).
* the campaign's earlier vendor captures: `opensource/docs/phase16..27/` (the vendor live-ring
  ground truth, the h2d-blocker, the handler-table) and the stock-parity lane's captured values
  (`wifi-stock-parity/README.md` §"the stock's own captured values").
* the deliverable: the vendor's post-AP-start H2D key list; diff against our driver's
  AP_MLME/scan paths; implement the missing message behind a param; one attended fire.

## Track B - the firmware's unicast address-match path (the campaign's original suspect)

The probes pass (broadcast); the unicast auth drops. The firmware's per-frame RX handling may
match the DA against a programmed MAC. The MAC's per-chain address entries (pair A/B at the chain
base 0x403FA000+0xEC..0xF8) read CORRECT live (0x00000200/0x68693501 = 02:00:68:69:35:01); but
the firmware may use a DIFFERENT slot (the "user MAC" the key-0x0000 set_mac payload carries, the
driver's readback once showed fw_mac=06:05:04:03:02:01 - the campaign's original prime suspect).

Where to look:
* the SMAC MAC address-filter registers (the MAC block CA 0x4005xxxx: the band0 live-bank
  snapshot in the RX_DP_STATUS dumps shows the MAC words; the smac address registers are the
  candidates - the campaign's `wifi-macrx-admit` lane has the address-entry map);
* the firmware's set_mac worker: the key-0x0000 payload's user-MAC application - the worker's
  write target (a MAC register or a RAM filter table);
* the live readback technique: `tools/rsh.sh 'R=/root/hi5622-bar0read; ...'` (read-only) on a box
  with the AP up - find a MAC/RAM slot that holds 06:05:04:03:02:01 (or zeros) where the AP's MAC
  should be;
* the fix: post the correct user MAC (a driver param/message) or patch the driver's set_mac
  payload; one attended fire (the pinned client is in the wrapper).

## Track C - the frame-record / info[+6] forward-flag writer (the last RX layer)

The firmware RX chain is decoded end-to-end (see the lane REPORT §262-§265): the producer event ->
the dispatch 0xBBC9C -> the resolver 0xA4FC8 -> the per-frame decoder 0xBA1C8 -> the group2/id2
message -> the CRX builder 0xB9780 with the per-frame forward flag `info[+6]`. The flag's writer
(the frame-record builder) is the SMAC RX ISR; its entry is not recoverable from the name table
(it is a build-artifact name table; no literal references) - the next techniques:
* the interrupt-registration path (the intc init: the device-base map at CA 0x1061E0 points at
  the intc base 0x40160000 but is computed-access; find the vector-table registration code);
* a region-reference Ghidra analysis (the loaded-base computations) or an emulation trace of the
  init path (`qemu-system-arm` is available in the toolchain);
* the deliverable: the `info[+6]` writer + what makes it clear for the auth but set for probes.

## Bench facts to keep (the fires' evidence)

* Wave `build/linux-kbuild/waves/round242-stockparity/` - the first-ever stock-parity fire:
  AP_START=OK, the five band-config frames, the AP radiated (-36 dBm), the client's 4 auths
  timed out; P8 +14.
* Waves `round243-pairb/`, `round244-pairb/` - the pair-B block SKIPPED (class A at the block, and
  the handshake page golden:0; the wait-for-class-C fix is in the rung); the phantom zero-BSSID
  beacon found (`00:00:00:00:00:00`; Mode A).
* `round245-pinned/` - the pinned client: all auths to the correct BSSID; **still 4 timeouts
  (Mode B)**; the delivered subtypes = probes only.
* `round246-nofilter/` - mgmt_filter=0: identical.
* `round247-setmaconce/` - SET_MAC_TWICE=0: a class-A variance (the MAC received no frames).
* The live readbacks used: `dmesg | grep "mgmt RX delivered"`, `cfg80211_status` (the ap_mlme wire
  counters), the P8 producer (CA 0x174BF0+0xCC0 = phys 0x4082D8B0), the `rd_decode` ring.
