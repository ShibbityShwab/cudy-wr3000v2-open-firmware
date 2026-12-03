# A21 — the ETE engine start/arm question: vendor sequence, our-driver diff, host-start verdict, staged falsification test

**Lane:** wifi-emission-control (Phase 8, host-only decode; no device, no SSH, no repo edits
outside this file). **Decoder:** decoder7. **Date:** 2026-12-03 (host clock; Asia/Bangkok).
**Answers the REPORT §291 next target** ("find the engine start/arm the vendor performs and that
our arm path misses").

---

## 0. Verdict (read this first)

**The vendor host driver contains no ETE "start" write for the D2H direction, and there is no
host-writable bit that starts the device->host copy engine.** The vendor's ETE bring-up is exactly:
intr-block RMW -> channel programs -> glue channel-resource RMW; the per-channel **enable
`block+0x00` is written by the device firmware itself**, not the host (`pcie_ete_chn_enable` @
0x147DC has **zero call sites** in `plat.ko`), and the only host doorbell in the design is the
**H2D/SR** one (`pcie_msg_send(chip,3)`); the D2H side is device-initiated (firmware channel enable +
device-local ring program + mailbox notify; the copy itself is a hardware act).

**The engine is not idle/unstarted in our boot.** Our round-211 `ete_dump` shows all seven channel
enables = 1, all `+0x48` = 1, ctrl = 0, ETE block id `0x10a`, intr mask `0x3f201818` — identical
to the stock live values — and SR0's group-A producer/consumer has advanced to `0x15` (the engine
has consumed 21 of our H2D nodes). What is true is narrower: **the DR channels' A-side producer is
never fed in our boot** (A PRD/CNS = 0 on all four DR channels) while the direct reader keeps seeing
the firmware's device-staged nodes — i.e. the firmware's D2H deposits bypass the engine's DR input.
No host write can start copies of work that was never published to the engine.

**Consequence:** the EV-367 sentence "the ETE DMA engine ... must be programmed/started" should be
reclassified: the engine is up; its D2H input is not fed by this boot's firmware deposit path.
What our arm actually misses vs the vendor is **one init-only glue register RMW** (CA 0x400392E8
`&= 0xFFFFFC20`, never performed by our driver) and the **automatic completion-status ack**
(status CA 0x40039510 -> clear CA 0x4003950C; our `ete_intr_ack` reads the clear register and so
always logs 0). Neither is a start trigger. Both are staged below as a **falsification experiment**
(default-off): if either moves `rd_status` past 64 the verdict is wrong and must be corrected; if
not (expected), the 64-node stall belongs to the firmware deposit path, not the host ETE arm.

### 0.1 Artifact correction (needed before reading the evidence)

The task named `FIRMWARE.bin` (sha256 `7fc87e20…`) with "CA = file offset + 0x40000" for the
`pcie_ete_*` functions. Those functions are **not** in the firmware image: they are host-side
`.text` functions of the vendor platform module
`/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_plat.ko`
(sha256 `27c697918bc00f37afd490a812edff49cd2df9f8ac1d791ce2ca79c87adbba27`, 371,708 B, not
stripped; `nm -S` gives `pcie_ete_intr_init 0x7528 0x158`, `pcie_ete_init 0x7820 0x2b4`, ...).
Their addresses are all **below 0x40000**, while `FIRMWARE.bin` maps only CA `0x40000..0x122C98`
(928,920 B, CA = file + 0x40000) — the host function CAs cannot even be addressed in the firmware
image. This is why the host half below is re-derived from `plat.ko`; the firmware image is used for
its actual half (channel enable + device-local ring programming + D2H mailbox notify) with the
`CA = file + 0x40000` convention, as the task requires. Both artifacts are pinned and were
disassembled with the pinned toolchain (commands in §6).

---

## 1. The vendor host ETE bring-up, re-derived (order, writes, gates)

Disassembly base: `plat.ko`, `.text` VMA = 0, so the numbers below are both the `objdump`
addresses and the symbol offsets. Probe call chain (0x704 `pcie_main_init`):

```
0x830: bl get_pcie_res             ; 0x838 str r0,[r5,#0x70]
0x868: bl pci_dev_res_init
0x8c0: cmp [r5,#0x6c],#1 ; ble 0x8e0            ; device count > 1 ?
0x8c8: ldr r3,[r8,#0x10] ; cbz r3,0x8e0          ; res->enable_remap hook present ?
0x8dc: bl oal_pcie_enable_remap.part.0          ; -> res+0x10 = shuangta_pcie_enable_remap
0x8e0: mov r1,r5 ; mov r0,#0
0x8e8: bl pcie_ete_init                         ; (0, chip_ctx)
0x944: bl pcie_comm_init                        ; thread init + msg init
```

`pcie_comm_init` @0x171CC: `pcie_thread_init` then tail-call `pcie_msg_init` @0xB6E4.

### 1.1 Write table (every device write in the host ETE path)

