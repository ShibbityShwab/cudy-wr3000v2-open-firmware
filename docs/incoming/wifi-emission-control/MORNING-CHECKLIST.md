# MORNING CHECKLIST - the overnight package (2026-11-29/30)

Run each rung on a **fresh cold power-cycle**; the bench must be attended (the recovery door
READY: `tools/recovery-card.sh`). The box is on the **round-248 boot** (the corrected association
module deployed, the AP up, the client auth timed out); everything below is staged.

## 0. The one-line state

The AP starts and beacons (the client hears it at -38 dBm during the start burst); the client's
auth reaches hostapd; the driver posts the auth response through the corrected raw-HCC g0-id6
carrier; the firmware's g0-id6 handler DROPS the frame because its VAP lookup (`hdr[3]`, the
driver's `vap_id=0`) finds a NULL entry in the runtime global object (`DAT_000943c8` =
`0x00170E28`; its id-0 VAP array is zero). The `vap_array_fix` attribute writes that entry.

## 0b. Host preflight (no device contact)

    bash build/morning-preflight.sh      # expect: MORNING PREFLIGHT: PASS (0 failures)

It checks the staged module's sha/attrs, the scripts' syntax, the deploy paths, the hostapd/WPA2
passphrase consistency, the image fixtures and the source tree.

## 1. Fire 1 - the VAP array fix (mode 1; the live base is 0, so modes coincide)

    nohup bash build/assoc-final-fire.sh > /tmp/assoc-vaf1.out 2>&1 &
    # then cold power-cycle the router (wall off ~5 s, on, no RESET)

The rung: deploys `build/assoc-build-artifacts/hi5622_wifi.mgmttx-vapfix.ko` (1,444,920 B sha `9fe5cba6...`; **persisted** - the `/tmp` build copy is volatile), runs the
ladder + the interface add + C2 TYPE 1 + the WPA2 AP (`cudy-ap-test`), writes `vap_array_fix=1`,
and the WPA2 supplicant tests the association.

Expected evidence:
* `vap_array_fix: mode=1 obj(CA 0x943c8)=0x00170e28 base=0x0000 vap=0x01010f18 entry was 0x0 ->
  0x01010f18 (readback 0x01010f18)`;
* the client's `AUTHENTICATING -> CONNECTED` or a new failure in `/tmp/assoc-vaf1.out`;
* **`D2H DIRECT: config_syn 0x01F3 mgmt-TX STATUS ...`** = the handler accepted the frame and the
  DMAC reported the TX (the mgmt-TX last mile closed at the firmware).

If mode 1 leaves the entry 0 (the readback 0): stop; the global read/write path needs review.
If the entry writes but no `0x01F3`: the handler's `ctl+4==1`/`ctl+5` checks rejected the frame ->
the round-33 note: add the parameterised control-field variant.

## 2. Fire 2 (only if Fire 1 fails) - the direct entry form

    tools/rscp.sh build/final-assoc-box.sh root@192.168.1.1:/root/final-assoc-box.sh
    tools/rssh  # then on a FRESH boot: sh /root/final-assoc-box.sh FIRMWARE.PD4.bin 2
    # (or edit build/final-assoc-box.sh's call in build/assoc-final-fire.sh to pass 2)

## 3. The sustained-beacon variants (separate boots)

* `nohup bash build/beaconvar2g-fire.sh > /tmp/bv2g.out 2>&1 &` - the deterministic arm
  (the recipe's PASS markers; the host scan sees `cudy-ap-test-he` on 3 consecutive boots = PASS).
* `nohup bash build/m4b-fire.sh > /tmp/m4b.out 2>&1 &` - the control line + the sub-3 build gate
  (`m4b_gate=2` -> the per-AC queues show work; the MAC fetch remains the residual, EV-382).

## 4. Reading the results

`STATUS.md` §4 + `opensource/docs/incoming/wifi-emission-control/REPORT.md` §45-§52 (the
overnight decode); the ledger's newest entries (mem-entries.md, newest wins). The overnight
report turned the "firmware didn't transmit" into: the handler's VAP lookup drop (the zero array)
-> the `vap_array_fix` stage -> the `0x01F3` decision line.
