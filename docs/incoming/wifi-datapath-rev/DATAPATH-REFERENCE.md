# DATAPATH-REFERENCE - Hi5622V100 TX / RX / security / power, complete reversal

**Lane:** `wifi-datapath-rev` (HOST-ONLY; no router contact, no bench action).
**Date:** 2026-11-28 (repo clock). **Status:** reference document + probe packs + a
layout-KAT tool. Every layout claim carries a grade and a named artifact; nothing
vendor-derived is copied into this tree (addresses, offsets, widths, constants and
original prose only).

Pins (read in place, never committed):

| artifact | identity | use |
| --- | --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`; **CA = file offset + 0x40000**, Thumb-2 | all firmware CAs below |
| vendor host module | `/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko` 2.4.15, 3,581,748 B, **unstripped** (md5 `1745ef77e728c411cef1921af3dc8731`) | descriptor/layout semantics with symbols |
| Ghidra dump | `/tmp/ghfw/dump.c` (36 s headless dump of the pinned image) | decompiled firmware CAs |
| rizin | `/usr/bin/rizin`, Thumb mode (`-e asm.bits=16 -m 0x40000`) | functions Ghidra merged/omitted (table workers) |

Address conventions (unchanged from the campaign):

* firmware CPU CA = file offset + 0x40000; **firmware RAM runtime CA `R` → host BAR0 = `0x6B8000 + R`**, phys = `0x40000000 + BAR0`;
* device IO CA `≥ 0x40000000` → host BAR0 = `0x3B8000 + (CA - 0x40000000)`; phys = `0x40000000 + BAR0`;
* PKTRAM/device-RAM CA `0x01000000..0x01FFFFFF`: the MAC sees it at its +0x01000000 "ACP alias" (e.g. PKTRAM CA `0x01060850` = ACP `0x02060850`), firmware addresses it directly by CA;
* **never write CA `0x400392F0`; never read the RC misc window `0x10161000`** (hard rules).

Grades: **[V]** re-derived in this lane from the named artifact; **[V\*]** committed
lane / bench fact cited; **[I]** inference from [V]; **[U]** not decodable statically
without a device read. Where this document differs from an older lane, the
correction is called out in square brackets.

---

## 0. THE ANSWER

**How a data frame moves, where the crypto sits, and what the power states are.**

1. **TX is a host-DRAM ring architecture with the queue in the ring you choose.**
   The host owns one MSDU-info ring per **station (user index) × TID**; each frame is
   one **8-byte ring entry** `{u32 buf_devva; u32 ctl}` pointing at a buffer whose
   16-byte device prefix precedes the 802.11 MPDU. The host publishes a packed
   producer index and the MAC DMA walks the ring. There is **no per-frame H2D
   message**: the only H2D traffic is the post-ready wiring —
   `0x0064` context-create, then `0x0320` "here is my 0x2524-byte TXQ table"
   and `0x00D8` MIB/A-MSDU config. Completions come back as 8-byte records in the
   MAC-written `tx_ba_info` buffer (256 entries), plus the D2H TX event. BA
   aggregation is **host-driven**: H2D `g0 0x0A` (ADDBA relay), `g0 0x0B`
   (A-MPDU start/end), `g0 0x1C` (TX BA notify) configure the firmware's per-TID BA
   context; the MAC schedules aggregated frames itself.

2. **RX has two paths.** The vendor design lets the MAC DMA frames (with a 32-byte
   hardware descriptor) into host-DRAM free rings that the *kernel driver* parses.
   Management frames additionally take the **firmware → host HCC message** path:
   a D2H `group 1 / id 13` message = `12-byte HCC header + 48-byte normalized
   RX-info + MPDU` (total = `frame_len + 60`). The 48-byte RX-info is the
   firmware's normalization of the same 32-byte MAC RX descriptor (it is built by
   overwriting the descriptor in place). This document decodes **all 48 bytes** and
   the 32-byte descriptor they come from; the previous `rx_parse` map covered
   `+0x11/+0x1F/+0x27/+0x2A` and left the rest `[U]`.

3. **The encryption is in the MAC/SMAC hardware, not in software and not in the
   host.** The firmware's key-install worker (`g0 id1` key `0x0078`) validates the
   cfg80211 key body exactly like the vendor host builder, classifies the cipher,
   then programs **device-RAM key tables** (STA keys at CA `0x01064260`, group keys
   at CA `0x01067860`, per-key cipher context at CA `0x0107A7E0`) and rings a
   **SEC/key-engine doorbell at CA `0x40101924`/`0x40101928`** (status bit 2 =
   accepted). `0x0079` selects the default key; `0x007A` removes. The host writes
   no MAC register and no key material for data frames. WPA2 and WPA3-SAE use the
   **same** CCMP data path; WPA3/PMF adds management-key classes at key indices
   4/5 (BIP), which the same worker routes into the mgmt cipher slot.

4. **Power management is three separate layers, and the deep one is dead on this
   board.** (a) *platform sleep*: host H2D mailbox id 1 → firmware PM object CA
   `0x00117C00`; firmware register handshake at CA `0x4000604C`/`0x40006050`
   (write 0x10, poll bit 4) and notify via `0x117C00+0x270/+0x284`; the device
   answers with D2H mailbox ids 4/5 and a GPIO IRQ (82/83); the host then closes
   BAL, and wakes by toggling the GPIO level and re-initialising BAL. Its arming
   vote (`g_wlan_pm_info+0x124`, written only by `plat_pm_vote`) has **no
   importer** on this board, so stock never sleeps. (b) *802.11 PS*: per-VAP STA PS
   configured through hostapd/cfg80211 → two firmware-internal config cmds
   (`0x1EE` mode, `0x0E8` params) and the SMAC per-user PS ISRs; AP mode does not
   use it. (c) *per-VAP chip power gating*: `hmac_config_pwr_on/off` around
   `wlan_pm_open/close` — firmware download + RF cal on power-up; our always-on
   transport keeps the chip on.

5. **The queue-selection rule in one line:** a TX frame's queue is
   `(user index = the station's firmware user slot, TID = 0..7)`; the ring for that
   pair is described by **cell `12*(tid + 8*user)` of the 12-byte-cell ring-descriptor
   table in PKTRAM at CA `0x01060850`** (address reported by the D2H ready message;
   MAC slot-5 `+0x10` points the MAC at it). Separately, a **0x2524-byte per-user
   TXQ config table** is synced to the firmware by H2D `g0 id1` key `0x0320` and
   stored per chip at CA `0x00167954 + chip*0x252C` (`+0x2524`).

---

## 1. Method and evidence policy

* Firmware: `dump.c` (Ghidra) for the big functions; rizin Thumb for the table
  workers Ghidra folded into a predecessor (e.g. `0x0A5824` key install) and for
  the small hardware-handshake helpers. No bespoke disassembly walker.
* Vendor host module: `arm-none-linux-gnueabihf-objdump -d` on the **unstripped**
  module gives exact symbol names and argument use for every descriptor builder
  (`hmac_tx_msdu_ring_push`, `shuangta_host_rx_get_msdu_info_dscr`,
  `hmac_tx_complete_event_handle`, …). This is the independent second witness for
  the firmware's layouts: the firmware normalization and the host parser read the
  **same** descriptor bytes with the **same** bit extracts.
* Bench facts are cited to the committed lanes that measured them (never re-run
  here; this lane touched no device).
* Honest limit: a handshake whose *meaning* is not in the code (e.g. which SEC
  status bit means "key accepted" vs "busy") is graded [V bits / I meaning].

---

## 2. TX path: host rings → firmware → MAC

### 2.1 Object model [V]

| object | where | size / stride | owner | evidence |
| --- | --- | --- | --- | --- |
| per-(user,TID) MSDU-info ring | host DRAM noncached (`oal_noncache_alloc`) | `depth × 8 B`; depth from the device object (`[dev+0x40]` after init), vendor default 64 | host produces, MAC consumes | `hmac_tx_msdu_ring_init` 0x18D7C, `shuangta_tx_msdu_ring_buf_alloc` 0x38F5C, `hmac_tx_msdu_ring_push` 0x18F18 |
| per-TID ring bookkeeping | device object `dev + tid*0x58` | fields: `+0xB1C` host ring base, `+0xB20` ring post object, `+0xAEC` frames, `+0xAF0` bytes, `+0xB2A` in-ring flag, `+0xAD4` packed producer index, `+0xB28` mirror index | host driver | `hmac_tx_msdu_dscr_init` 0x18654, ring_push |
| TXQ config table | host DRAM noncached; per chip | **0x2524 B** = 0x24-byte header + 148 × 0x40-byte per-user blocks (the size identity is exact); per-user block holds the per-TID u16 sequence/length cells + a TID-enable bitmap byte at block `+0x10` | host fills, firmware reads | `hmac_txq_table_init` 0x1B0B4 (alloc + `memset 0x2524`), `hmac_update_user_tid_txq_table` 0x1B294, `hmac_txq_table_addr_sync` 0x1AF00 |
| ring-descriptor table (12-B cells) | PKTRAM CA **0x01060850** (ACP `0x02060850`), i.e. the D2H ready id2 payload; MAC slot-5 `+0x10` points at it | cell = `table + 12*(tid + 8*user)`; `cell[0]` = ring devVA, `cell[1]` = `cell[2]` = depth | host writes cells (devca→hostva), MAC reads | `hmac_tx_msdu_info_ring_table_addr_init` 0x184F0 (`wlan_get_d2h_read_msg`, `memmap_get_dev_acp_addr`, `shuangta_set_msdu_info_ring_ptr_table_base` for both bands), `hmac_get_user_tid_tx_msdu_info_ring_table_addr` 0x183A0, `shuangta_tx_msdu_ring_buf_alloc` 0x38F5C |
| `tx_ba_info` completion buffer | device RAM, devVA in MAC slot-5 `+0x04` | **2048 B = 256 × 8-byte records**, depth in `+0x00` (0x100) | MAC writes, host reads | `shuangta_ba_info_res_alloc` 0x37D18 (`oal_noncache_alloc(2048)`), `hal_set_tx_ba_info_buf_*` 0x325D4/0x3269C |
| 20-byte per-frame DMA prefix | in the skb linear buffer, immediately before the MPDU | `{u32 host_skb; u8[16] zero}` | host | `hmac_tx_msdu_dscr_add` 0x19B40 (`pskb_expand_head(20)`, `memset(r8-20,0,20)`, `[r8-20]=skb`, `oal_dma_map_single(r8-20, len+20)`) |

The descriptor the **device** sees for a frame starts at `skb_data - 16` (the vendor
helper `shuangta_get_msdu_info_ring_addr` returns `[skb+0x118] - 16`, then adds the
host-DRAM window base `0xC0600000` and calls `pcie_if_hostca_to_devva`). [V]
`0x118` is the skb data pointer in the vendor build; the 16 bytes are host-zeroed
and are physically part of the DMA mapping, so the layout the MAC reads is:

```
buf_devva -> +0x00  u8[16]  host-zeroed prefix (reserved; D2H/device descriptor room)
             +0x10  802.11 MPDU (length = ctl[11:0])
```

**Open [U]:** whether the MAC *writes* anything into those 16 prefix bytes on TX, or
requires them at all, is not visible in either artifact (both zero them). A bench
probe cannot see the prefix after completion (host DMA-unmaps and frees the skb);
a live unit test would need to make the prefix non-zero and check the air capture.

### 2.2 The 8-byte MSDU-info ring entry [V]

Offsets relative to the ring entry. Every bit below is from `hmac_tx_msdu_ring_push`
(0x18F18) plus `hmac_tx_frame_control_dscr_set` (0x18B9C) and the per-frame info
pointer in the skb control block (`skb+0x39`).

| off | width | field | writer rule (vendor CA) |
| ---: | ---: | --- | --- |
| +0x00 | u32 | `buf_devva` | `pcie_if_hostca_to_devva(devva(hostca))`; source = `skb_data - 16 + 0xC0600000` (`0x38AD8` + `0x18FB0`) |
| +0x04 | u32 | `ctl` | bit map below |
| **ctl bits** | | | |
| 11:0 | 12 b | MPDU length | `bfi ctl, skb->len, #0, #12` (`0x18FD4`) — 12-bit bound, i.e. frames > 4095 B cannot be posted |
| 14:12 | 3 b | TX path class | `skb+0x41` (0..3); class 3 → 3; else `(class & (skb+0x3E >> 3)) ? 4 : 0` (`0x18FDC-0x1900C`, `0x191D4`) |
| 15 | 1 b | header flag | set only when the per-frame info pointer exists (`skb+0x39`) and `info[+1]` bit 2 is set: `ctl[15] = (info[+1] >> 2) & 1` (`0x191EC-0x19218`) |
| 19:16 | 4 b | header-info nibble | same condition: `ctl[19:16] = info[+22] & 0xF` (`0x191EC-0x19218`) |
| 21:20 | 2 b | VAP type class | `hmac_tx_frame_control_dscr_set`: VAP object byte `+8` == 1 → **0x10**, == 2 → **0x20**, else **0x30**; if the frame's `skb+0x0B` bit 6 is set, always **0x30** (`0x18BBC-0x18C24`). I.e. bits 21:20 carry values 1/2/3 |
| 31:22 | 10 b | not written | zero |

**Correction to `wifi-datapath` §6.2 [V]:** bits 19:16 are **not** a TID. The TID is
implicit in *which ring* the entry is written to (see 2.3); bits 19:16 carry a
per-frame header-info nibble that is only present when the header flag is set.

### 2.3 Queue selection and per-station queues [V]

* **User (station/VAP-member) index**: the vendor device object keeps a 16-bit
  `user` at `dev+0x0A`; the ring lookup takes it as the first argument
  (`hmac_get_user_tid_tx_msdu_info_ring_table_addr(dev, user, tid, &out)`), with
  `user ≤ 0x91` (145) and `tid ≤ 7` enforced by the firmware-side mirror
  (`FUN_0008D2E6`/`FUN_0008D338` gate exactly those bounds).
* **Ring-descriptor cell** = `ring_desc_table_devVA + 12*(tid + 8*user)`
  (`0x183E8-0x183FC`), where `ring_desc_table_devVA = [dev+0x92C]` is the ready-id2
  PKTRAM table address. The host converts the cell's device address to a host VA
  (`oal_pcie_devca_to_hostva`) and `shuangta_tx_msdu_ring_buf_alloc` writes it:
  `cell[0] = ring base devVA`, `cell[1] = depth`, `cell[2] = depth`
  (`0x3904C-0x39058`). Cell roles 1/2 are **[V write / U meaning]** (both initialised
  to the ring depth; they are not the producer index, which lives in the device
  object at `dev+tid*0x58+0xAD4`).
* **The 0x2524 TXQ config table is a different object**: per-user 0x40-byte blocks
  (size identity `0x24 + 148*0x40 = 0x2524`) written by
  `hmac_update_user_tid_txq_table`; it carries the per-user TID-enable bitmap and
  per-TID u16 cells, and it is the table whose device VA is sent by H2D key `0x0320`.
  Its per-user block base differs between the host writer (`0x524 + 0x40*user` for
  user ≤ 127) and the firmware bind offset (`0x564 + 0x40*user`) — **[V offsets /
  U which byte of the block the bind names]**. `hmac_tx_msdu_ring_init` does **not**
  use this table to find a ring; it uses the PKTRAM cell table above.
* **Ring init**: on the first push for a TID the vendor lazily allocates the ring
  from the cell (`hmac_tx_msdu_ring_init` → `hmac_get_user_tid_...` →
  `shuangta_tx_msdu_ring_buf_alloc`), then stores host base/devVA/depth in the
  per-TID slot.
* **Producer publication**: `shuangta_set_tx_msdu_info_ring(ring_base + idx*8,
  &entry)` (two 32-bit stores), `dmb ish`, then the packed index
  (`idx[14:0] | phase<<15`, phase toggled when `idx == depth`) is stored into
  `dev+tid*0x58+0xAD4`; `dsb ishst` + `sev` follow (`0x1904C-0x191A0`).
* **MAC side**: MAC slot-5 `+0x10` (band 0 CA `0x40040010`, band 1 CA
  `0x40060010`) = ACP address of the ring-descriptor table
  (`hal_set_msdu_info_ring_ptr_table_base`, 0x326B4: `str r0,[r1,#16]`). The
  firmware's ready message payload is that table's device address
  (`0x01060850`; `wifi-re-report` T12/payload 0x01060850). The host writes the
  12-byte cells into it (through `devca_to_hostva`) as each per-(user,TID) ring is
  lazily created, so no firmware copy step is needed for the ring bases: the
  firmware only publishes the table address and the MAC reads it. [V]
  **[U]:** the 0x2524 TXQ config table's *firmware* consumer offset
  (`0x564 + 0x40*user` in `FUN_0008D19C`) does not line up with the host writer's
  `0x524 + 0x40*user`; one 0x40 block of interpretation is missing there.

### 2.4 The firmware side of the TXQ wiring [V]

| H2D message | firmware consumer | effect |
| --- | --- | --- |
| `g0 id1` key **0x0064** (context create) | `CA 0x0449E4` | allocates the module context buffer at `ctx+0x190` (`FUN_000FE578`, `FUN_00001D56`-style), copies a 0x14-byte body; **required before 0x00D8** |
| `g0 id1` key **0x00D8** (TXQ config sync) | `CA 0x081038` | `payload[0] → [ctx+0x190+0x4C]` (2-instruction body: `ldrb r1,[r2]; ldr r3,[r0,#0x190]; strb r1,[r3,#0x4C]`) |
| `g0 id1` key **0x0320** (TXQ table address) | `CA 0x081444` | `devVA = payload[0..3]`; per-chip object base `0x00167954 + chip*0x252C` (stride 0x252C, chip = `u8[ctx+2]`); stores the TXQ-config-table devVA at **`obj+0x2524`**, logs at 0x8A9 with chip id |
| firmware user-queue bind | `FUN_0008D19C` | walks a pending-user bitmap at `[0x0008D29C+0x6F8]` (4 u32s), derives `idx = word_index*32 + set_bit`, converts the TXQ table devVA via `FUN_000BC14C`, then issues `FUN_0004986C(table_ptr, 0, per_chip_obj, 0, idx*0x40 + 0x564, 0)` — a per-user bind command carrying an offset `0x564 + 0x40*user` into the TXQ table; the gate is `user < [0x8D29C+0x6E8]` and `[0x8D29C+0x6F0] ≥ 0x80` |

The `0x564 + 0x40*user` offset (firmware) versus the host's per-user 64-byte block at
`0x524 + 0x40*user` (`hmac_update_user_tid_txq_table` 0x1B294) differ by exactly one
64-byte block; the host writes per-TID 2-byte sequence/length cells and a TID-enable
bitmap byte at block `+0x10` (`strb r3,[r6,#16]`, `strh` cells at `+0x04/0x06`), the
firmware reads from the next block window. **[V offsets / U whether the stride base
accounts for a header or a second half of the table; the 0x2524 size fits
`0x24 + 148*0x40` with a 0x24-byte header, so a base mismatch of 0x40 is plausible
but unproven].**

### 2.5 TX completion and the BA-info record [V]

* On the D2H TX-complete event (`hmac_tx_complete_event_handle`, 0x1C470):
  `count = hmac_tx_ba_info_count_get(dev)` reads the device-object ring count
  (`hal_ring_get_entry_count` on the object at `haldev+0x108`), then
  `hmac_tx_ba_info_data_get` maps the completed entries and returns their host
  pointer; `shuangta_tx_ba_info_dscr_get(fp, i, &rec)` decodes record `i` at
  `fp + i*8`.
* **8-byte BA-info record** (`shuangta_tx_ba_info_dscr_get`, 0x37CE8):

| rec off | width | field | decode |
| ---: | ---: | --- | --- |
| 0x00 | u16 | user(11:0) \| tid(15:12) | `rec[0] = u16 & 0x0FFF`; `rec[1] = (u8@1 >> 4) & 0xF` = TID; TID must be ≤ 7 (`0x1C574`) |
| 0x02 | u8 | not read by this decoder | **[U]** (device-side status/vap field) |
| 0x03 | u8 | status, bit 7 | `(u8@3 >> 7) & 1`; **1 = completion OK**, else the driver logs a warning and skips (`0x1C64C-0x1C660`) |
| 0x04 | u32 | not read | **[U]** |
| — | 8 B | stride | `lsl r1,#3` in `0x37CE8`; buffer 2048 B = 256 records |

* After decode the vendor pops the completed skb per `(vap,user,tid)`
  (`hmac_tx_msdu_ring_pop`), runs `hmac_install_rekey` (rekey hook), updates the TID
  sequence bookkeeping (`hmac_tx_skb_pop_tid`) and the TX scheduler notify. The
  per-frame *index* is not in the record: the ring is FIFO per (user,TID), so
  completion order is pop order. **[V]**
* **Correction to `wifi-datapath` §6.4 [V]:** the completion record is **8 B** and
  the `tx_ba_info` buffer is **2048 B / 256 records**; the "16-byte record" figure
  in that lane came from the separate 16-byte per-frame tx-dscr info copy helper
  (`shuangta_get_tx_msdu_dscr_info`, 0x38AE8), not from the BA record.

### 2.6 BA / aggregation hooks [V]

| wire (host → firmware) | len | payload layout | firmware consumer | meaning |
| --- | ---: | --- | --- | --- |
| `g0 id 0x0A` | 44 | `[0]=3` (action relay), `[1]=1` ADDBA-rsp / `2` DELBA, `[2..3]=uid`, `[7]=tid` (rsp), `[0x0C..0x0D]=BAW`, `[0x10..0x11]=timeout`, `[0x12]=A-MSDU`, `[0x14]=dialog`, `[0x15]=policy` | `CA 0x05FF64` (reads `node+0xC[0]==3`, subtype at `[1]`; gate `[0xC]==3`) | configure/tear down the firmware per-TID TX BA context |
| `g0 id 0x0B` | 20 | `[0]=0` start / `1` end, `[1]=tid`, `[2..3]=seq` (start), `[4..5]=user key`, `[6]=flow flag` (start) | `CA 0x05E2F4` (reads `payload[0]` 0/1; start → `0x95188`, end → second path) | A-MPDU burst window start/end |
| `g0 id 0x1C` | 32 | `[0..1]=user key`, `[2]=tid`, `[3]=value` (0 pending→active, 2 teardown) | `CA 0x05DFA0` | TX BA notify (informational; the firmware allocates an outbound message with HCC group nibble 2 and **id 0x0B**, i.e. it relays/echoes a D2H BA notification) |

All three are in the firmware group-0 receive table (CA `0x10CCFC`, 12-byte rows);
the exact wire bytes and the host-side negotiation sequence are committed in
`../wifi-ba-tx-impl/TABLES.md` T1-T5 and re-verified here at the firmware consumer
for 0x0A and 0x0B (payload type discriminator) and for 0x1C (the D2H echo). The MAC
hardware side is the `tx_ba_info` completion buffer above; its depth/address live at
slot-5 `+0x00/+0x04` (0x100 / devVA) and the host writes only those two registers
once, at init. The per-TID aggregation state itself lives in the firmware (the three
H2D BA messages) and in the SMAC; no host register exposes it.

### 2.7 MAC host-interface (slot-5) registers that the TX path depends on [V]

Base CA `0x40040000` (band 0) / `0x40060000` (band 1); host writes go through the
window `0x3B8000 + (CA-0x40000000)`. Live values from the campaign register dump
(cited in `../wifi-datapath/REPORT.md` 2.1):

| off | field | width | writer | live example |
| ---: | --- | --- | --- | --- |
| +0x00 | `tx_ba_info_buff_depth` bits 15:0 | u32 | host init (`hal_set_tx_ba_info_buf_depth`) | `0x00000100` (256) |
| +0x04 | `tx_ba_info_buf_addr` (devVA) | u32 | host init (`hal_set_tx_ba_info_buf_addr`) | `0x83FD7000` |
| +0x10 | `msdu_info_ring_ptr_table_base` (ACP) | u32 | host init from D2H ready payload | `0x02060850` |
| +0x1C | `rx_norm_buff_len[15:0] | rx_small_buff_len[31:16]` | u32 | host init | `0x00B0063C` (0x63C / 0xB0) |
| +0x20/+0x24/+0x28 | RX free/cmp ring devVAs | u32 | host init | — (see RX §3.1) |
| +0x2C/+0x30/+0x34 | RX ring sizes (256/512/4095) | u32 | host init | — |
| +0x48 | host-MAC interrupt mask | u32 | host init/ISR | `0xFFFFFCC1` |
| +0x38/+0x3C | RX free-ring producers (packed) | u32 | host | — |
| +0x40/+0x4C/+0x50/+0x54 | RX cmp rptr / wptr, free rptrs | u32 | host/device | — |

**Who programs what:** the *host driver* writes the slot-5 registers; the *firmware*
authors the pointer table in device RAM and reports its address in the ready
message. There is no H2D message per ring — the ring wiring is the three sync
messages of 2.4 plus these registers. [V]

---

## 3. RX path: MAC → firmware → host

### 3.1 The two receive flows [V]

| flow | carrier | producer | consumer | frame format |
| --- | --- | --- | --- | --- |
| **data/ring flow** | host-DRAM free rings + `rx_data_cmp_ring` | MAC DMA writes `[32-byte hw descriptor][MPDU]` into a host-posted buffer | vendor kernel driver NAPI (`hmac_rx_complete_proc_finish` → `shuangta_host_rx_get_msdu_info_dscr` → `hmac_rx_ring_entry_proc`) | vendor buffer = `[8-byte host prefix][32-byte hw descriptor][MPDU]` (0x28 descriptor + frame) |
| **firmware → host mgmt flow** | HCC D2H `group 1 / id 13` | firmware RX path (`CA 0xB9780` normalisation + `0xBA0A0..0xBA17A` delivery, `hcc_msg_tx` `0x102760`) | host mgmt decode (strip 60 → `cfg80211_rx_mgmt`) | `[12-byte HCC header][48-byte normalized info][MPDU]`, total = `frame_len + 60` |
| rings | `rx_norm_data_free_ring` 256 × 0x63C; `rx_small_data_free_ring` 512 × 0xB0; `rx_data_cmp_ring` 4095 entries | host posts free buffers; MAC writes buffers and completion records | host | slot-5 `+0x20/+0x24/+0x28`, sizes `+0x2C/+0x30/+0x34` |

The 48-byte block in the mgmt flow is **the same normalized record the vendor host
builds from the hardware descriptor** for the ring flow: the host-side constructor
`shuangta_host_rx_get_msdu_info_dscr` (0x3843C) fills a 0x30-byte structure with
exactly the same extracts, and the firmware normalisation (`FUN_000B9780`,
0xB98EA-0xB9A56) writes that 0x30 structure into the node. This equality is the
strongest single fact in the RX decode: two independent compilers, same field map.

### 3.2 The hardware RX descriptor: 32 bytes before the MPDU (W[0..0x1F]) [V]

Coordinates: the hardware descriptor is the **32 bytes immediately before the
MPDU**; `W[k]` is the byte `desc + (k - 0x20)` where the firmware's `desc` pointer
(`FUN_00040CCE` = node+0x3C) points **at the MPDU start**, so `W[k] =
info + 0x10 + k` (the info block begins 0x30 bytes before the MPDU and the raw
descriptor window occupies `info+0x10..info+0x2F`). In the vendor **host buffer** the
MPDU is at `buf + 0x28`, so `W[k] = buf[0x08 + k]`; the first 8 buffer bytes are a
host-private prefix the vendor parser never reads. The normalisation reads `desc-N`
and writes `info+(0x30-N)` for exactly this reason: `desc-N = info+0x30-N`.

| W off | buf off | width | info target | extract / meaning | evidence |
| ---: | ---: | --- | --- | --- | --- |
| 0x00 | 0x08 | u16 | +0x19 | `& 0x0FFF`; 12-bit descriptor word P0 | fw 0xB99C4; vendor 0x384A8/0x384B0 |
| 0x01 | 0x09 | u8 | +0x09 bits0-1, +0x08 bit0 | bit6→+0x09 bit0, bit7→+0x09 bit1, bit4→+0x08 bit0 | fw 0xB99CC/0xB9974; vendor 0x384E8/0x3856C |
| 0x02 | 0x0A | u8 | +0x0A | copied | fw 0xB99A4 |
| 0x03 | 0x0B | u8 | +0x08 bits7:4 | high nibble copied to +0x08; bit1 → **+0x05 bit4** (vendor only; firmware leaves +0x05 zero in the D2H record) | fw 0xB99CC; vendor 0x384F0/0x38548 |
| 0x04 | 0x0C | u16 | +0x0E bits2-4, +0x1D | low 3 bits << 2 into +0x0E; `u16 >> 4` 12-bit into +0x1D | fw 0xB9936/0xB9958; vendor 0x38518/0x3851C |
| 0x06 | 0x0E | u16 | +0x1F | `& 0x0FFF` | fw 0xB9968 |
| 0x07 | 0x0F | u8 | +0x0E bit5 | bit7 | fw 0xB9936 |
| 0x08 | 0x10 | u32 | (+0x21) | 32-bit chain/pointer word; vendor copies it into info+0x21 (D2H leaves zero) | vendor 0x385EC |
| 0x0A | 0x12 | — | — | inside the W[0x08] u32; not read separately | — |
| 0x0C | 0x14 | u16 | +0x25 | copied (vendor; D2H zero) | vendor 0x385C8 |
| 0x0D | 0x15 | — | — | **not read by either** | — |
| 0x0E | 0x16 | u16 | **+0x15** | **802.11 Frame Control word** (LE) — drives header-length classification and route | fw 0xB98FE/0xB9A04; vendor 0x3854C |
| 0x0F | 0x17 | — | — | not read | — |
| 0x10 | 0x18 | u16 | +0x13 | `& 0x0FFF`; **user index** (host `hdpp_user_get_valid(band, info+0x13)`) | fw 0xB98FE; vendor 0x385C8/0x10288 |
| 0x12 | 0x1A | u8 | +0x04 | copied; **RX window family** (G6 gate values, see 3.5) | fw 0xB99AC; vendor 0x385D8 |
| 0x13 | 0x1B | u8 | +0x0B, +0x0F | low nibble → +0x0B (TID); high nibble → +0x0F | fw 0xB99EC/0xB9936; vendor 0x38530-0x38540 |
| 0x14 | 0x1C | u16 | +0x17 | `u16 >> 4` 12-bit; **MPDU sequence number** (`hmac_mpdu_seq_num_is_equal` compares it) | fw 0xB98FE; vendor 0x38490-0x38520 |
| 0x16 | 0x1E | u16 | **+0x11** | **frame_len** (MPDU length) | fw 0xB99C4; vendor 0x38574 |
| 0x18 | 0x20 | u16 | +0x1B | `& 0x0FFF` | fw 0xB98FE/0xB9916; vendor 0x385C8 |
| 0x1A | 0x22 | u8 | +0x0D | copied | fw 0xB9922; vendor 0x384D4 |
| 0x1B | 0x23 | u8 | +0x0C, +0x09 bits2-5 | bit7 → +0x0C; low nibble << 2 → +0x09 bits2-5 = **frame-format class, 3 = 802.11 MPDU** (drives header length 24/30+2+4 vs 14) | fw 0xB9916/0xB9974; vendor 0x384D8-0x384E0, 0x13B94 |
| 0x1C | 0x24 | u32 | *(not in info)* | **next RX buffer device VA** (A-MSDU/sub-MSDU chain: `shuangta_rx_get_next_sub_msdu` reads `[skb_data+0x24]`, converts devca→hostva) | vendor 0x3885C-0x38884 |
| 0x1D-0x1F | 0x25-0x27 | 3 B | — | remaining 3 bytes of the W[0x1C] next-buffer pointer; no separate meaning | — |

12-bit words used by the info but with **[U] semantics** (all "length/offset-like",
all 12-bit, all read by both sides): P0 (W0→+0x19), P1 (W6→+0x1F), P2 (W8→+0x19?
see below), P3 (W0x10→+0x13 is the user index), P4 (W0x14→+0x17 is the MPDU SN),
P5 (W0x18→+0x1B). The remaining +0x19/+0x1B/+0x1D/+0x1F/+0x25 are candidates for
A-MPDU/A-MSDU segment bookkeeping; no consumer in either artifact gives them a
name, so they stay **[U]** rather than being guessed.

### 3.3 The complete 48-byte RX-info block [V]

`info` = payload of the D2H g1 id13 message (`wire + 0x0C`) = `node + 0x0C` in the
firmware node. The firmware zeroes 0x30 bytes on the stack, fills the fields below
from the descriptor, copies the block back over the raw descriptor window, and then
writes **+0x07 (channel, from the chip object), +0x27 (RSSI) and +0x28 (status)**
last (fw 0xB9A68-0xB9A7E); the last two are read from the RX completion-record node,
which is a different node from the info buffer.

| info off | width | field | normalization source (fw CA) | consumer / meaning | grade |
| ---: | ---: | --- | --- | --- | --- |
| +0x00 | u16 | `payload_len` = `frame_len - mac_header_len` | computed 0xB9A3E-0xB9A48 (underflow clamped 0) | vendor `hmac_rx_get_mpdu_payload_len` → stored here; [U] host use (debug/stat) | [V] |
| +0x02 | u8 | `mac_header_len` | computed 0xB9A08-0xB9A38: 0x18/0x1E + (order?4:0) + (QoS?2:0), or 14 for non-802.11 (format ≠ 3) | length arithmetic; **not** delivered header length | [V] |
| +0x04 | u8 | RX window family | `u8[desc-0x0E]` = W[0x12] 0xB99AC | firmware G6/gate family (values 0x00..0xFE; accepted small families: see 3.5) | [V src / U semantics] |
| +0x05 | u8 | flags: bit0 fragmented/defrag flag, bit4 BA/AMPDU-related | bit0: host sets (sub-msdu update); bit4: `W[0x03]` bit1 (vendor parser only) | `hmac_rx_ring_entry_proc_frame` tests bit0 → `hmac_defrag_process`; `hmac_ba_check_rx_aggr` tests bit4 | [V] |
| +0x06 | u8 | module/VAP index | not written by the normalisation; builder fills from the module resolver (`FUN_000961AE`) | `hdpp_vap_get_by_id(band, info+6)`; firmware route G7 uses it | [V] |
| +0x07 | u8 | **channel number** | `[chip+0xD72]` 0xB9A7A/B9A7E | vendor maps `msg+31` → frequency | [V] |
| +0x08 | u8 | bits7:4 class nibble; bit0 RX-flag bit | `(W[3] & 0xF0) | (W[1] bit4)` 0xB99CC-0xB99E8 | **must be 0x10-class for the 802.11 data path** (`(info+8 & 0xF0) == 0x10`, both fw 0xB9A98 and host 0x1025C) | [V] |
| +0x09 | u8 | bit0/1 W[1] bits6/7; bits2-5 = frame format (`W[0x1B] & 0xF`) | 0xB9974-0xB99A0 | format 3 = 802.11 MPDU → header length from FC (`hmac_rx_get_mac_header_len`); format ≠ 3 → 14 | [V] |
| +0x0A | u8 | desc W[2] | 0xB99A4 | [U] | [V src] |
| +0x0B | u8 | **TID** (`W[0x0D] & 0xF`) | 0xB99EC | host: TID validation/index into per-TID arrays (`hmac_check_tid_is_valid`, `hmac_mpdu_seq_num_is_equal`) | [V] |
| +0x0C | u8 | W[0x1B] bit7 | 0xB9916 | [U] flag | [V src] |
| +0x0D | u8 | W[0x1A] | 0xB9922 | [U] | [V src] |
| +0x0E | u8 | bits0-1 `W[0x19]>>4` (vendor only); bits2-4 `W[4]&7`; bit5 `W[7]>>7` | 0xB9936-0xB9954 | [U] mixed flags | [V src] |
| +0x0F | u8 | `W[0x13] >> 4` | 0xB99B4 | [U] | [V src] |
| +0x10 | u8 | bits0-1 `W[0x11]>>4 &3` (vendor only); bits7:4 = **band** (host caller writes it) | fw leaves 0; vendor 0x3858C, host 0x10B88 | per-band dispatch | [V] |
| +0x11 | u16 | **frame_len** = `u16[W[0x16]]` | 0xB99C4 | D2H `total = frame_len + 60`; host cross-checks `info+0x11 == total-60` | [V] |
| +0x13 | u16 | **user index** = `u12(u16[W[0x10]])` | 0xB99F8 | host `hdpp_user_get_valid(band, info+0x13)`; firmware user lookup in the RX path | [V] |
| +0x15 | u16 | **802.11 Frame Control word** = `u16[W[0x0E]]` | 0xB9A04 | fw type/subtype routing (`&0xC` = 0 mgmt / 8 data; Probe-Request subtype 0x40 path); host `hmac_mpdu_seq_num_is_equal` checks `(byte0 & 0xFC) == 0x88` (QoS data) and `hmac_ba_check_rx_aggr` checks seq/BA | [V] |
| +0x17 | u16 | **MPDU sequence number** = `u12(u16[W[0x14]] >> 4)` | 0xB98FE | per-TID/global seq compare for duplicate detection (`hmac_mpdu_seq_num_is_equal`, `hmac_ba_check_rx_aggr`) | [V] |
| +0x19 | u16 | 12-bit desc word `W[0]` | 0xB990A | [U] length-like | [V src] |
| +0x1B | u16 | 12-bit desc word `W[0x18]` | 0xB992A | [U] length-like | [V src] |
| +0x1D | u16 | 12-bit `W[4]>>4` | 0xB9958 | [U] | [V src] |
| +0x1F | u16 | 12-bit `W[6]` | 0xB9968 | [U] | [V src] |
| +0x21 | u32 | `u32[W[8]]` (vendor only; D2H zero) | vendor 0x385EC | host A-MSDU chain helper field **[U]** | [V src] |
| +0x25 | u16 | `u16[W[0x0C]]` (vendor only; D2H zero) | vendor 0x385F4 | [U] | [V src] |
| +0x27 | s8 | **RSSI** (dBm-like; vendor clamps `100+raw`) | completion record node +0x1D (separate from the info node) 0xB9A68 | vendor `msg+63 = cb+39`; live -86 dBm instance | [V] |
| +0x28 | u16 | **RX-status word** | completion record node +0x1E 0xB9A72 | rate/flags family; no consumer decoded ⇒ [U] semantics | [V src / U] |
| +0x21..+0x26, +0x2A..+0x2F | — | zero in the D2H record | memset 0x30 0xB9A56 (copy-back) | vendor fills 0x21-0x26 only on its own ring nodes | [V] |

Notes that close the old map:

* **+0x15 is the 802.11 FC word, not a "route word"** (correction to
  `wifi-rx-payload2` PAYLOAD-MAP §3 and `wifi-rx-post-class` T2): the `& 0xC` field
  is the 802.11 **type** (0 = mgmt, 8 = data), and the `0x70` field the firmware
  tests is the **subtype** nibble — a Probe-Request FC `0x0040` is exactly the value
  the bench saw (`info+0x15 = 0x0040` in `wifi-rx-chan-fix`), and it makes the
  header-length computation 0xB98xx a plain 802.11 length rule.
* **+0x04's "window family" is a real descriptor byte** (`W[0x12]`), not a length;
  the G6 gates operate on it, while the real length gate is G8
  (`total = frame_len + 60 ≤ 0x680`).
* The D2H record leaves "host-only" fields (**+0x05 bit4/+0x06/+0x07/+0x08 bit0/
  +0x10/+0x21/+0x25/+0x27/+0x28**) partly zero; the firmware writes +0x06/+0x07/
  +0x27/+0x28 itself and the rest are filled by the host-side constructor from the
  completion record on the ring path. Both sides read the same offsets.
* The block is exactly 0x30 bytes, which is why the vendor host copies 0x30 bytes
  into `hcc_msg->cb` and then strips 60.

### 3.4 The D2H g1 id13 message [V]

| wire off | size | field | value / rule |
| ---: | ---: | --- | --- |
| 0x00 | 1 | group nibble | **1** (the hmac D2H table); high nibble preserved |
| 0x01 | 1 | high nibble = destination nibble | **0 = host** (only wired dest); low nibble alloc |
| 0x02 | 1 | dest record +1 | dest module unit (0 for chip-manager) |
| 0x03 | 1 | dest module id | 0x12 = module 18 (chip manager) |
| 0x04 | 2 | total | **`frame_len + 0x3C`** (`0xBA146`/`0xBA156`) |
| 0x06 | 2 | message id | **13** (`0xBA150`) |
| 0x08 | 1 | untouched | [U] |
| 0x09 | 1 | destination nibble again | `hcc_msg_tx` copies `hdr[1]>>4` (`0x102782-0x102788`) |
| 0x0A | 2 | tag | **0x5A5A** (not written by the builder; applied by the deposit/ring path — [U] which step) |
| 0x0C | 48 | RX-info | §3.3 |
| 0x3C | `frame_len` | 802.11 MPDU | copied verbatim by the builder (`0xBA174`); no FCS strip anywhere |

Live validation: the F1-closed line was `total=0x177 (375) = 12 + 48 + 315`,
`tag=0x5a5a`, `dst=0`. The driver must take the frame at `+0x3C`, length
`total - 60`. [V\*]

### 3.5 Gates and delivery [V]

| gate | site | condition | effect |
| --- | ---: | --- | --- |
| G4 | 0xB9A84 | `info[+0x02] <= info[+0x11]` | else log 0x9A4 and drop (payload underflow) |
| G6/Gx | 0xB9A98-0xB9B6C | window family `info[+0x04]` inside the accepted small set (per-band variant keyed by `[chip+0x5E]`); rejected values log 0x9F5/0x9EE/0x9FF | drop |
| class | 0xB9A98 | `(info[+0x08] & 0xF0) == 0x10` | drop else |
| FC route | 0xB9A98..0xB9D1E | `(info[+0x15] & 0xC)`: 8 = data, 0 = mgmt; data QoS/4-addr sub-checks; probe-request subtype path | per-class handling |
| G7 | 0xBA134 | `dest_record = 0xBC524(info[+0x06])` non-NULL | else log 0x49F and drop |
| G8 | 0xBA110-0xBA12E | `frame_len + 0x3C <= 0x680` | else log 0x497, increment `chip+0xCC5`, drop |
| POST | 0xBA17A | `hcc_msg_tx` accepts | else log 0x4B3 |
| host | vendor | `total > 59`; `u16[data+29] == total-60`; strip 60 | deliver `frame_len` bytes to `cfg80211_rx_mgmt` |

### 3.6 The host-side constructor for the ring flow (the second witness) [V]

`shuangta_host_rx_get_msdu_info_dscr(dev, dest, dmactx)` (0x3843C): zeroes 0x30 bytes
at dest, then fills from `buf` (the RX buffer whose descriptor starts at the current
skb data) with exactly the extracts in §3.2/§3.3, then calls
`hmac_rx_get_mac_header_len` + `hmac_rx_get_mpdu_payload_len` to fill
`+0x02`/`+0x00`; afterwards `skb_put(len+0x28)`, `skb->len -= 0x28`,
`skb->data += 0x28`. Callers: `hmac_rx_complete_proc_finish` (0x109xx) per MSDU and
per A-MSDU sub-MSDU (`shuangta_rx_get_next_sub_msdu` follows the `W[0x1C]` chain),
then `hmac_rx_ring_entry_proc` (0x101E8) resolves VAP/user/TID from
`info+0x10/0x06/0x13/0x0B`, runs defrag (bit0 of +0x05), decrypt verdict, BA reorder
(`hmac_ba_check_rx_aggr`) and `hmac_rx_ring_entry_proc_frame` (0xF258) for
802.11→Ethernet.

`hmac_rx_get_mac_header_len(r0 = info[+0x0B] low nibble?? no: r0 = W[0x1B]&0xF,
r1 = &info+0x15)`: if `format != 3` return 14 (Ethernet), else parse the FC word at
`info+0x15`: 0x18/0x1E base by ToDS/FromDS, +2 for QoS data (subtype bit3), +4 for
order/HT-control. **This is a "format" descriptor field, not a MAC header length:
it says whether the buffer holds an 802.11 MPDU or an L2 frame.**

---

## 4. Security path: where the encryption sits and how keys are installed

### 4.1 The crypto engine is in the SMAC hardware [V]

The firmware's key install path programs **device-RAM key tables** and a **SEC
doorbell**, never host memory and never a software crypto routine:

```
g0 id1 key 0x0078 (44-B body)
  -> fw worker CA 0x0A5824  validate/cipher-classify, build 0x28-B key descriptor
    -> key-table manager FUN_000A43E8 (ctx+0x4B8), log ids 0x79/0x7C
      -> FUN_000F5500 (band object, descriptor)
        -> band accessor FUN_000F4F48 (0x174BF0 + 0xE28*band)
        -> chain A = [bandobj+0x2A0] (0x40042000 / 0x40062000):  chainA+0x0C |= 3   (key access enable)
        -> key tables in device RAM:
             group keys : CA 0x01067860 + band*0x1C0 + key_idx*0x1C     (16 keys/band, 0x1C-B entry)
             STA keys   : CA 0x01064260 + user*0x50                       (0x50-B per-user entry)
             key ctx    : CA 0x0107A7E0 + slot*0x20                       (0x20-B per-key cipher context)
             cipher id  : byte table at CA 0x0010B330 + 0x670 + (cipher_low_byte - 1)
        -> SEC engine handshake: FUN_000B286C (write 0x40101924/0x40101928 protocol)
           and FUN_000B285C (ack/clear 0x40101924, wait via 0xFDF50)
```

* `FUN_000B286C` reads CA `0x40101920`, writes the same value to `0x40101924`,
  then polls `0x40101928` bit 2 before proceeding (0xB289C-0xB28A8); on failure it
  logs through `0x203710EF` and retries. `FUN_000B285C` writes 0 to
  `0x40101924` and calls 0xFDF50. [V instructions / I: "key access" meaning]
* The three tables and the 0x1C/0x50/0x20 strides are **literal addresses in the
  image** (pair census: 0x01064260 has 21 literal references, 0x01067860 six,
  0x0107A7E0 five) and the entry bit-fields (`entry+0xA` cipher nibble/valid, write
  flag `|= 0x80` at `entry+0x1` / `+0x5` / `+0x9`) are written by the install path.
  [V]
* Consequence: **CCMP/TKIP/GCMP encrypt/decrypt, IV/PN generation and replay
  checking run in the MAC/SMAC**, before/after the DMA to host DRAM. No software
  AES exists in the firmware image for the data path (no AES S-box/round constants
  in the image; the only crypto-shaped code is the SEC/key handshake). [V
  negative + I]
* The **host never writes a key register or key material** for data frames: the
  cfg80211 key op path is hostapd → cfg80211 → vendor `wal_cfg80211_add_key`
  → one 0x48-byte WAL config event → firmware. [V]

### 4.2 The WPA2 key-install messages (0x0078 / 0x0079 / 0x007A) [V]

Carrier: the WAL cfg-event / `g0 id1` config-event family (12-byte HCC header with
group 0, alloc nibble 1, dst 0, tag 0x5A5A; payload = `token[8] | u16 cmd | u16 len |
body | pad[4]`), `total = 0x1C + len`.

`0x0078` add-key body, **0x44 B** (vendor `wal_cfg80211_add_key` 0x1007F4 2.4.15 /
0x1009FC 2.5.24; firmware worker 0x0A5824):

| off | type | field | firmware validation |
| ---: | --- | --- | --- |
| +0x00 | u8 | key_index | `>5` → error 0x520A |
| +0x01 | u8 | pairwise | 1 → look up the user by MAC (`FUN_001028F4`); 0 → VAP user key from `ctx+0xACC` |
| +0x02 | u8[6] | mac_addr | pairwise only |
| +0x08 | u8[32] | key | `key_len` copy bound |
| +0x28 | u8[16] | seq | `seq_len` copy bound |
| +0x38 | u32 | key_len | `>0x20` → 0x5209 |
| +0x3C | u32 | seq_len | `>0x10` → 0x5209 |
| +0x40 | u32 | cipher (nl80211 suite, low byte used) | `>0x0D` → 0x520B |

Cipher classification (single-bit masks on the cipher low byte):

| class | mask | accepted low bytes | key-index rule | stored |
| --- | ---: | --- | --- | --- |
| data | 0x0714 | 2 TKIP, 4 CCMP, 8 GCMP, 9 GCMP-256, 10 CCMP-256 | index ≤ 3 | `user+0x310` (index), `user+0x311` (cipher) |
| mgmt | 0x3840 | 6 AES-CMAC, 11 BIP-GMAC-128, 12 BIP-GMAC-256, 13 BIP-CMAC-256 | index 4 or 5 | `user+0x312`, `user+0x313` |
| WEP | 0x0022 | 1 WEP40, 5 WEP104 | 0..5 | chip WEP flag bit `[ctx+0x190+0x64]`, legacy path `FUN_000FFF6C` |

`0x0079` default-key body **0x28 B** (worker 0x0A5C9C): `+0x00 = key_index`,
`+0x01 = unicast`, `+0x02 = multicast` (unicast and multicast must not both be 0);
`+0x04 = mgmt cipher` used only on the `key_index > 3` path. This selects which
installed key the hardware uses for group/mgmt traffic; for non-WEP data keys the
data-path side is a consumed no-op on this firmware (the WEP legacy branch is
`FUN_000FFF6C`). `0x007A` remove-key body **8 B**: `+0 key_index`, `+1 pairwise`,
`+2..7 mac` (worker 0x0A4271, user lookup by MAC for pairwise).

### 4.3 WPA2 vs WPA3 in the data path [V]

| aspect | WPA2-PSK | WPA3-SAE / WPA2+WPA3 / WPA3-hardened |
| --- | --- | --- |
| authentication | 4-way handshake, PMK from PSK | SAE (host-side `wpa_supplicant`/`hostapd`), 4-way after SAE |
| data cipher | CCMP (or GCMP-256) via the same `0x0078` data class | identical — SAE changes *how* the PMK is derived, not where crypto runs |
| pairwise key install | `0x0078`, pairwise=1, idx 0, peer MAC → STA key table at `0x01064260+user*0x50` | identical |
| group key install | `0x0078`, pairwise=0, idx 1 (GTK) → group table at `0x01067860` | identical |
| default key selection | `0x0079` multicast/unicast | identical |
| management protection | none (unless PMF required) | PMF: BIP keys at indices 4/5 → mgmt class (0x3840), `0x0079` mgmt path; IGTK + optional BIGTK |
| SAE frames | n/a | management frames (auth/assoc), protected by the host; they are not data-path-encrypted by the MAC key cache until PMF is established |

So the answer to "WPA2/WPA3: where does the encryption sit" is: **WPA3 adds key
*classes* (BIP/mgmt) and a host-side authentication exchange; the data encryption
is the same SMAC hardware CCMP path, installed through the same 0x0078/0x0079
messages.** The WPA3 lane (`../wifi-wpa3-sae/`) decoded the hostapd profiles and the
PMF AP-start gate; this lane closes where the keys land in hardware. The only
still-open wiring for a working WPA3 AP is the management TX/RX path and
`.add_station`, not the crypto.

### 4.4 What a wrong key path would look like (for the probe pack) [I]

If the host ever tried to "install keys itself", it would have to write the three
device-RAM tables and the SEC doorbell — addresses the vendor host module never
contains (the pair census of `../wifi-rx-pool-writer/` T2 lists the firmware's
device-register→RAM pairs; none of the key-table addresses appear in the vendor
module). The firmware is the only writer. A probe can confirm the engine is live by
reading the SEC status register (bit 2) and by reading a key-table entry's write
flag before/after an install.

---

## 5. Power management: states, handshake, wake

### 5.1 Three layers [V]

| layer | who controls | mechanism | state in stock |
| --- | --- | --- | --- |
| platform sleep / BAL | host platform driver `hi5622v100_plat.ko` | H2D **mailbox id 1**; D2H mailbox ids **4** (sleep-disallow) / **5** (wake-dev-ok); D2H GPIO IRQ 82; then `bal_close` / GPIO level toggle + `bal_reinit` + RF-cal + firmware re-download on wake | implemented but **not armed** (vote below) |
| 802.11 PS (per-VAP STA) | hostapd/wpa_supplicant → cfg80211 → vendor WAL | firmware-internal config cmds **0x1EE** (mode byte) and **0x0E8** (PM params) from `hmac_config_set_sta_pm_on`; SMAC per-user PS ISRs | only when userspace asks; AP mode never uses it |
| per-VAP chip power gating | vendor driver | `hmac_config_pwr_on/off` → `wlan_pm_open/close` → `wlan_power_on/off` (BAL init + `hwifi_rf_cali_file_load` + `firmware_download_function`) | our clean-room stack holds the chip always-on |

The **arming gate is dead**: `wlan_pm_try_to_sleep` requires
`g_wlan_pm_info+0x124 == 1`, that field is written only by `plat_pm_vote()`, and
**no vendor module imports `plat_pm_vote`**; `wifi_debug.ko` (the only hipriv
`pm_switch` user) is loaded only when `/etc/hi_version` contains "turbo", which the
stock version strings do not. Stock therefore never enters the sleep handshake. [V,
`../wifi-power-perf/REPORT.md` §2]

### 5.2 The firmware PM object and handshake registers [V]

| object | address | meaning |
| --- | --- | --- |
| firmware PM state object | CA **0x00117C00** (early-boot object; ~27 literal references) | main PM/early-boot state block |
| state byte | `0x00117C00 + 0x250` | compared to **2** by the notify path; **[I]** 2 = "host sleep allowed/PM active" |
| notify handle / arg | `0x00117C00 + 0x270` (handle), `+0x274`/`+0x284` (args) | passed to `FUN_000C6D0C` after the register handshake |
| PM/SLP trigger register | CA **0x4000604C** (write **0x10**) | firmware writes 0x10 and polls the companion |
| PM/SLP status register | CA **0x40006050** bit 4 | `0x10` write accepted when bit 4 reads 1; else log path `0x00117E94` |
| host-visible PM pointer regs | CA `0x40101250`, `0x40105030` = value CA `0x00117C00` | firmware hands the PM object address to the device side (pair census) |
| firmware PM/sleep entry points | CA `0x00040510` (notify: `[0x117C00+0x270]` handle + `+0x274` arg into `FUN_000C6D0C`) and CA `0x00040524` (the event-0x46 PM service: writes `0x4000604C`, polls `0x40006050` bit 4, then notifies with `+0x284` when the state byte is 2) | PM handshake and notify |
| platform D2H sleep-disallow | mailbox D2H id 4 (vendor `bal_msg_register(0,4,…)`) | clears `pm+0x194`, completes the sleep ack event |
| platform D2H wake-dev-ok | mailbox D2H id 5 | completes `st_wkup_dev_ok_event` after BAL reinit |
| D2H GPIO IRQ | GPIO 82 (`wlan_pm_d2h_gpio_irq_callback`), level toggled by host work | falling edge = sleep ack path; the host sets/clears the level for wake |

The host-side sequence (vendor, `../wifi-power-perf/REPORT.md` §2.1):

```
sleep:  arm vote -> try_to_sleep -> sleep_work -> bal_msg_send(0,1)      (H2D mailbox id 1)
        -> wait st_slp_ack_event <= 500 ms -> bal_close -> GPIO level low -> complete
wake :  plat_pm_wakeup -> h2d_gpio_level_set(0) then (1) -> wait ack -> bal_reinit
        -> wait st_wkup_dev_ok_event -> "wlan_pm_mode_restore!" -> resume
```

### 5.3 802.11 PS states (SMAC / per-user) [V bits / U full state machine]

* Per-user PS state byte: ISR `smac_user_ps_5g_isr` (CA 0x0E7748) / `_2g_isr`
  (CA 0x0EB3B8) call the band PS worker (`0x0D7BD4` 5G / `0x0BEAE8` 2G) with
  `(r1 = user, r6, u16(r3))` and then:
  `user+0x8E = r6`, `user+0x92 = r5`, **`user+0x112 = 2`**.
  The `2` is a state constant written on every PS ISR; **[U]** what 0/1 are.
* Per-band TX/suspend gates (host-readable, used by the beacon/TRX machinery):
  `CA 0x40101220` bit0 = 5 GHz / bit1 = 2.4 GHz enable; `CA 0x40101208` suspend
  latch (5 GHz 0x1|0x4, 2.4 GHz 0x2|0x8); `CA 0x401015CC` = clock/power enable +
  settle (paired `CA 0x400024B0 = 100` delay); TRX enable/disable worker
  CA 0x0E8520 writes `0x4010E150/54/58` (5 GHz) and
  `0x4010820C/0x40108214` (2.4 GHz).
* PS configuration messages are firmware-internal (hostapd doesn't send them
  directly): `hmac_config_set_sta_pm_on` (vendor 0x160EB8) derives a mode byte
  (`vap+0xED0`, 2/3 special values) and sends config cmds **0x1EE** then **0x0E8**
  through `hmac_config_sync_cmd_common`; the firmware's internal hmac config
  dispatcher consumes them. [V host side / U firmware consumer address]
* U-APSD: H2D `g0 id1` key **0x000B** (`hmac_config_set_uapsden`) writes chip flag
  `[ctx+396]` and RAM word CA 0x00117B80. [V]

### 5.4 What "wake" means for our stack [V]

Because the chip is always-on and the platform vote is dead, there is no wake path
to implement for the AP proof: the only wake events the vendor has are the
BAL-close/reinit cycle above. The safe-subset lane (`../wifi-power-perf/`) keeps PM
off and only offers a gated one-shot sleep request + ASPM parity assert. Any future
deep-PM work must reproduce: (1) the mailbox id 1 send, (2) the ≤500 ms ack / GPIO
dance, (3) BAL reinit with firmware re-download + RF cal, (4) the D2H ids 4/5
completion bookkeeping.

---

## 6. Frame lifecycle (one page)

**TX data frame**

```
ndo_start_xmit -> build MPDU in buffer (802.11 header + LLC/SNAP + payload)
  -> 20-B DMA prefix at data-20 {host skb ptr, 16 B zero}
  -> ring entry {buf_devva, ctl(len[11:0]|class[14:12]|hdrflag[15]|nibble[19:16]|vap[21:20])}
  -> ring_base(user,TID) + idx*8 ; packed idx -> dev+TID*0x58+0xAD4
  -> dmb ish ; dsb ishst ; sev
  -> MAC DMA (band slot-5 ptr table) -> PHY (SMAC hardware crypto for protected frames)
completion <- tx_ba_info 8-B record {user(11:0)|tid(15:12), status bit7} -> pop skb
BA          H2D g0 0x0A relay / 0x0B start-end / 0x1C notify ; firmware per-TID BA ctx
```

**RX management frame (D2H g1 id13)**

```
MAC -> firmware normalization (desc -> 48-B info) -> gates G4/G6/G7/G8
  -> build hdr{group1,id13,total=60+frame_len,tag} ; MPDU at +0x3C
  -> hcc_msg_tx -> host service -> strip 60 -> cfg80211_rx_mgmt(frame_len)
```

**RX data frame (ring flow)**

```
host posts free buffers -> MAC writes [8-B host prefix][32-B hw desc][MPDU] into
buffer + completion record -> driver parses desc -> hmac_rx_ring_entry_proc ->
defrag/BA/decrypt-verdict -> 802.11->Ethernet -> netif
```

**Key install (WPA2/WPA3)**

```
hostapd -> cfg80211 -> vendor add_key -> WAL 0x78 (44-B body)
  -> firmware group-0 id-1 worker 0x0A5824 -> cipher class -> 0x28-B key desc
  -> key tables (0x01067860 group / 0x01064260 STA / 0x0107A7E0 ctx)
  -> SEC doorbell 0x40101924/28 -> SMAC hardware key cache
```

---

## 7. Open items (honest gaps)

| # | item | why it is open | cheapest close |
| ---: | --- | --- | --- |
| 1 | who writes the 16-byte TX prefix after the host zeroes it | both artifacts zero it; no device consumer visible | live: make it nonzero, capture air frame / MAC behavior |
| 2 | TXQ cell[1]/cell[2] meaning (both initialised to depth) | no reader in either artifact | read a live cell pair after traffic |
| 3 | the 0x40-byte host/firmware per-user block offset mismatch (0x524 vs 0x564) | table geometry fits a header + two halves, not proven | read the firmware-side bind command args (0x4986C) live |
| 4 | RX-info +0x19/+0x1B/+0x1D/+0x1F/+0x25 semantics | 12-bit descriptor words with no named consumer | correlate with A-MPDU/A-MSDU test frames |
| 5 | RX-info +0x28 RX-status word bit map (rate/MCS/BW) | firmware copies it from the completion byte pair; no consumer decoded | live read vs known rate |
| 6 | exact SEC status semantics (0x40101928 bit 2) | code polls it; no doc | live read during/after a key install |
| 7 | 802.11 PS state values (user+0x112 = 2 on PS ISR; 0/1 unknown) | only the ISR write is decoded | live read of the user struct across PS transitions |
| 8 | who stamps HCC tag 0x5A5A | no store in the image | deposit/ring path instrumentation |
| 9 | firmware msg for PS cfg cmds 0x1EE/0x0E8 | host builder decoded, firmware consumer not located | xref the internal hmac config dispatcher |

None of these blocks the clean-room data path as it is being brought up: the
per-frame TX/RX layouts (items 1-4 are the only ones that touch a frame) are
cross-checked by two independent compilers, and the probe packs below let the bench
settle them read-only.

---

## 8. Evidence index

| claim group | artifact | regenerate |
| --- | --- | --- |
| firmware decompiled functions (RX normalisation/build, TXQ bind, key mgr, BA handlers) | `/tmp/ghfw/dump.c` (Ghidra 12.2 headless of the pinned image) | `ghidra-headless /tmp/ghfw proj -import …/FIRMWARE.bin -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000 -scriptPath "$PWD/tools/ghidra" -postScript DumpFuncs.java /tmp/ghfw/dump.c` |
| workers Ghidra merged (0x0A5824 key install, 0x081444 0x320, 0x0F5500 key tables, 0x0B286C/0x0B285C SEC, 0x040524 PM, 0x05FF64/0x05E2F4/0x05DFA0 BA) | rizin Thumb of the pinned image | `rizin -q -b 32 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true -m 0x40000 -c 's <CA>; pd <n>' …/FIRMWARE.bin` |
| host descriptor/layout semantics | vendor `hi5622v100_wifi.ko` (unstripped) | `arm-none-linux-gnueabihf-objdump -d --no-show-raw-insn …/hi5622v100_wifi.ko` |
| bench: D2H g1 id13 shape / strip 60 / live RSSI / channel | `../wifi-rx-payload2/`, `../wifi-ap-mgmt/`, `../wifi-rx-chan-fix/` | cited, not re-run |
| MAC slot-5 live register values | `../wifi-datapath/REPORT.md` 2.1 + campaign register dump | cited |
| platform PM behaviour / dead vote | `../wifi-power-perf/REPORT.md` §2 | cited |
| BA wire KATs | `../wifi-ba-tx-impl/TABLES.md` T1-T5 | cited + re-verified at fw consumers |
| key body/cipher classes | `../wifi-wpa-static/TABLES.md` T1-T5 | cited + extended to the hardware install |
| this lane's layout KATs | `tools/dp_ref.py --selftest` | `.provision-venv/bin/python opensource/docs/incoming/wifi-datapath-rev/tools/dp_ref.py --selftest` |

License: docs CC BY-SA 4.0-style project docs license as used by the campaign
(original prose, derived constants only); code GPL-2.0 (kernel-linking).
