# LOCAL-FIRMWARE COMPLETENESS - plan and acceptance criteria (owner directive D297)

**Status:** plan v1, 2026-12-11. **Upstream (OpenWrt/kernel) is PARKED** until this gate passes: the owner directive is "no submission to OpenWrt till we have our own completely working firmware locally".
**Current deployment baseline:** clean-room Linux 6.18.60 + hi5622 driver **A118-fix71b** (module `bffe25d5`/2,356,664/121, deploy `9fe0d0bd`/738,200/121, patch 0088 `0a412953`; full KAT 28/28, A68 122/122). Bench image #3 (rootfs-only path, Path A) was installed and accepted earlier; **our own target-built image has NEVER booted (Path B)**.
**Key references:** `opensource/docs/incoming/upstream2/INSTALL-PATH.md` (Path A done / Path B never run; gap list), `opensource/docs/FLASH-PLAN.md`, `opensource/docs/HYBRID-IMAGE-PLAN.md`, `BENCH-FACTS.md`, `RUNBOOK.md`, `tools/fire.sh`/`fire-preflight.sh`/`fire-device.sh`/`bench-install.sh`/`recovery-card.sh`.

## 1. What "completely working local firmware" means (acceptance gate)

The gate is **behavioral and reproducible**, measured over an attended N-boot campaign on the unit. Proposed acceptance (owner may amend):

| # | Requirement | Measurement | Pass criterion |
|---|---|---|---|
| A1 | **Boots reliably** | N consecutive attended boots (power-cycle + reboot mix) | N>=10, zero unrecoverable/hung boots; at most 1 AP-start "dud" retry per boot (launcher retry ladder counts) |
| A2 | **AP starts** | rung `ap_ready=1` + beacons on air | 10/10 boots |
| A3 | **Client WPA2 4-way completes** | A33 PASS-FULL (eapol_posts>=1, msg1>=1), client `CTRL-EVENT-CONNECTED` | 9/10 boots (one retry allowed); no systematic no-auth class |
| A4 | **Bidirectional data plane** | A96 ping: client->AP and AP->client | 2/2 replies each way, on >=9/10 boots (class-5 TX repeatability) |
| A5 | **Stability** | 15-min soak with ping/iperf-lite; no wedge stalls/hangs | no driver fault; wedge counter not stuck (A112 signature absent or recovered) |
| A6 | **Reboot/power-cycle survival** | 5 cycles after A1-A5 | same pass |
| A7 | **Recovery door intact** | recovery-card READY before/after each flash/boot; stock pair A rollback verified | READY + rollback boots |
| A8 | **On our own image** | the above measured on an image we build ourselves (target-built L0 or equivalent), not only the rootfs-only hybrid | gate requires A1-A7 on our own image |
| A9 | **No unapproved firmware patch** | any WiFi-firmware change requires explicit owner approval; none applied by default | holds |

**Known documented negatives that are NOT part of the gate but must stay recorded:** WPA3-SAE/PMF lane closed as a documented negative (`WPA3-SAE-LANE-FINAL.md`), and the 0x0B firmware-side pre-class mgmt-auth drop (D296). If "completely working" is defined to include WPA3, the gate is currently **not achievable without a firmware patch decision** - owner call needed (see section 5).

## 2. Measurement protocol (per boot)

Every measured boot follows the existing audited fire discipline:
1. Host: stop wpa_supplicant, `modprobe -r mt7921e; sleep 2; modprobe mt7921e; sleep 4`, `nmcli device set wlan0 managed no`, `tools/bench-link.sh` PASS, `tools/recovery-card.sh` READY.
2. Box: `sync; reboot -f`; verify fresh boot (uptime<300, module not auto-loaded).
3. Fire the audited rung (`timeout 600`), preserving the attempt dir; record A33 gates, A69 monitor counters, A96 ping, `mgmt_del`, dmesg errors, wedge/cls5 signature.
4. Teardown: stop supplicants, `tools/bench-teardown.sh --apply`, bench-link/recovery re-check.
5. Log one row per boot in BENCH-LOG and a campaign sheet (below).

**Campaign sheet fields:** boot #, time, AP-dud?, ap_ready, msg1, eapol_tx, client connected?, ping c->AP, ping AP->c, wedge signature, errors, verdict.