| # | order | function (CA) | target CA | offset | width | value written | gate / readback |
|---|-------|---------------|-----------|--------|-------|---------------|-----------------|
| 1 | probe, before ete_init, **only if the multi-instance probe counter > 1** | `pcie_main_init` (0x704) -> `oal_pcie_enable_remap.part.0` (0x6A94) -> `shuangta_pcie_enable_remap` (0x1AE3C) | **0x4003A200** | ETE block +0x200 | 32 | `0x00000001` | address resolved by `oal_pcie_devca_to_hostva(0x4003A200)`; no post-read in vendor code. Live vendor + ours = 1 |
| 2 | ete_init entry | `pcie_ete_intr_init` (0x7528) | **0x40039508** | intr block +0x00 (block base read as 0x40039508) | 32 | `old & 0xFFE0F8F8` | map via `oal_pcie_inbound_ca_to_va`; if VA==NULL -> `-EIO` (0x7590..0x75A4). **This clears bits 0-2 (SR done), 8-10 (SR err), 16-20 (DR done) = unmasks the ETE completion/error conditions**; everything else kept. Live pre 0x3F3F1F1F -> post **0x3F201818** |
| 3 | `rings_init` -> `init_src_ring`/`init_dst_ring` + per-channel `sr_init`/`dr_init` | `pcie_ete_sr_reg_init` (0x14A48) per SR0-2 | SR block CA 0x4003A400/450/4A0 + `0x10` | group A base | 32 | `pcie_hostca_to_devva(node-array DMA)` | write order A.5; readback not checked by vendor |
| 4 | same | `pcie_ete_sr_reg_init` | SR +0x14 | group A depth | 32 | bfi `[9:0] = depth-1 (0x1F)`, upper bits preserved | cfg[4]=0x20 |
| 5 | same | `pcie_ete_sr_reg_init` | SR +0x18 | group A producer | 32 | `[inst+0xC]` packed index = 0 at init | — |
| 6 | same | `pcie_ete_sr_reg_init` | SR +0x08 | ctrl | 32 | bfi `[2:0] = cfg[5]`; cfg table byte +5 = **0** | live vendor 0 |
| 7 | `rings_init` -> `dr_init` | `pcie_ete_dr_reg_init` (0x1483C) per DR0-3 | DR block CA 0x4003A590/5E0/630/680 + `0x30` | group B base | 32 | `pcie_hostca_to_devva(node-array DMA)` | — |
| 8 | same | `pcie_ete_dr_reg_init` | DR +0x34 | group B depth | 32 | bfi `[9:0] = depth-1 (0x1F)` | — |
| 9 | same | `pcie_ete_dr_reg_init` | DR +0x38 | group B published index | 32 | `[inst+0x1C]` packed index = **0 at init** (no buffers pre-posted at probe) | — |
| 10 | after rings | `pcie_ete_chn_res` (0x7490) | **glue block 0x40039000 + 0x2E8 = CA 0x400392E8** | glue +0x2E8 | 32 | `old & 0xFFFFFC20` (clears bits 0-4, 6-9; keeps bit 5 and bits 10-31) | loops the per-chip device array; base = `[dev+4]->[0]`, skipped when `dev[+4]->0x18 != 0`; `dsb sy`, `dsb st`, `arm_heavy_mb` around the store. Live vendor 0x000003FF -> **0x00000020** (kprobe-captured, phase21 live-binding) |
| 11 | after comm_init | `pcie_msg_init` (0xB6E4) | six mailbox CAs | — | 32 | message-handler registration; H2D mask CA 0x40039010, D2H bitmap CA 0x40039014, H2D doorbell CA 0x400392D4, D2H ack CA 0x40101438, D2H rearm CA 0x40101414, out[5] CA 0x400392F0 | handlers: id1 dev_ready, **id3 -> pcie_ete_transfer_done_handle (0x8730)**, id6/7 -> pcie_trigger_ete_sending_handle |
| 12 | probe IRQ | `do_request_irq` (0x1081C) | none | — | — | `request_threaded_irq(pci_dev->irq, oal_pcie_intx_isr, ..., dev_id)` | the number comes from PCI config space (`PCI_INTERRUPT_LINE`); IRQ enable is a host `enable_irq()` only (`wlan_power_on` -> `bal_irq_enable`) — **no device register write enables the interrupt** |
| 13 | [U] success path after comm_init | `pcie_main_init` 0x958..0x9F8 | **CA 0x40002210** (SoC/SSU control, not ETE) | +0x10 | 32 | `old & 0x3F | 0x180` via devca_to_hostva + filp_open/fsync/close sequence | purpose [U]; outside ETE; recorded so it is not lost (our stack does not do it) |

Write order inside `pcie_ete_sr_reg_init`: base (+0x10) -> depth-1 (+0x14) -> producer (+0x18) ->
ctrl (+0x08); `pcie_ete_dr_reg_init`: base (+0x30) -> depth-1 (+0x34) -> published index (+0x38).
Quotes (0x14A48 / 0x1483C):

```
14ab0: str r0,[r5,#0x10]      ; SR+0x10 = devva(node array)
14ac0: ldrb r3,[cfg,#4] ; 14ac8: sub r3,#1 ; 14acc: bfi r1,r3,#0,#0xa ; 14ad0: str r1,[r2,#0x14]
14ad8: ldr r2,[inst,#0xc] ; 14adc: str r2,[r3,#0x18]
14ae4: ldrb r1,[cfg,#5] ; 14af0: bfi r2,r1,#0,#3 ; 14af4: str r2,[r3,#8]
14888: str r0,[r6,#0x30]      ; DR+0x30 = devva(node array)
148a4: bfi r1,r3,#0,#0xa ; 148a8: str r1,[r2,#0x34]
148b4: str r2,[r3,#0x38]      ; DR+0x38 = [inst+0x1C]
```

