# TABLES - wifi-setmac-order: the post-bind key-0x0000 set_mac (the firmware's own admission writer)

**Lane:** `wifi-setmac-order`, host-only build lane, 2026-11-28 (repo ledger clock).
Every address below is a decoded/committed fact of a sibling lane; the artifact and the
KAT are this lane's. Grades: **[V]** asserted by the lane's KAT from the shipped sources,
**[V\*]** committed bench/lane datum, **[I]** inference, **[U]** needs a device read.

Regenerate everything with:

```
TREE=/home/shibbityshwab/setmacorder/build/tree-setmacorder \
BASE=/home/shibbityshwab/twocycle/build/tree-twocycle \
WORK=/home/shibbityshwab/setmacorder \
    opensource/docs/incoming/wifi-setmac-order/tools/run-kat.sh
TREE=... WORK=... opensource/docs/incoming/wifi-setmac-order/tools/pin.sh
```

---

## T1. Artifact pins (the fire artifact)

| item | value |
| --- | --- |
| **module** | `/home/shibbityshwab/setmacorder/artifacts/hi5622_wifi.setmacorder.ko` |
| **sha256** | `6f57531ee43d1f3fd7e4ea2914f541574b341b6bc0c3eb396bc89b973830d966` |
| size | 447,728 B |
| params | **85** (the fired 84-param wifi-two-cycle module + `set_mac_post_bind`) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` |
| depends / name | `cfg80211` / `hi5622_wifi` |
| `.text` | `073fe090518b0c2f20cdc1dd908f9c8ebc506529a3caad0242aab08b8069f81e` |
| unstripped (not for deploy) | `e50c82d745745eb9784511d7181da74eb21297b83b971e9f973bee23d51c1f28` 1,663,088 B |
| strip convention | `arm-openwrt-linux-muslgnueabi-strip --strip-unneeded`, then `objcopy -R .comment -R .note.gnu.build-id -R .note.GNU-stack` |
| prior fired module | `hi5622_wifi.twocycle.ko` `320cba6c7dd556edd198cf9ede88e630c4619993210ee7938c7863180d4110ac` 437,432 B 84 params, `.text` `9184ea60ad0b2e3a048611c9728d69cca49e19d770a8d98b79ca36fec02259e3` |
| firmware | **unchanged** - the PD4/PD13R research image, 928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| source delta vs the unmodified two-cycle tree | exactly 7 files: `hi5622_scan.c`, `hi5622_scan_logic.{c,h}`, `hi5622_vap_set_mac.{c,h}`, `vapstart_frames.{c,h}`; `Kbuild` unchanged (no new object) |
| reproduction | [patches/0001-wifi-setmac-order.patch](patches/0001-wifi-setmac-order.patch) applies CLEAN to a fresh copy of the two-cycle tree and rebuilds the **byte-identical** slim sha ([evidence/08-reproduce.txt](evidence/08-reproduce.txt)) |
| build | clean OpenWrt 6.18.60 (KDIR `.../linux-6.18.60`), **0 warnings / 0 errors, 58 CC** ([evidence/01-clean-build.log](evidence/01-clean-build.log)) |

Pins and the parameter delta: [evidence/07-pins.txt](evidence/07-pins.txt) (**pin: ALL GATES
PASS**). Host KAT: [evidence/03-kat.txt](evidence/03-kat.txt) (**44/44**) and the shell gates
[evidence/04-run-kat.txt](evidence/04-run-kat.txt) (**23/23**).

---

## T2. The new parameter contract [V]

| parameter | values | meaning |
| --- | --- | --- |
| `set_mac_post_bind` | `0` (default) | the wifi-two-cycle artifact exactly: one key-0x0000 frame, no device write, no dmesg line; the plan is byte-identical over all 4096 knob combinations |
| | `1` | re-post the key-0x0000 set_mac **after** the `bind_cycle` step with the temporary create-mode byte `u8[mctx+0x3E9]=2`, so the firmware's own CA `0xF4744` unicast-admission writer runs with `u32[mctx+0x4B0]!=0`; the mode byte is restored to 0 before the 0x0065 |
| | `>1` | refused before any frame |

`set_mac_post_bind=1` is fail-closed at `start_ap` (before any frame) unless **all** of:
`vap_set_mac=1`, `beacon_static=1`, `vap_two_cycle=1`, `vap_add_body6=0`, `set_mac_twice=0`
([hi5622_scan.c] fail-closed gate; KAT claim 1). Rationale: the step needs the posted frame
(`vap_set_mac`), the vendor AP ladder (`beacon_static`), the bind cycle that opens the gate
(`vap_two_cycle`); `vap_add_body6=2` would make the mode 2 persistent (the proven beacon
suppressor, lane `wifi-fw-admit` D1) and `set_mac_twice=1` is the early host double-post this
rung replaces (one record writer per boot).

---

## T3. The plan with the rung armed [V]

The fire line's knob row (`enabled vap_start vap_g0 desc dfs band_start vap_set_mac
set_mode state_syn chan_tx_cali plan_chan_first orderfix` = `111111111100`, filtered by
`vap_two_cycle=1 set_mac_post_bind=1`):

```
vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan chan_tx_cali
ap_ssid ap_cfg bcn_interval bind_cycle vap_set_mac_bind vap_start_g0 band_start ap_vap_start
```

* the early `vap_set_mac` (plan step 2) stays: it is the vendor's post-create identity
  message and carries the chain-A branch (`u8[mctx+0x3E9]=0`) that the H1 fire proved
  beacon-compatible;
* `bind_cycle` (step 12) completes the key-0x0064 conditional bind (or is a logged no-op);
* `vap_set_mac_bind` (step 13) is the new post-bind record post, immediately before the
  0x0065;
* with `set_mac_post_bind=0` the plan is **byte-identical** to the wifi-two-cycle plan over
  all 4096 knob combinations ([evidence/06-plan-equivalence.txt](evidence/06-plan-equivalence.txt));
* exhaustive 2^14 ordering invariant: the new step exists for exactly the
  `enabled && vap_two_cycle=1 && vap_set_mac=1 && set_mac_post_bind=1` combinations, exactly
  once, directly after `bind_cycle`, and `vap_start_g0` immediately follows it (KAT claim 2).

---

## T4. The gate values (what the firmware writer tests) [V\*]

The key-0x0000 set_mac worker **CA `0x840B4`** branches at `0x840E4` (`cmp #2`) on
`u8[mctx+0x3E9]` (the create-mode byte, written by the key-0x0064 create continuation CA
`0x44C6C` from create-body byte 6). On the `==2` branch it builds the 12-byte record
`{MAC[0..5], u16[mctx+0x522], 1, band, 0…}` at CA `0x8415C` and calls
**CA `0xF4744(bandobject, record)` only if `u32[mctx+0x4B0] != 0`** - otherwise firmware log
`0x25E` and no record. Source of every value: lane `wifi-class-route` REPORT §3.1 [V].

