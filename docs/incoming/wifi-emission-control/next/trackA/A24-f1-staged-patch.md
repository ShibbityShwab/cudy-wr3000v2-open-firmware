# A24 - the F1 firmware patch, STAGED (NOT AUTHORIZED, NOT DEPLOYED)

**Status:** staged offline artifact only. It exists so that, if the owner authorizes a diagnostic
firmware fire, the patch is ready and pre-verified. Nothing was deployed, flashed, or run.

## What F1 is (A22 section 6)

The firmware D2H deposit task stops because its progress (record+0x10) is never commanded (A22). F1
bypasses the deposit gates so the already-working host direct reader receives the queued host-bound
messages (including the client auth) regardless of the engine's release state. Four Thumb
instruction edits in the D2H task (CA = firmware CPU address; file offset = CA - 0x40000):

| # | CA | file | edit | meaning |
| --- | --- | --- | --- | --- |
| 1 | 0x0C66D0 | 0x0866D0 | 44d1 -> 44e0 | `bne.n 0xC675C` -> `b.n 0xC675C`: always enter the emit loop |
| 2 | 0x0C66B4 | 0x0866B4 | 28bf -> 00bf | `it cs` -> nop: do not clamp the loop count to the window |
| 3 | 0x0C66B6 | 0x0866B6 | 1f46 -> 00bf | `movcs r7,r3` -> nop (pair of #2) |
| 4 | 0x0C676E | 0x08676E | b0d1 -> 00bf | `bne.n 0xC66D2` -> nop: do not stop on a still-busy slot |

The loop still stops on a null message list and after r7 iterations (the message count from
0xC6718), so it is bounded; the ring wraps and the host stays current.

## Staged artifact (built locally, gitignored)

`tools/f1-stage.py` (tracked) builds `build/fw-staged/FIRMWARE.F1.bin` from the pinned PD4 image:

* base `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`
  sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` (size 928,920);
* output sha256 `bee5928844f3ac06e55229419a78fad16a5a92e480ebb392ee0c8ea9ad031105` (size 928,920);
* byte-level verification: exactly **6 changed bytes** at the four sites above
  (0x866b4, 0x866b6, 0x866b7, 0x866d1, 0x8676e, 0x8676f), nothing else;
* base-identity check and per-site original-byte check are fail-closed (the tool refuses on any
  mismatch); a manifest is written next to the output.

## Deploy (ONLY if the owner explicitly authorizes a diagnostic fire)

1. `tools/rscp.sh build/fw-staged/FIRMWARE.F1.bin root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.F1.bin`
2. run the normal attended fire wrapper with `FW_ARG=FIRMWARE.F1.bin` (the rung passes the firmware
   name to the boot script); recovery door armed, human at the bench, fresh cold boot.
3. Revert: reboot / rerun the normal line - the wrapper deploys the requested firmware each fire and
   PD4 remains the base; the staged file is inert on the host otherwise.

## PASS / FAIL / INVALID and risk

* **PASS:** on the auth window, `rd_status` nodes advance beyond 64, a new g1/id13 node appears,
  `mgmt path rx_delivered` > 0, and the client's auth is answered (association may still hit other
  walls). This answers "is deposit -> host delivery the only remaining gap?" in one boot.
* **FAIL:** no change (the deposit path has another gate or the ring ownership still blocks).
* **INVALID:** no client TX/box-side evidence.
* **Risk (must be stated in the fire plan):** the firmware would overwrite not-yet-read device-ring
  slots; the direct reader polls at tens of ms and a client auth burst is ~11 messages against ring
  depth 32, so an overrun is unlikely but possible - watch the reader's `overruns` counter and check
  frame delivery immediately; abort on page/AER anomalies; recovery = power-cycle.

## Why this exists

It is the ONLY route to actual auth delivery identified by A22/A21/A20; it is staged here so the
decision is a yes/no, not another build. **It is NOT authorized. Do not deploy without the owner's
explicit go-ahead.**