### 1.2 The start triggers that exist — and that do not

* **SR/H2D per-transfer trigger (the only host doorbell):** `pcie_ete_sending_trigger` (0x13F90)
  fills a host SR node (`shuangta_ete_sr_dscr_fill` 0x17858: word0 = host buffer devva,
  word1 = (len<<16)|0x6D2B), walks the packed indexes (`pcie_ete_ring_ptr_plus` 0x13EF8), and on a
  phase-wrap commits the channel's two index words to the block:
  `0x14430 str r2,[r3,#0x38]` (=[inst+0x1C]) and `0x1443C str r2,[r3,#0x18]` (=[inst+0x28]);
  then `pcie_msg_send(chip,3)` (0x160F4):
  `0x161A0 str r3,[r2]` -> **CA 0x40039010 = pending mask**; `0x161A4 ldr r2,[r6,#0x34]` ->
  `0x161AC orr r3,r3,#1 ; 0x161B0 str r3,[r2]` -> **CA 0x400392D4 |= bit0**. This is the H2D path
  our `h2d_send`/`hcc_core` already implements (and it works: SR0 A consumer advanced).
* **No D2H host trigger exists.** Nothing in `plat.ko` writes a "send DR" doorbell, a ctrl bit, or
  a channel enable. The D2H initiation is device-side (firmware image, CA = file + 0x40000):
  - `pcie_msg_init` file 0x9334 = CA 0xC9334. DR loop (4 objects, stride 0x354, block ptr at
    obj+0x31C): `CA 0xC9426 str r1,[r2,#0x10]` base; `CA 0xC9438 str r1,[r2,#0x14]` depth-1;
    `CA 0xC9444 str r2,[r3,#0x18]` producer; `CA 0xC9454 str r2,[r3,#8]` ctrl; then a second walk
    `CA 0xC948A ldr r3,[r3,#0x31C]` -> `CA 0xC9490 ldr r2,[r3]` / `0xC9492 orr #1` /
    `0xC9496 str r2,[r3]` = **DR `+0x00` enable set by the firmware**.
  - SR loop (3 objects, stride 0xCC, block ptr at obj+0xB0): `CA 0xC951C str r1,[r3,#0x30]` base;
    `CA 0xC952E str r0,[r1,#0x34]` depth-1; `CA 0xC953A str r1,[r3,#0x38]` producer; enable
    `CA 0xC9562 ldr r2,[r3] / 0xC9564 orr #1 / 0xC9568 str r2,[r3]`.
  - D2H notify primitive file 0x86170 = CA 0xC6170: id bound <=10; sets the pending shadow, writes
    it to **out[1] CA 0x40039014**, then ORs bit0 into the **D2H doorbell CA 0x40101434**. Its
    flush entry file 0x86108 = CA 0xC6108 re-asserts a channel enable, spins until **out[1]==0**
    (CA 0xC6120..0xC6128), then publishes the mask; the host answers with mailbox ack
    (CA 0x40101438=1) and re-arm (CA 0x40101414=1) plus clearing out[1] — all implemented in our
    `hcc_core` (`HCC_CA_D2H_ACK`/`HCC_CA_D2H_REARM`, hcc_core.c:514/519).
* **The dead function proves the point:** `pcie_ete_chn_enable` @0x147DC is literally
  `if (p) { *(u32*)p |= 1; }` — but `nm` + a full `.text` scan find **no call site and no data
  reference** to it anywhere in `plat.ko`. The vendor host never enables a channel; the device does.

### 1.3 Completion/status path (what the missing ack is)

`oal_pcie_intx_isr` (0x854C) -> `oal_pcie_transfer_done` (0x83E4):

```
8418: ldr r5,[r3,#8]        ; ETE transfer status dword
8464: bic r5,#0xff000000 ; 8468: bic #0xe00000 ; 846C: bic #0xf800 ; 8474: bic #0xf8
      ; => status & 0x001F0707: [2:0] SR done, [10:8] SR error, [20:16] DR done
8480: ldr r3,[r0,#4] ; 8484: orr r3,r3,r5 ; 8488: str r3,[r0,#4]   ; ack = read+OR(write-1-to-clear)
8490: bl pcie_ete_h2d_isr_handle   (r1 = bits[10:8], r2 = bits[2:0])
84A0: bl pcie_ete_d2h_isr_handle   (r1 = 0, r2 = bits[20:16])
84A8: bl pcie_intr_handle          ; glue status CA 0x400392EC & 0x3D8, dispatch table [comm+0x48]
```

**[I]** (strong): `pcie_ete_intr_init` stores the mapped block of CA **0x40039508** at `ete_ctx+0xC`;
`oal_pcie_transfer_done` takes its status block pointer from the same object -> the status dword is
**CA 0x40039510** and the ack is **CA 0x4003950C** (the intr block as our `ete_dump` already reads it:
base CA 0x40039500 shows `00=0 04=0 08=3F201818 0C=0 10=00000100`). The "completion interrupt
enable" is therefore the intr_init RMW of §1.1 row 2 (clears the completion/error bits), not a
separate register and not a vector write; the vector is the endpoint INTx line, and the vendor's
live delivery was observed on the sibling endpoint (irq 209, phase21 live-binding).

---

## 2. Our-driver diff (vendor write vs current stockparity tree)

