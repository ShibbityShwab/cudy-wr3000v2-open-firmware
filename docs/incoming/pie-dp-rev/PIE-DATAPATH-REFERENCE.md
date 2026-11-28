# PIE packet engine: data-path reference (RX/TX descriptors, offload flags, WoC/GRO, ACP, port/queue model)

**Lane:** `pie-dp-rev` (HOST-ONLY reverse engineering; successor of the `socport` lane residue in
`incoming/soc-port/REPORT.md` section 6.2). **No router contact, no register write, no bench
claim.** This document closes the static-analysis part of that residue and gives a clean-room
driver the descriptor, register and port/queue model it needs. Every claim carries the
repository's evidence marker: **[V]** verified from a named local artifact, **[I]** inferred
conclusion or design decision, **[U]** unknown/unmeasured. The program code of a vendor module is
GPL-declared (`license=GPL`, `GPL-REQUEST.md`) and this lane only reads disassembly/symbol tables of
local fixtures; no vendor bytes are reproduced in this text.

Companion documents (read in this order): [PIE-DATAPATH.md](../../PIE-DATAPATH.md) (the base
register/descriptor spec this document extends and corrects), [LSW-SPEC.md](../../LSW-SPEC.md)
(switch side), [VENDOR-SKB-BRIDGE-PORT.md](../../VENDOR-SKB-BRIDGE-PORT.md) (the vendor `struct
sk_buff` layout that all private-field offsets below refer to).

---

## 0. The fixture and how to reproduce every number here

| fixture | sha256 | role |
| --- | --- | --- |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_kpie.ko` (68,524 B) | `333cb968eed464ebab89636fa31d9db43db2b5c2766417d3e380e4a827590072` | the PIE engine (v100/v200/v250/v300 code in one module) |
| `rootfs-2.5.24/lib/hisilicon/ko/hi_kpie.ko` | same hash | second rootfs image, byte-identical |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_acp.ko` (6,756 B) | `c633a63517f2b64895a5fbc826166df03e708ed0c2310fa5c9352e7bda0b298c` | the ACP (coherency) driver |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_lsw_dp.ko` (67,164 B) | `f0010305caf15c6da71981b7c4b51c7f9c0ce55c1911b0ca031a44892fdcd535` | LSW queue manager; registers the PIE probe hook and programs port→QID maps |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_lsw_pfe.ko` (52,412 B) | `12ea9fcb90bef0b77f8ba54b4781f72de4af91b2a24c31d68813878212c49d1a` | LSW PFE; `port_qid_map_set`/`qid_map_set` (cited by PIE-DATAPATH section 7) |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_kmac.ko` (75,116 B) | `3936719cfb403936c996ede7fefcc446e91cfc3d5d00a0369d1cb459fe31b544` | the MAC/net_device owner; builds the 8-byte port descriptor |

Commands (read-only, local; full raw dumps and the Ghidra decompiler output are kept outside the
repository in the lane scratch tree `~/piedp/`, gitignored/untracked):

```sh
T=build/linux-kbuild/toolchain/bin
K=rootfs-2.4.15/lib/hisilicon/ko
$T/arm-none-linux-gnueabihf-objdump -dr --no-show-raw-insn $K/hi_kpie.ko > ~/piedp/dis/kpie.dis
$T/arm-none-linux-gnueabihf-readelf -rW $K/hi_kpie.ko     # ops-table relocation map
# decompiler dump (base 0x10000, so Ghidra address = module address + 0x10000):
ghidra-headless /tmp/x proj -import $K/hi_kpie.ko \
  -scriptPath "$PWD/tools/ghidra" -postScript DumpFuncs.java /tmp/x/kpie.c