## 3. What we have today (inventory)

* **Working at bench:** rootfs-only bench image #3 (Path A) with our 6.18.60 kernel, fixed cfg80211, ax hostapd, merged module, US regdomain, WPA3-SAE+HE on air; stock pair A rollback intact. TX data-plane proof locked (round385-a111 attempt7, A96 ping 2/2; boot-intermittency caveat). RX fully proven.
* **Intermittencies observed:** AP-start "duds" (~1/3 historically; launcher retry ladder handles), **no-auth boot class** (17 mgmt frames delivered, 0 auth-subtype; firmware-side pre-class/log-free drop per D296), **class-5 TX carrier boot-intermittent** (wedge signature: dfd==2, ring walk empty).
* **Our own image:** target scaffold (hisilicon/luofu, 82 files, DTS+recipe) host-build verified; L0 image 6,267,199 B `27d2b9fe` deterministic, **NEVER BOOTED, NOT FLASHABLE-UNTIL-INSTALLED**; Path B gaps per INSTALL-PATH.md: A/B selector model, kernel-slot write with rollback, one attended boot, recovery door.

## 4. Milestones (each bounded; audited; recovery-gated; no blind flash)

* **M0 (this doc) - definition + measurement protocol.** Owner review of section 1 (esp. whether WPA3 is in scope).
* **M1 - baseline campaign on the current deployment (no flashing).** 10 audited boots, measure A1-A3/A5; quantify dud rate, no-auth rate, msg1 rate, TX repeatability. Deliverable: campaign sheet + verdict.
* **M2 - reliability hardening of the local deployment (host-side, no firmware patch).** Based on M1 data: bounded host-side mitigations (AP-start retry ladder already exists; consider driver-side re-init/retry for the no-auth class only if a host-observable trigger exists; TX carrier retry). Every change audited + KAT + measured in a 10-boot campaign.
* **M3 - our own image path (biggest gap).** (a) build the image from our tree reproducibly; (b) implement/exercise the A/B selector + kernel-slot write with rollback on inactive pair B (recovery armed, attended); (c) boot our image attended and bring up WiFi with our driver; (d) run the A1-A7 matrix on it.
* **M4 - repeatability campaign on our own image; the "completely working" gate.** Then, and only then, revisit upstream (PR-1 package refresh + posting decision).

## 5. Open decisions for the owner

1. **Scope of "completely working":** WPA2 + bidirectional data + reboot reliability (recommended as the near-term gate) vs requiring WPA3-SAE/PMF too (currently blocked by the firmware-side 0x0B pre-class drop; would need a firmware-patch decision).
2. **Which image counts as "our own":** the target-built L0/Path-B image (recommended; it is the one that matters for upstream) vs the current rootfs-only hybrid over the stock kernel slot.
3. **Flash-risk posture for M3:** inactive pair B only, with full readback before/after and recovery door armed (recommended); explicitly confirm "no blind flash writes" still holds for this.
4. Owner availability for attended sessions (each flash run + campaign needs the bench attended).

## 6. Non-goals (unchanged)

No upstream submission; no WiFi-firmware patch without explicit owner approval; no blind flash writes; no secrets/vendor blobs in tracked text; UART stays read-only; every fire attempt preserved; independent audit before every fire.

## 7. OWNER DECISIONS (2026-12-11) - RESOLVED

* **Scope:** A - WPA2 4-way + EAPOL on air + client connected + reboot/recovery reliability on stock firmware. Bidirectional data and WPA3 are **documented firmware-side blockers**, not stock-firmware gate items (D332).
* **Firmware-side path:** AUTHORIZED as a bounded, owner-approved investigation/patch lane (audited, recovery-gated, inactive pair B, no blind writes) (D333). Targets: DP TX rptr/consumer stall; pre-class 0x0B admission drop. Any changed firmware image requires a written patch plan + independent audit + recovery-gated fire first.
* **Implication for the gate:** A1-A7 are the scope-A bars (boot reliability, AP start, WPA2 4-way/air/connected, recovery); A4's bidirectional ping becomes a firmware-lane target tracked separately; WPA3 remains out of the stock-firmware gate.
