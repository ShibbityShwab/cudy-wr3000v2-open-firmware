# A4 — vendor host register-write census (wifi.ko + plat.ko) and the RX-accept delta

**Agent:** a4-regwrite (Track A-4, shared task task-9). **Date:** 2026-12-02.
**Mode:** HOST-ONLY static RE. No router contact, no fire, no git, no edits outside
`next/trackA/`. Writes: this file, `claims.json`, `tools/`, `evidence/`.

**Pins (read in place):**

| artifact | pin |
| --- | --- |
| vendor host module (the driver the stock runs) | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` — 3,564,728 B sha256 `de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521`, ET_REL, symbols present |
| vendor platform module (PCIe/HCC/BAL/DMA + BAR0 mapper) | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_plat.ko` — 364,660 B sha256 `6f2eac415dbf4d3e8e71c1abd941ea4f9d97b159674d28d5e99d4ecb0e6cd491` |
| wifi.ko decompile | `/home/shibbityshwab/vendorassoc/ko25-dump.c` (Ghidra; .text dump = symbol + 0x10000) |
| plat.ko disassembly | `/home/shibbityshwab/fwruntime/platko.dis` + `platko.rel` (objdump + relocs) |
| pinned firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e20…c3ef311b`, **CA = file offset + 0x40000** |
| mask ROM | `/home/shibbityshwab/staging-fi/rom16k.bin` 16,384 B (cpu address = file offset) |
| our driver (buildable) | `/home/shibbityshwab/stockparity/tree` (the stock-parity rung; `dp_rings.c/h`, `hi5622_dp.c`) |
| boot ladder | `build/lineA-box.sh` (+ tracked copy under `opensource/docs/incoming/wifi-emission-control/tools/`) |

Grades: **[V]** re-derived this operation from a named local artifact with the regen command;
**[V\*]** committed lane/bench datum cited, not re-derived; **[I]** inference; **[U]** unknown.

---

## 0. THE ANSWER

There is **no host-written RX accept/filter/classification register delta** between the vendor
stack and ours: the vendor host modules never write the MAC chain/address blocks' mode/status
pair (+0x50/+0x54), never write the per-chain address entry pairs (+0xEC..+0xF8), and contain
no per-band RX enable / accept-all / filter-mode / user-table / promiscuous word at all. Every
device write in the vendor host stack that lands in 0x40000000–0x4006FFFF has been enumerated
(§3): it is the **MAC host-interface block 0x40040000** (RX/TX ring descriptors, buffer lengths,
interrupt status/mask, MSDU ring pointer table, TXBA buffers), the **test-mode / error-injection
words** in 0x40042000 (+0xa8/+0x910/+0x924), the **CSI buffer words** in 0x4004a000
(+0x00/+0x04/+0x08), the **PCIe glue** (PCIe message registers 0x40039010/14/2d4, ETE ring block
0x4003a000+, L1SS 0x40039220/92d0/9a20/9ad0, pinmux 0x40000554/5bc, remap enable 0x4003a200,
early init RMW at 0x40002210), and — in the 0x40050000 live bank — only the three ring
producer/consumer pointers (+0x08/+0x0C/+0x10) the vendor caches in its device struct. None of
these encodes a unicast-vs-broadcast accept decision. The per-chain address/match state is
written by the **firmware/MAC hardware**, not by the host driver; the vendor's own driver never
programs it. **Track A-4 therefore returns a decisive negative for the host-side lever too: the
unicast-auth drop is not caused by a missing vendor host register write.** It lives in Track B
(the MAC address-filter/accept state the firmware programs) or Track C (the per-frame descriptor
forward/class fields) — both firmware-owned.

**Additional result for the Lead's precise target (device RC config block
0x40000280–0x40000300 / 0x400002CC): nothing in the vendor host stack writes it, and nothing in
the firmware or mask ROM writes it either.** The only references are reads: the firmware's
init-time RX template packer reads `u32[0x40000280+0x4C]` (= 0x400002CC) for the class nibble
(no store anywhere near the packer or any other reference site), the chip-type dispatch reads
0x400002A8, and plat.ko's link-down save path reads 0x400002A8 and 0x400002D4 (via the
`.rodata+0xcb0` CA table) into a crash file. No literal, no movw/movt-formed constant and no
`.rodata` word holds 0x400002CC / 0x400002C4 / 0x400002C8 / 0x400002D0 in either module, the
firmware, or the ROM (§4). The only host-programmable writer that *could* reach it is the
firmware's WID **"regwrite"** H2D path (g0 key 0x014d; firmware handler CA 0x42284 parses a
`regwrite [32/16] [addr] [val]` text command and stores to the given address) — but the pinned
vendor module has no in-module call site for its send wrappers and the stock 86.5 s H2D capture
has no 0x014d record, so it is a vendor-debug/WID path, not the stock boot path, and it is
post-boot (after the packer consumed the word). **Ranking of remaining options: (1) the RC class
word is a hardware power-on/strap/efuse default (most likely — no software writer exists in any
artifact we hold); (2) the H2D regwrite route is the one untested host-side lever, but it can only
matter if the template is re-packed after boot [U]; (3) the class hypothesis itself / the
"vendor boots class 1" premise is not established by the static artifacts — the vendor's own
boot would consume the same default value unless a component we do not hold (bootloader/strap
GPIO at chip reset, or a vendor userspace regwrite before the packer — impossible by timing)
changes it.**

---

## 1. Method and primitives

### 1.1 What a "register write" is in this stack [V]

* **Neither module has a `readl`/`writel`/`ioremap` call site in the WiFi MAC path.**
  `hi5622v100_wifi.ko` imports no io accessor and has no ioremap; a `.symtab` scan finds no
  symbol matching `readl|writel|ioremap|__raw_*`. The WiFi module reaches registers through
  **`oal_pcie_devca_to_hostva(dev, ca, out, flag)`** (device CA → host VA, imported from
  plat.ko), then ordinary `ldr`/`str`; 63 call sites in 19 functions [V — relocation scan].
* **plat.ko owns the mapping** and imports `ioremap`/`iounmap` (3 ioremap sites: two in
  `oal_pcie_dev_init` for the PCIe resources, one in `exception_handler` for the RC-misc status
  window). It also implements the HCC mailbox and ETE ring drivers.
* **`hmac_config_reg_write` / `wal_config_reg_write` are not MMIO helpers.** Both are 4-line
  wrappers that dispatch an H2D config event with key **0x014d** (§4); `hmac_config_reg_info` /
  `wal_config_reg_info` dispatch key 0x014c. The `hmac_config_reg_write` @0x15fa88 body calls
  only `hmac_config_send_event` [V, `ko25-dump.c`]. `pid`/`hal_get_*`/`hal_set_*` operate on the
  pointer argument they are given; when a `shuangta_set_*` wrapper passes a descriptor block VA,
  the `hal_set_*` store is a **real device register write** (this is how the RX ring words are
  programmed, §3.1) [V].
* **Primitive inventory:** one device-CA accessor family
  (`oal_pcie_devca_to_hostva` / `oal_pcie_inbound_ca_to_va` / `pcie_hostca_to_devva` /
  `pcie_if_hostca_to_devva` / `memmap_get_dev_acp_addr`), one PCIe config-space writer family
  (`pci_write_config_dword`, used only for the inbound iATU viewport programming in
  `pcie_inbound_region_cfg`/`pcie_inbound_viewport_switch`), and the indirect `bal_write`
  (firmware download / custom-block send only). There is no direct `writel` in the WiFi MAC
  register path.

### 1.2 The per-band register-base descriptor tables [V]

The WiFi module resolves every MAC/PHY register block once at init from two `.rodata` CA tables
(20 / 32 words), fills the per-chip descriptors and then stores/loads through the cached host VAs:

`.rodata+0xb60` (MAC, 10 CAs per band; band0 then band1):
`0x40042000 0x40044000 0x40046000 0x40048000 0x4004a000 0x40040000 0x4004c000 0x40052000
0x40050000 0x40054000` | `0x40062000 0x40064000 0x40066000 0x40068000 0x4006a000 0x40060000
0x4006c000 0x40072000 0x40070000 0x40074000`.
`.rodata+0xc4c` (PHY, 16 CAs per band): 0x4008xxxx/0x4009xxxx/0x400axxxx/0x400bxxxx/
0x400cxxxx/0x400dxxxx blocks.

Descriptor slot → block (byte offset into the 0x28/0x40-byte host descriptor):
slot 0x0..0x24 in 4-byte steps map to the 10 table words above, so e.g. slot 0x14 =
0x40040000 (host-interface cfg), slot 0x20 = 0x40050000 (live/status bank), slot 0x10 =
0x4004a000 (CSI), slot 0x0 = 0x40042000 (chain/d-mac bank0). The band1 chip's descriptor is
filled from the second half of the same table (+0x20000 mirrors). Tool: `tools/regwrite_census.py`
encodes this mapping.

### 1.3 Tooling [V]

| tool | purpose | output |
| --- | --- | --- |
| `tools/regwrite_census.py` | pyelftools+capstone abstract interpreter: every store whose base register carries a descriptor-slot / accessor-returned-VA label, resolved to a device CA; also the per-CA accessor call-site census | `evidence/wifi-ko-writes.{txt,json}` |
| `tools/rcblock_scan.py` | RC-block (0x40000280–0x300) census across both modules + firmware (pc-literal scan + movw/movt scan) + ROM | `evidence/rcblock-census.txt` |
| Ghidra dump (`ko25-dump.c`) | decompiler-level cross-check of the same stores (patterns, caller maps, `hal_set_*` offsets) | quoted inline |
| `objdump -dr` / `platko.dis` | plat.ko glue-write direction and value (no decompile available) | `evidence/plat-ko-glue-writes.txt` |

---

## 2. Census result — the *complete* set of vendor host writes landing in
0x40000000–0x4006FFFF

Values below are device CA targets (band0); the band1 mirror is +0x20000 for the MAC blocks and
+0x20000/+0x30000 for the PHY blocks. "RMW" means the code reads the word, masks, writes back.

### 2.1 `hi5622v100_wifi.ko` — direct descriptor-block stores (21 stores in 13 functions) [V]

| target CA | writer (module symbol) | width | value/operation |
| --- | --- | --- | --- |
| 0x40040044 | `shuangta_clear_host_mac_int_status` | 32 | W1C: write the ISR bit mask back to the host-MAC interrupt-status word |
| 0x40040048 | `shuangta_host_mac_irq_mask` / `_unmask` | 32 | RMW: mask/unmask bit N of the host-MAC interrupt mask |
| 0x400420A8 | `shuangta_disable_tx_err_inj_en`, `shuangta_config_psdu_inj_err_param`, `shuangta_psdu_inj_err_timeout` | 32 | RMW of bit 0/bit 3: TX-FCS/PSDU error-injection enable (test mode) |
| 0x40042910 | `shuangta_psdu_inj_err_timeout`, `shuangta_config_psdu_inj_err_param` | 32 | RMW bits 24+: PSDU error-injection parameters (test mode) |
| 0x40042924 | `shuangta_to_hmac_set_fcs_error_inj` | 32 | TX-FCS error-injection word (test mode) |
| 0x4004A000 / +4 / +8 | `shuangta_to_hmac_csi_set_param` / `_set_buf_addr` / `_set_buf_size` | 32 | CSI buffer parameter/address/size |
| 0x40080D24 | `shuangta_set_spectral_data_addr` | 32 | PHY spectral buffer address (outside the task window) |
| 0x40083438 | `shuangta_set_spectral_psd_en` | 32 | PHY PSD enable (outside the task window) |
| 0x40090864 | `shuangta_clear_host_phy_int_status` | 32 | PHY interrupt-status clear (outside the task window) |

### 2.2 `hi5622v100_wifi.ko` — `hal_set_*`-family stores through the same descriptor blocks [V]

These are the vendor's RX/TX host-interface programming (the writer wrappers pass the
descriptor block VA as the `hal_set_*` base argument):

| target CA | writer wrapper → `hal_set_*` | operation |
| --- | --- | --- |
| 0x40040000 | (TXBA) `hal_set_tx_ba_info_buf_depth` | bits 15:0 = TX BA buffer depth |
| 0x40040004 | (TXBA) `hal_set_tx_ba_info_buf_addr` | TX BA buffer base device address |
| 0x40040010 | `shuangta_set_msdu_info_ring_ptr_table_base` → `hal_set_msdu_info_ring_ptr_table_base` | MSDU-info ring pointer table base (device address) |
| 0x4004001C | `shuangta_rx_host_init_dscr_queue` → `hal_set_rx_data_buff_len` | norm[15:0] / small[31:16] RX buffer lengths |
| 0x40040020 | same → `hal_set_rx_norm_data_free_ring_addr` | normal free-ring base |
| 0x40040024 | same → `hal_set_rx_small_data_free_ring_addr` | small free-ring base |
| 0x40040028 | same → `hal_set_rx_data_cmp_ring_addr` | completion-ring base |
| 0x4004002C / 0x30 / 0x34 | same → `hal_set_rx_*_ring_size` | ring sizes (bits 11:0) |
| 0x40040048 | `shuangta_host_chip_irq_init` → `hal_set_host_intr_mask` | **host interrupt mask = 0xFFFFFCC1** |
| 0x400401B0 | `shuangta_host_chip_irq_init` → `hal_set_cfg_intr_mask_host` | cfg interrupt mask = 0x1F (this is the 0x1B0 shadow word, not a live RX word) |
| 0x40048010 / +0x14 / +0x18 | `shuangta_to_hmac_set_txbf_ht_matrix_buffer` → `hal_set_ht_matrix_buffer_{pointer,step,num}` | TXBF HT-matrix buffer (WID/alg path) |
| 0x40048618 | `shuangta_set_cca_nav_bypass_*` → `hal_set_cca_nav_bypass_*` | CCA/NAV bypass config (WID/alg path) |
| PHY blocks (0x4008xxxx…0x400Dxxxx, out of window) | `shuangta_set_lmi_*`, `shuangta_init_spectral_param_defaults` → `hal_set_cfg_lmi_*` / `hal_set_psd_*` | LMI event/PSD/PSD-FFT PHY config |

**Caveat on the phantom RX rptr/wptr words:** the `hal_set_rx_*_ring_{wptr,rptr}` functions
exist in the module (they write +0x38/+0x3C/+0x40/+0x4C/+0x50/+0x54 of the 0x40040000 block) but
have **no callers in the pinned module** (whole-dump caller scan: definitions only) [V]. The
active RX ring publication in the vendor path therefore goes through the *live bank* pointers,
not the cfg-bank wptr/rptr words — matching our driver's committed decode ("0x4004004C/50/54
stay 0; the live bank carries the real rptrs", `hi5622_rx_live.h`) [V\*]. The host-interface
block's active writes are the init-time base/size/buff-len/mask/status ones listed above.

### 2.3 `hi5622v100_wifi.ko` — MAC live bank 0x40050000 [V cache / I writer]

`shuangta_rx_host_init_dscr_queue` caches three pointers into the live bank in its device struct:
`[dev+0xa4] = 0x40050000+0x08`, `[dev+0xf4] = 0x40050000+0x0C`, `[dev+0xc8] =
0x40050000+0x10` [V, decompiler cross-check]. Those are the normal/small free-ring producer
pointer, the completion-ring producer pointer and one further ring pointer; the vendor's DP
paths write them as the ring pointers move [I — the exact store sites are in the RX/DP worker
paths whose decompiler renderings do not carry the store through the cached pointer in a
recognisable form; the caching and the pointer roles are [V]]. No accept/filter/mode word is in
this block.

### 2.4 `hi5622v100_plat.ko` — PCIe glue writes in the window [V]

| target CA | writer | operation / value |
| --- | --- | --- |
| 0x40002210 | `pcie_main_init` (.text+0x98c) | RMW: `(v & 0x3F) | 0x180`, one early PCIe-init write (dsb/arm_heavy_mb around it) |
| 0x4003A200 | `shuangta_pcie_enable_remap` (.text+0x1ae60) | write 1 — inbound-remap enable |
| 0x40039220 / 0x400392D0 / 0x40039A20 / 0x40039AD0 | `shuangta_pcie_l1ss_set` / `_clear` | RMW set/clear of L1SS control bits (PCIe PM paths) |
| 0x40000554 / 0x400005BC | `pcie_l1ss_dev_pinmux_set` | RMW pinmux fields (L1SS) |
| 0x40039010 / 0x40039014 / 0x400392D4 / 0x400392F0 | `hcc_msg_tx` / `hcc_queue_post_msg` via the VAs mapped by `shuangta_pcie_msg_reg_map` | HCC host↔device doorbells/message registers (0x400392F0 is the never-write contract word) |
| 0x4003A000 + 0x00/0x08/0x10/0x14/0x18/0x28 (SR, channel offsets 0x400/0x450/0x4A0) and +0x30/0x34/0x38/0x3C (DR, 0x590/0x5E0/0x630/0x680) | `pcie_ete_sr_reg_init` / `pcie_ete_dr_reg_init` + the ETE runtime producer/consumer path | ETE ring enable/control/base/depth/pointer words (the device ETE register block is CA 0x4003A000) |

The HIF message registers at CA 0x40101438/0x40101414 (MAC-side) are also mapped/written by the
HCC path but lie outside the task window (0x4010xxxx > 0x4006FFFF).

### 2.5 intc 0x40160000 [V]

**No host write exists and none can exist.** (a) CA 0x40160000 lies outside the vendor's
inbound region 3 (BAR0 0x3B8000–0x4D7FFF ↔ CA 0x40000000–0x4011FFFF), so
`oal_pcie_devca_to_hostva` cannot map it (the module's own region bound check would fail);
(b) neither module contains a real materialised 0x4016xxxx constant (the only raw dword hits are
unaligned instruction/ksymtab bytes; the address is never an aligned immediate or table word);
(c) the firmware owns the event controller (ROM S1 writes 0x40160100/0x40160104 during boot
[V\*]). Our transport explicitly refuses such CAs and documents the block as not host-visible
[V\*: `hi5622_contract.h`, `transport.c`].

---

## 3. FOCUS — RX accept / filter / classification words: vendor vs ours

The task's focus registers, checked against both modules with the full-store census (all
descriptor-slot stores, all `hal_set_*` device-base stores, all accessor call sites):

| register | vendor host writer? | ours (default ladder) | could it gate UNICAST mgmt RX vs broadcast? |
| --- | --- | --- | --- |
| 0x40042050 / 0x40042054 (band0), 0x40062050/54 (band1) — chain mode/status pair | **NONE** [V]. No descriptor slot access at +0x50/+0x54; no `hal_set_*` device-base write at +0x50/+0x54; no CA-relative accessor call reaches that block+offset. | no default write. Bench-only knob `mode_words` writes 0xFFFFFFFF/0xFFFFFFFF (BAR0 0x3FA050/54, `hi5622_cfg80211.c`) — **ours-only experiment, not vendor parity** [V\*] | plausible in principle (word pair sits in the chain block) but since the vendor never writes it, a host-side difference here is not vendor-derived; the value is MAC/firmware-owned |
| 0x400420EC / +0xF0 / +0xF4 / +0xF8 (band0), 0x400620EC.. (band1) — per-chain address entry pairs | **NONE** [V]. Same evidence: the chain block 0x40042000 is written by the vendor only at +0xA8/+0x910/+0x924 (test mode). The pairs are programmed by the firmware/MAC hardware. | no default write. Bench-only: `bar0write4 0x403FA0F4/0xF8` in `build/lineA-box.sh` (gated PAIRB) and the `chain2` sysfs knob (writes 0x400440EC..F8) — **ours-only experiments; the chain2 fire's readback did not change** (round 243/244 class-A) [V\*] | yes in principle (this is the MAC address filter), but the vendor proves the host does not own it; host writes to this block appear ignored by the device, so the lever is firmware-side (Track B) |
| per-band RX enable / accept-all / filter-mode word in 0x4004xxxx/0x4006xxxx | **NONE** [V]. No such offset is written by any descriptor-slot store or `hal_set_*` device-base write; no runtime CA matches a block+offset form. | none | any real gate here would be firmware/MAC-owned |
| user-table / promiscuous bit | **NONE** [V] (same census) | none | as above |
| host-written RX classification config | **NONE** [V]. The only "classification" word the firmware consumes is the RC config class nibble at 0x400002CC bits 9–12 (§4); no host module writes it. | none | yes it gates the class, but neither vendor nor we write it from the host — see §4 ranking |
| 0x40040044 / 0x40040048 — host-MAC interrupt status/mask | yes: W1C clear + mask; **mask value 0xFFFFFCC1** at chip IRQ init [V] | yes: `dp_rings.c` models DP_MAC_REG_INT_STATUS (W1C) and INT_MASK 0xfffffcc1 [V\*] | gates ALL host RX delivery (not unicast-specific); if wrong, probes would drop too — probes are delivered, so this is not the delta |
| 0x40040000+0x00/04/10/1C/20/24/28/2C/30/34 — TX/RX ring descriptors | yes (init) [V] | yes: `dp_rings.c` DP_MAC_REG_* model implements the same register set [V\*] | ring delivery (all frames), not a unicast filter |
| 0x40050008 / 0x4005000C / 0x40050010 — live-bank ring pointers | pointers cached by the driver; the DP paths move them [V/I] | our driver decodes the live bank and its `rx_arm`/drain path reads these; no unicast filter | ring flow (all frames) |
| 0x4004A000 / +4 / +8 — CSI buffer config | yes, only if CSI is enabled [V] | none | not an RX accept gate |
| 0x400420A8 / 0x40042910 / 0x40042924 — TX FCS/PSDU error injection | yes, test-mode/WID paths [V] | none | TX test mode, not RX accept |

**Verdict for the focus:** the vendor host stack contains **zero** writes to any RX
accept/filter/classification word in the band MAC blocks. The modes/status pair and the
per-chain address entries are not host-programmed by the vendor at all. Our bench-only writes to
those words are hypotheses, not vendor parity. Therefore **no host register delta exists that
could gate unicast mgmt RX forwarding vs broadcast forwarding** — the difference must be in the
state the firmware programs into the MAC filter / the per-frame descriptor flags (Track B/C).

---

## 4. The Lead's RC-config target: 0x40000280–0x40000300 (incl. 0x400002CC)

### 4.1 Host modules: no writer [V]

`tools/rcblock_scan.py` (raw dword scan of every content section + movw/movt formed-constant
scan over every sized function + the full accessor call-site census) over both modules:

* **wifi.ko:** no raw dword and no movw/movt-formed value in 0x40000280–0x40000300 anywhere
  (the only raw hit is a byte coincidence inside `.rel.text`, addend field — not a code
  reference). All 63 `oal_pcie_devca_to_hostva` call sites resolve to: the two read-only dump
  windows (0x40000000/0x40002000/0x40003000/0x40004000/0x40030000/0x40031000/0x40039000/
  0x40039800/0x4003A000/0x40100000/0x40101000/0x40108000/0x40109000/0x4010A000/0x4010C000/
  0x4010D000/0x4010E000/0x40110000/0x40114000), the descriptor-table fillers (the 10/16-CA
  tables above), and runtime device-RAM addresses (MSDU ring tables, RX descriptors). **No CA
  in 0x40000280–0x40000300 is ever mapped.**
* **plat.ko:** the only RC-block words referenced are `.rodata+0xcc8 = 0x400002D4` and
  `.rodata+0xce8 = 0x400002A8` — entries of the `.rodata+0xcb0` link-down save table (pairs of
  {offset, CA} for 0x40004208/0x40039224/0x40039A24/0x400002D4/0x4000500C/0x40101230/
  0x40101234/0x400002A8/0x4000505C/0x40005060/0x40004110). The consumers are the exception
  save/status paths, which **read** each mapped word (instruction-level check of the
  `exception_handler` / `exception_pcie1_link_down` accessor sites: map then ldr, no store) into
  the crash file; `exception_pcie1_link_down` also reads 0x400002A8 (chip id/status) and
  0x40039A24. No store to 0x40000280–0x40000300 exists in plat.ko, and **no reference of any
  kind exists to 0x400002CC/0x400002C4/0x400002C8/0x400002D0**.

### 4.2 Firmware + mask ROM: no writer [V]

* `FIRMWARE.bin`: exactly seven raw dwords equal 0x40000280 (CA 0x40D84, 0x40DE8, 0x41374,
  0x45918, 0x4719C, 0x4761C) plus one 0x40000300 (CA 0x4591C). All are Thumb pc-literal pools;
  all ten pc-relative references were resolved (CA 0x40D60, 0x40DC0, 0x40EFA, 0x41078, 0x41284,
  0x458BE, 0x458C2, 0x46F84, 0x4712E, 0x475F0) and every use is a **read**:
  - chip-type dispatch: `ldr rX,[base+0x28]` (= u32[0x400002A8]) then `uxtb` (CA 0x40D60);
  - the init-time RX template packer (CA 0x46F84 main / 0x475F0 variant 0x4752C for chip
    type 3): `ldr rX,[base+0xNN]` for template fields — at CA 0x47586 the 4-byte load
    `ldr r3,[r2,#0x4C]` = u32[0x400002CC], then `ubfx #9,#4` stores to the template byte
    [0x16FBB8+0x1F] (class) and `ubfx #1,#4` to +0x1D (fwd flag). **No store to the block
    anywhere in the packer windows or the other reference windows**;
  - the copy-out loop at CA 0x458CC (base 0x40000280, end 0x40000300) reads words into a RAM
    buffer; its stores go to the RAM buffer, not the block;
  - CA 0x41284: boot init reads base+0x20 (0x400002A0/A4 words) into a scheduler object;
  - no `movw/movt` forms any 0x40000280–0x40000300 value anywhere in the Thumb stream;
  - no literal dword 0x400002C4/C8/CC/D0/D4/D8/F0 anywhere in the image.
* **ROM** (`rom16k.bin`): zero references to 0x40000280/0x400002A8/0x400002C4/C8/CC/D0/D4.

**So the class word 0x400002CC (live read 0x00004F2E, class nibble 7) has no writer in any
software artifact we hold: not the vendor host stack, not the firmware, not the ROM.** It is the
chip's power-on/strap default (consistent with the classgate3 C1/C3 conclusion, now re-derived
independently at instruction level including the packer itself).