```

Two fixture facts matter for reading the offsets below: the module carries **four complete code
generations** (every `hi_pie_*` function exists four times; the local symbols keep the same
names), and the **v250** copies are the ones the board uses. The v250 functions cited here are
`hi_pie_reg_init@0x148c`, `hi_pie_rx_init_chan@0x1378`, `hi_pie_tx_init_chan@0x1334`,
`hi_pie_rx_get_desc@0xf14`, `hi_pie_tx_set_desc@0x11ac`, `hi_pie_tx_get_hw_feature@0x1328`,
`hi_pie_get_hw_ctrl_v250@0x1878` (returns the `.rodata+0x118` ops table); the shared (non
per-generation) functions are `hi_pie_tx_send@0x3250`, `hi_pie_drv_tx_init@0x3614`,
`hi_pie_drv_rx_recv@0x3870`, `hi_pie_drv_rx_addbuf@0x3a24`, `hi_pie_drv_rx_kick@0x3c5c`,
`hi_pie_drv_rx_init@0x3ca0`, `hi_pie_rx_interrupt@0x3f88`, `hi_pie_rx_poll@0x4058`,
`hi_pie_drv_xmit@0x42ac`, `hi_pie_drv_init@0x4378`, `hi_pie_probe@.text.unlikely+0`,
`hi_net_dev_probe@0x5eec`, `hi_net_dev_xmit@0x637c`, `hi_net_rx_proc@0x6568`, and the
`hi_woc_*`/`hi_net_woc_*`/`hi_net_spec_xmit` Wi-Fi-offload block at `0x4a10-0x56e8`.

---

## 1. The answer in one screen

1. **The engine is a descriptor-ring DMA engine with 8 channel slots (16 in the `hwver 0x260`
   layout), grouped as RX/TX ring pairs at `0x3000/0x2000 + ch*0x10`.** Board (`hwver 0x250`):
   2 wired RX channels (ch0/ch1) and 2 wired TX channels (ch0/ch1) are live; the **same boot also
   configures four WoC RX channels (ch4-ch7)** for the Wi-Fi offload, and no GRO ring. The four
   interrupt vectors are hard-wired to channel pairs `ch0+ch7`, `ch1+ch6`, `ch2+ch5`, `ch3+ch4`;
   the *channel→vector* routing is a 2-bit field per channel in register `0x3404` that the vendor
   programs in `rx_init_chan`. [V] code + [V] measured (`0x3404 = 0x1b04` and RX masks
   ch0/1/4/5/6/7 unmasked on the stock boot). **A driver that leaves `0x3404` at 0 and enables
   ch1 will not get ch1 completions on the vector-0 handler.**
2. **The RX completion descriptor is 32 bytes, device-written**: `u16 len@0`; status/error
   `byte8` bits 6:0; **flag class A `byte10` bits 5:4** (in-frame VLAN/tag class); **flag class B
   `byte13` bits 6:5** (both flags are 2-bit classes, not checksum bits); port/vport either
   `u32@16` (normal: byte0 port, byte1 vport) or packed at `byte23` bits 7:4 / `byte24` bits 4:0
   (no-status and exception paths). The driver pre-fills `u32 addr@4` and `owner = byte3 bit2`.
   [V] code, [V] measured under traffic (patch `053`).
3. **RX has no Linux checksum verdict.** The vendor decoder never sets `skb->ip_summed` or the
   csum fields; class B has **no consumer in `hi_kpie`** on the wired path; class A is consumed
   only to copy the in-frame 802.1Q TPID/TCI words into *vendor-private* skb fields (the tag stays
   in the frame). The clean-room driver keeps `CHECKSUM_NONE` and does not advertise RX
   checksum/VLAN offload. On `hwver >= 0x300` the decoder additionally fills summary byte 8
   (5 bits from descriptor `+20` bits 31:27); the v250 decoder does not, yet the shared
   `hi_net_rx_proc` still reads that byte — a vendor v250 quirk, not a field to rely on.
4. **TX is a 32-byte request structure → 32-byte hardware descriptor.** The request is filled by
   the driver (`hi_pie_drv_xmit`), the shared offload classifier (Ghidra `FUN_00012918@0x2918`,
   which `objdump` shows as `hi_pie_get_hw_ctrl_v300+0x1d4`) and the frame assembler
   (`hi_pie_tx_send`); `hi_pie_tx_set_desc` renders it. **Normal (non-TSO)** descriptor carries
   length, owner/valid + descriptor class, DMA address, port tag (`port` low nibble +
   `1<<port` bitmap bits 26:11) and the type-0 control block. **TSO** descriptor is selected by
   request byte +15 bits 6:4 == 2 (`0x20`), carries `header length@2`, L3 offset `@8`, L4 offset `@9`,
   MSS `@10` bits 11:0 + total length `@14`, and the port/control block at `+16`.
   **Checksum offload uses the normal descriptor** with `desc[12] bit2` + `desc[13] bit6` set and
   L3/L4 header offsets in `desc[12..13] bits12:7` / `desc[14] bits6:1`; the vendor zeroes the
   IPv4 header checksum in software and programs the offsets, and its TX feature mask is
   **`0x00110013` = `NETIF_F_SG | NETIF_F_IP_CSUM | NETIF_F_IPV6_CSUM | NETIF_F_TSO |
   NETIF_F_TSO6`** (no `HW_CSUM`, no VLAN-TX offload). [V]
5. **The egress "queue handle" in the vendor port context table is dead on this build.** The
   LSW's queue hook (`hi_dev_queue_enable`) is called from `hi_net_dev_probe`, programs the
   switch-side port→8-QID map, and never writes the PIE per-port context word; the TX request
   queue nibble is therefore always 0. The descriptor's port tag *is* the egress selector the
   vendor sends, and the queue decision happens inside the LSW. (Correction of PIE-DATAPATH
   section 7.) [V]
6. **TX channel selection is per-CPU, not per-port**: `hi_pie_tx_send` takes the channel index
   from the current CPU id (`thread_info` byte), requires `cpu < tx_ch_num`, and rejects with
   `chan err %u` otherwise. TX completion is poll-only (`0x200c` read pointer, no completion
   IRQ); the doorbell `0x2008` is written with `(last produced ring index + 1) & ring_mask`. [V]
7. **ACP.** `hi_acp.ko` is a self-contained coherency-attribute driver: 13 `hsan,acp-*`
   compatibles in a fixed order (`fmc,dmac,sec,usb,usb2,usb3,pcie0,pcie1,pcie2,pie,pcu,woe,mmc0`;
   **event id 9 = pie**), and for each available, DMA-coherent node it applies the DT
   `acp-pre-cfg-attr` triples at init (PIE node: `0x1010015c = 0x1b1b1b1b`,
   `0x10100160 = 0x16161717`) and the `acp-gate` triple (`0x10100174`, mask `0x1000000`, value 0;
   cleared for a coherent node). `hi_kpie` calls `hi_acp_notifier_call_chain(9, NULL)` only from
   the **v300** register-init and only when the node has `dma-coherent`; **on the 0x250 board the
   ACP programming is done by `hi_acp` at boot before `hi_kpie` loads and the notifier call is
   never made**. A clean-room image without `hi_acp` must reproduce the three read-modify-writes
   itself (or prove on the bench that the bootloader state suffices). [V] code + [V] DT.
8. **Port/queue model.** The MAC owns the net_device and registers an 8-byte port descriptor
   `{u8 port, u8 vport, u8 lsw_port, u8 lsw_subport, u32 opaque}` with the engine. The engine keys
   a pointer table `g_api_priv[(port<<8)|vport]` of 64-byte context entries (queue word, up flag,
   netdev, descriptor words, RX hook, team id, counters). RX delivery resolves the port to that
   netdev; TX resolves (port,vport) to the entry and passes descriptor+queue word to the engine.
   The switch side programs the egress queues from the *netdev probe hook*, not from the engine.
   The "per-port engines" are therefore: one PIE channel engine per channel slot + one per-port
   context entry per (port,vport) pair + the LSW's per-port QID map. [V]

---

## 2. Variant/ops model (v250 is the board)

`hi_pie_probe` reads DT `hwver`; `hi_pie_drv_init` selects the ops table:

| hwver | ops table | generator |
| --- | --- | --- |
| `< 0x200` | `.rodata+0x000` (`hi_pie_get_hw_ctrl_v100`) | v100 |
| `0x200..0x24f` | `.rodata+0x060` (`hi_pie_get_hw_ctrl_v200`) | v200 |
| `0x250..0x2ff` | `.rodata+0x118` (`hi_pie_get_hw_ctrl_v250`) | **v250 (this board)** |
| `>= 0x300` | `.rodata+0x1d0` (`hi_pie_get_hw_ctrl_v300`) | v300 |

The v250 table (0x60 bytes) was already listed in PIE-DAPATH section 3; the **relocation-verified**
contents are unchanged except for the notes below. Two generation facts to keep straight:

- descriptor/ring allocation unit (table +0 and +4) is **32 bytes for v250** (v100: RX unit 16);
- `hi_pie_tx_get_hw_feature` (table +0x50) returns **`0x00110013`** on v100/v250, **`0x00000012`**
  on v200 (`IP_CSUM|IPV6_CSUM` only), and on v300 it takes the hwver-low-byte argument: hwver 1
  returns `0x13` (`SG|IP_CSUM|IPV6_CSUM`), otherwise `0x110013`. [V]
- `hi_pie_rx_set_gro_len` (table +0x2c) exists only in v300. [V]

The v250 `hi_pie_reg_init@0x148c` write set (verified instruction by instruction; register
semantics that are new versus PIE-DAPATH are in the register map below):

```
0x1000 = (old & ~0x1c1) | 0x1c0            ; low 16 bits; bits 8:6 set, bit0 clear
for ch in 0..chan_num-1:
    0x3210+ch*4 = 3 ; 0x3290+ch*4 = 2 ; 0x3310+ch*4 = 8   ; per-slot constants
    0x0180+ch*4 = 1 ; 0x0200+ch*4 = 1 ; 0x0380+ch*4 = 1   ; per-slot constants
    0x0400+ch*4 = 1                                      ; RX IRQ mask = masked
