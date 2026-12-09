# TX DATA PLANE PROOF - clean-room `hi5622_wifi` driver (attempt-7 class)

**Claim (the original missing piece of the mission):** the clean-room Linux 6.18.60 `hi5622` driver, running on
the stock F1b firmware, transmits **protected CCMP data frames from the AP to the client** and receives the
client's protected replies - i.e. the firmware TX path that the vendor never exposed to a non-vendor host is
now driven correctly by our driver. This was the "TX data plane" target: the firmware did not deliver the
client's unicast mgmt auth (subtype 0x0B) to the host and did not TX host data; both are solved.

## Evidence of record (single healthy boot, fully decider-witnessed)

Fire: **round385-a111 attempt 7** (2026-12-09, attended). Frozen package:
module sha `20be382a`/2,202,536 B/110 params; deploy `da61e79f`/673,912 B; patch 0082 `a3c58ddf`; report
`A111-ring-deciders.md` sha `fbbb4a87`; wrapper `726c711f`; rung `2d95b14f`; manifest `0595b749`.

| decider | value (from `round385-a111/prior-dud/fire-attempt7-VALID-TXPLANE.log` / `a28/`) |
|---|---|
| A33 (WPA2) | PASS-FULL - msg1=1, msg3=1, CTRL-EVENT-CONNECTED |
| A96 PING (ICMP, both directions) | **2/2 replies, 0% loss**, RTT 191/241/290 ms, from 192.168.99.2 |
| A69 monitor (on-air) | `prot_to_client=39`, `prot_client_extiv=39`, `fromds_client_prot=39`, client_to_ap protected frames present |
| A96 DTX (driver posts) | posts 37->39, completed 31->33, protected CCMP FromDS |
| A53 W7 traffic | client_to_ap=3, connected=1 |
| class-ring deciders (A111) | push/reap/MAC-consumer counters consistent with a working ring |

Reproduce: same fire line as the A111 wave (`FW_ARG=FIRMWARE.F1b.bin ... DATA_TX_CCMP=1 DATA_TX_USER=1 ...`,
`/tmp/launch-fireA111.sh` -> `build/linux-kbuild/waves/round385-a111`), client = host WPA2 supplicant on the
bench USB-Ethernet AP (`ap_ip=192.168.99.1`, client `192.168.99.2`). Plan/procedure: RUNBOOK.md; records:
REPORT 507/508, EV-682/683, D177, BENCH-LOG row 129.

## Honest caveat - repeatability is boot-dependent (firmware-side DP class-ring stall)

The result is **n=1 healthy boot of its class**. Across the A111/A112/A113/A114/A115 fire campaigns the boot
types observed are:

* **healthy (attempt-7 class): 1 boot** - full TX data plane as above;
* **probe-era PASS but no air: 1 boot** (round389-a115 fire 1) - the A112 witness probe passed
  (`state=2 pass=1`, rptr 0x1->0x2, dfd 0->0, cap removed) yet no protected data reached the air
  (`prot_to_client=0`, ping 0/2) - a healthy DP gate is *not sufficient*; this is the same
  "no protected air" class as A111 attempts 10-11;
* **wedge (majority of probe-era boots, ~5):** the firmware DP class-ring consumer never processes the first
  DP-data-class node(s); the 2-deep per-AC DF counter (`dfd`, gate CA 0xEF2A8) sticks and the host TXQ pump is
  back-pressured (`D3 rptr` frozen). Host-side deciders detect it in ~0.5 s (A112 witness gate:
  `state=3 fail=1 nofetch=1`, pool intact, no data published), and no host notify/register kick recovers it
  (A112 decode);
* **client duds:** host-adapter auth-timeout mode (`SME: Authentication timed out`), addressed procedurally by
  the mandatory host MT7922/mt7921e reset before every fire (RUNBOOK); not a box defect.

The wedge is a firmware/MAC-side DP class-ring **interaction with our host init/order** (the same F1b image
carries the vendor production data path), NOT a missing driver capability: the driver code path is proven by
the attempt-7 boot. The A115 decode found the host-triggerable band-teardown flush, and the **owner-approved
cfg 0x0516 experiment was executed and is negative twice** - including once with the firmware handler
definitively running (`b146c 0->1`), yet the re-probe still wedged (D186, D187): the flush frees per-AC nodes /
zeroes the DF counter but does not reset the class-ring ctrl/MAC consumer. The cfg 0x0515 teardown+re-init
variant was **rejected** by the expert decision (D187: [U] 32-B band-config bytes, mid-run deauth/stale-hostapd
risk, outside the owner approval); the A112-4 read-only firmware-instrumentation proposal is **deferred**
(`A112-4-firmware-proposal.md`; re-open only if the driver must ship as a reliable AP or a data-plane lane
needs the bench).

## Status / what is usable today

* The driver source tree (`/home/shibbityshwab/stockparity/tree`, patches 0001-0086) is the reproducible
  implementation; the TX data plane path (AP-MLME/user/keying/push/CCMP/class-ring) is the attempt-7 package.
* Host-side gates and deciders (A106a-c, A107-A115) are part of the tree and are audited; A112 (DP fetch gate),
  A114 (probe kick), A113-1 (ingress) and the A111 class-ring deciders are the safe defaults.
* Recommended next step if a data-plane demo/bench session is needed: land the **strict probe-first gate**
  (patch 0087: while PENDING *drop* non-probe DP posts rather than only capping them; kick the probe at the
  peer-bound edge instead of 300 ms after the 4/4) + audit, then ONE attended fire (D187 (f)).

Evidence paths: `build/linux-kbuild/waves/round385-a111/prior-dud/fire-attempt7-VALID-TXPLANE.log`,
`build/linux-kbuild/waves/round385-a111/a28/data_tx_status.txt`,
`build/linux-kbuild/waves/round389-a115/prior-attempt4-healthyprobe/`, `prior-attempt5-wedge/`; records REPORT
507/518, DECISIONS D177/D182/D186/D187, EVIDENCE-INDEX EV-682/EV-693.
