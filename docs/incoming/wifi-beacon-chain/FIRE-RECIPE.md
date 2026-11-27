# FIRE-RECIPE - PD16 "BOTH": the admission record **and** the SMAC chain-A words without the body6=2 mode flip, then the beacon and the client auth

**Lane:** `wifi-beacon-chain`, 2026-11-29. **This lane never fires and never
contacts the router.** The Lead fires, human-attended, with the resident bench
procedure: `tools/bench-link.sh` PASS, `tools/recovery-card.sh` READY, UART
capture **read-only** (never write the tty). Inherit **all** non-negotiables
verbatim from [../wifi-fw-admit/FIRE-RECIPE.md](../wifi-fw-admit/FIRE-RECIPE.md)
(which inherits [../wifi-mgmt-carrier/FIRE-RECIPE.md](../wifi-mgmt-carrier/FIRE-RECIPE.md),
[../wifi-fire-prep/RUNBOOK-R5.md](../wifi-fire-prep/RUNBOOK-R5.md) and the
F1-closed fire): **one rung per fresh power-cycled boot, one module load per
boot, never `rmmod`, never write CA `0x400392F0`, never read the RC misc window
`0x10161000..0x1016ffff`, no blind flash, page/state/mask anomaly ->
power-cycle, record, no retry in the boot.**

**This fire changes exactly TWO things vs the H14 (host-role) fire:**
1. the firmware image: `fw_path=hi_wifi/FIRMWARE.PD16.bin` (PD4 + the 3 PD16
   windows) instead of PD4/PD13R;
2. the two D1 knobs off: **`vap_add_body6=0 vap_wait_valid=0`** - the create
   body byte 6 stays 0, i.e. the `u8[mctx+0x3E9]` mode byte stays **0** for all
   23 readers (the whole point of PD16).
The module and every other knob stay the F1-closed R1 line.

## 0. Question, single delta, artifacts

**The question:** with `body6=0` (mode byte 0, the body6=0 configuration under
which the 2.4 AP beaconed [V\*]) can the same key-0x0000 call write **both**
the 12-byte admission record **and** the SMAC chain-A per-chain MAC words, so
the boot has the admission door **and** the beacon? PD16 forces the worker onto
the record branch locally (CA `0x840E4` nop) and then falls through into the
original chain-A encoder after CA `0xF4744` (CA `0x84168` -> `0x8416A`), with
the record role = 1.

| item | pin |
| --- | --- |
| **firmware under test** | `/home/shibbityshwab/beaconchain/artifacts/FIRMWARE.PD16.bin` **928,920 B sha256 `41c754845375cf199ae49e75398bb4ddb401dc6d8fbeb62ac2a648acc9368ec2`** |
| module (unchanged) | `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko` **418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`**, 79 params |
| new knobs | `vap_add_body6=0` and `vap_wait_valid=0` (both defaults; the module then behaves as the combined baseline on the wire) |
| slot zero | W-PD12C: host BAR0 u32 write **0** to phys **`0x407D0AEC`** (CA `0x118AEC`), after the golden gate and before the AP plan; verify read-back 0. **Mandatory** (PD16 does not carry the durable PD12-C) |
| rollback firmware | PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (`fw_path=hi_wifi/FIRMWARE.PD4.bin`) |
| rollback module/line | the combined `2d7287df...a2fd3` (77 params) on the same F1-closed R1 line, or the D1 module with both knobs 0 |
| probe/AP tools | inherit `../wifi-mgmt-carrier/tools/authrx-probe.sh`, `tools/apstart-guard.sh`, and the box-side `bar0read4` |
| recipe / KAT | [PD16-BOTH.recipe.json](PD16-BOTH.recipe.json) / [tools/kat_pd16_both.py](tools/kat_pd16_both.py) 88/88; [evidence/build-verify.txt](evidence/build-verify.txt) |

**PASS (one fresh boot)** = the admission row **and** the chain-A `+0xF0`
word **and** the beacon on air **and** (if the client transmits) the auth
delivered + hostapd authenticated, with the golden page/mask and slot 0. The
**decisive datum** is the beacon on a boot whose only differences from the
body6=0 control are the record apply and the role patch.

## H0 - host preconditions (read-only, on the host)

```
tools/bench-link.sh                        # PASS
tools/recovery-card.sh                     # READY
sha256sum /home/shibbityshwab/beaconchain/artifacts/FIRMWARE.PD16.bin
    # 41c754845375cf199ae49e75398bb4ddb401dc6d8fbeb62ac2a648acc9368ec2  928920
sha256sum /home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko
    # 0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3