Our arm path is `service.c` `hcc_ete_intr_init` (line 118), `hcc_arm_sr` (135), `hcc_arm_dr`
(158), `hcc_arm_rings` (187), reached from the `hcc_arm` sysfs step; the direct reader is
`d2h.c`; the ring/engine helpers are `ete.c`; mailbox core is `hcc_core.c`; diagnostics
`ete_dump`/`ete_intr_ack` are in `hi5622_cfg80211.c:2653..2734`.

| vendor write | vendor CA/value | ours | delta |
|---|---|---|---|
| intr block RMW | CA 0x40039508 `&= 0xFFE0F8F8` | `service.c:125-128` same CA, same mask, checked readback | **none** |
| SR group A base/depth/prod/ctrl | CA 0x4003A410/414/418/408 (+0x50 stride) | `hcc_arm_sr` `service.c:142-148` base, bfi depth, prod 0, ctrl bfi 0 | **none** (vendor ctrl = 0; live matches) |
| DR group B base/depth/published | CA 0x4003A5C0/5C4/5C8 (+0x50) | `hcc_arm_dr` `service.c:167-184`: base, bfi depth, **pre-posts and publishes free buffers (+0x38 = 0x10 at arm; 0x410 after the in-session republish)** | value differs (vendor writes 0 at probe, posts later); **not a missing write** |
| remap enable | CA 0x4003A200=1 (multi-instance only) | `service.c:232` unconditional, same value, readback logged | **none** (REPORT §18.2 already fired this negative) |
| glue channel-resource RMW | **CA 0x400392E8 `&= 0xFFFFFC20`** | **never** (no constant / no write in the tree; `grep -rn '0x2e8\|392e8\|chn_res' stockparity/tree/*.c` finds only the `ete_dump` read of ETE block +0x2E8 = CA 0x4003A2E8, a *different* register) | **MISSING** (init-only) |
| channel enable `block+0x00` | firmware-only (CA 0xC9490 / 0xC9562) | not written by host either | **none** (live = 1 all 7 ours; =1 stock) |
| ctrl `+0x08`, `+0x28`, `+0x48` | no host writes; firmware writes ctrl; +0x48 live=1 | not written; live `ete_dump` 08=0, 48=00000001 | **none** (+0x28 not in our dump — only open item) |
| H2D doorbell after SR post | mask CA 0x40039010, CA 0x400392D4 OR bit0 | `hcc_core`/`h2d_send` implement the same mailbox contract | **none** |
| D2H mailbox ack/re-arm | CA 0x40101438=1, CA 0x40101414=1 + clear out[1] | `hcc_core.c:514/519` + drain | **none** |
| ETE completion status ack | status CA 0x40039510 & 0x001F0707 -> OR into CA 0x4003950C | automatic: **none**. The sysfs `ete_intr_ack` attr (`hi5622_cfg80211.c:2710`) reads/writes **CA 0x4003950C** (the clear register) and therefore always logged status 0 | **MISSING service** (not a start) |
| ETE/channel callbacks + INTx | `request_threaded_irq` + four callbacks | we poll/direct-read by design; no INTx handler | by design, not a start |
| post-comm_init CA 0x40002210 RMW | `old & 0x3F | 0x180` | not present | [U] outside ETE |

**Reading of the diff:** every write that gates ETE *data movement* in the vendor is already in our
arm except the glue chn_res init RMW; the completion ack is a service gap. There is no missing
start/enable/trigger/PCIe-config write, because the vendor has none.

---

## 3. Host-start verdict

**Can the host start/arm the D2H ETE engine? No.** There is no vendor-coded host action that starts
a device->host copy. The engine's D2H direction is fed by the device (firmware programs the
device-local group and the enable; the copy is hardware), and in our boot that input is absent: the
round-211 `ete_dump` shows DR A producer/consumer = 0 on all four channels while the direct reader
holds the 64 boot nodes from the firmware's device-staged rings. That matches the independent
negative from the firmware decode (phase43 §5: the image contains **no store to any DR-block
register**, only reads of `DR+0x30`; the firmware's D2H contribution is the enable + device-local
program + mailbox notify).

Evidence that the engine itself is running and reachable:
* all 7 channel enables 1 (u32 read), ctrl 0, `+0x48` 1, ETE block id 0x10A, intr mask 0x3F201818
  = the stock live values (phase42 B / phase43 §1 / phase21 live-binding) — see §6 quote;
* SR0 group-A producer == consumer == 0x15 (the engine consumed 21 of our H2D nodes);
* DR `+0x38` commit moves `+0x3C` to 0x10, exactly the hardware reaction measured on the
  firmware-less takeover (phase20 rx-loop B.1) — the DR engine arbitrates the published index;
* DR transfer-done status bits [20:16] are 0 — no DR completion ever exists to ack.

So the residual host lever set is: **W1** glue chn_res init parity (vendor-valid, never tried by
our arm) and **W2** completion-status ack (vendor-valid, currently mis-addressed). Both are init/
service writes, not a start; W1 is the only one that could plausibly change the engine's readiness
(its bits 0-4/6-9 are a glue channel-resource reset whose semantics are [U]). §4 stages them as a
one-fire falsification test; §5 ranks the read-only comparison first.

---

## 4. Staged, param-gated experiment (default OFF)

### 4.1 Parameters and gates

```
module parameter: ete_arm_parity  (uint, 0644, default 0)
  0 = current behaviour (no glue write, no status ack service)   [default: unchanged]
  1 = W1 only (glue chn_res init RMW at arm, before release)
  2 = W1 + W2 (W2 = automatic ETE status ack on the service loop)
```

