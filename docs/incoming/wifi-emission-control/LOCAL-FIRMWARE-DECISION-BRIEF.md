# OWNER DECISION BRIEF - local firmware completeness (2026-12-11)

**Why you are being asked:** the host-side reachable scope is now measured. On the proven-env A111 baseline, a GOOD boot reaches: **EAPOL msg1 on air, WPA2 4-way complete, client connected** (REPORT 658/672). But **bidirectional data (ping) fails because the MAC never advances the DP TX ring rptr** (posts=16 completed=0, full=27 drops; the driver completes only on rptr advance - REPORT 673), and the no-auth 0x0B RX intake drop is likewise **pre-class/log-free in firmware** (D296, decoder consensus D312/D313/D317). Host-side cannot advance the rptr or restore pre-class delivery; only avoidance is possible.

## Decision 1 - What counts as completely working (scope)
- **A (recommended if stock firmware only):** WPA2 4-way + EAPOL on air + client connected + reboot/recovery reliability; **data plane and WPA3 documented as firmware-side blockers.** Achievable now (proven-env baseline) apart from boot-class rates.
- **B:** require bidirectional ping/data too - **not reachable on stock firmware** by host changes alone (evidence above).
- **C:** include WPA3 - additionally blocked by the 0x0B pre-class RX drop (host lane closed, D276/D296).

## Decision 2 - Is a firmware-side path authorized?
The remaining blockers (DP TX rptr freeze; pre-class 0x0B admission) are in the WiFi firmware/MAC. A firmware patch/flash plan would be needed (fully audited, recovery-gated, inactive pair B, human at bench). Options:
- **Yes, authorize a bounded firmware investigation/patch lane** (owner-approved; no blind writes; recovery door armed) - highest chance of true completely-working.
- **No, host-only** - then scope A is the honest maximum; document blockers and finish the M1 reliability campaign on that scope.

## What continues meanwhile (no decision needed)
- fix79 DP-completion in-window pack -> audit -> GOOD-boot classification fire (repeat until GOOD).
- decoder15 memo on the firmware DP TX fetch consumer (read-only).
- A118-baseline boot-0 qualification per the expert M1 design.
- Boot-class rate campaign on the proven-env baseline (currently GOOD 2 / no-air 2 / assoc-no-4way 2 / client-dud 1).