0x3208 = 0x7d ; 0x3204 = 0
0x3200 = (old & ~3) | (chan_num==1 ? 2 : 0)              ; [I] single-channel mode bit
if gro_ring configured: 0x3700 = gro_ring[0]-1 ; 0x3408 = 0
0x3404 = 0
```

`chan_num` here is the *total* RX channel count (wired+GRO), forced to 16 when `hwver == 0x260`.
Two additional registers are only touched by the DFX counter path (not the data path):
`0x3200` bit 4 pulses clear-then-set, `0x2200` bit 21 pulses clear-then-set
(`hi_pie_dfx_write_chl_cnt@0x143c`); v300 clears `0x2200` bit 22 at init. [V]

---

## 3. Register map (PIE window `0x10a70000`, 64 KiB)

All offsets are from the window base; `ch` is a channel index; MMIO is plain (v250 helpers use
`dmb ishst`, v100 uses `arm_heavy_mb`/`dsb`). "R/W1C" = write 1 to clear.

### 3.1 Rings (channel engines)

| offset | width | access | meaning |
| --- | --- | --- | --- |
| `0x2000 + ch*0x10` | 32 | W | TX descriptor ring base address (DMA) |
| `0x2004 + ch*0x10` | 32 | W | TX channel config = ring-size shift `N` (descriptor count `1<<N`) |
| `0x2008 + ch*0x10` | 32 | W | **TX doorbell**: write pointer; `(last produced index + 1) & ((1<<N)-1)` |
| `0x200c + ch*0x10` | 32 | R | TX completion read pointer (low 16 bits; ring index) |
| `0x3000 + ch*0x10` | 32 | W | RX descriptor ring base address (DMA) |
| `0x3004 + ch*0x10` | 32 | W | RX channel config = ring-size shift `N` |
| `0x3008 + ch*0x10` | 32 | R/W | RX pointer word: bits 15:0 = last ring index handed to the engine ("wptr"), bits 31:16 = first buffer still outstanding ("sf") |
| `0x300c + ch*0x10` | 32 | R | RX completion read pointer (low 16 bits; ring index of next descriptor to complete) |
| `0x3504 + ch*0x10` | 32 | W | per-channel RX buffer-size word >> 7 (RX init; v250 layout when chan_num != 16) |
| `0x3200` bits 16-25 | 12 | W | the same per-channel RX size value, in the 16-channel layout (`hwver == 0x260`) |

Descriptor stride 32 bytes; ring bytes = `32 << N`. The vendor's RX buffer size comes from the
*second* Ring DT pair word (clamped to <= 9600, default 2048) and drives `0x3504 = size>>7`:
live board pair `<N=0x8, size=0x600>` -> 8 KiB ring / 256 descriptors and `0x3504 = 0xc`
(measured). TX live pair `<N=0xc, count=0x2>` -> 128 KiB ring / 4096 descriptors, 2 TX channels.
[V] code, [V] measured, [I] "descriptor count = 1<<N" (only the programmed value is measured).

### 3.2 Interrupts

| offset | width | access | meaning |
| --- | --- | --- | --- |
| `0x0300 + ch*4` | 32 | R/W1C | RX interrupt status, bit 0 |
| `0x0400 + ch*4` | 32 | R/W | RX interrupt mask: 1 = masked (init writes 1 to all; unmask writes 0) |
| `0x3404` bits `2ch+1:2ch` | 2 | W | **channel→IRQ-vector routing**; value = vector index 0..3, written by `rx_init_chan` from the caller's per-channel config = the IRQ table index. Measured live `0x1b04` -> ch0→v0, ch1→v1, ch4→v3, ch5→v2, ch6→v1, ch7→v0 (ch2/ch3 not configured) [V] write, [V] live value, [I] field meaning (see §7.3 for the proof) |
| `0x3408` bit ch | 1 | W | set by `rx_init_chan` when that channel's RX buffer size word > 9600; the init path clears the word when a GRO ring is configured. Field meaning [I] |

The four vectors serve fixed channel pairs from the `.data` IRQ table (stride 0x48:
`{char *name; int count; int ch[...]}`): **`pie-ch0,7`, `pie-ch1,6`, `pie-ch2,5`, `pie-ch3,4`**.
The handler checks mask, checks status bit0, `napi_schedule_prep`, **masks the channel**, W1C the
status, schedules NAPI; the poll re-opens the mask when it completes. [V]

### 3.3 Global and per-slot control (unchanged from PIE-DAPATH unless noted)

| offset | value / field | meaning |
| --- | --- | --- |
| `0x1000` | bits 8:6 set, bit0 clear | global control |
| `0x3200` bit 0 | 1 | global RX enable |
| `0x3200` bit 1 | set iff total RX channel count == 1 | [I] single-channel mode |
| `0x3200` bit 4 | pulse clear→set | DFX/statistics clear gate [I] |
| `0x3204` / `0x3208` | 0 / 0x7d | init constants, semantics [U] |
| `0x0180+ch*4`, `0x0200+ch*4`, `0x0380+ch*4` | 1 | per-slot init constants, semantics [U] |
| `0x3210+ch*4`, `0x3290+ch*4`, `0x3310+ch*4` | 3 / 2 / 8 | per-slot init constants, semantics [U] |
| `0x3700` | gro_ring[0]-1 when a GRO ring exists; measured `0xffff` on the stock boot | GRO ring descriptor-count-1 [I]; the board DT has no `gro_ring` |
| `0x2200` bit 21 | pulse clear→set | DFX counter clear (v250); v300 clears bit 22 at init [V write, U meaning] |

Measured boot state (2026-11-18 inventory, unchanged): `0x1000=0x000a01c8`, `0x2200=0x0045e000`,
`0x3200=0x00002001`, `0x3204=0`, `0x3208=0x7d`, `0x3404=0x00001b04`, `0x3408=0`,
`0x3700=0x0000ffff`, `0x3504..0x3534=0xc`, RX mask ch0=0,ch1=0,ch2=1,ch3=1,ch4-7=0, RX status 0.

**Live channel model correction.** The mask pattern (ch4-7 unmasked) and `0x3404` together give:
**ch0/ch1 = wired RX (2 channels), ch4-ch7 = WoC RX (4 channels)**; ch2/ch3 unconfigured; TX ch0/1
wired (2 channels). PIE-DAPATH section 5.4 read only the ch0-3 ring blocks and concluded "only
ch0/ch1 configured"; that is true for the wired rings but not for the WoC half of the same boot.
The base-DT `woc_rx_ring = <0xa 0x800> x4` / `woc_tx_ring = <0xc 0x4>` is therefore consistent
with the live boot (`woc_ch_start = max(4, wired_rx_count) = 4`, 4 WoC RX channels); the live
overlay was not read, so the live `woc_*` values are [I] from this evidence chain, not [V] DT bytes.

### 3.4 Channel/CPU model

- 8 channel slots (16 when `hwver == 0x260`); wire channels 0..3, WoC channels from
  `max(4, wired_rx_count)`; `hi_pie_get_woc_ch_start()/num()` and `hi_pie_get_gro_ch_start()/num()`
  export the partition to the LSW driver. [V]
- 16 NAPI instances are always allocated (one per possible slot); only the active ones poll.
  `hi_pie_rx_poll` dispatches: channel `< total_rx_channels` -> wired poll (the sequence below),
  otherwise `hi_woc_drv_rx_poll(ch)`. [V]
- TX channel = current CPU id; `tx_ch_num` = TX ring DT count word (live 2, base DT 4); a frame
  from CPU 0/1 goes to TX ch0/ch1 and `cpu >= tx_ch_num` is an error. [V]
- Both TX and RX are per-channel lock-free (one producer per channel: per-CPU TX; one NAPI RX). [I]

---

## 4. RX path

### 4.1 RX descriptor (32 bytes; device-written except addr/owner)

| offset | width | field | evidence |
| --- | --- | --- | --- |
| +0 | u16 | **frame length** | `rx_get_desc` copies to summary+4; `skb_put` uses it |
| +2 | u16 | not read by the v250 decoder | [U] |
| +3 bit 2 | 1 | **owner/valid**: driver sets 1 when arming; engine clears on completion [I direction] | `rx_set_owner@0xefc` (`bfi #2,#1`) |
| +4 | u32 | buffer DMA address (driver-written) | `rx_set_addr@0xf0c` |
| +8 bits 6:0 | 7 | **status/error code**, 0 = no error | `rx_get_desc` (`ubfx #0,#7`) |
| +8 bit 7 | 1 | not decoded | [U] |
| +9 bits 7:4 | 4 | **port** on the exception path | `rx_get_desc@0xfc4` |
| +10 bits 5:4 | 2 | **flag class A** (VLAN/tag class) | `rx_get_desc` (`ubfx #4,#2` -> summary+7 bits 4:3) |
| +13 bits 6:5 | 2 | **flag class B** | `rx_get_desc` (`ubfx #5,#2` -> summary+7 bits 2:1) |
| +16 | u32 | **normal path**: byte0 = port, byte1 = vport. Non-zero selects this path | `rx_get_desc@0xfa8` |
| +18 | u16 | normal path second summary word | summary+2 |
| +20 bits 3:0 | 4 | no-status path: low nibble of summary+2 | `rx_get_desc@0xf74` |
| +23 bits 7:4 | 4 | no-status path: **port** | same |
| +24 bits 4:0 | 5 | no-status/exception path: **vport** | same |
| +24 bits 6:1 | 6 | no-status path: upper bits of summary+2 | same |
| +20 bits 31:27 | 5 | **v300 only**: filled into summary byte 8 (see 4.3) | v300 `rx_get_desc@0x1908` |