Fail-closed gates (all must hold before any write; log and refuse otherwise):
1. `ctx->windows_programmed` and the existing ring-program readbacks (base/depth/prod) are OK;
2. ETE block id read(CA 0x4003A000) == **0x0000010A** (block-id word);
3. intr mask read(CA 0x40039508) == 0x3F201818 (post-RMW vendor value);
4. channel enable read(CA 0x4003A400 + 0x50*i + 0x00) == 1 for all seven channels;
5. boot-complete (handshake latched) is NOT required for W1 (vendor does it before release) and IS
   required for W2;
6. a *pre-read* of glue CA 0x400392E8 is logged; W1 is skipped (INVALID for this boot) if the value
   already equals the vendor post value 0x00000020.

### 4.2 Exact writes + expected readbacks (all 32-bit MMIO; BAR0 offset = 0x3B8000 + (CA - 0x40000000))

| ID | when | BAR0 off | CA | write | expected readback | abort if |
|---|---|---|---|---|---|---|
| **W1** | arm, after the SR/DR ring programs (vendor order is intr -> rings -> chn_res), before release, `ete_arm_parity >= 1` | `0x3F12E8` | 0x400392E8 | `v = read() & 0xFFFFFC20; write(v)` | == v; expected pre 0x000003FF -> **0x00000020** (vendor live post) | readback != v; pre read == 0x20 (INVALID/inconclusive); any read 0xFFFFFFFF |
| **W2** | service loop, at most once per 100 ms and **max 4 total**, `ete_arm_parity >= 2`, boot-complete | status `0x3F1510`, ack `0x3F150C` | 0x40039510 / 0x4003950C | `s = read(status); bits = s & 0x001F0707; if (bits) { a = read(ack); write(a | bits, ack); } ` | readback(ack) == a|bits; on next poll status bits clear (or at least unchanged mask CA 0x40039508) | mask CA 0x40039508 changes; readback mismatch; >4 writes; bits & 0x001F0000 != 0 (**that would be a DR completion — capture rd_status immediately, then stop**) |

Explicitly **not** written: channel `+0x00` enable (firmware-owned), `+0x28`, `+0x48`, DR A-side
registers (firmware-owned), CA 0x400392F0 (out[5]; never write — project rule), RC misc window
0x10161000 (never read/write), device RAM / PKTRAM, firmware image, any PCI config space byte, no
H2D message. Every write is MMIO inside the documented ETE/glue windows the vendor itself writes on
every boot; nothing persists across a power-cycle.

### 4.3 PASS / FAIL / INVALID / STOP

**PASS (any one, within 10 s of a client auth attempt in the window):**
* `rd_status` nodes advances past 64 and keeps advancing on new firmware posts; or
* `hcc_events` id3 (ETE transfer done) count becomes > 0; or
* `mgmt path rx_delivered > 0` / `ap_mlme rx queued > 0` (the auth reaches the host).
On PASS: the host-start hypothesis is **revived**; record which W moved it (W1 vs W2) and promote
the corresponding write out of the experiment parameter.

**FAIL:** W1 and W2 logged with matching readbacks, boot complete, a client auth attempt inside the
window, and after >= 10 s: `rd_status` nodes == 64 (unchanged), `hcc_events` id3 == 0,
`mgmt rx_delivered == 0`. This confirms §3 (host cannot start the D2H engine) and closes this
decode line.

**INVALID (no verdict; do not retry in-session):** pre-read of CA 0x400392E8 already 0x00000020 or
readback mismatch; existing arm readbacks MISMATCH; boot not complete when W2 fires; no client auth
attempt in the window; class-B/C boot that never starts AP; status word unstable across two reads
(differs without a write).

**STOP (capture, power-cycle; do not retry):** any ETE/glue read returns 0xFFFFFFFF (window bound/
unmapped); PCIe AER/fatal or SError in dmesg; firmware exception mask CA 0x00040008 changes; device
heartbeat/g4 id4 stops; channel enable reads back 0 after a write; panic. Recovery is the standard
power-off + recovery door; MMIO-only, no flash, no persistence, no firmware patch.

### 4.4 Fire plan

One attended fire, after a fresh cold boot, AP up, client staged: enable `ete_arm_parity=1` in one
run; only if W1 alone is clean and a follow-up run is justified, `ete_arm_parity=2`. Alternative
zero-write option first: §5.A (read-only boot) — it decides whether W1 is even worth a write (if our
glue chn_res pre-read is already 0x20, W1 is INVALID and the whole host-start question is closed
without a write).

---

## 5. Alternatives (ranked) if the host-start verdict holds

**A. Preferred: one read-only boot — finish the stock-vs-ours ETE comparison (REPORT §18.3 plan).**
The existing `ete_dump` already covers the ETE block; add (read-only, no new parameter) the **glue
block** words: CA 0x40039000 (block id, stock 0x10B), 0x400392E8 (chn_res, stock post = 0x20),
0x400392EC (glue status), plus ETE status CA 0x40039510/+0x14. Expected closing table:
ETE block id 0x10A = match; channel enable=1/ctrl=0/+0x48=1 = match; intr mask 0x3F201818 = match;
glue id 0x10B = unknown; **chn_res = expected 0x3FF if our arm never wrote it**; ETE status
0x40039510 = **0x100 in our boot vs 0x00 stock idle** (bit 8 = SR-error class, latched because no
one acks it); +0x14 = 0x100 ours vs 0x09001000 stock [U]. That single read settles W1's validity and
the status anomaly, and costs no writes.