| gate word | CA | host phys (canonical 2.4 ctx `0x00119758`) | required at the post-bind post |
| --- | --- | ---: | --- |
| `u8[mctx+0x3E9]` mode | `0x119B41` | `0x407D1B41` | **2** (opened by the driver for the post only, restored to 0 after) |
| `u32[mctx+0x4B0]` per-link | `0x119C08` | `0x407D1C08` | **non-zero** (= `u32[bandobj+0x1A00]`, the published per-link) - the rung's reason |
| `u32[mctx+0x4B8]` band object | `0x119C10` | `0x407D1C10` | **= `bandobj`** (band 0 `0x0015CA08`, band 1 `0x0015E570`) |
| `u32[mctx+0x190]` VAP object | `0x1198E8` | `0x407D18E8` | non-zero (the worker dereferences it) |
| `u16[mctx+0x522]` role | `0x119C7A` | `0x407D1C7A` | 0 (its only writer is dead code - `wifi-class-route` §3.2; the class-route P19 readback) |
| `u32[bandobj+0x1A00]` publish | band0 `0x15E408` / band1 `0x15FF70` | band0 **`0x40816408`** / band1 `0x40817F70` | non-zero and equal to the per-link |

---

## T5. The admission table the firmware writer fills [V\*]

`wifi-class-route` REPORT §3.1 (`CA 0xF4744-0xF48A4`, release `CA 0xB2B80-0xB2BBE`):

