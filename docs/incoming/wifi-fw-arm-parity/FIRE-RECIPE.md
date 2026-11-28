# FIRE-RECIPE - PD20-ARMKEEP + the arm/enable sampler

**Attended only.** A human at the bench, the recovery door READY
(`tools/recovery-card.sh`), the read-only UART capture running
(`tools/uart-capture.sh`), the bench link PASS (`tools/bench-link.sh`; identify by MAC
`00:e0:4c:68:02:14`). No rmmod; one module load per boot; a stuck Wi-Fi chip needs a
**wall power-off** (a soft reboot does not reset it). This fire uploads a firmware
image to `/lib/firmware/hi_wifi/` (a RAM load, not a flash): the pair slots and the
boot selector are untouched.

## Status: FIRED (round 132) - the arm test is negative, the build path is the gate

The 2026-11-30 fire ran clean but refuted the arm premise: the slot arm bit was set in 1 of
5777 samples while `state[0x60]` ran to 653 -> the sub-3 **build path** ran ~once and the
counter was the busy-skip path. The next fire's job is the **busy state**: read
`u8[R+0x5C0]`/`u32[R+0x5C4]` of the sub-3 dispatch record R (decode the event-0x1F dispatch
group first; see REPORT.md section 5) and the build-failure reason. The queue sampler now
reads the aligned `+0xDFC` word (byte1), and the wrapper aborts unless the host interface is
in monitor mode. PD20-ARMKEEP is retired as an emission fix (kept as a diagnostic base).

## 0. The one command

```sh
# host, repo root; the wrapper refuses without --attended and sha-pins the image
bash build/bench-armparity-fire.sh --attended
```

What the wrapper does, in order: preflight (bench link / recovery card / UART);
`scp` the KAT-pinned `FIRMWARE.PD20-ARMKEEP.bin` (sha `6e9c544c…536b53`),
`build/armparity-box.sh` and `build/arm-sample.sh`; host monitor ch6; reboot; start
the ch6 capture-first (`auth-sniff.py -s 90 -t`); run the box line; fetch
`/root/arm-sample.csv`; restore the host radio.

Box line on top of the last fire line (`build/f2m-box.sh`): **only `fw_path` changes**
to `hi_wifi/FIRMWARE.PD20-ARMKEEP.bin`; the sampler is started before the boot ladder;
the D2/F2r/F2c levers are unchanged; F2m is not needed for this A/B and is left out
of the box script to keep the tuple minimal.

## 1. Preconditions (all must hold before the fire)

| check | command | must be |
| --- | --- | --- |
| bench link | `tools/bench-link.sh` | PASS |
| recovery | `tools/recovery-card.sh` | READY (2.5.24 armed, md5 `bc405809…`) |
| UART | `tools/uart-capture.sh check` | a read-only capture running (never transmit) |
| box | `ROUTER_HOST=root@192.168.1.1 tools/rsh.sh 'uname -r'` | `6.18.60` |
| image | `sha256sum /home/shibbityshwab/fwpatch20/FIRMWARE.PD20-ARMKEEP.bin` | `6e9c544c…536b53` |

## 2. What PASS/FAIL means (the decision table)

PASS = **both**: the ch6 capture shows our BSSID beyond the ~9 s start burst, and the
sampler has at least one row with `slot_arm bit5 set` **and** `band0_enable & 0xF ==
0xF`. The **per-AC queue sampler** (`/root/q-sample.csv`, the 10 pending counts at the
CA 0xB9450 flush) is the second discriminator (REPORT.md §2):
all-zero rows => the sub-3 frame never reached a per-AC queue (the submit drops in the
builder/scheduler); any non-zero => the queue holds the frame and the flush/drain (or the
MAC TX engine) is the gate. Then the parity was the gate; the next work is sustaining the beacon (the wheel
cadence) and then the client association chain.