**B. Fix the status-ack addressing and re-test only that.** Change `ete_intr_ack` (and the §4 W2
service) to read **CA 0x40039510** and OR-write **CA 0x4003950C** instead of reading/writing
+0x0C. If the latched bit 8 is a stale SR-error that the hardware is waiting on, acking it is a
one-write, readback-verified, fully reversible diagnostic. Do not expect a D2H change (no DR bits).

**C. Redirect the fire budget to the firmware deposit path (the actual 64-node wall).** With the
engine framed correctly, the stall is downstream of the firmware queue: R1-shaped (queue0 drains,
g1 id13 posts move, no host delivery). A12 has the deposit chain CA 0xC192A and the independent
counters (O1-O8); the next decode/fire budget belongs there, not to host ETE writes. The host direct
reader already consumes/republishes the device ring; it cannot make the firmware publish to an
engine input it never writes.

**D. H2D/message path (low confidence).** The vendor's D2H notify requires `out[1] == 0` (met: our
drain counts id6=39, need_dr=39) and a valid id <= 10; our boot sees only id6/id2 and never id3. If
some H2D message made the firmware switch from device-staged deposits to host-buffer deposits, the
engine could be fed; the stock H2D key census (REPORT §6) found no missing AP-start key, so this is
ranked last unless the direct-deposit decode says otherwise.

---

## 6. Evidence

### 6.1 Artifacts and pinned commands

```
KO=/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_plat.ko
   sha256 27c697918bc00f37afd490a812edff49cd2df9f8ac1d791ce2ca79c87adbba27   371,708 B, ELF not stripped
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
   sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b   928,920 B (CA = file + 0x40000)
OD=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
NM=.../arm-none-linux-gnueabihf-nm ; RE=.../arm-none-linux-gnueabihf-readelf

$NM -S --defined-only $KO | grep -E 'pcie_ete|pcie_main_init|pcie_msg_send'
  -> 00007068 ... pcie_ete_init_src_ring / 0000727c dst_ring / 00007490 chn_res / 00007528 intr_init
     00007680 rings_init / 00007820 init / 000146dc.. sr/dr reg_init / 000147dc chn_enable
     0001483c dr_reg_init / 00014908 dr_init / 00014a48 sr_reg_init / 00014b98 sr_init
     00013f90 sending_trigger / 00015c1c d2h_isr / 00015a84 h2d_isr / 000160f4 msg_send / 0000704 main_init
$OD -dr --start-address=0x7820 --stop-address=0x7AD4 $KO          # pcie_ete_init: intr_init -> rings_init -> chn_res only
$OD -dr --start-address=0x7528 --stop-address=0x7680 $KO          # intr RMW CA 0x40039508
$OD -dr --start-address=0x7490 --stop-address=0x7528 $KO          # glue +0x2e8 RMW
$OD -dr --start-address=0x14A48 --stop-address=0x14B98 $KO        # SR program registers
$OD -dr --start-address=0x1483C --stop-address=0x14908 $KO        # DR program registers
$OD -dr --start-address=0x13F90 --stop-address=0x14568 $KO        # the only host trigger (SR/H2D)
$OD -dr --start-address=0x160F4 --stop-address=0x1629C $KO        # mailbox / doorbell
$OD -dr --start-address=0x83E4  --stop-address=0x854C  $KO        # transfer-done status/ack
$OD -dr --start-address=0x147DC --stop-address=0x1483C $KO        # chn_enable (no caller)
$OD -dr --start-address=0x704   --stop-address=0xA2C   $KO        # probe order
# firmware half (CA = file+0x40000):
$OD -D -b binary -m arm --disassembler-options=force-thumb \
    --adjust-vma=0x40000 --start-address=0xC9334 --stop-address=0xC94B0 $FW
$OD -D -b binary -m arm --disassembler-options=force-thumb --start-address=0x9370 --stop-address=0x94B0 $FW
$OD -D -b binary -m arm --disassembler-options=force-thumb --start-address=0x86080 --stop-address=0x86200 $FW
```

### 6.2 Key quotes

* No start write in `pcie_ete_init` (0x78B8..0x78E8):
  ```
  78b8: bl 7528 <pcie_ete_intr_init>
  78d4: bl 7680 <pcie_ete_rings_init>
  78e8: bl 7490 <pcie_ete_chn_res>
  78ec: mov r0,r6 ; 78f0: add sp,#8 ; 78f4: pop {r4,r5,r6,r7,r8,pc}   ; return - no other write
  ```
* `chn_res` real target (0x74FC..0x7520): `ldr r8,[r3,#0x2e8]` ; `and r8,r8,#0xfffffc20`
  (movw 0xfc20/movt 0xffff) ; `dsb sy` ; `dsb st` ; `bl arm_heavy_mb` ; `str r8,[r2,#0x2e8]`.
* `pcie_ete_chn_enable` (0x147DC): `ldr r3,[r4] ; orr r3,r3,#1 ; str r3,[r4]` — and
  `grep -c '<pcie_ete_chn_enable>' plat.dis` = 1 (the definition only); no `bl`/literal anywhere.
