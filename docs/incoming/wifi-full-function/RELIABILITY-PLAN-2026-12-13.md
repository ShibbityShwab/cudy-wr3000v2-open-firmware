# Reliability, sysupgrade and recovery plan (post-boot)

**Status:** prepared 2026-12-13; execution starts only after the first 6.18.67 boot test passes.
Owner-attended for every device action; recovery door armed; one variable per step.

## Scope

The objective's last clause: the final image survives reboot, sysupgrade to a newer build, and
physical recovery - with honest evidence, not a single happy boot.

## Preconditions

1. The fc4369ba (or newer) image booted once on pair A and verified: uname 6.18.67, r0-afb0e472,
   Ethernet/switch, overlay, Wi-Fi AP + WPA2 client.
2. The boot-selector pair semantics are recorded (current_pair, raw, next_pair) before every
   action; the inactive pair is known.
3. Recovery door READY (UDP 69, recovery.bin md5 known); UART read-only capture armed.
4. The previous container and the recovery.bin are kept as the two rollback layers.

## R1 - reboot campaign (10 boots)

Per boot: pair, uname, uptime, AP start, A50 beacons, client auth/4-way, data ping, dmesg fatal.
Classify PASS-FULL / PASS-STEP / DUD / LOW (D353). Record every attempt; no hiding.
Bars: 10/10 reach SSH + Ethernet; AP starts 10/10; the WPA2/data rate is recorded as measured.
A LOW boot is a bench-period sample, not silently retried.

## R2 - sysupgrade round-trip (both directions)

1. Build image v2 (any tracked change gives a new reproducible sha; keep the v1 container).
2. From the booted image, sysupgrade v2 to the inactive pair (fail-closed A/B path, read-back
   verified); boot v2; verify the same smoke set.
3. From v2, sysupgrade the saved v1 container to the now-inactive pair; boot v1; verify.
4. Record both pair transitions (current_pair/raw before and after), the written-slot read-back,
   and that the previously running pair was never touched.
Bars: both directions succeed; a deliberate mid-write failure (if safely testable) leaves the
active pair selected; no unplanned recovery.

## R3 - physical recovery drill (owner-attended, once)

1. Power off; RESET held through the counter; TFTP recovery.bin; stock LAN returns at
   192.168.10.1.
2. Verify the stock image, then reinstall the project image (stock-telnet path or the standard
   A/B path from the stock side).
3. Record the elapsed time, every step, and the exact commands; this is the last-resort door and
   must be proven once on this unit.

## R4 - data-plane validation (interleaved with R1)

On a PASS-FULL boot, run the 6.18.67 lane (round480-d374b-6718) with mirror=0 / host CCMP=1.
Success: A55 uni_user=4/uni_nouser=0, monitor protected FromDS to the client (prot_to_client>0,
ExtIV set), A96 box->client and A67 client->AP ping. If it fails, collect the A55/A34/DP witnesses
and iterate the fix; LOW boots are not a fix negative.

## Evidential rules

- One variable per step; every attempt preserved under build/audit/ (gitignored) with a ledger row.
- Claims only from the run's own deciders; A52/A53 INVALID means no data verdict.
- The stock pair A overwrite (D379) is a known, recorded trade-off; recovery.bin is the restore.
- The goal closes only when R1-R4 pass with their evidence in STATUS/EVIDENCE-INDEX.

## Open preconditions

- Owner go for the first boot test (sysupgrade -n /tmp/sysupgrade-test.bin).
- A fresh bench period (host reboot / longer box power-off) for the PASS-FULL data-plane sample.
