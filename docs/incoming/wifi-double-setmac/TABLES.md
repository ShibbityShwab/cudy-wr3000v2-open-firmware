# TABLES - wifi-double-setmac: pins, the one knob, the two writes, the evidence lines and the readback addresses

**Lane:** `wifi-double-setmac`, 2026-11-30. **HOST-ONLY.** All host phys
addresses: RAM = `0x40000000 + 0x6B8000 + CA`, device IO = `CA + 0x3B8000`
(the committed geometry of the sibling lanes).

## T1 - pins

| item | pin |
| --- | --- |
| **module (fire this)** | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` **423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`**, **80 params** |
| module (symbols) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.unstripped.ko` 1,617,136 B sha256 `2e157a892e49190bf6e5a138e875a85eeee6fe74ee92036013fb2a6504eb112f` |
| D1 baseline (rollback module / build gate) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.baseline.ko` (re-derived from the copied D1 tree, = the D1 artifact) 418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`, 79 params |
| base build tree | `/home/shibbityshwab/admitpatch/build/tree-vapwait` (the D1 module's tree; the five pinned source shas are in `tools/build-doublemac.sh`) |
| delta patch | [patches/0001-set-mac-twice.patch](patches/0001-set-mac-twice.patch) sha256 `e33067ba74c0bb62b5b8ca6b6bb419f0ca83123decf643daa024f544ffcedf39`, additions only, 3 files |
| firmware under test | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (928,920 B; **no firmware patch**) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` |
| build/KAT tools | [tools/build-doublemac.sh](tools/build-doublemac.sh), [tools/kat-doublemac.py](tools/kat-doublemac.py) |
| evidence | [evidence/build-repro.txt](evidence/build-repro.txt), [evidence/kat.txt](evidence/kat.txt), [evidence/01-set-mac-twice-build.log](evidence/01-set-mac-twice-build.log) |

## T2 - the one new parameter (default-inert)

| param | default | accepted | effect when set |
| --- | ---: | --- | --- |
| `set_mac_twice` | **0** | 0 / 1 (`>1` refused before any frame; `1` requires `vap_set_mac=1`) | after the first key-0x0000 frame and its chain-A completion: host-write `u8[mctx+0x3E9] = 2` (FW-RAM RMW, read back), post the **same** frame again (label `vap_set_mac_2`), bounded-wait for the admission record + print it, print the second worker's readback, then **restore the byte to 0** |

With the default 0 the module behaves exactly as the D1 module: one set_mac
frame, no new device access, no new dmesg line. Never combine
`set_mac_twice=1` with `vap_add_body6=2` (the driver refuses: the pre-post
`gate3e9` would not be 0).

## T3 - the two device state changes (both RAM-only, both read back)

| # | object | host phys (historical mctx `0x00119758`) | write | expected readback | when |
| ---: | --- | ---: | --- | --- | --- |
| W1 | mode **word** `u32[mctx+0x3E8]` (byte 1 = `u8[mctx+0x3E9]`) | `0x407D1B40` (byte `0x407D1B41`) | RMW: keep the other 3 bytes, byte 1 = **2** | `gate3e9 = 2` | after the first set_mac frame + its chain-A words are observed, before the second frame |
| W2 | the same word | `0x407D1B40` (byte `0x407D1B41`) | RMW: byte 1 = **0** | `gate3e9 = 0` | after the second worker's record is observed, before the later plan steps |

The runtime address is **computed by the driver** from its live mctx
(`module_table[slot0] + (u16)module_table_base`, accepted only inside the
firmware-RAM window) - the formula is
`0x40000000 + 0x6B8000 + mctx + 0x3E8`. If the fire's mctx differs from the
historical CA, use the driver's printed values (see T4, line 5); the box-side
probe is `bar0read1 $((0x406B8000 + CTX + 0x3E9))`.

The bench-side writes before the AP start (not the driver): slot zero
`bar0write4 0x407D0AEC 0` and the role RMW `0x4082CBF0` byte 1 = 1 (the
published per-link `0x40816408` must read `0x00174BF0` first).

## T4 - the dmesg contract (in order, with `set_mac_twice=1`)