* Doorbell (0x160F4): `0x161A0 str r3,[r2]` (CA 0x40039010 mask), `0x161AC orr r3,r3,#1 ;
  0x161B0 str r3,[r2]` (CA 0x400392D4).
* Transfer-done (0x83E4): `8418 ldr r5,[r3,#8]` ; mask `0x001F0707` (BIC
  0xff000000/0xe00000/0xf800/0xf8) ; `8488 str r3,[r0,#4]` (ack) ; dispatch h2d/d2h.
* Firmware channel enable (CA 0xC9490): `ldr r2,[r3] ; orr r2,r2,#1 ; str r2,[r3]`; (CA 0xC9562)
  same for SR.
* Our round-211 `ete_dump` (box-out.log lines 40-55, wave
  `build/linux-kbuild/waves/round211-intrack-fire/box-out.log`):
  ```
  g+0x000 = 0x0000010a   g+0x200 = 0x00000001   g+0x2e8 = 0x00000000
  ch0 (0x400): 00=00000001 08=00000000 10=833c7000 14=0000001f 18=00000015 1c=00000015 30=01060750 34=0000001f 38=00000015 3c=00000015 48=00000001
  ch1 (0x450): 00=00000001 08=00000000 10=8342d000 14=0000001f 18=00000000 1c=00000000 ... 48=00000001
  ch2 (0x4a0): 00=00000001 08=00000000 10=8345d000 14=0000001f 18=00000000 1c=00000000 ... 48=00000001
  ch3 (0x590): 00=00000001 08=00000000 10=01060440 14=0000001f 18=00000000 1c=00000000 30=8347f000 34=0000001f 38=00000010 3c=00000010 48=00000001
  ch4..ch6 same shape (A base 01060330/01060220/01060110; pub 0x410/0x410/0x10; fill 0x10)
  intr block (CA 0x40039500): 00=00000000 04=00000000 08=3f201818 0c=00000000 10=00000100
  ```
  (This is the engine-up evidence: enable/ctrl/+0x48 and the intr mask match the stock live table;
  SR0 A PRD=CNS=0x15; DR A PRD/CNS=0; DR B fill fixed at 0x10 = the documented hardware reaction to
  the +0x38 commit, phase20 rx-loop B.1.)
* Stock reference values: ETE block id 0x10A, glue id 0x10B, chn_res post 0x20, intr
  0x40039508=0x3F201818, +0x0C=0, +0x10=0, per-channel enable 1 / +0x28=0xFFFF / +0x48=1,
  SR A base = host DRAM, DR B base = host DRAM (phase42 `ete-registers-reconciled.md` B,
  phase43 `device-dr-side.md` §1, phase21 `live-binding.md` A.1/A.3).

### 6.3 Prior-art citations (read; not repeated)

* `opensource/docs/incoming/wifi-emission-control/REPORT.md` §15.2 (EV-367: +0x1C ignored),
  §16-18 (rounds 197-200: arm matches, remap negative, SR ctrl decode, decode targets),
  §19-20 (rounds 201-202: ete_dump first readout; "deposits bypass the engine"), §291 (this target).