The decoder writes a 12-byte fixed software summary that the rest of the receive path consumes:
`+0 port, +1 vport, +2..3 u16, +4..5 len, +6 status, +7 bit0 = (status==0), bits 2:1 = class B,
bits 4:3 = class A`. Note the widths differ by path (normal vport is a full byte, no-status vport
5 bits; both are port<=31). [V]

### 4.2 RX flow (vendor module)

1. Hard IRQ: per channel of the vector -> mask check -> status check -> `napi_schedule_prep` ->
   mask the channel -> W1C -> `__napi_schedule`. [V]
2. NAPI poll (`hi_pie_rx_poll`): per descriptor: `hi_pie_drv_rx_recv` (decode+unmap+`skb_put`),
   `hi_pie_drv_rx_addbuf` (new skb, `skb_reserve(128)`, DMA-map FROM_DEVICE, write addr+owner,
   re-arm used list), `hi_net_rx_proc(skb, summary)`; then `hi_pie_drv_rx_kick` writes the pointer
   word's last-armed index; on completion `napi_complete` + re-open mask. [V]
3. `hi_net_rx_proc` ($5 below): (port,vport) -> `g_api_priv` entry (+port-only fallback), count,
   dev_hold(netdev), set `skb->dev`, per-port RX hook, global RX hook list, optionally the
   `ndo_start_xmit` re-injection on the exception path, `eth_type_trans`, `netif_rx`. [V]

### 4.3 What each summary flag means (the "checksum/VLAN flags" residue)

- **Class A (`desc+10` bits 5:4 -> summary+7 bits 4:3)** — the only flag with a consumer. When
  non-zero the vendor copies `ntohs(frame[12])`/`ntohs(frame[14])` (the in-frame 802.1Q TPID and
  TCI, i.e. the *outer* tag of the Ethernet header) into vendor-private skb `+0xb0`/`+0xb2`, sets
  private byte `+0xb6` bit 0 ("tag info valid"), and stores the class value at private `+0xb4`.
  The frame itself is not modified; there is no `skb->vlan_tci`/`__vlan_hwaccel_put_tag` call.
  Class values 1..3 are plausible as "number of tags / tag class"; only "non-zero" is used by the
  consumer, the exact enum is [U]. **Clean-room implication: keep the tag in the frame; deliver
  with CHECKSUM_NONE; do not advertise `NETIF_F_HW_VLAN_CTAG_RX`.** [V] code, [I] enum.
- **Class B (`desc+13` bits 6:5 -> summary+7 bits 2:1)** — [V] bit positions; **no consumer in
  `hi_kpie`** on the wired path (the summary bits are never read by `hi_net_rx_proc`; only an RX
  hook registered by another module could see them). It is *not* a checksum verdict in this
  module, and the module never touches `skb->ip_summed`/csum fields on RX. Treat as [U] and do not
  act on it. PIE-DAPATH's open question 7 is therefore answered "no checksum meaning proven; no
  consumer; keep CHECKSUM_NONE".
- **Summary byte +8** — on `hwver >= 0x300` the decoder fills bits 4:0 from descriptor `+20` bits
  31:27; `hi_net_rx_proc` then sets vendor-private `skb+0xa4 = 4` and `skb+0xa8 = value`. **The
  v250 decoder does not write summar+8 at all**, so on this board that byte is stale stack and the
  consumer's branch must be treated as a vendor bug/vestige. [V] code.

### 4.4 Exception (error-status) frames

Status != 0 takes the error path: `rx_get_desc` decodes port from `byte9` bits 7:4 and vport from
`byte24` bits 4:0; `hi_net_rx_proc` bumps the entry error counter and then — this is new relative
to PIE-DAPATH — **re-injects the skb through the receiving netdev's `ndo_start_xmit`** when the
port's context entry is up (`netdev_ops->ndo_start_xmit(skb, netdev)`), freeing it and printing
`port(%u), vport(%u) is exit` when the port is down. This is the vendor's CPU exception-forwarding
path (the frame is looped back into the transmit side, where the LSW TX hook / port tag handles
it), not a silent drop. The driver lane's `luofu_pie.accepterr`/`cpucopy_deliver` experiments
(patch `053`/`057`/`060`) are the clean-room approximation of the two *different* vendor
behaviours: normal port-0 CPU-copy completions travel the normal path; exception completions are
re-injected. [V] code.

### 4.5 WoC and GRO channels

- **WoC (`woc_rx_ring`/`woc_tx_ring`)** is a Wi-Fi-offload sub-engine built from *the same*
  channel slots and descriptors. `hi_woc_drv_init` (0x5658) allocates a ring per WoC RX channel
  with `rx_init_chan` (base/config/size regs identical), fills the RX ring from a per-CPU pool of
  2592-byte skbs (`hi_net_woc_alloc_skb*`, magic `0xdeadbeef` at private `skb+0x90`), arms each
  descriptor with `rx_set_addr`/`rx_set_owner` (the same 32-byte RX descriptor; the mapped length
  is 0x80 bytes), sets the pointer word, and unmasks the channel. WoC TX uses the same
  `hi_pie_tx_set_desc` with class byte 3 (`hi_net_woc_xmit_type`) or a special shape
  (`hi_net_spec_xmit`, port/queue-word encoded in request +8..11) selected by
  `hi_net_woc_xmit`. WoC starts at `max(4, wired_rx_count)` and its count is exported to
  `hi_lsw_dp` (`hi_pie_get_woc_ch_start/num`) — the WoC channels are the Wi-Fi offload's queue
  endpoints, **not needed by the wired path**. [V] code shape.