### 4.3 The only host-programmable writer that *can* reach it: H2D "regwrite" [V module+fw / V\* capture]

* Host side: the vendor module carries two dead wrappers that send g0-id1 key **0x014d**
  (`hmac_config_reg_write` @0x15fa88 and `wal_config_reg_write` @0x13b6b8); a relocation-aware
  caller scan finds **no call site** for either — they are WID-ops-table entries reachable only
  through the vendor private-ioctl/WID dispatch. `hmac_config_reg_info`/`wal_config_reg_info`
  send key 0x014c (read).
* Body encoding: the vendor WAL source in this notebook
  (`wifi-algcfg-slice/vendor/hi3881-wal/wal_hipriv.c`) documents the same command family as a
  **text command**: `regwrite [32/16] [addr] [val]` ("写寄存器: regwrite [32/16] [addr] [val]"),
  sent as WLAN_CFGID_REG_WRITE with a NUL-terminated parameter string.
* Firmware side: table-A entry 105 (key 0x014d) → handler CA 0x42284. Instruction-level: it
  string-compares the command words, enforces 4-byte alignment (`addr & 3` check at CA 0x42358,
  error path for unaligned), then **stores the parsed value to the parsed address** (CA 0x4237A
  `str r2,[r3]`). The same handler family covers 16/32-bit writes. This is a genuine
  host-requested *device register write* primitive executed on the firmware's internal bus.