* `opensource/docs/phase17/ete-init.md` A.2-A.6 (vendor init, doors, node format);
  `opensource/docs/phase20/rx-loop.md` A.6-A.8 (DR consume protocol, +0x3c reaction, stock live);
  `opensource/docs/phase21/live-binding.md` A.1/A.3 (the two binding writes captured live:
  intr 0x3F3F1F1F -> 0x3F201818, chn_res 0x000003FF -> 0x00000020, in that order);
  `opensource/docs/phase42/ete-registers-reconciled.md` B (stock register truth);
  `opensource/docs/phase43/device-dr-side.md` §1-§6 (firmware-side writes and the "no firmware store
  to any DR block" exhaustive negative).
* `next/trackA/A12-post-snapshot-lost-path.md` §4.4 (firmware deposit chain CA 0xC192A /
  notify CA 0xC6170 / counters) — the actual 64-node wall.
* Driver: `service.c` 118-294, `d2h.c` 477-535, `hcc_core.c` 384-519, `hi5622_contract.h` 198-250,
  `hi5622_cfg80211.c` 2653-2734.
* Evidence ledger: EV-367 (+0x1C engine-authored), EV-369 (mailbox drain running; engine hypothesis),
  EV-468 (latest row; this document suggests EV-469).

---

## 7. EVIDENCE-INDEX row suggestion (next free id at decode time: EV-469)

| ID | phase | claim | tag | refs | regen |
|---|---|---|---|---|---|
| **EV-469 | 8.1 | A21 — THE ETE ENGINE HAS NO HOST START: the vendor host driver never starts the D2H copy engine; the engine is up and SR-live in our boot, and the DR input is never fed (2026-12-03, host-only decode of the pinned `plat.ko` + `FIRMWARE.bin`).** Re-derived the complete vendor host ETE sequence: `pcie_ete_init` = `intr_init` (map CA 0x40039508, `*p &= 0xFFE0F8F8` = clear the SR/DR completion+error bits = the only completion enable) -> `rings_init` (SR group A base/depth/producer/ctrl blocks CA 0x4003A400/450/4A0, ctrl=0; DR group B base/depth/published blocks CA 0x4003A590/5E0/630/680, published=0) -> `chn_res` (glue CA 0x400392E8 `&= 0xFFFFFC20`, live 0x3FF->0x20) -> `pcie_comm_init`. `pcie_ete_chn_enable` (0x147DC, `block+0x00 |= 1`) has ZERO call sites; the channel enable is written by the device firmware (FIRMWARE.bin CA 0xC9490/0xC9562). The only host doorbell is the SR/H2D one (`pcie_ete_sending_trigger` -> `pcie_msg_send(chip,3)`: CA 0x40039010 mask + CA 0x400392D4 bit0); D2H is device-initiated (mailbox out[1] CA 0x40039014 + doorbell CA 0x40101434; host acks 0x40101438 / rearms 0x40101414). Our-arm diff: the complete vendor data-path arm is present (intr RMW, SR group A, DR group B, remap); the ONLY missing vendor write is the init-only glue chn_res RMW (CA 0x400392E8, never done; our `ete_dump` "g+0x2e8" is the different ETE-block CA 0x4003A2E8), and the only missing service is the completion ack (status CA 0x40039510 & 0x001F0707 -> OR into clear CA 0x4003950C; the existing `ete_intr_ack` reads/writes the clear register, so it always logged 0). Engine-up evidence: round-211 `ete_dump` has all enable=1/ctrl=0/+0x48=1, ETE id 0x10A, intr 0x3F201818 = stock, SR0 A PRD=CNS=0x15 (21 H2D nodes consumed), DR A PRD/CNS=0 (the firmware's direct deposits bypass the ETE DR input), DR B fill fixed 0x10 = the hardware reaction to the +0x38 commit. **Verdict: no host write can start the D2H engine; EV-367's "the engine must be programmed/started" is reclassified to "the D2H input is not fed by this boot's firmware deposit path".** Staged falsification (default-off `ete_arm_parity`): W1 glue chn_res RMW 0x3FF->0x20, W2 status ack (<=4), PASS = rd_status > 64 / hcc id3>0 / mgmt rx_delivered>0; FAIL = no change with readbacks OK; prefer the read-only glue+status comparison boot first (adds glue id expected 0x10B, chn_res expected 0x3FF-on-ours vs 0x20-stock, ETE status 0x100-ours vs 0x00-stock idle) | [V] code / [I] start-verdict / [U] chn_res semantics | `next/trackA/A21-ete-engine-start.md` (this file); lane REPORT §291 | `$OD -dr --start-address=0x7820 --stop-address=0x7AD4 /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_plat.ko`; `$NM -S --defined-only .../hi5622v100_plat.ko | grep pcie_ete`; `grep -c '<pcie_ete_chn_enable>' plat.dis` = 1; `$OD -D -b binary -m arm -M force-thumb --start-address=0x948A --stop-address=0x949A $FW` (firmware enable write); live box `cat /sys/bus/pci/devices/0000:00:00.0/ete_dump` (round-211 values quoted in §6.2) |

---

## 8. Honest uncertainties

| tag | claim | status / what would move it |
|---|---|---|
| [V] | The vendor host ETE init sequence and the absence of a start write (intr RMW, ring programs, chn_res, remap; `pcie_ete_chn_enable` unused; only SR doorbell) | proven by quoted instructions + nm + full `.text` scan of `plat.ko` (sha256 in §6.1) |
| [V] | The two vendor "binding writes" and their live values/order (intr 0x3F201818, chn_res 0x20) | kprobe capture, phase21 live-binding A.1; matches the older stock dumps |
| [V] | Firmware writes the channel enables and the device-local groups; D2H notify = out[1]/0x40101434 with out[1]==0 spin; no firmware store to any DR block | quoted firmware instructions at CA 0xC9334..0xC9568 / 0xC6108 / 0xC6170; phase43 §5 exhaustive negative |
| [V] | Our boot live ETE state = stock except DR A-side producer 0, fixed DR B fill 0x10, and ETE status word 0x100 | round-211 `ete_dump` quote; stock table phase42 B |
| [I] | The completion status/ack CAs (status 0x40039510, ack 0x4003950C) and that the intr RMW is the completion enable | instruction trace + block layout; would be proven by the W2 ack with readback (staged) |
| [I] | The engine's D2H input is the DR A producer, which the firmware's direct-deposit path never writes; therefore no host start exists | follows from the two [V] rows; the §4 test is the falsification |
| [I] | chn_res is an init reset unrelated to data movement (no evidence it is a start) | semantics of its cleared bits 0-4/6-9 are [U]; W1 tests readiness only |
| [U] | What the firmware/hardware checks to begin a DR copy; why our boot stops at 64 nodes (queue credit vs deposit gate vs ring occlusion) | the real 64-node wall — A12 §4.4 and A14; NOT answerable from the host ETE code |
| [U] | Meaning of the latched ETE status bit 8 (0x100) in our boot and of CA 0x40039514 (ours 0x100 vs stock 0x09001000) | read-only glue/status boot + the corrected ack test |
| [U] | The post-comm_init CA 0x40002210 RMW (0x958..0x9F8) | outside ETE; follow-up decode if PCIe-level differences ever matter |
| [U] | Whether our glue chn_res pre-read is 0x3FF or already 0x20 | the read-only comparison boot (§5.A) decides W1's validity |
| [U] | The +0x28 channel word live value on our boot (our `ete_dump` does not read it; stock = 0xFFFF) | add it to the read-only dump in §5.A |

---

*Host-only decode; no device, no SSH, no writes outside this report; no firmware/driver changes
committed. Reproduction commands are in §6.1 and the EVIDENCE-INDEX draft.*