| structure | CA | host phys | content |
| --- | --- | ---: | --- |
| admission pool (16 × 12 B) | `0x01067260` | **`0x4023F260`** | `+0` next bucket link, `+4..5` flags: bit0 VALID, bits1..2 band, bit3=1, bits4..15 role; `+6..7` MAC group-reverse u16; `+8..11` MAC group-reverse u32 |
| hash bucket heads (512 × 4 B) | `0x01066A60` | `0x4023EA60` | hash = `(mac[0]+…+mac[5]) & 0x1FF`; the new entry is linked as the bucket's last node |
| slot bitmap | `0x001ADA40` | `0x40865A40` | one bit per pool slot; the allocator's apply marker |

For the bench AP MAC **`02:00:68:69:35:01`** (hash `0x109`), band 0:

| readback | host phys | expected |
| --- | ---: | --- |
| row `+0` next link | **`0x4023F260`** | `0x00000000` (a fresh table's only entry is the last node) |
| row `+4` flags+MAC-lo dword | **`0x4023F264`** | **`0x02000009`** (`flags 0x0009`, `lo 0x0200`) |
| row `+8` MAC-hi dword | **`0x4023F268`** | **`0x68693501`** |
| bucket `[0x109]` head | **`0x4023EE84`** | **`0x4023F260`** (points at the row) |
| bitmap | `0x40865A40` | non-zero |

The row dwords are the same MAC pair the set_mac chain-A encoder writes (`+0xEC =
0x00000200`, `+0xF0 = 0x68693501`); the H1 fire measured the same row value
`0x02000009` under lane `wifi-vendor-order`.

---

## T6. The frame (unchanged) [V\*]

36 B: `12-B HCC header | 8-B inherited preamble | key u16 0x0000 | len u16 0x0008 |
body(6-byte VAP MAC + 00 00) | 4 × FF tail`; `hdr[3]` = the module selector (field B = 0 in
the fire line), `hdr[4..5] = 0x0024`, `hdr[6..7] = 0x0001`, `hdr[10..11] = 0x5a5a`. Built by
the same `hi5622_vap_set_mac_build()` as the fired `vap_set_mac` step; this lane adds no wire
bytes.

---

## T7. Failure/refusal surface of the new step (fail closed) [V]

| condition | behaviour |
| --- | --- |
| `set_mac_post_bind > 1` or the dependency set is wrong | `start_ap` REFUSED before any frame, `-EINVAL`, logged |
| module ctx does not resolve (`mctx == 0`) | step REFUSED before the frame, AP start aborts before the 0x0065, `-ENODEV` |
| VAP object `u32[mctx+0x190] == 0` | REFUSED, `-EFAULT` (the worker would fault) |
| `u32[mctx+0x4B0] == 0` or `u32[mctx+0x4B8] != bandobj` or `b4b0 != published` | REFUSED, `-EIO` (the CA 0xF4744 gate is not open; the driver never fabricates the state) |
| mode byte not in {0, 2} | REFUSED, `-EIO` |
| mode-window write readback != 2 | REFUSED, best-effort restore, `-EIO` |
| frame build/post fails | best-effort mode restore, AP start aborts |
| record not applied within 200 ms | **not** an abort: evidence-grade negative datum, mode restored, the 0x0065 proceeds |
| mode restore readback != 0 | **abort before the 0x0065** (a persistent mode 2 is the beacon suppressor), `-EIO` |
| pre-existing VAP base / host-side restart (no create this call) | step SKIPPED (logged); no re-post, no record |