- **GRO ring (`gro_ring`)** is appended to the wired RX channel list
  (`total_rx = wired + gro`), each pair being an ordinary RX ring; `0x3700` is programmed from the
  first gro word (`-1`). On v250 the vendor's only GRO-specific knobs are those register/init
  values (there is no `rx_set_gro_len` op before v300; `hi_pie_set_gro_size` is a DFX/`gro_size`
  interface that checks the configured cap). **The board DT has no `gro_ring`, so no GRO channel
  is configured; the vendor driver still calls the WoC init unconditionally.** Do not initialize
  either in a wired-only driver. [V] code, [V] DT, [I] 0x3700 meaning.

---

## 5. TX path

### 5.1 The 32-byte TX request (the driver/classifier/frame-assembler contract)

`hi_pie_drv_xmit@0x42ac` builds it, `hi_pie_tx_send@0x3250` extends it, the classifier
`hi_pie_get_hw_ctrl_v300+0x1d4` (Ghidra `FUN_00012918`, at module offset `0x2918`) fills the
offload fields and maps each fragment, and `hi_pie_tx_set_desc@0x11ac` renders the hardware
descriptor from it. Offsets below are into that request; "src" is where the field comes from.

| offset | width | field | src / use |
| --- | --- | --- | --- |
| +0 | u32 | **TX channel index** | `tx_send` (per-CPU); also read by the classifier to index the channel state |
| +4 | u32 | fragment page pointer (per-fragment loop) or 0 for the linear part | classifier |
| +8 | u8 | **port** (desc8 byte 0) | `drv_xmit` |
| +9 | u8 | **vport** (desc8 byte 1) | `drv_xmit` |
| +10 | u16 | desc8 word 1 (bytes 2..3: **lsw_port, lsw_subport**) | `drv_xmit`; helper uses bits as port-tag extras |
| +12 | u16 | **fragment length** (linear: `len - data_len`; per-frag: frag size) | `tx_send`/classifier |
| +14 | u8 | skb flag byte (vendor-private `skb+0x9a` bits 4 and 3:1) | `drv_xmit` |
| +15 | u8 | **descriptor control byte**: bit0 last fragment, bit1 "linear present", bits3:2 VLAN depth+1, bits6:4 offload class (0 normal, 2 = 0x20 TSO), bit7 IPv4 (TSO) | `tx_send` + classifier |
| +16 | u8 | vendor-private `skb+0x98` bits 16:8 (9 bits) | `drv_xmit`; selects the alternate control block when non-zero |
| +17 | u8 | bits1:0 type (0 IPv4, 1 IPv6, 2/3 tunnel/other), bits7:2 L3 header offset>>1 | classifier |
| +18 | u8 | bit0 csum-partial flag, bit1 TCP(1)/UDP(0), bits7:2 L4 header offset>>1 | classifier |
| +19 | u8 | bit0 csum-partial flag, bits4:1 TCP header length in 32-bit words, bits6:5 L2 encapsulation class (1/2 = PPPoE discovery/session) | classifier |
| +20 | u32 | bits11:0 = **MSS** (gso_size), bits27:12 = **total frame length** | `tx_send` + classifier |
| +24 | u32 | port fallback (`skb+0xb7` when `skb+0xb8!=0`, else 4) | `drv_xmit` |
| +28 | u32 | **DMA address** of this descriptor's buffer | classifier (per fragment) |

Request offsets +17..+19 are the descriptor "class/offload" bytes; +15 is the selector. [V]

### 5.2 Normal (non-TSO) TX descriptor — the byte image

`hi_pie_tx_set_desc` is called with `desc` and the request *base* (`req+8` in the normal path, i.e.
`+0` in the WoC path); it first zeroes the 32-byte hardware descriptor, then:

The helper (`FUN_00010fe8`, decompiled as "type-0 descriptor helper") is called with the pointer
`desc+8`; the request it reads is the one described in 5.1. Fields it does not touch are zero
(the descriptor was zeroed first):

| desc offset | value / field | derivation |
| --- | --- | --- |
| +0..1 | u16 **frame length** | request +4 (u16) |
| +2 | 0 in the normal branch (TSO uses it) | - |
| +3 | bit2 = 1 (owner/valid), bit4 = 1 (normal descriptor), bits6:5 = (req+15 bit1) + (req+15 bit0), bits2:0 preserved | `((req15&2)+(req15&1))<<5 | 0x10 | old&7`, then `|= 4` |
| +4..7 | u32 **buffer DMA address** | request +28 |
| +8 bits 3:0 | **egress port** = `req+8 & 0xf` (written last, after the bitmap) | helper tail |
| +8 bit 6 | set to 1 when `req+16 != 0` | alternate control block |
| +8..9 bits 10:7 | `req+24 & 0xf` when `req+16 != 0` | alternate control block |
| +8..9 bits 26:11 | **egress port bitmap `1 << port`** | `(1<<(port&0xf))<<11` |
| +10..11 bits 12:7 | **L3 header offset >> 1** (6 bits: bit7 of `desc[10]` + bits4:0 of `desc[11]`) | `req+17 >> 2` |
| +10 bits 6:3 | **descriptor type class** from `req+17 & 3`: type0 -> 4, type1 -> 8, type2 -> 9, type3 -> 6 | helper switch |
| +10 bit 2 | **csum-partial flag** = `req+18` bit0 | helper |
| +11 bit 5 | 1 (control word present) | helper |
| +12 bits 6:3 | type class as above (same value, second copy) | helper |
| +12 bit 7 | LSB of the 6-bit L3 field | helper |
| +13 bits 4:0 | bits 5:1 of the 6-bit L3 field | helper |
| +13 bit 6 | csum-partial flag = `req+19` bit0 | helper |
| +13 bit 7 | 1 when TCP (`req+18` bit1 = 1) | helper |
| +14 bits 6:1 | **L4 header offset >> 1** = `req+18 >> 2` | helper |
| +14 bit 0 | 1 when UDP (`req+18` bit1 = 0) | helper |
| +14 bit 7 | 1 when `req+16 != 0` | alternate control block |
| +15 bits 3:0 | `req+16 - 1` when `req+16 != 0`, else 0 | alternate control block |
| +15 bits 6:4 | `(req+14 & 0xf) >> 1`, else 0 | helper |
| +16 bits 3:0 | `req+10 & 0xf` (the LSW port id of desc8) | helper |
| +17 bits 7:4 | `req+10` bits 6:3 | helper |
| +17 bits 4:0 | vport = `req+9 & 0x1f` | helper |
| +19 bits 4:3 | copy of `desc[3]` bits 4:3 | `tx_set_desc` tail |

