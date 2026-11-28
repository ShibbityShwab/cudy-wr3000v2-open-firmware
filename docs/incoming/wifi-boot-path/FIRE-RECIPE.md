# FIRE-RECIPE — open the SMAC response handshake with a TX prime

**Lane:** `wifi-boot-path`, 2026-11-28. **HOST-ONLY document.** The fire is attended (human at
the bench, recovery door armed, `tools/fire-preflight.sh` PASS, `STATUS.md` naming the
delivery plan — BENCH-FACTS/RUNBOOK rules). Nothing here is fired by the lane.

**Goal:** prove the causal chain `host mgmt TX → CPU0 frame submission → entry0 +0x40 staged &
+0x115 cleared → SMAC answers the client's unicast auth`, and leave the box in a state where
the client's WPA2 auth/assoc completes.

**Do exactly one rung per boot; read the gates before and after; stop on the first refusal.**

---

## Preconditions

1. `tools/fire-preflight.sh` PASS, recovery door READY, bench link on MAC
   `00:e0:4c:68:02:14` (never the tether), UART capture armed read-only.
2. The booted module must carry the read-only gate probe. If it does not, build it from this
   tree: add a `DEVICE_ATTR_RO(smac_gate)` to `transport.c` that reads, with
   `hi5622_reg_read_ca()` (region 1, no writes):
   * `+0x40` u32 CA `0x004164C0`, `+0x44` u32 `0x004164C4`, `+0x48` u32 `0x004164C8`,
     `+0x114` u32 `0x00416594` (print as the pair: bytes +0x114/+0x115), `+0x116` u8
     `0x00416596`;
   * the same fields for entry1 (`0x004165D8/…/0x004166AC/0x004166AE`);
   * the band0 MAC timing word = `+0x8C4` of the band device block (`0x404248C4`).
   One line, hex, no other side effects. (`hi5622_reg_read_ca` already range-checks; the F1
   probe's values are the expected baseline.)
3. `status`/`dp_status`/`boot`/`golden` clean on the pre-fire boot; page golden.
4. Client (the laptop) ready with the Cudy-1C73 profile; serial console available for the
   client-side log.

## Probe pack (read-only; record in the lane evidence)

| id | read | expected before R1 | meaning |
| --- | --- | --- | --- |
| G0 | entry0 `+0x40` | `0x00000000` | no descriptor staged → response builder cannot run |
| G1 | entry0 `+0x48` | `0x0201D1A8` (bench value) | beacon staging is fine (control) |
| G2 | entry0 bytes `+0x114/+0x115` | `00 01` | SMAC not busy; CPU0 staging gate closed (= boot value) |
| G3 | entry1 `+0x115` | `01` | same on band 1 |
| G4 | MAC band0 `+0x8C4` | `0` | +0x116 interval not stamped (5G beacon lane item; informational) |
| G5 | dmesg `golden`/`boot` | clean | boot environment same as the stock_parity fire |

## R0 — baseline (one boot, no new action)

Stock_parity ladder only (`stock_parity=1`, AP up, beacon on air; `mgmt_tx=0`).
Read G0..G5. This reproduces the F1 reading and is the negative control.

**Pass:** G0=0, G2=`00 01`, G1 non-zero. Then proceed to R1 in a fresh boot (the gate read is
read-only, but keep one action per boot for clean attribution).

## R1 — the TX prime

1. Deploy the corrected combined management-carrier module (the `wifi-mgmt-carrier` +
   `rx-payload2` artifact, or the current tree with the carrier integrated), params:
   `stock_parity=1 ap_mlme=1 mgmt_tx=1 mgmt_filter=1 rx_parse=2 allow_frames>=4`.
2. Ladder to AP-up (2.4 GHz), beacon on air, then have the client **scan only** (no auth yet).
   The broadcast probe requests are already delivered to the host (bench: `rx_parse` subtype
   `0x04`); with `mgmt_tx=1` the host stack answers one probe with a probe response.
3. Watch the readout: `cfg80211: mgmt TX posted (… g0 id6 carrier)` and the probe-scale
   evidence (4 probes → 4 posted responses, zero faults).
4. Read G0..G3 again **after** the response TX (sample 3× over ~500 ms; `+0x115` is 1 only
   during the staging window).

**Pass (the decisive row):** G0 becomes **non-zero** and G2 becomes `00 00` (then stays 0),
i.e. `entry0 +0x40 != 0` and `+0x115 == 0`. This proves the g0/id6 carrier enters the CPU0
frame submission.
**Fail:** G0 still 0 and G2 still `00 01` → go to R1b.

## R1b — the data-path prime (only if R1 failed)

1. Same boot: `dp_setup`, `dp_txq_sync`, then `dp_tx_frame` one null-data / QoS-null to the
   client's MAC (the proven dp TX ring; `data_tx=1`).
2. Re-read G0..G3.

**Pass:** G0 != 0, G2 `00 00` → the data TX ring is the submission path; the prime must be a
data-path TX in the bring-up (and the AP MLME's probe/assoc responses should also move to the
data path).
**Fail:** neither carrier opens the gate → the remaining gate is the [U] device-IRQ / boot
environment item; stop and take the code question back to static analysis (do not poke the
SMAC DTCM).

## R2 — the client's auth (after a pass)

1. Keep the R1/R1b boot with the gates open (G0 != 0, G2 `00 00`).
2. Client runs the WPA2 association to Cudy-1C73.
3. Expected, in order:
   * client: no "authentication timed out"; auth → assoc proceed;
   * host dmesg: the D2H indication for the client's auth (g1 id13/`0x0b`) — with
     `mgmt_filter=1` the subtype bitmap includes auth `0x0b` and assoc `0x00`;
   * `hap_handle_auth` posts the 30-byte open response through the same g0/id6 carrier;
   * `hostapd: IEEE 802.11: authenticated`, then association / 4-way (`EAPOL` data path).
4. Read G0..G3 after the exchange: `+0x40` reflects the last submission, `+0x115` back to 0.

**Pass:** WPA2 association completes and data flows (the stock's ground truth reproduced).
**Partial (ACKed but no host delivery):** the auth is ACKed (client does not time out) but the
D2H g1 id13 never arrives → the mgmt-subtype filter (key `0x02EA`) is wrong/not posted —
verify `mgmt_filter=1` and the posted bitmap in dmesg; do not touch the SMAC DTCM.
**Partial (gates open, still no ACK):** escalate to the static lanes: the MAC
receive-admission surface (chain pairs / mode words `+0x50/+0x54`, `../wifi-macrx-admit/`,
`../wifi-ack-path/`) — but record the gate readings, because the response-builder path is now
proven open.

## Stop / abort rules

* Any `golden:0`, fault mask, or page mismatch after a step → stop, capture, no further
  writes in this boot; power-cycle only (never `rmmod` after release).
* **Never write the SMAC DTCM window** (`0x401C0000 + local`, the `0x401D64xx..0x401D66xx`
  addresses). The F2 fire did and the SMAC crashed (mask `0x3db50010`). The gate probe is
  read-only; only the CPU0's own TX submission may move `+0x40/+0x115`.
* No boot-ladder re-run on an already booted chip (the driver refuses; keep it that way).
* One rung per boot; after any FAIL, capture dmesg + the gate line and cold-boot before the
  next attempt.

## What to put in the ledger after the fire

The gate readings G0..G5 before/after, the number of probe responses posted, the client
subtypes seen (D2H), and one line: "the CPU0 frame submission opened `+0x40/+0x115` /
did not". That single bit decides between the host-MLME path (R2 pass) and the remaining
MAC-admission question.