* **But it is post-boot** (H2D config messages are processed after the firmware reached its H2D
  service state; the class template is packed during SMAC RX init in the boot path), **and the
  stock never uses it**: the 86.5 s stock H2D capture contains no 0x014d (or 0x014c) record
  [V\*, `wifi-stock-h2d-census`], and the vendor module's AP-lifecycle send set (A1) has no
  reg-write.

### 4.4 Verdict + ranking for the Lead

**No vendor host-stack write to the RC config block exists — not before firmware release, not
after.** The request's decision branch ("if the vendor host writes it …") is therefore not
taken; no pre-release vendor write site/value/timing can be quoted because there is none.

Ranked remaining options:

1. **[most likely] Hardware power-on/strap/efuse default (no software writer).** The value is
   identical on every boot that does not have a writer; the class nibble 7 and the pool nibble at
   0x400002C4 (live 0x7298) look like strap-sampled nibbles. The "vendor stock boot gets class 1"
   premise is *not established by any artifact we hold* — the vendor runs the same firmware
   (same packer reads the same default) and neither its driver nor its boot code writes the word.
   This points back to Track B: either the class hypothesis is incomplete, or the stock path has
   a hidden component we do not hold (bootloader/strap GPIO before chip release).
2. **[testable, one new host-side lever] H2D regwrite (g0 key 0x014d) to 0x400002CC.** The only
   host-programmable path to the word (the BAR0/inbound path is observed write-ignored; the
   firmware-bus write might not be). It can only matter if the SMAC RX template is re-packed
   after boot (e.g. on band start / channel change) — [U]; if it is init-only (the classgate3
   model), the write lands too late and the experiment fails closed. The same primitive can also
   write the template byte/dword in firmware RAM, but that is riskier.
