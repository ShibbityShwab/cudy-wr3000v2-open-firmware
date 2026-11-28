# pie-dp-rev evidence log (host-only)

Local scratch: `/home/shibbityshwab/piedp/` (untracked; vendor-derived bytes are kept out of the
repository). Everything below is read-only static analysis of the fixtures named in the lane
README; no device was contacted.

## Fixtures

| file | sha256 |
| --- | --- |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_kpie.ko` | `333cb968eed464ebab89636fa31d9db43db2b5c2766417d3e380e4a827590072` |
| `rootfs-2.5.24/lib/hisilicon/ko/hi_kpie.ko` | same |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_acp.ko` | `c633a63517f2b64895a5fbc826166df03e708ed0c2310fa5c9352e7bda0b298c` |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_lsw_dp.ko` | `f0010305caf15c6da71981b7c4b51c7f9c0ce55c1911b0ca031a44892fdcd535` |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_lsw_pfe.ko` | `12ea9fcb90bef0b77f8ba54b4781f72de4af91b2a24c31d68813878212c49d1a` |
| `rootfs-2.4.15/lib/hisilicon/ko/hi_kmac.ko` | `3936719cfb403936c996ede7fefcc446e91cfc3d5d00a0369d1cb459fe31b544` |

## Commands used (reproducible)

```sh
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
T=build/linux-kbuild/toolchain/bin
K=rootfs-2.4.15/lib/hisilicon/ko

# symbols + sizes (four code generations per hi_pie_* function; v250 copies cited in the doc)
$T/arm-none-linux-gnueabihf-nm -n -S $K/hi_kpie.ko

# per-generation ops tables and the exact function pointers of the v250 table (0x118..0x178)
$T/arm-none-linux-gnueabihf-readelf -rW $K/hi_kpie.ko | grep -A80 'rel.rodata'
$T/arm-none-linux-gnueabihf-objdump -s -j .rodata $K/hi_kpie.ko

# the v250 RX/TX decode functions:
#   hi_pie_rx_get_desc@0xf14, hi_pie_tx_set_desc@0x11ac, helper FUN_00010fe8@0xfe8,
#   hi_pie_tx_send@0x3250, hi_pie_drv_xmit@0x42ac, FUN_00012918@0x2918,
#   hi_pie_rx_poll@0x4058, hi_pie_drv_rx_recv@0x3870, hi_net_rx_proc@0x6568,
#   hi_pie_reg_init@0x148c, hi_pie_rx_init_chan@0x1378, hi_pie_tx_init_chan@0x1334,
#   hi_pie_drv_init@0x4378, hi_pie_drv_rx_init@0x3ca0, hi_pie_drv_tx_init@0x3614,
#   hi_woc_drv_init@0x5658, hi_woc_drv_rx_set_desc@0x4a10, hi_pie_rx_interrupt@0x3f88
$T/arm-none-linux-gnueabihf-objdump -dr --no-show-raw-insn $K/hi_kpie.ko > ~/piedp/dis/kpie.dis
$T/arm-none-linux-gnueabihf-objdump -dr --no-show-raw-insn $K/hi_acp.ko   > ~/piedp/dis/hi_acp.dis
$T/arm-none-linux-gnueabihf-objdump -dr --no-show-raw-insn $K/hi_lsw_dp.ko > ~/piedp/dis/hi_lsw_dp.dis
$T/arm-none-linux-gnueabihf-objdump -dr --no-show-raw-insn $K/hi_kmac.ko  > ~/piedp/dis/hi_kmac.dis

# whole-module decompiler dump (Ghidra address = module offset + 0x10000)
ghidra-headless ~/piedp/ghidra proj1 -import $K/hi_kpie.ko \
  -scriptPath "$PWD/tools/ghidra" -postScript DumpFuncs.java ~/piedp/ghidra/kpie_dump.c

# the two helper functions used for interpretation checks (offsets, not a runtime test):
#   - struct sk_buff offsets for the *mainline* lab kernel (vendor layout differs by +0x74/+0x78,
#     see VENDOR-SKB-BRIDGE-PORT.md; the lane compiled offset probes in ~/piedp/km/)
#   - DT data: opensource/docs/soc/luofu-r116-pinned.dts pie node lines 1253-1269 (read only)
#   - measured register words: 2026-11-18 read-only inventory, quoted via PIE-DATAPATH.md section 4.5
```

## What was decoded here (delta versus PIE-DATAPATH.md)

1. v250 `hi_pie_rx_get_desc@0xf14` instruction-exact field map (status/flags/port/vport paths,
   summary layout, and the v300-only summary byte 8).
2. `hi_net_rx_proc@0x6568` behaviour: VLAN/tag private-skb extraction, the per-port/global hooks,
   and the **exception path re-injection through `ndo_start_xmit`**.
3. `hi_pie_drv_xmit@0x42ac` 32-byte request layout and `hi_pie_tx_set_desc@0x11ac` +
   `FUN_00010fe8@0xfe8` normal/TSO descriptor byte images; classifier `FUN_00012918@0x2918`
   (header parsing, IPv4 checksum zeroing, L3/L4 offsets, MSS/total length, VLAN/PPPoE class).
4. TX feature mask per generation (`0x110013` v250) and the per-CPU TX channel selection.
5. `hi_pie_reg_init@0x148c` exact write set; `0x3404` = per-channel IRQ-vector routing
   (live `0x1b04` decodes to ch0→0, ch1→1, ch4→3, ch5→2, ch6→1, ch7→0); live channel model
   2 wired RX + 4 WoC RX.
6. WoC/GRO channel model (same descriptors/registers; per-CPU pre-allocated skb pool; 0x80-byte
   WoC RX mapping) and the GRO register `0x3700`.
7. `hi_acp.ko` complete model (13 compatibles, event id 9 = pie, pre/gate/later attribute RMW,
   coherent-node inversion) + the exact DT values for the pie node + the v300-only kpie call site.
8. `hi_kmac.ko` desc8 build (`port`/`vport`, byte2 = lsw port, byte3 = lsw subport) and the
   `hi_lsw_dp.ko` `hi_dev_queue_enable` hook that programs the switch port→8-QID map but never
   the PIE context queue word.

## Held-out / open

See the reference doc section 10. Nothing here validates the descriptor images on hardware.