modinfo /home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko | grep -c '^parm:'   # 79
tools/fire-preflight.sh                    # PASS
```
STOP if any pin differs. No flash, no module rebuild.

## H1 - fresh power cycle, deploy, ONE load (no retry)

Push and verify on the box (the firmware `fw_path` grammar accepts
`FIRMWARE.PD16.bin`; if a host tool insists on `[A-Z0-9_]`, deploy the same
bytes under a name of that grammar - the image bytes are the pin):

```
tools/rscp.sh /home/shibbityshwab/beaconchain/artifacts/FIRMWARE.PD16.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD16.bin
ssh root@192.168.1.1 sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD16.bin
    # 41c75484...
```
The module is loaded fresh in this boot (`hi5622.main.autoload=0`; if
`/proc/modules` lists `hi5622_wifi`, power-cycle - never `rmmod`).

## H2 - the load line (the F1-closed R1 line; only `fw_path` + the two knobs)

The exact H2 line of [../wifi-fw-admit/FIRE-RECIPE.md](../wifi-fw-admit/FIRE-RECIPE.md)
with `fw_path=hi_wifi/FIRMWARE.PD16.bin`, **without** `vap_add_body6` /
`vap_wait_valid` (or with both `=0` explicitly - they are the defaults; the
line must still carry `vap_set_mac=1 ctx_create_band=1 chan_tx_cali=1` and the
rest of the F1-closed values). Knob readback:

```
for p in vap_add_body6 vap_wait_valid vap_set_mac ctx_create_band chan_tx_cali mgmt_filter rx_parse; do
    printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
    # 0 0 1 1 1 1 2