If `(req+14 & 0xf0) == 0x10` the helper takes a short alternate branch instead:
`desc[8..11] = ((port&0xf)<<7) | 0x40 | (old & 0x9ffff83f)` and returns before the bitmap/type
finalization. That is the "type 0x10" descriptor class; its producer and meaning are **[U]** (the
board's wired MAC path leaves `req+14` at 0 or 2 in the paths decoded here).

The current driver's transcription (`0x74` at byte 3, `port_word = port | 1<<port << 11`, `0x30`
at byte 11, `0x00010020` at dword 12, `0x10` at byte 19) is the single-linear-frame image and
matches this table; keep it as the no-offload shape. [V]

### 5.3 TSO descriptor

Selected when request byte +15 bits 6:4 == 2 (`0x20`; the classifier sets this only when
`shinfo->gso_size != 0`, the L3 type is direct IPv4/IPv6 and the L4 is TCP; a port value of 1 also
suppresses it). Byte image (only the fields that differ from the zeroed descriptor):

| desc offset | field |
| --- | --- |
| +0..1 | u16 fragment length |
| +2 | **header length** = L4 offset + TCP header length (bytes) |
| +3 | bits6:5 = 4 + (req+15 bit0) + (req+15 bit1) (TSO classes 4..7), bit3 = 1, bits1:0 = `(req+15 bit7)<<1 | 1`, bit2 = (L2 encapsulation class == 1) |
| +4..7 | DMA address |
| +8 | **L3 header offset** (bytes) = 2*((req+17>>2)) |
| +9 | **L4 header offset** (bytes) = 2*((req+18>>2)) |
| +10..11 bits 11:0 | **MSS** (request +20 bits 11:0) |
| +11 bits 7:5 | VLAN depth (`req+15` bits 3:2) |
| +14..15 | **total frame length** = request +20 bits 27:12 |
| +16..27 | the same type-0 control block as the normal descriptor's +8..+19, shifted by 8 (port nibble at +16, port bitmap at +16..17 bits26:11, type class at +20 bits6:3, csum flags at +20 bit2/+21 bit6, L3 offset>>1 at +20..21 bits12:7, L4 offset>>1 at +22 bits6:1, LSW port nibble at +24, vport at +25 bits4:0, control bit at +19 bit5, +27 = normal +19) |
| +19 bits 4:3 | copy of desc[3] bits 4:3 |

The classifier also **zeroes the IPv4 header checksum** in the packet
(`iph->check = 0` at IPv4 offset 10) whenever `skb->ip_summed == CHECKSUM_PARTIAL`, and works out
the L3/L4 offsets through up to two in-frame VLAN tags and an IPv6 extension-header walk
(`hi_pie_get_hw_ctrl_v300+0x1d4` walks next-header 6/17/4 and calls two helpers for
extension chains). It does not insert VLAN tags: the tag scan only computes the L3 offset, and the
PIE TX feature mask has no `NETIF_F_HW_VLAN_CTAG_TX`. [V] code, [I] hardware acceptance.

### 5.4 Checksum offload (normal descriptor)

There is no separate "checksum descriptor": the vendor uses the normal descriptor with
`desc[12] bit2` and `desc[13] bit6` set (both from request +18/+19 bit0 =
`skb->ip_summed == CHECKSUM_PARTIAL`), the L3 offset in `desc[12]..desc[13] bits12:7` and the L4
offset in `desc[14] bits6:1` (all in 2-byte units from `skb->data`), the protocol type from
request +18 bit1 (TCP/UDP) and the IPv4/IPv6 type from request +17 bits1:0. The vendor requires a
writable linear header: `hi_pie_tx_send` calls `skb_copy_expand(skb, 0x80, 0, GFP)` when the skb
is cloned/not head-writable (it tests vendor-private skb flags at `skb+0x13`, `skb+0xd6`,
`skb+0x120`/`skb+0x130`), and it
`skb_linearize`s through the per-fragment loop only for SG frames. Linux mapping therefore is:
`skb->ip_summed = CHECKSUM_PARTIAL`, `skb_checksum_start_offset(skb)` and
`skb->csum_offset` semantics are equivalent to L3/L4 offsets, and the driver must
`skb_cow_head`/linearize if it modifies the header (the IPv4 checksum zeroing is exactly such a
write). Advertise `NETIF_F_IP_CSUM | NETIF_F_IPV6_CSUM` (+ the GSO bits) only once the descriptor
is implemented. [V] code, [I] hardware acceptance.

### 5.5 Ring producer/consumer and completion