3. **[deterministic fallback, already developed] Firmware patch PD5** forces the class byte to 1
   at the packer (`wifi-fw-class-patch`, replaces the `ubfx` at CA 0x47588). This does not
   depend on any host writer and is the only route guaranteed to change the packed class.

---

## 5. Delta table (register, vendor writer+value, ours, gate?)

"Ours" = `/home/shibbityshwab/stockparity/tree` default stock-parity ladder
(`build/lineA-box.sh`). Bench-only sysfs knobs/bar0write steps are marked (ours-only experiment)
and are NOT fired by the default ladder.

| register | vendor host writer + value | ours | unicast-vs-broadcast gate? |
| --- | --- | --- | --- |
| 0x40042050/54 (band0), 0x40062050/54 (band1) | **none** (firmware/MAC-owned) | none in default; bench `mode_words` = 0xFFFFFFFF/0xFFFFFFFF (ours-only) | possible in principle; not a vendor-vs-ours host delta |
| 0x400420EC/F0/F4/F8, band1 +0x20000 | **none** (firmware/MAC-owned; pairs observed correct live) | none in default; bench `chain2` knob + `bar0write4` pair-B (ours-only, did not take) | yes in principle; host not the owner — Track B |
| per-band RX accept/filter/user-table/classification word | **none** | none | firmware-owned |
| 0x40040044 / 48 int status/mask | W1C + mask **0xFFFFFCC1** | `dp_rings`: W1C + 0xfffffcc1 | all RX (not unicast-specific) — parity ok |
| 0x40040000+0x00/04/10/1C/20/24/28/2C/30/34 ring descriptors | base/size/buff-len/pointer writes at RX init | `dp_rings` DP_MAC_REG_* equivalent | all RX — parity ok |
| 0x40050008/0C/10 live-bank ring pointers | driver-cached pointers, moved by DP paths | decoded/published by `hi5622_dp_txrx` | all RX — parity concept |
| 0x4004A000/4/8 CSI | yes when CSI enabled | none | no |
| 0x400420A8/910/924 test-mode/error-injection | yes in test/WID paths | none | no (TX test mode) |
| 0x40048010/14/18 HT-matrix, 0x40048618 CCA bypass | yes in WID/alg paths | none | no |
| 0x400002CC (RC class/fwd source) | **none** (host), **none** (firmware/ROM) | none | yes the class gate, but no writer owned by either side |
| 0x40039010/14/2D4, 0x4003A000+ ETE, 0x40039220.., 0x40000554/5BC, 0x40002210, 0x4003A200 | plat.ko PCIe glue/HCC/ETE writes (values in §2.4) | ETE + message regs: parity (`hi5622_contract.h` CA_* map); L1SS/pinmux/early-init: host-PCIe layer (not our driver) | no RX filter |
| 0x40160000 intc | **none; unreachable** (outside inbound region 3) | refuses | no |