| # | line (stable prefix) | the datum |
| ---: | --- | --- |
| 1 | `cfg80211: start_ap beacon_static=1 plan (14 steps):` | includes `vap_add vap_set_mac ...` (the step is still one plan entry) |
| 2 | `frame post 'vap_add': ...` / `cfg80211: vap_add post: ...` | `ctx=0x...` (the live mctx), `vap=`, `perlink=`, `bandobject=` |
| 3 | `frame post 'vap_set_mac': ...` + `cfg80211: vap_set_mac: posted g0 id1 key 0x0000 body 02:00:68:69:35:01` | the first frame (chain-A branch) |
| 4 | `cfg80211: vap_set_mac post: ... gate3e9=0 ... (match)` | the first frame's readback: the mode byte is still 0 |
| 5 | `cfg80211: set_mac_twice: first set_mac chain-A OBSERVED ... (band0 +0xEC=0x00000200 +0xF0=0x68693501 ... mctx=0x... gate3e9=0)` | **the beacon-side identity path ran** (CA `0xBD038` encoding of the posted MAC) |
| 6 | `cfg80211: set_mac_twice: mode byte write u8[mctx+0x3e9]=2 (u32 word ... -> readback ... gate3e9=2; the byte ... host phys 0x... )` | **the write + readback** (the poke) |
| 7 | `frame post 'vap_set_mac_2': ...` + `cfg80211: set_mac_twice: posted g0 id1 key 0x0000 a SECOND time ... gate3e9=2 ...` | the second frame (record branch) |
| 8 | `cfg80211: admission set_mac_twice-post2: bitmap=0x... rows_nonzero=1 first_slot=0 row=.../.../...` | **the admission record** (role write = 1 shows as `+4..5 = 0x000B`, MAC at `+6..11`) |
| 9 | `cfg80211: set_mac_twice post2: ... gate3e9=2 ...` | the second worker's readback (identity + the smac words) |
| 10 | `cfg80211: set_mac_twice: create-mode byte restored to gate3e9=0 ... record=PRESENT` | the restore (every later plan step sees the body6=0 mode) |
| 11 | the rest of the plan (`vap_set_mode`, `vap_state_syn`, ..., `AP-ENABLED`) | unchanged F1-closed contract |

Line 8 is the driver's **snapshot right after the second post**; the box-side
R5/R6 reads after `AP-ENABLED` are the final datum (an early snapshot can catch
the row mid-fill - both exist for exactly that reason). Line 5's `bandN` is the
AP band (0 for the 2.4 GHz R1 fire).

A `chain-A NOT OBSERVED` (line 5), a missing record (line 8:
`rows_nonzero=0`), a non-2 write readback (line 6) or a refused second post is
a recorded datum, not a retried one - never re-post in the same boot.

## T5 - the bench readback addresses (box-side, read-only; no writes except T3's bench block)

| # | object | host phys | width | expected |
| ---: | --- | ---: | ---: | --- |
| R1 | slot zero (W-PD12C) | `0x407D0AEC` | u32 | `0x00000000` |
| R2 | role byte (per-link `+1`) | `0x4082CBF0` (byte 1) | u32 | byte1 = `1` (after the pre-AP RMW) |
| R3 | published per-link pointer | `0x40816408` | u32 | `0x00174BF0` (unchanged by the role write) |
| R4 | mode byte `u8[mctx+0x3E9]` (historical) | `0x407D1B41` | u8 | **0** after the plan (the restore); the "2" datum is the dmesg line 6 |
| R5 | admission table row 0 | `0x4023F260` / `+4` / `+8` | u32 x3 | row with `+4..5 = 0x000B` (word1 `0x0200000B`), MAC `00 02 01 35 69 68` (word2 `0x68693501`) |
| R6 | admission allocator bitmap | `0x40865A40` | u32 | bit 0 set for row slot 0 (e.g. `0x00000001`) |
| R7 | band0 chain-A `+0xEC` | `0x403FA0EC` | u32 | `0x00000200` |
| R8 | band0 chain-A `+0xF0` (the key word) | `0x403FA0F0` | u32 | **`0x68693501`** |
| R9 | band0 chain-A `+0xF4` | `0x403FA0F4` | u32 | secondary; has read 0 on earlier boots even when `+0xEC` was written |
| R10 | band1 chain-A | `0x4041A0EC` / `0x4041A0F0` | u32 | as the firmware writes them |
| R11 | beacon (host observer) | - | - | `cudy-ap-test-he`, BSSID `02:00:68:69:35:01` |

R7/R8 come from the dmesg line 5 **before** the later `0x0073` step can
re-apply the chain-A from `perlink+0xF4..F9`; the box-side R7/R8 read after
AP-ENABLED is the secondary datum. R5/R6 come from dmesg line 8 and/or the
box-side reads; R4's "2" comes from dmesg line 6 (the byte is restored by the
time the AP is enabled).

## T6 - the fail-closed gates of the delta

| gate | behaviour |
| --- | --- |
| `set_mac_twice > 1` | refused before any frame (`-EINVAL`), AP start aborted |
| `set_mac_twice = 1` without `vap_set_mac = 1` | refused before any frame (there is no first frame to double) |
| pre-post `u8[mctx+0x3E9] != 0` | refused before any write (the boot is not in the body6=0 configuration; never combine with `vap_add_body6=2`) |
| mctx / VAP object unresolved | refused before any write (`-EFAULT`) |
| write readback not 2 | refused, no second frame (`-EIO`) |
| second frame refused by the frame path | AP start aborted; best-effort restore of the mode byte |
| chain-A completion not observed in 200 ms | **logged**, the step continues (evidence-grade) |
| record not observed in 200 ms | **logged** (`record=ABSENT`), the mode is restored, the step continues |
| restore readback not 0 | logged warning; the record stays applied, the later steps may see gate3e9=2 (recorded before judging the beacon) |
