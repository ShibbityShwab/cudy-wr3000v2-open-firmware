# TABLES — the SMAC per-link response gate and the boot/ bring-up reference points

**Lane:** `wifi-boot-path`, 2026-11-28. **HOST-ONLY**: static decode of the pinned local
artifacts (`FIRMWARE.bin`, the two vendor host modules, our `stockparity` tree). No router
contact, no device write, no build, no UART, no git. No vendor bytes are reproduced here —
only addresses, offsets, mnemonics and derived values (lane convention).

Grades: **[V]** re-derived in this lane from the pinned artifact by the committed tool
([`tools/kat_bootpath.py`](tools/kat_bootpath.py)); **[V\*]** a committed lane / bench datum
(quoted, not re-assumed); **[I]** inference; **[U]** needs a device read.

Firmware address convention: **CA = file offset + 0x40000** (TOOLING.md). SMAC-DTCM local =
CA − 0x400000; host phys (BAR0 region 1) = BAR0 base + `0x1C0000 + (CA − 0x400000)`.

---

## T1 — the four SMAC per-link entry fields the response path needs

| field | CA (entry 0) | host phys | meaning | readers / writers |
| --- | ---: | ---: | --- | --- |
| `+0x40` u32 | `0x004164C0` | `0x401D64C0` | staged TX-descriptor **device address** | **written by the CPU0 TX submission** at CA `0x9810A` (`str.w r0,[r8]`, `r8 = *(per-link+0x6C8) = &+0x40`); read by the SMAC response builder (SMAC ITCM `0x4E86`) **[V]** |
| `+0x44` u32 | `0x004164C4` | `0x401D64C4` | second staged descriptor (the non-ft8 response branch) | pointer published at boot (CA `0xD3C1A`); read by the SMAC at ITCM `0x4ACE` **[V]** |
| `+0x48` u32 | `0x004164C8` | `0x401D64C8` | beacon-descriptor device pointer (`0x0201D1A8` on the bench boot) | staged by the CPU0 beacon path, consumed by the SMAC beacon builders **[V\***] |
| `+0x114` u8 | `0x00416594` | `0x401D6594` | SMAC busy (the SMAC sets 1 when it starts a response TX; the CPU0 bails if 1) | SMAC writes 1 (ITCM `+0x4E82`), SMAC clears 0 (ITCM `+0x3FC4` path, local `0x12230` array); CPU0 **reads** it at CA `0x5307E` **[V]** |
| `+0x115` u8 | `0x00416595` | `0x401D6595` | CPU0 **staging** gate: the SMAC response builder only runs while 0 | boot sets 1 (`0xD3BF2`); CPU0 frame-submit sets 1 (`0x5308A`) and clears 0 (`0x531B0`) **[V]** |
| `+0x116` u8 | `0x00416596` | `0x401D6596` | TBTT interval stamp (beacon path) | CPU0 beacon build; consumed by the SMAC class-0 builder **[V\***] |

Entry 1 base is CA `0x00416598` / phys `0x401D6598` (stride `0x118`); entry 1's fields are the
same offsets (+0x40 = `0x401D65D8`, +0x48 = `0x401D65E0`, +0x114 = `0x401D66AC`,
+0x115 = `0x401D66AD`, +0x116 = `0x401D66AE`).

**The gate:** the SMAC response builder (`FUN_00004DA0`, SMAC ITCM `+0x4DA0`) for a
MAC-status frame type 8 polls `u8[entry+0x115]` up to 5000 times and aborts while it is 1,
then requires `u32[entry+0x40] != 0`. A boot that leaves `+0x115 = 1` and `+0x40 = 0` cannot
answer any unicast frame (no ACK, no auth response) even if the MAC hardware admitted it **[V]**.

## T2 — settlement: who writes `+0x115` (the earlier lane's open question)

The `wifi-smac-rev` census searched for **direct** `+0x115` stores and found only "set 1"
writers, concluding "no writer of 0 exists". The byte is written **indirectly through the
per-link object**; the clear was missed. The complete writer set:

| site | what | instruction | value | source |
| --- | --- | --- | ---: | --- |
| CPU0 CA `0xD3BF2` | SMAC per-link boot init | `strh.w r3,[r2,#0x114]`, r3 = `0x0100` | +0x114=0, +0x115=1 | CPU0 image **[V]** |
| CPU0 CA `0x5308A` | frame-submit staging start | `strb.w r8,[fp]` through `*(per-link+0x6D8)` | 1 | CPU0 image **[V]** |
| CPU0 CA `0x531B0` | frame-submit success end | `strb.w r0,[fp]` through `*(per-link+0x6D8)`, r0 = 0 | **0** | CPU0 image **[V]** |
| SMAC ITCM `+0x4E82` | SMAC response TX start | store 1 into `entry+0x114` (busy) | (does not touch +0x115) | SMAC image **[V]** |

