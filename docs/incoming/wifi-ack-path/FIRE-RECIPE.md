# FIRE-RECIPE - the ACK fire: restore the hard MAC's receive address and re-run the auth

**Lane:** `wifi-ack-path`, host-only deliverable. **The Lead fires.** No fire in this lane.
**HOST-ONLY:** nothing below was executed. This is the recipe + the decision matrix + the stop
rules; the probe pack is [PROBES.md](PROBES.md), the decode [REPORT.md](REPORT.md).

## 0. The one-line fire

**Send the VAP create with `body[6] = 0` and exactly one `key 0x0000` set_mac after the create
(vendor parity), so the firmware's set_mac worker CA `0x840B4` takes the chain-address branch and
writes pair A + pair B for the AP VAP; then run the client auth.** PASS = the producer counter
moves, the client completes authentication (the ACK is on air), `subtype 0x0b` is delivered.
If the module cannot be rebuilt in this session, the equivalent host write is FIX B (pair B at
the AP's chain slot, P10).

## 1. Preconditions (all required, in this order)

1. Human at the bench; the recovery door armed (`tools/recovery-card.sh`), bench link PASS
   (`tools/bench-link.sh`), on the bench adapter by MAC `00:e0:4c:68:02:14` — never the tether.
2. A fresh boot of the current complete-stack line (two-cycle bind + `0x0069` mode + `0x0073`
   state 4 after `0x0065` + `0x07E8` chan_tx_cali + slot zero + PD4 firmware) with the **beacon
   on air** (the host's real scan sees `02:00:68:69:35:01`) and the page `golden:1 / mask 0`.
   A non-beaconing boot is not a valid auth test — reboot, do not stack attempts.
3. The client's TX path is confirmed before any negative is believed: the host dmesg must show
   `send auth try 1/3 … 3/3` and the box must have been on the same channel/BSSID. (The
   session-long MT7921e flakiness produced false negatives; the H9 probe/PD5C fires are the
   reliable negatives because the TX was confirmed.)
4. Artifact pins: firmware `FIRMWARE.PD4.bin` sha256 `cfe24bfb…37b1` (or the current verified
   line); module rebuild's sha256 recorded before loading; the module parameters and their
   defaults recorded in the fire log.

## 2. FIX A — the primary fire (message content, no host pokes)

**Change from the current D1 line:**

| item | current (record line) | FIX A (vendor parity) |
| --- | --- | --- |
| VAP create body byte 6 | `0x02` | **`0x00`** |
| mode poke `u8[mctx+0x3E9]=2` @ `0x407D1B41` | yes | **remove** |
| set_mac posts | twice (D1) | **exactly one**, after the create is consumed |
| role write `u8[0x4082CBF1]=1` | no (already removed) | no |
| record row | expected | not expected (the firmware DB record is not built; the vendor never builds it) |
| everything else | the complete stack | unchanged |

The set_mac body is the proven 8-byte body (AP MAC + 2 pad) on the same g0 id1 carrier as the
other config frames; keep the existing `vap_wait_valid` gate and the post-create ordering.

**Steps:**

```
# 0. build/deploy the module in the usual way (the Lead's harness), record sha256
# 1. fresh boot -> page golden:1/mask 0, beacon on air (host scan finds the BSS)
# 2. run PROBES P1..P5 (read-only)  -> record mode byte (expect 0), helper (band/idx), P4 pairs
# 3. the guard AP start (tools/apstart-guard.sh): wpad stop -> wlan0 recreate -> C2 -> ONE hostapd
# 4. re-read P4 (after the AP start): expect pair A AND pair B = 0x00000200 / 0x68693501
#    at the AP's band/slot; page golden:1/mask 0
# 5. stimulus: the host client scans, connects to 02:00:68:69:35:01, sends the auth
# 6. watchers: host dmesg (auth try 1..3/3 + success), driver g1 id13/rx_parse subtype 0x0b,
#    P8 producer counter before/after, optional on-air ACK capture
```

**PASS:** P4 shows both pairs at the AP's slot **and** the producer counter moves across the
auth **and** the client completes authentication (ACK received) **and** subtype `0x0b` is
delivered / hostapd `authenticated`.

**PASS-PARTIAL:** both pairs present, producer moves, no ACK — capture the on-air exchange; the
ACK itself is then a hard-MAC/PHY question (out of scope; report, do not poke).

**FAIL:** pairs present, producer 0 → the pair surface is not the comparator; STOP. Read P5/P7
and report. Do not stack writes; do not re-run in the same boot.

**FAIL-BUILD:** mode byte still 2 after the fire → the create body byte did not land; do not
proceed (the branch is the whole fix).

## 3. FIX B — the host-write fire (if the module cannot be rebuilt this session)

On a fresh complete-stack boot (D1 line, mode 2, record present — the current state):

1. P1–P5 read-only.
2. P10: write pair B at the AP's slot `(band, k)`:
   `bar0write4 0x403FA0F4+0x80*k = 0x00000200`, `bar0write4 0x403FA0F8+0x80*k = 0x68693501`
   (band0; `0x4041A000` for band1); verify readback; page golden:1/mask 0.
3. The auth stimulus; the watchers of FIX A step 6.

PASS/FAIL identical to FIX A (with the caveat that the record line remains the boot
configuration; if pair B PASSes, FIX A is the durable form and the record line is retired).

## 4. FIX C — the firmware fallback (demoted; only after A/B)

Artifact: `FIRMWARE.PD18-PAIRB.bin` (PD4 + the 2-byte window at CA `0x84168`: `f5 e7` → `ff e7`,
`b #0x84156` → `b #0x8416A`), sha256 `80561b6f…` [built and KAT'd by `../wifi-macrx-admit`; the
naming warning there applies: deploy as `FIRMWARE.PD18-PAIRB.bin`, never bare `PD18.bin`].
It makes the mode-2 record branch fall through into the chain branch (record + both pairs from
one set_mac). It was fired once with the D1 line and the auth did not complete, but that boot
does not record a confirmed client TX; re-test only with the confirmed-TX protocol. Flash gate:
`tools/fire-preflight.sh` + `tools/fire-device.sh`, recovery armed.

## 5. FIX D — the `bit3` record write (diagnostic; never the primary)

Only if P6 shows `row+4..5 = 0x0001` with the AP MAC at `+6..11` and the bucket links to the
row: `bar0write2 0x4023F260+12*slot+4 = 0x0009` (band0; `0x000B` band1), verify, re-test.
Expect a no-op (the set_mac writer already writes `0x0009`; the record is a firmware DB). If the
auth completes after this write, report the PKTRAM table as the hardware filter — it would
override §6 of the report.

## 6. Stop rules / rollback

* One fire per boot; after any FAIL, the next test is a **fresh boot**, never a re-run.
* Any fault (`mask != 0`, non-golden page) → stop the lane, snapshot the page, do not continue.
* The P10/P11 writes are RAM-only (FW-RAM/PKTRAM); a reboot restores the boot state — no
  persistent rollback needed. A loaded module is reverted by the next boot (module not
  auto-loaded from the test line unless the harness says so).
* A flashed firmware is rolled back with the pair-slot recipe in `RUNBOOK.md` (the pair A/B
  selector); never flash a wrong-slot image.
* Never write CA `0x400392F0`; never read the RC misc window `0x10160000..0x1016FFFF`; never
  `rmmod` the vendor modules; UART stays read-only.

## 7. What PASS/FAIL settles

| result | conclusion |
| --- | --- |
| FIX A: both pairs + ACK + counter + `0x0b` | **the hard MAC's receive-address entry was the gate** → campaign's ACK/RX question closed; retire the record line; the durable config is the vendor parity line |
| FIX B: pair B write + ACK + counter | same conclusion, proven by the minimal write; FIX A is the durable form |
| FIX A: pairs present, no counter | pair surface falsified → cause 3 (P5/P7: `vap+0x494`, per-user table) and the ordering fix (set_mac before the start path's VAP-MAC copy) |
| FIX A: pairs absent after mode 0 | the create body byte did not reach the worker → re-check the message body/build; do not proceed |
| FIX D: `bit3` write + ACK | the PKTRAM table is the hardware filter (would need a follow-up lane) |