---

## 6. Proposed change / fire recipe

**No default-ladder driver change is justified by this census** (there is no host-written RX
filter delta to match). The one honest host-side experiment this census newly identifies is the
**H2D regwrite** route for the RC class word; it is fail-closed and cheap to gate:

* **Change (default-off, module param `rc_class_regwrite=0`):** after the ready-pair gates pass
  and before any AP/band start, post one g0-id1 config event **key 0x014d** whose body is the
  vendor WAL text command `regwrite 32 400002cc 00000200` (sets the class nibble bits 9–12 = 1,
  preserves bits 1–4 fwd source and all other fields; body length = strlen+1, matching the
  vendor WAL carrier). Fail-closed gates: (a) param set and the live read of CA 0x400002CC
  through the driver window is non-zero and its class nibble `(v>>9)&0xF != 1`; (b) ready pair
  1/1/1 and mask 0; (c) exactly one post per load; (d) never retry after a firmware fault and
  never re-post on a failed stimulus; (e) never write CA 0x400392F0; (f) never read the RC misc
  window 0x10161000; (g) never use /dev/mem for the write. Log the exact posted bytes, then
  **never judge by reading the register back** (the host read view is write-decoupled) — judge by
  the delivered-frame class + g1 id 0x0d delivery.
* **Timing:** the write must be posted as early as the H2D channel is serviceable (before the AP
  plan), and the verdict is only meaningful on a boot where the template was packed *after* the
  write — if the firmware does not re-pack per band start, the write cannot affect the current
  boot (this is the experiment's own falsifier).
* **Fire (attended, read-only unless the param is armed):** standard fail-closed boot ladder on
  endpoint 0000 (prepare/upload/verify/seed/hcc_arm/hcc_loop/release 0x5A5A), then arm
  `rc_class_regwrite=1` and post the regwrite before the AP steps; stimulus = the pinned client's
  auth; verdict = `dmesg | grep "mgmt RX delivered"` subtype set (0x0B must appear) + the ap_mlme
  wire counters + the P24 counter ladder. This is a *new* test: all prior class attempts wrote
  through BAR0//dev/mem and are known to leave the read view at 0x4F2E; none exercised the
  firmware-bus writer.
* **Deterministic fallback:** if the H2D write cannot matter (init-only template), use the
  firmware PD5 patch (class byte forced to 1 at the packer) — Track A-4 does not propose it for
  the bench because it changes the firmware image, but it is the only guaranteed route.

**Not proposed:** any module parameter that writes the mode/status pair, the chain address
entries or the MAC accept words from the host — the vendor never does, and the bench evidence
(chain2/pair-B readback unchanged) says the device ignores host writes to that block.

---

## 7. Limits / what remains [U]

1. **Live-bank 0x40050000 writer sites [I]:** the vendor caches pointers to +0x08/+0x0C/+0x10
   [V]; the exact store instructions that move them are inside RX/DP worker paths not rendered
   through the cached pointer in the decompiler. This does not affect the RX-filter verdict (no
   filter word in the bank) but the writer list is not instruction-pinned.
2. **RC class word provenance [U]:** whether the stock vendor boot's RC word differs (strap/
   bootloader/GPIO path we do not hold) or whether the class hypothesis is incomplete. No
   software writer exists in the artifacts; a stock-side read of 0x400002CC on the pair-A boot
   (read-only, attended) would settle whether the default is 7 on stock too.
