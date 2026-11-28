# lsw-tables — the internal LSW switch table formats, decoded

**Lane:** `lswtables` (host-only RE; **no router contact, no register write, no git**).
**Date:** 2026-11-28 (repo clock). **Status:** deliverable, host-only static RE.
**Fixture:** the vendor LSW kernel modules in the local, gitignored `rootfs-2.4.15/lib/hisilicon/ko/`
tree (and the byte-identical `rootfs-2.5.24` copy) — never copied into the repository.
**Outputs:** this document set, plus the reusable format codec
[`tools/lsw_tables.py`](tools/lsw_tables.py) (self-testing, no vendor bytes).

This lane closes the residue the `soc-port` lane left as hardware-only [U] work:

> "LSW L2/VLAN/ACL/IFC table formats [U], the per-frame egress selection [U],
> the LSW queue handle [U]"

## What was decoded (short form)

| # | item | result | grade |
| --- | --- | --- | --- |
| 1 | **L2 MAC table** | There is **no software writable L2 MAC table** in this build. The complete synthetic-address census of every module shows *zero* writes to the L2 window (id 1, `0x12180000`); the only L2 accesses in the whole vendor module set are the DFX counter reads at `l2+0x40000..0x4001c`. MAC learning is a **software FDB** in the CFE layer that is then installed as an **IFC/ACL flow** (`hi_cfe_lrn_l2_add` → `hi_adp_flow_add`), not as an L2 row. The hardware L2 block is a self-learning search engine that software only observes (counters `port_move`, `age_drop`, `sport_clash`, `search_ok_mc`, `search_fail_mc`). | [V] absence + [V] call-path; L2 HW row format [U] and not software reachable in this build |
| 2 | **VLAN table** | The tag-action table: table-manager id `0x708` "tagact", 63 entries, 12-byte key/data; hardware row = **`pub` window (`0x12480000`) + `0x54000` + id*16**, two meaningful words (outer tag word0, inner/action word1), TPID index from `0x8100/0x88a8/0x9100`, tag op in word1 bits 14:12. Full bit layout in [TABLE-FORMATS.md](TABLE-FORMATS.md) §4. | [V] layout/code shape; op/`tag_type` semantics [I/U] |
| 3 | **ACL** | The ACL is the **IFC classifier**: a 20-byte match key over up to **3 field slots** with (field id, operator, value, mask) each, plus `igr_bitmap`; 44-entry field-id enum recovered; operator enum `{=, !=, <, >=}`; action word with `car_id/car_en/pq/pq_en/statis_idx`. Written through the ifc command engine (`ifc+0x120`, data `ifc+0x138..0x148`), action through the 16-byte action RAM at `ifc+0x50000`. §3. | [V] full bit layout + field enum; match semantics of `mask`/`map_pri`/`label` [I] |
| 4 | **IFC (ingress flow classification)** | Same table as #3; the vendor's default seed entries 1..8 (ids 0..8 reserved, table-manager base id = 9, 119 entries) and the CFE-side builder (`hi_cara_intf_set_stat`: per-interface rule with `igr_bitmap = 1<<port`, `frm_type`/`tag_type`/`l4t` match fields, action `statis_idx`/`car`) are decoded. §3.5-3.6. | [V] code shape; some seed fields [U] |
| 5 | **Egress selection (per frame)** | **The LSW is written zero times per frame** (census). The egress identity is carried by the PIE 32-byte TX descriptor: `request[8..11]` = the MAC netdev's 8-byte `desc8` word pair, `request[14] bits 7:4` = the **queue handle**, `request[16]` = per-netdev byte, plus length at `request[24..27]`. Init-time the egress path is programmed by the qid maps (`opp+0x42800/0x43800`), the EQM queue-manager tables (19/16/17/32/34/35/37) and the EPS channel map. What the engine does with the descriptor port vs. the qid on a frame is **still not software-answerable** — it needs a bench trace. §5. | [V] call sites + descriptor layout; selection rule [U] (bench) |
| 6 | **Queue handles** | The per-port PIE context word 0 is the queue handle (`hi_net_queue_hook` stores `hi_dev_queue_enable` at context+0x24; `hi_net_dev_xmit` passes `context[0]` into the TX request). **Nothing in the vendor stack ever writes it**: it is 0 in the shipped build, so the TX descriptor's queue-handle field is 0. The real queue state is the LSW port→qid run (8 qids/port, qid 0 unused) + the DP 46×56-byte port table + the per-qid EQM records. §6. | [V] |

## Files

| file | content |
| --- | --- |
| [TABLE-FORMATS.md](TABLE-FORMATS.md) | the format reference: table-manager layer, IFC/ACL, VLAN tag action, L2/FDB, queue/EQM tables, PIE TX descriptor + egress |
| [REGISTERS.md](REGISTERS.md) | window map, every decoded table base/stride, the two indirect engines, the register/DFX-counter census |
| [DRIVER-IMPLICATIONS.md](DRIVER-IMPLICATIONS.md) | what a clean-room upstream LSW driver needs, what it must not assume, and the validation plan |
| [EVIDENCE.md](EVIDENCE.md) | fixtures, tools, exact repro commands, artifact layout, [V]/[U] grading |
| [tools/lsw_tables.py](tools/lsw_tables.py) | clean-room codecs (IFC key/action, VLAN tag row, qid maps, EQM command word, sht record) with a synthetic self-test |

## What this lane did **not** do

- No router/network/UART/TFTP/flash contact; no register read or write; nothing was executed on the LSW.
- No GPL/vendor source was found in the repository (`grep` for `hi_lsw`/`lsw_pfe` sources: only our own
  clean-room patches and prior lane artifacts exist). The decode is from the shipped modules.
- No vendor binary, object, disassembly or decompiled C is copied into this repository. The static
  artifacts (decompiled C, `.dis`, strings) live only in the local scratch tree
  `/home/shibbityshwab/lswtables/` and are gitignored-by-location, not tracked.
- `LSW-SPEC.md` itself was **not edited** (outside this lane's write scope). The corrections it should
  take are listed at the end of [EVIDENCE.md](EVIDENCE.md) for the Lead to fold in.

## Reproduction

```sh
# toolchain and fixture (paths relative to the repo root; both are local-only)
TB=build/linux-kbuild/toolchain/bin
K=rootfs-2.4.15/lib/hisilicon/ko

# 1. symbol/section surface of the LSW modules
$TB/arm-none-linux-gnueabihf-nm -n $K/hi_lsw_pfe.ko > pfe.nm
$TB/arm-none-linux-gnueabihf-objdump -dr --no-show-raw-insn -j .text $K/hi_lsw_pfe.ko > pfe.dis

# 2. decompile the whole module (Ghidra headless; see TOOLING.md)
ghidra-headless /tmp/lswproj p -import $K/hi_lsw_pfe.ko \
  -scriptPath "$PWD/tools/ghidra" -postScript DumpFuncs.java /tmp/lsw_pfe.c -deleteProject

# 3. the codec self-test (pure format; no fixture needed)
python3 opensource/docs/incoming/lsw-tables/tools/lsw_tables.py
```
