# FIRE-RECIPE - wifi-5g-tbtt: one attended READ-ONLY pass (the Lead fires)

**Lane:** `wifi-5g-tbtt`. **Host-only decode** ([REPORT.md](REPORT.md)); this
recipe is the bench pass that turns the decode's last row into a measurement.
**No write, no patch, no image.** Nothing in this recipe changes device state.

Prerequisite discipline (AGENTS.md): `tools/bench-link.sh` PASS, recovery door
READY (`tools/recovery-card.sh`), UART capture read-only and routed to an
absolute path, one fresh boot per sample set, no typing into the tty.

## What the pass decides

The per-link control block decode ([REPORT.md](REPORT.md) §2) leaves exactly
one open question: on the staged 5 GHz AP boot, does the band-1 SMAC block get
the same host-visible state as the working band-0 block (band index, staged
beacon descriptor, interval stamp), or is the band-1 path already broken before
the SMAC? The pack answers it with four reads, and - if they are healthy - it
is the last confirmation of the documented 5G hardware ceiling.

## Configuration

* Deploy the current approved image / module combination used by the last 5G
  AP attempt in `STATUS.md` (`fw_path` and module params unchanged). This lane
  ships no artifact.
* Bring up the host transport, the 2.4 GHz reference AP (if the boot under
  test also runs one) and the 5 GHz AP with the same line every earlier 5G
  attempt used, so the comparison band exists in the same boot.
* Have the host scan running (or run one scan after AP-ENABLED and one after a
  beacon interval) to record whether `cudy-ap-test-he` / the 5 GHz SSID is on
  air. That is the only datum that closes the ceiling.

## Read sequence (one fresh boot)

1. Before the 5G AP start: read the whole pack
   ([PROBE-PACK.json](PROBE-PACK.json)) - `bar0read4`/`bar0read1` only.
2. After `AP-ENABLED` for both bands: read the pack again.
3. One beacon interval later: read the pack a third time and run the host
   scan.

The three samples are needed because `+0x48` is written at VAP start and
`+0x116` is re-stamped by the beacon build each interval; a single post-boot
sample cannot tell "not staged" from "staged but not yet stamped".

## The four decisive reads

| field | phys | width | healthy value |
| --- | ---: | --- | --- |
| band-1 per-link index byte (`P4`) | `0x4082DA19` | u8 | `0x01` |
| band-1 per-link `+0x6C6` beacon state (`P12`, low byte of the u32 at `+0x6C4`) | `0x4082E0DE` | u8 | `0x01` |
| entry1 `+0x48` beacon descriptor device pointer (`T5`) | `0x401D65E0` | u32 | non-zero |
| entry1 `+0x116` interval stamp (`T6c`) | `0x401D66AE` | u8 | `0x64` (100 TU) |

Compare against the same four on band 0 (`P3` `0x4082CBF1`, `P11+2`
`0x4082D2B6`, `T2` `0x401D64C8`, `T3c` `0x401D6596`). The working band is the
control.

`P4` is the only field whose corruption can redirect the whole beacon build:
it selects entry 0/1 of the SMAC block (see REPORT §2.2/§3). `T5 == 0` means
the 0x0065 VAP start never published a band-1 beacon descriptor; `T6c != 0x64`
means the per-band beacon build never ran. Neither is a MAC-register issue.

## Stop rules

* any read fault / page anomaly -> stop, power-cycle, record; do not retry in
  the same boot;
* do **not** write the table, the per-link objects, or any register from this
  pack (a write would be a new mechanism and needs its own approval-gated
  lane);
* never read the RC misc window `0x10160000..0x1016FFFF`;
* if the boot shows no golden-page state, the sample is not a datum.

## Decision (copy of REPORT §4)

| P4 | P12 low byte | T5 | T6c | verdict -> next |
| --- | --- | --- | --- | --- |
| != 1 | any | any | any | the 5G context is not on band1's per-link: re-check the 0x0065 VAP-start band binding (`../wifi-fw-beacon-tx` C1) |
| 1 | != 1 | any | any | the beacon state was never staged on band1: the VAP start, not the MAC |
| 1 | 1 | 0 | any | the VAP start did not publish `entry+0x48`: firmware path at CA `0x46714` |
| 1 | 1 | != 0 | != 0x64 | the interval stamp never ran on band1: per-band cadence gate (`../wifi-beacon-driver-id` D1/D2) |
| 1 | 1 | != 0 | 0x64 | **the 5G ceiling is confirmed**: all host-visible state is healthy and symmetric; the fetch is SMAC-internal -> record the ceiling, next evidence is the per-band MAC block double-sample (`H1`/`H2` + the `0x40110xxx`/`0x40114xxx` blocks) |

## The datum to record in every case

`P3`, `P4`, `T5`, `T6c`, the matching band-0 controls, the host scan result,
and the boot's golden-page/mask state - plus one line saying which row of the
decision table the boot landed on. That is the whole deliverable of the pass.

## Safety

Read-only register loads only. The addresses in this pack are host-readable
windows that earlier committed fires or the stock golden trace already read
(the DTCM window `0x401D0000` was read and written by the GP3/GP4 fires; the
FW-RAM window by every beacon fire; the device-IO controls by the macair
pack). No write path is used, so the pass cannot change the boot.