- TX has **no completion interrupt**. `tx_send` polls the 16-bit read pointer at
  `0x200c+ch*0x10`, masks it with `(1<<N)-1`, and reclaims every software node whose ring index
  equals the pointer before it (the node's `+8` holds the ring index, `+0xc` the skb); the walk
  frees the skbs. [V]
- The doorbell at `0x2008+ch*0x10` is written with `(last produced node index + 1) & mask` after
  the descriptors are ready. Software node size 20 bytes, descriptor 32 bytes. [V]
- First production after init starts from wptr 0 (`tx_init_chan` writes `0x2008=0`); TX init
  allocates `32<<N` bytes coherent and `20<<N` bytes of nodes per channel. [V]

---

## 6. ACP (the accelerator/coherency block)

`hi_acp.ko` is small enough to describe completely; it is the *only* writer of these registers
in the vendor stack (`hi_kpie` never touches them).

**Model.** `init_module` iterates one fixed compatible list (13 entries, order matters because the
index is the notifier event id):

| idx | compatible | notes |
| --- | --- | --- |
| 0..5 | `hsan,acp-fmc`, `-dmac`, `-sec`, `-usb`, `-usb2`, `-usb3` | |
| 6..8 | `hsan,acp-pcie0`, `-pcie1`, `-pcie2` | DT gate masks bit 25/26 (and bit 24 for pie) |
| **9** | **`hsan,acp-pie`** | **the PIE node; `hi_kpie` v300 calls event 9** |
| 10..12 | `hsan,acp-pcu`, `-woe`, `-mmc0` | |

For each node that exists and is `available`, it allocates a 24-byte entry
`{u32 gate_count; u32 pre_count; u32 later_count; u32 *gate; u32 *pre; u32 *later}`, parses the
three DT properties (each is a flat array of `(addr, mask, value)` u32 triples; counts are
validated to be a multiple of 3), and then:

1. it ioremaps 4 KiB at each `acp-pre-cfg-attr` address and applies
   `word = (word & ~mask) | (value & mask)` (`hi_acp_hw_set_cache_attr@0xc8`, `isb` after the
   store) — **only for DMA-coherent nodes**;
2. it ioremaps each `acp-gate` address and applies the same RMW **with the value inverted when the
   node is not DMA-coherent** (`value = ~value`); the pie node is coherent, so the DT `(0, mask
   0x1000000)` **clears bit 24 of `0x10100174`**;
3. `acp-later-cfg-attr` is parsed but applied only through the exported blocking notifier:
   `hi_acp_notifier_call_chain(event, data)` -> callback applies the *later* triples for that
   entry with the raw values (and logs `set %s acp attr succ`; unknown event ids return
   `NOTIFY_BAD = 0x8002`).

The `pie` DT node (pinned vendor DT `soc/luofu-r116-pinned.dts` lines 1253-1255) has
`dma-coherent`, `acp-gate = <0x10100174 0x1000000 0>` and
`acp-pre-cfg-attr = <0x1010015c 0xffffffff 0x1b1b1b1b  0x10100160 0xffffffff 0x16161717>`, and **no
`acp-later-cfg-attr`**. Therefore, on a stock boot:

- `hi_acp` (loaded before `hi_kpie`, `rootfs-2.4.15/etc/rc.d/luofu`) clears ACP gate bit 24 for
  PIE and programs `0x1010015c = 0x1b1b1b1b`, `0x10100160 = 0x16161717` (both full-word masks);
- the v250 `hi_pie_reg_init` has **no** ACP call. The call exists only in v300
  (`hi_pie_reg_init@0x2274`, site `0x2400-0x24e8`): it calls
  `__symbol_get("hi_acp_notifier_call_chain")` and then `chain(9, NULL)` **iff the register-init
  config's `dma-coherent` word is non-zero** (i.e. the DT property exists); failure prints
  `pie acp config fail` / `hi_acp_notifier_call_chain not support`. For this board the notifier
  call would be a no-op anyway (no later triples), and it is not made.
- `0x1b1b1b1b` / `0x16161717` are per-master cache-attribute words (4 bytes each); decoding the
  ACP attribute encoding (AxCACHE-style bits) is **[U]** — the driver only needs the RMW values.

**Clean-room implication.** A kernel without `hi_acp` leaves the ACP block at bootloader/ROM
values. Reproduce the three observed writes before enabling PIE DMA (two full-word writes at
`0x1010015c`/`0x10100160`, one RMW clear-bit24 at `0x10100174`), or make the bench comparison the
explicit gate (coherent DMA with and without them). Do **not** read the RC misc window
`0x10161000` (hard rule) and do not model the whole ACP block speculatively. [V] code + DT, [I]
driver decision.

---

## 7. Port/queue model (the per-port engines)

### 7.1 The MAC→PIE 8-byte port descriptor (`desc8`)

Built by `hi_mac_probe` (`hi_kmac.ko`) from DT and passed to `hi_net_dev_probe`; the same pointer is
handed to the engine on every TX (`ndo_start_xmit` tail-calls `hi_net_dev_xmit(skb, dev+0x5a8)`):

| offset | field | source |
| --- | --- | --- |
| +0 | u8 **port** | DT property `port` (board: 8..12) |
| +1 | u8 **vport** | DT property `vport` (absent on this board -> 0) |
| +2 | u8 **lsw_port** | copy of byte 0; the switch queue hook uses this byte as the queue-port id (for hwver <= 0x321 it remaps 64..93 -> 64..79) |
| +3 | u8 **lsw_subport** | 0 on this board (the LSW hook's second index) |
| +4..7 | u32 opaque | zero on this board |

Correction to PIE-DAPATH section 2.2 (which listed +2..3 as reserved zero and +4..7 opaque): byte 2
and 3 are a *second* port/subport pair consumed by the LSW queue hook, not reserved. The MAC also
programs the net_device from the PIE feature/mtu API at probe: netdev features/hw_features/
vlan_features |= `hi_pie_get_tx_hw_feature()` (`0x00110013` on v250), and a max-MTU-ish field from
`hi_pie_get_mac_mtu()` (`ctrl+0x2c`) minus 26. [V] code.

### 7.2 The engine's per-port context table

`g_api_priv` is a **pointer table** in the engine module: `g_api_priv[(port<<8)|vport]`, 4 bytes
per slot (`.bss` object of `0x803c` bytes = 8207 slots; index max `0x1f1f` with port<=31), each
slot pointing at a `kmalloc(64)` context entry. Entry layout [V]:

| offset | field |
| --- | --- |
| +0x00 | u32 **queue handle** — passed as the TX "queue" nibble; **always 0 in this build** (no writer) |
| +0x04 | u32 up flag (set by `hi_net_dev_open`, cleared by `hi_net_dev_close`) |
| +0x08 | `struct net_device *` |
| +0x0c | desc8 word 0 (port \| vport<<8 \| ...) |
| +0x10 | desc8 word 1 (opaque) |
| +0x14 | per-port RX hook function pointer; +0x18 its argument (`hi_net_dev_rx_hook`) |
| +0x1c | team/group id (`hi_net_team_add/del`) |
| +0x20 | statistics counters: +0x20 delivered, +0x24 TX-path no-queue, +0x28 TX-path with-queue, +0x2c RX error, +0x30..0x3c hook-failure counters |
| +0x34..0x3c | further hook counters |

`hi_net_dev_probe` allocates the entry, rejects a duplicate `(port,vport)`, calls the global
**queue hook** (a function pointer registered through `hi_net_queue_hook`) with
`(netdev, desc8)` *before* publishing the entry, then stores the entry in the table. The hook is
how the switch driver learns about a new port. [V]

### 7.3 The switch side: where the egress queue actually comes from

`hi_lsw_dp.ko` (`hi_queue_init`) registers a netdevice notifier and calls
`hi_net_queue_hook(hi_dev_queue_enable)`; `hi_dev_queue_enable(netdev, desc8)` then:

1. maps `desc8+2` (the lsw port id, remapped `64..93 -> 64..79` for hwver > 0x321) plus
   `desc8[3]` through a per-port queue lookup (`hi_lsw_dp` function at `0x2060`, shown by objdump
   as `hi_eqm_get_que_port+0x64`) and caches the per-port queue descriptor (netdev list, qid
   base/count);
2. loops **8 times** calling the registered `qid_map_set`-style callback with
   `(port, subport, n, qid_base + qid_num/8*n)` — i.e. programs the LSW's port→8-QID map for the
   new netdev (this is the same map described in PIE-DAPATH section 7.3 via
   `hi_lsw_pfe!port_qid_map_set`);
3. links the netdev into the LSW per-port list; it **never writes the engine context word +0**.

Consequence for the clean-room driver: the PIE TX descriptor's port tag selects the egress port;
the per-port queue is the *switch's* concern (programmed from the port-probe hook). The vendor
`g_api_priv[].queue` word is vestigial here (always 0), and the spec's "queue handle the LSW fills"
is not observable in this build. The observed channel/queue mapping that *is* in the descriptor is
the port nibble + port bitmap in `desc+8`. [V] code (both modules).

### 7.4 Per-channel engines summary

| engine | count (v250 board) | selects via |
| --- | --- | --- |
| wired RX channel | 2 (ch0/ch1) | IRQ vector pair table; each channel one NAPI, one ring |
| wired TX channel | 2 (ch0/ch1) | CPU id (`< tx_ch_num`), doorbell per channel, poll completion |
| WoC RX/TX channels | 4 (ch4..ch7) | Wi-Fi offload API (`hi_net_woc_*`), per-CPU TX |
| GRO channel | 0 on this board (appended after wired if `gro_ring` present) | RX NAPI, no separate IRQ |
| per-port context | one per (port,vport) registered netdev | `g_api_priv[(port<<8)|vport]` |
| switch port queue | 8 QIDs per port | `hi_dev_queue_enable` at netdev probe |

---

## 8. Driver implications (for `luofu-pie.c` / `luofu-gmac.c`)

Host-only statements about the current draft driver (the `incoming/soc-port` device-model split is
assumed); none of this is a hardware claim.

1. **Program `0x3404` per RX channel = the IRQ vector index before unmasking** (2 bits/channel,
   from the fixed pairing 0<->7, 1<->6, 2<->5, 3<->4). The current draft leaves it 0, which routes
   every channel to vector 0; the vector-0 handler only services ch0/ch7, so ch1 completions on a
   stock-style 2-vector configuration would be lost. This is a correctness bug independent of
   traffic (also the `rx_init_chan` missing write). [V] code, [I] consequence.
2. **Channel model:** do not assume 4 IRQs = 4 channels. The live board has 2 wired RX + 2 wired
   TX *and* the vendor also configured 4 WoC RX channels; a wired-only driver must leave WoC/GRO
   alone (no `woc_*` ring init, no `0x3700`), but it must still mask/unmask exactly its own
   channels and drive the per-vector pair correctly.
3. **RX:** keep `CHECKSUM_NONE`; do not advertise RX checksum or VLAN offload. The in-frame tag is
   not stripped. If the port's link layer is used with VLANs, leave the tag in the frame (the
   vendor's private skb fields are not a Linux contract). Status!=0 frames are the switch's
   exception path: the vendor re-injects them through `ndo_start_xmit`; the lane's current
   accepterr/cpucopy flags are a different approximation and should be documented against this.
4. **TX:** the normal non-TSO byte image is correct as implemented. To add offloads, emit the
   request-level fields of section 5.1 and render the normal descriptor with `desc[12] bit2`/
   `desc[13] bit6` + L3/L4 offsets for checksum, and the TSO image of section 5.3 for
   `gso_size != 0`; linearize/`skb_cow_head` first and zero the IPv4 checksum. Advertise only the
   mask the engine reports (`0x00110013`). `VLAN TX` and `HW_CSUM` are not in the mask.
5. **TX queue/channel:** select the TX channel by CPU (`smp_processor_id() < tx_ch_num`), not by
   port; ring the per-channel doorbell with the masked next index; poll the per-channel read
   pointer for completion (no IRQ). Multi-queue `ndo_select_queue` is unnecessary; the vendor is
   per-CPU with 2 live TX channels on a 2-CPU part.
6. **Port/queue:** keep the `(port,vport)` context model; the descriptor port tag (nibble+bitmap)
   is the egress selector a clean driver can write. A switch-side queue map (LSW QID programming)
   is required for a *real* egress path, and it is not a PIE register.
7. **ACP:** add the three observed RMWs (or gate the coherent-DMA claim on a bench comparison).
   The DT carries the values; the ACP block is not part of the PIE window.
8. **Do not** use the dead `g_api_priv` queue word as a descriptor queue; do not use class B or
   summary byte 8 on v250.

---

## 9. Corrections to PIE-DATAPATH.md

| PIE-DAPATH | corrected here |
| --- | --- |
| §2.2 desc8 `+2..3 reserved zero, +4..7 opaque` | `+2` = lsw port id (copy of port), `+3` = lsw subport (0), `+4..7` opaque (0) — consumed by the LSW queue hook |
| §3 ops table `+0/4` units | v250 32/32; v200/v300 feature masks differ (v200 `0x12`, v300 per-variant); v100 RX unit 16 |
| §4.3 `0x3404` "2 bits per channel, meaning [U]" | channel→IRQ-vector routing, programmed by `rx_init_chan` from the caller config; live `0x1b04` decodes as ch0→0, ch1→1, ch4→3, ch5→2, ch6→1, ch7→0 |
| §4.3 `0x3408` | set when RX buffer-size word > 9600; cleared when GRO configured [I] |
| §5.2 RX summary "two flag classes [U]" | class A = VLAN/tag class consumed (private skb fields); class B has no consumer and no checksum meaning; summary byte +8 exists only on v300 |
| §5.2 TX "port tag `port | 1<<port` at +8" | low nibble = port, 16-bit bitmap `1<<port` at bits 26:11 |
| §5.2 normal class "3 for single linear, 2 when fragments follow" | bits6:5 = (request+15 bit1)+(bit0); single linear request byte is 3; fragment descriptors carry per-descriptor bits |
| §5.3 "4 wired + 4 WoC split [I]" | confirmed direction, but the live wired boot is 2 wired RX + **4 WoC RX** channels (ch4-7); the 4 vectors are a fixed channel-pair property |
| §7 "queue handle is forwarded from g_api_priv, filled by the LSW queue hook" | the hook fills the switch's port→QID map; the engine context word stays 0; the descriptor port tag is the egress selector |
| §5.1 "rx_ring second word ... [I]" | live value 0x600 is the RX buffer size and `0x3504 = size>>7` (measured 0xc); descriptor count `1<<N` stays [I] |
| §8 "ACP only in v300; whether 0x250 needs it [U]" | hi_acp programs PIE's ACP entry at boot for any coherent `hsan,acp-pie` node; v250 kpie never calls the notifier; the DT values are the ones to reproduce; field semantics [U] |
| §10 "RX checksum bits" | no RX checksum verdict exists in the vendor module; keep CHECKSUM_NONE |
| §10 "exception frames vendor drops" (from the round-2 note) | vendor re-injects error-status frames via `ndo_start_xmit` when the port is up |
| §11.2 P5 "PIE<->LSW host-queue hook [U]" | identified: `hi_net_queue_hook(hi_dev_queue_enable)`, invoked from `hi_net_dev_probe`; programs port→8 QIDs; the engine-side queue word is dead |

---

## 10. Open questions (do not design around silently)

1. **Class B semantics** (`desc+13` bits 6:5): bit positions [V], no consumer in `hi_kpie`; probably
   a switch/flow class seen only by an RX hook. A known-frame capture with a hook that logs the
   summary would close it (bench).
2. **Class A enum** (1/2/3): only "non-zero" is consumed; whether 2/3 mean QinQ depth is [U].
3. **`0x3700` GRO exact meaning** (ring descriptor count - 1 vs max length): [I]; no GRO ring on
   the board, so bench-only.
4. **Hardware acceptance** of the normal, checksum and TSO descriptor images: [U] until traffic
   (all host-compiled).
5. **ACP attribute encoding** and whether the bootloader/ROM already leaves the block in the
   vendor-programmed state: [U]; bench comparison under traffic.
6. **`0x3404` vs live unconfigured ch2/ch3**: measured 0; consistent with "not configured", but a
   per-channel readback after a known config would fully close the field width/meaning.
7. **WoC live `woc_*` DT** values: inferred 4 RX channels from mask+0x3404; the live node bytes
   were never read.
8. **TX request +16 (vendor-private skb+0x98) semantics**: selects the alternate control block;
   the vendor-private skb block layout itself is only partly decoded (see
   VENDOR-SKB-BRIDGE-PORT.md).

---

## 11. Local evidence (not committed, outside the repository)

The lane scratch tree `~/piedp/` (never `/tmp`, never the repository) holds the raw evidence used
for every [V] above: `dis/kpie.dis`, `dis/hi_acp.dis`, `dis/hi_lsw_dp.dis`, `dis/hi_kmac.dis`,
`ghidra/kpie_dump.c` (250 decompiled functions), and `evidence/commands.txt` with the exact command
lines and SHA-256s from section 0. These files contain vendor-derived bytes and are deliberately
**not** tracked in the public notebook; the claims above are reproducible from the fixtures with the
commands in section 0.