| capture | sampler | verdict / next |
| --- | --- | --- |
| beacons beyond the burst | armed+enabled overlap seen | **CONFIRMED**: the disarm is the gate; keep PD20 as the base for the sustain work |
| beacons beyond the burst | no overlap seen | re-read the sampler (the window may have missed it); if real, the emission is not the arm - treat as CONFIRMED-AT-A-DISTANCE and move to the submit-path decode |
| start burst only / 0 frames | armed+enabled overlap seen | **the arm is NOT the gate**: the frame leaves the cycle armed+enabled and still does not radiate -> the submit/descriptor path (CA `0xA3A00` -> `0xBFE54` -> TX scheduler `0xB8528` -> the hardware hand-off `0xA7234`) is next |
| start burst only / 0 frames | no overlap seen | the wheel did not reach the start half (check `state[1]`, `state[0xd]` and the `g2/id9` dispatches); re-fire with the probe pack's `M4b` (`ctx+0x5C0`) |
| page not golden / a fault | - | **ABORT**: power-cycle (wall), re-verify the recovery card, do not re-fire the same tuple |

Record the exact dmesg key lines (`H2=0`, `boot page 0x86807fef`, `C2=0`,
`apstart PASS`, `F2r`, `F2c`, `s60` before/after) and the sampler summary in the
round's `build/linux-kbuild/waves/armparity-<date>/ROUND.md`.

## 3. Abort / rollback

* Any page/mask anomaly or a fault: stop, wall power-off, re-arm the recovery card,
  then the normal line (`bash build/bench-f2m-fire.sh`) restores the working
  (non-beaconing) boot. The PD20 image stays only in `/lib/firmware/hi_wifi/`; a
  normal `fw_path=hi_wifi/FIRMWARE.PD13R.bin` boot ignores it. Nothing on the pair
  slots changed, so no recovery flash is needed for this fire alone.
* Never re-fire two tupled changes at once: this fire changes the firmware image and
  adds a read-only sampler; the sampler is not allowed to grow into a driver change
  in the same fire.

## 4. After the fire

Append the round to `mem-entries.md`, refresh `SESSION-HANDOVER.md` sections 1-2,
`STATUS.md` section 4 and `EVIDENCE-INDEX.md`; regenerate the ledger index
(`python3 tools/gen-ledger-index.py`); `tools/check-repo.sh` PASS; commit. Evidence
goes under `build/` (gitignored); no vendor bytes or secrets in tracked text.

## Status round 153 (2026-12-01): the PD10 confound and the corrected experiment

The round-132 PD20 fire (and every post-round-112 fire) ran on a base WITHOUT the PD10 wheel
patches (PD13R = PD4; PD20 = PD4 + the arm nops). The corrected experiment:

```sh
# A) the clean wheel-patched baseline (PD10 is on the box; the wrapper deploys it):
bash build/bench-armparity-fire.sh --attended --fw FIRMWARE.PD10.bin
# B) the arm-parity test on the wheel-patched base (PD20B = PD10 + the two arm nops,
#    sha256 5cea926b3012d660c56ed74824838e1f641bb50d7470f9631ab091a847fe637f):
bash build/bench-armparity-fire.sh --attended --fw FIRMWARE.PD20B-WHEELARM.bin
```

Both keep the arm/enable + per-AC queue samplers and the capture-first ch6 monitor. PASS for A =
the sub-3 counter advances with the arm alternating (the wheel alive under PD10); PASS for B = A's
wheel plus beacons beyond the start burst with an armed+enabled overlap sample. The PC/box scripts
restore the host radio at the end; a wall power-off is still the only reset for a stuck chip.

## Status round 165 (2026-12-02): the SMAC-DTCM lever fire

The round-162 live probe showed the SMAC per-link entry has the staged descriptor (`+0x48`) and the
interval stamp (`+0x116 = 0x19`) but the beacon-builder gate `ctx[0x29] = 0`, and the `+0xEE==1`
pre-TX branch is dead code. The `wifi-smac-rev` lane's host-writable SMAC-DTCM fixes are now wired:

```sh
# attended; deploys bar0write3 (capped to 0x401C0000..0x401D7FFF) and applies the F1/F2 bytes
# after apstart, then the standard line + both samplers + capture-first ch6:
bash build/bench-armparity-fire.sh --attended --fw FIRMWARE.PD10.bin --levers
```

Box-side writes (byte mode, each with a readback VERIFY): `0x401D6595 <- 0` (the 2.4 entry ACK
gate `+0x115`), `0x401D6596 <- 0x64` (the interval `+0x116`), `0x401D199E <- 1` (band-0
`bandctx+0xEE`). PASS = beacons on ch6 beyond the start burst (with the samplers showing the
event). The `bar0write3` envelope refuses anything outside the SMAC-DTCM viewport; the fire is
attended with the recovery door READY and the UART capture running.