```

## H3 - the ladder, slot zero, guard AP, client

Exactly the H3 ladder + the golden gate of the admit recipe, then:

```
bar0write4 0x407D0AEC 0x00000000
bar0read4  0x407D0AEC                    # MUST read 0
bar0read4  0x40816408                    # the published per-link pointer (expect 0x00174BF0)
```
then the guard AP (`tools/apstart-guard.sh` - wpad stop, wlan0 recreate, C2,
ONE hostapd) and the client auth stimulus exactly as H4/H5 of the admit
recipe.

## H3b - the knob caveat (read this before the readout)

The D1 module's **admission-table dmesg probes and the gate wait are gated on
`vap_wait_valid == 1`** (`hi5622_scan.c`: the `admission post-set_mac`/`post-ap`
lines and the `vap_wait_valid: ... READY/TIMEOUT` line). With the primary line
`vap_wait_valid=0` they are **off** - deliberately, because the body6=0
control boots had no pre-set_mac wait and the beacon datum must not be
confounded by a 500 ms plan delay. The **`cfg80211: vap_set_mac post:` line is
unconditional** (it prints `gate3e9`, `fw_mac`, `ctx494` and
`smac band0 idx0=<+0xEC>/<+0xF4>`), and the record/bitmap/chain-A `+0xF0` are
read box-side in step 4/5. If the Lead wants the admission dmesg lines as
well, a second boot may use `vap_wait_valid=1`: the wait will log `TIMEOUT`
after ~500 ms with `gate3e9=0` (itself the proof that the mode byte stayed 0)
and the plan continues; note the added delay in the boot record.

## H4 - the readout, in this order

1. **Safety first:** golden page `0x86807FEF`, state 1, mask 0, slot 0, no
   `vector_capture`. Any anomaly -> power-cycle, record, no retry in the boot.
2. **The beacon (do it before the client traffic):** host scan must see
   `cudy-ap-test-he` with BSSID **`02:00:68:69:35:01`**. Record the scan count.
3. **The mode byte stayed 0:** the dmesg `cfg80211: vap_set_mac post:` line
   must show `gate3e9=0` and `fw_mac=02:00:68:69:35:01` (and
   `smac band0 idx0=<+0xEC>/<+0xF4>` - note the module probe prints `+0xEC`
   and `+0xF4`, not `+0xF0`).
4. **The admission record (box-side; the dmesg probe is off at `wait=0`):**
   ```
   bar0read4 0x4023F260      # row slot0 word0 (0 before the plan; the list ptr after)
   bar0read4 0x4023F264      # word1 = +4..7: expect 0x....000B (role 1 + the record bit)
   bar0read4 0x4023F268      # word2 = +8..11: expect 0x68693501 (MAC 00 02 01 35 69 68)
   bar0read4 0x40865A40      # the allocator bitmap: the slot bit set
   ```
   The record is present iff word1's low byte is `0x0B` and word2 is
   `0x68693501` (row0 may become the list next pointer after the plan; read it
   immediately after the AP-ENABLED). If a second boot runs with
   `vap_wait_valid=1`, the `admission post-set_mac`/`post-ap` dmesg lines give
   the same data (`rows_nonzero`, `first_slot`, `row=...`).
5. **The chain-A (box-side, read-only):**

   ```
   bar0read4 0x403FA0EC      # band0 +0xEC  expect 0x00000200
   bar0read4 0x403FA0F0      # band0 +0xF0  expect 0x68693501  <-- THE KEY WORD
   bar0read4 0x403FA0F4      # band0 +0xF4  expect 0x00000200 (secondary)
   bar0read4 0x403FA0F8      # band0 +0xF8  expect 0x68693501
   bar0read4 0x4041A0EC      # band1 +0xEC  (as written)
   ```
   `0x403FA0EC = 0x00000200` **and** `0x403FA0F0 = 0x68693501` prove the
   chain-A encoder ran with our MAC **on this record-path boot**. A `0` at
   `+0xF4` alone is not a failure (that register has read 0 on earlier boots
   even when `+0xEC` was written - probe/register behaviour, not the branch).
   **Readback caution:** the plan's later `vap_state_syn=1` step reaches CA
   `0x5FC80` -> CA `0x5E118`, which re-applies the chain-A from
   `perlink+0xF4..F9` if its latch `u8[ctx+0x534]` is clear; the `+0xEC` value
   in the (earlier) `vap_set_mac post:` dmesg line is the post-set_mac datum.
   If `+0xF0` is not our MAC, record both and (diagnostic boot) repeat with
   `vap_state_syn=0`.
6. **The auth:** client auth frames -> `rx_parse g1 id13 ... subtype 0x0b`
   and/or `rx_parse mgmt delivered ... subtype 0x0b`; hostapd
   `IEEE 802.11: authenticated`.
7. **Optional cross-checks:** `bar0read4 0x4082CBF0` (the per-link word; the
   role byte is bit 1 - PD16 patches the role, so this should already be 1
   without the H14 write), `bar0read1 0x407D1B41` (the mode byte, if the mctx
   is the historical CA `0x00119758`; otherwise skip - dmesg already prints
   it), `bar0read4 0x40816408` (the published per-link pointer, expect
   `0x00174BF0`, unchanged by this fire).

## H5 - decision matrix

| observation | verdict | next |
| --- | --- | --- |
| record `+4..5=0x000B` + MAC + chain-A `+0xF0=0x68693501` + **beacon on air** + `gate3e9=0` | **THE TRADE-OFF IS CLOSED.** The admission record, the chain-A words and the beacon coexist; the body6=2 mode flip was the beacon suppressor. | keep PD16 as the association line's firmware; next rung = the client auth/association on the same image (no host role write needed) |
| record + chain-A + `gate3e9=0`, **beacon absent**, reproduce on a second fresh boot | the chain-A is exonerated (it ran on every beaconing body6=0 boot); the suppressor is the `0xF4744` record apply or another PD16 effect | the next split is PD16 minus the record apply (chain-A only) vs PD16 as built; then the 0xF4744/per-user path |
| record absent, `0x25E` / bitmap 0 | the per-link was 0 at set_mac time | add the `[mctx+0x4B0]` wait (D1 `vap_wait_valid` pattern) or move the set_mac later; do not re-fire the same boot |
| chain-A `+0xEC=0x200` but `+0xF0 != 0x68693501` | the fall-through's MAC source was stale | read the VAP object MAC (driver `fw_mac` line; PKTRAM phys `0x402E8F18`) and the helper gates; decode follow-up |
| record + chain-A absent entirely | the worker never ran (frame/dispatch) | record the `vap_set_mac post:` line + the H2D ring; do not relax a gate |
| any mask/exception/page anomaly | not a rung datum | power-cycle, record, no retry in the boot |

## H6 - rollback

Power-cycle; re-push/point `fw_path` at PD4 (`cfe24bfb...`) with the same R1
line (the module is unchanged). RAM-only slot/role writes vanish on the power
cycle. No flash, no recovery cycle.

## H7 - abort rules

* Never write CA `0x400392F0`; never read the RC misc window; never `rmmod`.
* One fresh boot per attempt; if the H2D lane closes (`-16` / "lane closed by a
  previous timeout"), power-cycle - do not retry the plan in the boot.
* Do not combine PD16 with `vap_add_body6=2` (that re-introduces the mode flip
  and makes the beacon datum unattributable).
* If the beacon is absent, **do not** "fix" it by posting extra messages in the
  same boot; the whole point is the single-variable comparison with the
  body6=0 controls.