3. **H2D regwrite body/[U]:** the exact g0-id1 body framing for key 0x014d in this firmware
   (text command length/nul and whether it is the WAL `write_msg` header or the bare text) is
   derived from the sibling vendor WAL source, not from a captured 0x014d record (none exists).
   One host-only encode test against the firmware handler's string-compare order would pin it.
4. **Template re-pack [U]:** whether the init-time template at 0x16FBB8 is re-packed on band
   start/channel change (this decides whether a post-boot regwrite can matter) — Track B/C.
5. **PHY beyond the window [V]** but not enumerated offset-by-offset: PHY block writes are
   outside 0x40000000–0x4006FFFF; only the families are listed.

---

## 8. Regeneration

```bash
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-emission-control/next/trackA
KO=rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
PL=rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_plat.ko

# pins
sha256sum "$KO" "$PL"   # de78ec07...9521 / 6f2eac41...c491

# 1. full wifi.ko store census (abstract interpretation over descriptor slots)
$PY $T/tools/regwrite_census.py --ko "$KO" --json $T/evidence/wifi-ko-writes.json \
    > $T/evidence/wifi-ko-writes.txt
#    expect 21 stores in 13 functions; every CA in the output is a device register write target

# 2. RC-config block census (modules + firmware + ROM): raw dwords, movw/movt, pc-literals
$PY $T/tools/rcblock_scan.py > $T/evidence/rcblock-census.txt
#    expect: no writer in either module; plat.ko table words 0x400002d4/0x400002a8 only;
#            firmware 10 pc-literal refs all reads; 0 formed constants; ROM 0 refs

# 3. plat.ko glue-write direction (instructions quoted in evidence/plat-ko-glue-writes.txt)
OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
$OBJ -dr --start-address=0x704  --stop-address=0xa24  "$PL"   # pcie_main_init (0x40002210)
$OBJ -dr --start-address=0x1ae3c --stop-address=0x1aeb8 "$PL" # enable_remap (0x4003a200)
$OBJ -dr --start-address=0x1ac2c --stop-address=0x1b040 "$PL" # L1SS set/clear
$OBJ -dr --start-address=0x1b1a0 --stop-address=0x1b2a4 "$PL" # msg reg map
$OBJ -dr --start-address=0x10328 --stop-address=0x1040c "$PL" # link-down read only
$OBJ -dr --start-address=0x14a48 --stop-address=0x14b00 "$PL" # ETE SR reg init
$OBJ -dr --start-address=0x1483c --stop-address=0x148f0 "$PL" # ETE DR reg init

# 4. firmware packer reads of the RC word (instruction level)
$PY - <<'EOF'
import struct
d=open('/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin','rb').read()
BASE=0x40000
# literal pools holding the RC base / end
for ca in (0x40d84,0x40de8,0x411d4,0x41374,0x45918,0x4591c,0x4719c,0x4761c):
    print(hex(ca), hex(struct.unpack_from('<I', d, ca-BASE)[0]))
EOF
# then disassemble CA 0x46F80-0x47140 / 0x47500-0x47660 (Thumb) and check every [r2,#off]
# access is ldr, not str (the packer windows)

# 5. the H2D reg-write path (dead senders + firmware handler)
$PY $T/tools/grab.py hmac_config_reg_write wal_config_reg_write hmac_config_reg_info
$PY $T/tools/callgraph.py callers hmac_config_reg_write wal_config_reg_write
$PY $T/tools/fw_entry.py 0x014d     # -> table A entry 105, worker CA 0x042284
grep -n 'regwrite' opensource/docs/incoming/wifi-algcfg-slice/vendor/hi3881-wal/wal_hipriv.c
```

---

## 9. Artifacts written

| path | content |
| --- | --- |
| `next/trackA/A4-regwrite.md` | this report |
| `next/trackA/claims.json` | machine-readable claims |
| `next/trackA/tools/regwrite_census.py` | descriptor-slot/accessor store census (wifi.ko; accessor census works for both modules) |
| `next/trackA/tools/rcblock_scan.py` | RC-block census across modules + firmware + ROM |
| `next/trackA/evidence/wifi-ko-writes.{txt,json}` | the 21-store census + descriptor tables |
| `next/trackA/evidence/rcblock-census.txt` | the RC-block census (modules/firmware/ROM) |
| `next/trackA/evidence/plat-ko-glue-writes.txt` | plat.ko glue-write instruction evidence |
