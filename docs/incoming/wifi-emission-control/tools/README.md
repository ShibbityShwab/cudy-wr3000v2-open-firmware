# wifi-emission-control tools - the round-211 corrected LINE A rung

These are the **tracked, byte-identical copies** of the live fire artifacts in the (gitignored)
`build/` tree, promoted here so the round-211 correction is reproducible from the notebook:

| file | live copy | what |
| --- | --- | --- |
| `lineA-box.sh` | `build/lineA-box.sh` | the LINE A rung that runs ON THE BOX: the full emission-proven 89-param insmod line (round-211 fix: `vap_start_g0=1`), the D2/F2c lever order, the AP-start assertion (`AP_START=OK/FAILED - RUN INVALID`), and the read-only devmem boot-class classifier |
| `assoc-final-fire-lineA.sh` | `build/assoc-final-fire-lineA.sh` | the host fire wrapper: fresh-cold-boot wait, module/loader/fixture/classifier probe deploy, the primary host scan loop, and the explicit `RUN VERDICT` (AP_START + CLASS + sightings, VALID/INVALID) |

**Why this matters.** Rounds 183-210 shipped a rung that set `vap_two_cycle=1` without
`vap_start_g0=1`. The stockparity module's `hi5622_bind_cycle_check()` refuses `start_ap` with
`-EINVAL` in that combination, so hostapd never started the AP and every "silent" A/B result was
a false negative. The full record, evidence and the withdrawn conclusion are in
[`../REPORT.md`](../REPORT.md) §235; the preserved box logs and the host validator proof are in
`build/linux-kbuild/waves/round210-lineA-aprefused/` (gitignored, local evidence).

**Operator run (human at the bench, recovery card READY):**

    bash build/assoc-final-fire-lineA.sh      # then cold power-cycle the box while it waits

The wrapper prints `RUN VERDICT`: `AP_START`, `BOOT CLASS`, `SCANS RUN`, `AP SIGHTINGS`, and
`RESULT: VALID RUN ...` / `RESULT: RUN INVALID ...`. Never record a `RUN INVALID` as an emission
negative.

**Safety gate (round 211).** The wrapper now refuses to fire unless the recovery door is armed
first: it runs `tools/recovery-card.sh --arm` (idempotent; starts the UDP-69 TFTP server) and
exits 4 if that card is not READY - nothing is captured, deployed or run in that case. The human
at the bench is still required for the physical RESET-hold step; stop the door after the session
with `tools/recovery-card.sh --stop`.
