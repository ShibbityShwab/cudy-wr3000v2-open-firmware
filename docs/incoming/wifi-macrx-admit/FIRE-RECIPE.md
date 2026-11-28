# FIRE-RECIPE - complete the per-chain address entry: pair B (`+0xF4/+0xF8`)

**Lane:** wifi-macrx-admit. **HOST-ONLY lane**: this document is the procedure
only. The Lead fires, with a human at the bench, `tools/bench-link.sh` PASS and
the recovery door READY (`tools/recovery-card.sh`). One coherent boot per tuple;
no retries. No flash, no partition write; the firmware form is a 2-byte image
patch loaded from `/lib/firmware` (never flashed).

Inherit the bench procedure of `../wifi-mgmt-carrier/FIRE-RECIPE.md` /
`../wifi-double-setmac/FIRE-RECIPE.md` (fresh power cycle, the H1 load line, the
boot ladder, the C2, the interface before the C2, `tools/apstart-guard.sh`, the
guard AP). The **delta of this fire is one step: the pair-B completion at the AP's
chain slot** ([PROBES.md](PROBES.md) P4 -> P10).

## H0 - preconditions (read-only)

```
uname -r                                             # 6.18.60
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                                # page 0x86807FEF / 1 / 0
sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD4.bin     # cfe24bfb...3037b1
modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # the accepted count
```

STOP on any mismatch. Recovery armed, human present, UART capture running
(read-only).

## H1 - the boot (the H1 line, unchanged)

Fresh power cycle -> the H1 load line (the D1/`set_mac_twice` line that produces
the **beacon + the record**, `gate3e9` observed, the slot zero `0x407D0AEC = 0`)
-> the boot ladder (endpoint 0000 only) -> the interface add **before** the C2 ->
`echo 1 > $D/h2d_ctx_create` (C2 TYPE 1) -> the guard AP
(`tools/apstart-guard.sh`) -> AP-ENABLED and the host scan sees
`cudy-ap-test-he` (BSSID `02:00:68:69:35:01`).

If the beacon is absent this boot, RE-ROLL (the known variance); do not write.

## H2 - the P-pack (read-only; PROBES P1-P8)

Record in this order: P2 (the chain base), P4 (**all 16 slots, both pairs, both
bands** - the read the earlier fires never made), P5 (the helper bytes -> the AP's
`band`/`idx`), P3, P6, P7, P8 (the counters baseline).

**Decision:** the target slot is the one where `A0=0x00000200 / A1=0x68693501`
already sit; if none, use `(band, idx)` from P5. Write down the chosen `o`.

## H3 - the pair-B write (the fix candidate)

```
O=$(printf '0x%X' $((<base_phys> + 0x80*k)))   # base_phys from P2; k from P4/P5
bar0write4 $(printf '0x%X' $((0x${O#0x} + 0xF4))) 0x00000200
bar0write4 $(printf '0x%X' $((0x${O#0x} + 0xF8))) 0x68693501
bar0read4  $(printf '0x%X' $((0x${O#0x} + 0xF4))) \
           $(printf '0x%X' $((0x${O#0x} + 0xF8)))   # must read back the two values
cat $D/boot $D/status                # page golden:1 / mask 0
```

STOP if the readback is not the written value (a guarded/different-read-view
register - go to H5b/H5c without further writes).

## H4 - the stimulus and the readout

A real client auth to the BSSID (the host as the client, or the phone), then:

1. P8: the `perlink+0xCC0` producer **must move** across the auth (MAC accepted);
2. `dmesg | grep -E "rx_parse|g1 id13"`: the auth (`subtype 0x0b`) delivered
   (`cfg80211_rx_mgmt`) - the `rx_chan_check` fix must be in the module;
3. the client's state: `authenticated` (hostapd) or at least no "timed out";
4. page `golden:1 / mask 0` after.

## H5 - PASS/FAIL and the alternatives

| outcome | meaning | next |
| --- | --- | --- |
| P8 producer moves + the auth delivered + hostapd authenticated | **PASS - pair B was the wall** | make it permanent: H5b (vendor parity) or fold the two u32 into the module's set_mac step |
| the producer moves, the auth delivered, the client still times out | the RX path is fixed; the residual is the host ack path (a different lane) | report; no further MAC writes |
| the producer does not move, the readback was fine | pair B necessary but not sufficient | report P4/P5/P7 and STOP (no stacking) |
| the readback is 0 | guarded register | H5c |

**H5b - vendor parity (the durable form, no writes at all).** `vap_add_body6=0`
(mode byte 0) + one `vap_set_mac` (the module's plan step) + **no role write**:
the firmware's set_mac then takes the chain-A branch and writes pair A **and**
pair B for the AP VAP itself (CA `0x8416E` + `0x8417C`), exactly the stock's state
(`../wifi-vendor-order` T1/T5). This is the control that also validates the
"the record was never needed" conclusion. If it produces the auth, it is the
preferred final configuration.

**H5c - the firmware form (2 bytes, the only patch this lane proposes).**
[PD18-PAIRB.recipe.json](PD18-PAIRB.recipe.json) = PD4 + one 2-byte window,
CA `0x84168` `f5 e7` -> `ff e7` (`b #0x8416A`): the record branch falls through
into the chain-A branch, so one mode-2 set_mac programs the record **and** both
pairs. It is **PD16 window 3 alone** (PD16's failure came from its other two
windows). Build with the shared builder:

```
PY=.provision-venv/bin/python
B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
OUT=/home/shibbityshwab/macrxadmit/artifacts
$PY $B --build PD18 --recipe-file opensource/docs/incoming/wifi-macrx-admit/PD18-PAIRB.recipe.json \
   --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source \
   --deploy-name FIRMWARE.PD18-PAIRB.bin --out $OUT --manifest-out $OUT/manifest-PD18.json
$PY $B --verify $OUT/FIRMWARE.PD18.bin --patch PD18 \
   --recipe-file opensource/docs/incoming/wifi-macrx-admit/PD18-PAIRB.recipe.json \
   --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
```

Deploy to `/lib/firmware/hi_wifi/FIRMWARE.PD18.bin` (ADD it), load it with
`fw_path=hi_wifi/FIRMWARE.PD18.bin` on the H1 line, and expect: the beacon on
air, the record present, **pair A and pair B both non-zero at the AP's slot**, the
auth accepted. Rollback = the PD4 line.

## H6 - rollback / abort

* Rollback everywhere = reload the base line (`fw_path=hi_wifi/FIRMWARE.PD4.bin`)
  and power-cycle; restore the module from the firepack. No flash.
* ABORT (power-cycle, no further writes): page not `golden:1`; `mask != 0`; an
  H2D lane timeout; the H2D status `refused != 0`; a failed `bar0read*` width; any
  readback of a written word that differs; the AP not AP-ENABLED.
* Never write CA `0x400392F0`; never read the RC misc window
  `0x10160000..0x1016FFFF`; never `rmmod` the vendor modules; never re-attempt a
  failed step on the same boot.