`fp` is loaded at CPU0 CA `0x52FB4`-function entry as `*(u8**)(per-link + 0x6D8)`, and the slot
`+0x6D8` was published by the boot init at CA `0xD3C0A`. The check at CA `0x5307E`
(`ldrb r3,[r3]` through `*(per-link+0x6D4)` = `&+0x114`, `cmp r3,#1`, bail) is the CPU0 respect
of the SMAC-busy byte. **No host-module writer exists** (T5).

**Consequence:** `+0x115` is a **runtime handshake**, not a boot constant. Any CPU0 frame
submission that completes leaves it 0 (the boot's 1 is the initial "not yet staged" state).
In the stock working AP the first host-originated management TX (a probe response during the
client's scan) performs exactly that submission.

## T3 — the CPU0 frame-submit path (where the handshake lives)

Function CA `0x52FB4` (Thumb), index 0 of the 8-entry Thumb-pointer table at CA `0x5D5C0`:

```
CA 0x5307E  ldrb r3,[r3] ; cmp r3,#1 ; beq return   ; *(per-link+0x6D4) == 1 -> SMAC busy
CA 0x53084  mov.w r8,#1
CA 0x5308A  strb.w r8,[fp]                          ; *(per-link+0x6D8) -> entry+0x115 = 1
            memset(*(per-link+0x6D0), 0x1E); build 0x1E-byte descriptor header + SA/DA
            (FUN_00052DF8 with the 0x01C8 descriptor-type word); rate lookup (FUN_000509AC);
            submit (FUN_00050668)
CA 0x531A2  ldr r3,[r4,#0x1a] ; str r3,[sl,#0xdc]   ; publish the submit result
CA 0x531AA  movs r3,#0x1E ; strh r3,[r7,#0x6DC]     ; per-link submit counter = 0x1E
CA 0x531B0  strb.w r0,[fp]                          ; entry+0x115 = 0  (staging complete)
```

The descriptor-device-address slot is staged separately by function CA `0x97CA8`
(1,660 B, called from CA `0x4547E` and CA `0x98586`):

```
CA 0x980DE  ldr.w r8,[r6,#0x6C8]        ; &entry+0x40 (published at boot CA 0xD3BFA)
CA 0x980E2  add.w r0,r7,#0x20
CA 0x980E6  bl CA 0xEE394                  ; buffer CA -> device address
CA 0x9810A  str.w r0,[r8]               ; entry+0x40 = descriptor device address
```

## T4 — the per-link (band) object pointer map (CPU0 side, CA `0x174BF0` band0)

Published by the SMAC per-link boot init (CA `0xD3B40..0xD3C20`); band 0 base `0x174BF0`,
band 1 base `0x175A18` (stride `0xE28`). The init code's `r4` is base+`0x40`, hence the
`r4+0x6xx` stores below map to the listed per-link offsets.

| per-link offset | value | written at (CA) |
| ---: | --- | ---: |
| `+0x6BC` | `&entry+0x48` (beacon descriptor) | `0xD3BDC` |
| `+0x6C6` | 0 (valid flag byte) | `0xD3BE0` |
| `+0x6C8` | `&entry+0x40` (TX descriptor) | `0xD3BFA` |
| `+0x6D4` | `&entry+0x114` (SMAC busy) | `0xD3C06` |
| `+0x6D8` | `&entry+0x115` (staging gate) | `0xD3C0A` |
| `+0x6E0` | `&entry+0x44` (second descriptor) | `0xD3C1A` |

The boot init obtains the entry base as `0x416480 + 0x118*band` (literal pool at CA `0xD3C5C` =
`0x00416480`), i.e. the SMAC-DTCM CA view — CPU0 owns the SMAC DTCM.

## T5 — negative census: the vendor HOST modules never write the SMAC DTCM

Word scan of the two vendor modules for any 4-byte value in the SMAC-DTCM CA windows
(`0x00410000..0x00418000`, `0x00400000..0x00401000`) and the host-phys window
(`0x401C0000..0x401D8000`):

| module | hits in those windows | verdict |
| --- | --- | --- |
| `hi5622v100_plat.ko` | 8 words: only the endpoint-iATU region-1 table `{0x00400000, 0, 0x00417FFF, 0}` (file `0x349A0`/`0x349B0`) plus code constants | no SMAC-DTCM pointer **[V]** |
| `hi5622v100_wifi.ko` | 343 words, all code/data constants (no `0x004164xx`/`0x004165xx`, no `0x401D64xx`/`0x401D65xx`) | no SMAC-DTCM pointer **[V]** |
| exact `0x00416480`, `0x00416595`, `0x004164C0`, `0x401D6480`, `0x401D6595` | **absent in both** | the vendor host driver does not write the entries **[V]** |

So the "vendor driver's boot write into the SMAC DTCM" hypothesis is **closed negative**: the
per-link entries are CPU0-firmware-owned (T1/T2/T3). The host's only roles are the firmware
load (custom-info seeds) and the H2D frames.

## T6 — boot/bring-up checkpoints used by the comparison (vendor vs ours)

| # | checkpoint | vendor 5.10 stock | our 6.18 clean-room | grade |
| ---: | --- | --- | --- | --- |
| B1 | chip reset/power | `hi_pcie.ko` RC-probe pulse on SoC GPIO0 20/21/28 (assert low 5 ms, release high, 50 ms) before LTSSM | devicetree GPIO hog: pins static high, no pulse; RC enumerates | **[V\*]** |
| B2 | endpoint iATU | 6 inbound viewports through the endpoint BAR2, verified | 6 viewports, same order + read-back (`transport.c` regions 0..5) | **[V\*]** |
| B3 | ETE host init | intr-mask RMW `0x40039508 &= 0xFFE0F8F8`, then per-SR/DR depth/ctrl RMW | same RMW in `service.c` (`HI5622_ETE_INTR_KEEP`) | **[V\*]** |
| B4 | firmware upload | image → CA `0x01240000` (region 5; BAR0 `0x6f8000`), then verify | same upload+verify in `transport.c` | **[V\*]** |
| B5 | custom-info seeds | platform block CA `0x1B2800` (0x60 B, 24 words) + Wi-Fi custom block CA `0x1B2860` (0x9A8 B), host-populated before release | same two blocks; platform block verified word-for-word vs a stock capture | **[V\*]** |
| B6 | release / gate | CPU release CA `0x40000108` = `0x5A5A`; boot handshake `0x4000010C` served (ROM `0xCEED`, post-latch `0xCECE`) | release `0x5A5A`; `0xCECE` only as a guarded post-latch kick; boot completes (ready seen) | **[V\*]** |
| B7 | device IRQ | `oal_pcie_probe_irq_init` / `do_request_irq` / `oal_enable_pcie_irq` (vendor enables a PCI IRQ) | no IRQ in our driver: SR commits and D2H are polled | **[V]** (our tree) |
| B8 | H2D boot ladder | hmach/wal init posts the boot config family (stock H2D capture, 1,129 records) | replayed as the 17-step stock_parity plan (bandwidth byte 2, FSM 3→1, etc.) | **[V\*]** |
| B9 | AP start / beacon | 0x0065 VAP start + beacon template; beacons generated by the CPU0/SMAC beacon path | same ladder; AP up, beacon on air | **[V\*]** |
| B10 | **first host frame TX** | hostapd answers the client's probe request: mgmt TX via the raw HCC **g0/id6** control message → CPU0 TX submission → **`+0x40` staged, `+0x115` cleared** | **never happens before the client's auth**: `.mgmt_tx` fail-closed (`mgmt_tx=0`), the in-driver AP MLME forwards probe requests to cfg80211 and drops probe responses; no host frame is transmitted | **[V]** / **[V\*]** |

B10 is the decisive difference; B1..B9 are the boot/ bring-up deltas the mission asked to
enumerate, and none of them touches the response gate directly.

## T7 — bench anchors inherited from the earlier lanes (quoted, not re-derived)

| datum | value | source |
| --- | --- | --- |
| F1 probe on our stock_parity boot | entry0 `+0x40` = `0x00000000`, `+0x115` = `0x01`, `+0x48` = `0x0201D1A8`; band0 MAC timing word `0x404248C4` = 0 | ledger 2026-11-28 22:45 **[V\*]** |
| SMAC-DTCM window writable at runtime | **NO** — the F2 fire wrote `0x401D66AC`/`0x401D1CF8` and faulted the SMAC (golden 0, mask `0x3db50010`) | ledger 2026-11-28 22:00 **[V\*]** |
| our AP MLME probe policy | probe requests forwarded to cfg80211; probe/assoc responses dropped (vendor-parity switch) | `hi5622_ap_mlme.c` **[V]** |
| `.mgmt_tx` default | `mgmt_tx=0` → `-EOPNOTSUPP`; `=1` = the corrected raw HCC g0/id6 carrier | `hi5622_mgmt.c` **[V]** |
| the g0/id6 carrier puts frames on air | 4× probe responses transmitted, zero faults (probe-scale PASS) | `../wifi-mgmt-carrier/REPORT.md` **[V\*]** |
| mgmt-subtype RX filter | device key `0x02EA` ORs a u16 subtype bitmap into VAP `+0x188`; the host-list enqueue tests it; our driver only posts it with `mgmt_filter=1` (default 0) | `../wifi-mgmt-carrier/` **[V\*]** |
