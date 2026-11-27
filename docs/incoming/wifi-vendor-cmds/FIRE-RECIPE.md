# FIRE-RECIPE - the VAP-MAC probe and the one-frame set_mac_addr rung

**Lane:** wifi-vendor-cmds (host-only decode). This recipe is for the **Lead** to fire,
human-attended. Nothing here was fired by this lane.

**Idea.** The vendor's VAP-add path sends `g0 id1` config key **0x0000 set_mac_addr** (8-B body:
the 6-byte VAP MAC) right after the `0x0064` create; our ladder never sends it, so the firmware's
VAP identity (`[ctx+0x190]+0..5`, the beacon BSSID/SA source and the SMAC VAP-record MAC) is
written by nobody. The read-only pack below proves the gap on the current boot; the one-frame
rung closes it.

## 0. Preconditions (unchanged project rules)

`tools/bench-link.sh` PASS; recovery door READY (`tools/recovery-card.sh`); read-only UART
capture running; a human at the bench; the current proven boot ladder / module (the R5 lineage
the last fires used) and the `PD4` firmware pin; page golden `0x86807FEF/7/2/0xabcd`, state 1,
mask 0, staging 0 before any new action. One boot per tuple; one frame per boot; no retry. Do
**not** write CA `0x400392F0`; do not read the RC misc window; no register writes; no firmware
patch; no `rmmod`; no flash.

## 1. Rung P - the read-only probe (no write, one boot)

Run the normal ladder up to and including the AP plan + `AP-ENABLED` (the existing R5 rung), and
read:

| # | object | where |
| ---: | --- | --- |
| P0 | page golden / state / mask / staging | `0x829E28`, CA `0x40008` via the standing pack |
| P1 | the `vap` pointer and `mctx` from the existing `vap_start_g0 pre` dmesg line, then **the VAP body's first 6 bytes** (the firmware VAP MAC) | pointer conversion: fwram CA -> `0x6B8000 + CA`; pktram CA -> `0x01D8000 + (CA - 0x01000000)` |
| P2 | `ctx + 0x494` (the MAC copy made by the VAP start CA `0xBD114`), 6 B | same conversion on the ctx pointer |
| P3 | SMAC chain-A per-chain MAC idx0: `0x403DA0EC`, `0x403DA0F4` (band0); `0x403FA0EC`, `0x403FA0F4` (band1) | device IO: CA `0x400420EC/F4`, `0x400620EC/F4` + `0x3B8000` |
| P4 | the host AP netdev MAC (`ip link show`) - the reference value | host |
| P5 | the host scan BSSID for our SSID (the beacon identity the client sees) | host |

**PASS (model confirmed):** P1 and/or P2 read 0 or something != P4, P3 reads 0, and P5 shows a
BSSID != P4. **Model refuted:** P1/P2 already equal P4 -> the MAC arrived by another path; skip
the write and fall through to the rung-2 notes below.

## 2. Rung W - the one frame (the missing vendor message)

Post **one** `g0 id1 key 0x0000` frame, total 36 B, immediately after the `0x0064` vap_add step
is consumed and before `desc_table` / `ap_chan`. Geometry and field values: [TABLES.md](TABLES.md)
T5. Body = the AP netdev MAC (P4) + `00 00`; header field B (byte 3) = the same VAP/module
selector the `0x0064` frame uses; same SR-node + mailbox-3 announce carrier as every existing
plan frame; the module's one-frame budget applies.

Then re-run the **unchanged** AP plan + the F1 auth stimulus (the host `nmcli`/auth burst that
produced P24 `0x0b0b`).

**PASS:** page golden / mask 0 + host `g1 id13 > 0` (or the PD9 delivery-route counters move),
i.e. the frames enter the delivery route instead of dying at `Gclass`. **Secondary PASS (even
without delivery):** P1/P2/P3 now read the AP MAC and the scan BSSID (P5) = the AP MAC.

## 3. Rung 2/3 - only if W does not move delivery

1. `g0 id1 key 0x0069` set_mode_event: 4-B body `{mode, band, cfg}` from
   `../wifi-5g-smac-keys` T2/T3 (one value per boot; the stock sends it per VAP mode).
2. `g0 id1 key 0x0073` vap_state_syn: 1-B body = the VAP FSM state (stock sends 1/4/7 in its
   sequence; fire one state per boot).

If W + 0x0069 + 0x0073 still leave delivery at 0, the VAP-identity model is refuted and the
residual is the `0xBA07E`/`0xBA092`/`0xBA134` delivery-route gates / the `rxinfo[6]` dest wiring
(the documented firmware-internal RX ceiling).

## 4. Evidence to capture

`dmesg` (plan lines, the new frame line, P1-P3 values), the host scan (BSSID/SSID), `h2d_status`,
the D2H catalogue delta (`g1 id13` count), page golden/mask/staging, and the box-state file under
`build/evidence-bench-gates/<date>-vapmac/`. Rollback = the normal reboot; the change is one H2D
frame, no register and no firmware change.
