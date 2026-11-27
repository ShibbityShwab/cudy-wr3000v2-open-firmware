# PROBE-PACK - the one-boot READ-ONLY 2.4 GHz boot classifier

**Purpose.** Every 2.4-GHz-dependent fire (the F1/RX line) needs a *beaconing*
boot; today ~half are not. This pack turns one boot into a classification
datum - and chooses the next rung - with **no new module and no writes**.

**Prereqs.** The bench is up (SSH 192.168.1.1), the 2.4 AP has been started
(hostapd AP-ENABLED), the host observer scan has been recorded, and the
committed read-only helper is deployed at `/root/hi5622-bar0read`
(`../wifi-bench-tooling/tools/bar0read.c`, PROT_READ only; reads
`/dev/mem`; refuses the RC misc window). Deploy the script:

    tools/rscp.sh opensource/docs/incoming/wifi-beacon-variance/tools/beaconvar-2g-probe.sh \
        root@192.168.1.1:/root/beaconvar-2g-probe.sh

**Run (on the box):**

    iw dev <OBS> scan freq 2437 2>/dev/null | grep -c cudy-ap-test-he   # host
    ssh root@192.168.1.1 sh /root/beaconvar-2g-probe.sh 2>&1 | tee /tmp/bv2g-probe.log
    # copy /tmp/bv2g-probe.log to build/evidence-bench-gates/<date>-beaconvar/

`/tmp` is transport only; the evidence copy goes under `build/` (gitignored)
or the lane's `evidence/`.

**What it reads** (the full word list and host phys: [TABLES.md](TABLES.md)
T2-T5; every band-dependent address is derived from the live pointers):

* **A-pack** - the module ctx: type, mctx[0x0E] (G12), the channel/band word,
  the VAP pointer, the per-link (A5), the band object (A7), b440, the
  template slots (G17), the start helper.
* **B-pack** - the live band object: the bind publish word (B1), the VAP-list
  count, the run-state (state[0..3]), **state[4]**, the counter, the interval
  mirror +0xDB8, the band-id/band-up bytes, the SMAC/device-word pointers,
  the CB9 common-timer counter.
* **C-pack** - the per-link beacon state: +0x6B8/+0x6C0/+0x6C4/**+0x6C6**,
  the aux, the +0x11D band byte, the per-slot arm record, the +0xC00 record.
* **D-pack** - the band arm words: the band-0 MAC enable 0x40108214, the
  band-0 MAC-start bit 0x4011080C, the band-0 TRX 0x4010820C, the self-test
  and reset-pulse readbacks, the band-1 controls, the run/suspend words.
* **E** - the host scan (the only on-air proof; the box cannot prove its own
  emission).
* **F** - the verdict.

## Decision table (the F-pack)

| observation | class | meaning | next |
| --- | --- | --- | --- |
| A5 = 0 **or** C3 +0x6C6 = 0 | **B** | the 0x0065 beacon-state build was skipped or failed (ctx+0x4B0 zero at the 0x0065, perlink stale, or 0x5F450 failed) | [FIRE-RECIPE.md](FIRE-RECIPE.md): the `beaconvar2g` G16 gates refuse the start with the values, and the green_ap test becomes meaningful only when the state exists |
| state present (C3=16/1) **and** (B3 state[1] != 2 **or** D1 != 0xF) | **A** | the band-0 MAC arm never ran: the firmware boot state machine did not arm it, and the host never posted green_ap | [FIRE-RECIPE.md](FIRE-RECIPE.md): the fix posts the vendor 0x0242 green_ap for band 0 |
| C3=16/1, B3 state[1]=2, D1=0xF, D9 bit1=1, and no BSS | **C** | the host-visible state is complete; the residual is the firmware emission path (the SMAC beacon-update / TRX / descriptor band) | hand to the emission lane with the F-pack + the UART log-id capture ([../wifi-fw-macair/FIRE-RECIPE.md](../wifi-fw-macair/FIRE-RECIPE.md) M4b) |
| host scan sees the BSS | beaconing | a good boot | record the F-pack as the beaconing reference; fire the RX line |

The machine-readable form: [PROBE-PACK.json](PROBE-PACK.json).

## Host-side validation (no device)

The script is exercised on the host against a mock reader that models a
healthy beaconing boot and a class-B boot (the mock is a test aid only; it is
not a device model):

    BV2G_READER=evidence/mock-reader.sh sh tools/beaconvar-2g-probe.sh
    # healthy: F1 EXISTS, F3 = 2, D1 = 0x0f -> CLASS C (with the mirror = 100)
    # class-B: C3 +0x6C6 = 0 -> CLASS B

The same values are what the `beaconvar2g` module prints in its own dmesg
(the G15c/G16/G17 lines + the new band-arm evidence line), so one boot gives
both the gate decisions and the classifier.

## Safety

Read-only by construction: the script only invokes `bar0read` (O_RDONLY,
PROT_READ) on the addresses above; it has no write path; it never touches the
RC misc window; it never reads the mailbox/ring addresses. A read fault is
reported (`READFAULT`) and does not abort the boot. Re-run it only after the
AP start (before that the ACP window may not be programmed).
