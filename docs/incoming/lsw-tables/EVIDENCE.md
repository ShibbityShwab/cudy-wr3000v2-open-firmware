# Evidence — fixtures, method, artifacts, grading

**Lane:** `lswtables`, 2026-11-28 (repo clock). Host-only static RE; no device contact.

## 1. Scope discipline

- No router, network, UART, TFTP or flash contact; no register read or write; no code executed on
  the LSW.
- No git operation; no tracked text outside `opensource/docs/incoming/lsw-tables/`.
- **No vendor bytes in this repository.** The pinned vendor modules are local fixtures
  (`rootfs-2.4.15/lib/hisilicon/ko/`, gitignored). All disassembly/decompilation/strings artifacts
  were written to the local scratch tree `/home/shibbityshwab/lswtables/` and are not tracked.
  This document set contains only offsets, bit positions, field names, formulas and derived
  facts.
- `LSW-SPEC.md` was read but **not edited** (outside this lane's write scope); corrections are
  listed in §6 for the Lead.

## 2. Fixtures (sha256 for reproducibility; bytes are never published)

| module | sha256 | role |
| --- | --- | --- |
| `hi_lsw_pub.ko` | `4b934310…c800e5` | register layer + generic table manager |
| `hi_lsw_dp.ko` | `f0010305…dcd535` | queues/EQM/EPS/IPS, PIE hook |
| `hi_lsw_pfe.ko` | `12ea9fcb…c49d1a` | IFC/ACL, VLAN tag, flow tables, DFX |
| `hi_kcara.ko` | `e429ecd7…8f9922` | CFE↔PFE adapter (flow/intf/tag builders) |
| `hi_kcfe_pub.ko` | `06d038b2…e41604` | CFE service + ADP hook tables |
| `hi_kcfe_lrn.ko` | `87b6d806…b73731` | learning core (flow key compilation) |
| `hi_kcfe_lrn_l2.ko` | `c6c16e17…c976755` | L2 learning library (FDB → flow) |
| `hi_kcfe_lrn_mc.ko` | (see rootfs) | multicast learning |
| `hi_swa.ko` | `c43a9b79…a226ea` | switchdev/rootif glue (stub handlers) |
| `hi_kpie.ko` | `333cb968…590072` | PIE: TX request/descriptor, per-port context, queue hook |
| `hi_kmac.ko` | `3936719c…b544` | MAC netdevs (desc8 source) |

All are ARM32 relocatable ELF for `5.10.201 SMP mod_unload ARMv7`, GPL-declared, "Hisilicon Inc.",
**with full `.symtab`** (not stripped) — which is why the decode was tractable at function-name
granularity. `hi_lsw_pub`/`hi_lsw_dp`/`hi_lsw_pfe`/`hi_kcara`/`hi_kcfe_pub`/`hi_kcfe_lrn*`/`hi_swa`/
`hi_kpie` are the fixtures used; 2.4.15 and 2.5.24 copies are byte-identical (LSW-SPEC 2.2).

## 3. Method (reproducible)

```sh
TB=build/linux-kbuild/toolchain/bin
K=rootfs-2.4.15/lib/hisilicon/ko

# 1. surface
$TB/arm-none-linux-gnueabihf-nm -n -S  $K/hi_lsw_pfe.ko
$TB/arm-none-linux-gnueabihf-nm -u     $K/hi_lsw_pfe.ko    # cross-module imports
$TB/arm-none-linux-gnueabihf-readelf -s -S -r $K/hi_lsw_pfe.ko
$TB/arm-none-linux-gnueabihf-objdump -dr --no-show-raw-insn -j .text $K/hi_lsw_pfe.ko

# 2. whole-module decompilation (TOOLING.md's Ghidra flow; ~1-2 min/module)
ghidra-headless /path/proj_$m p -import $K/$m.ko \
  -scriptPath tools/ghidra -postScript DumpFuncs.java /path/$m.c -deleteProject
# modules decompiled: hi_lsw_pub, hi_lsw_dp, hi_lsw_pfe, hi_kcara, hi_kcfe_pub,
#                     hi_kcfe_lrn_l2, hi_kpie, hi_swa

# 3. data-table resolution (the format secret sauce): read the .data/.rodata
#    initialised structs with their R_ARM_* relocations applied, e.g. the table-manager
#    cfgs at hi_lsw_pfe .data+0x68 (5 records of 0x38: id + 52-byte cfg), the module-id
#    table, and the .rodata pointer tables used by ifc_dump (field names) and tag_dump.
#    The helper used is /home/shibbityshwab/lswtables/elfdump.py (local; pyelftools).

# 4. counter census: pair each hi_lsw_read(addr) with the following hi_dfx_print() text in
#    the decompiled DFX dump functions (script output: dfx-counter-map.txt, 133 rows).

# 5. format codec self-test (tracked, no fixture needed)
python3 opensource/docs/incoming/lsw-tables/tools/lsw_tables.py
```

## 4. Local artifacts (scratch tree, not tracked; regenerable by §3)

```
/home/shibbityshwab/lswtables/
  dis/            objdump -dr of the modules (.dis)
  str/            strings -a -t x of the modules
  nm/             symbol-name lists
  gh/*.c          Ghidra decompiled modules (the main working set)
  gh/*.proj_*     Ghidra project dirs (deleted by -deleteProject)
  elfdump.py      ELF struct/reloc resolver (pyelftools)
  dfx-counter-map.txt  the 133-row address→counter-name map
  README-artifacts.txt (see below)
```

The decompiled C is *derived* vendor content. It stays in the local scratch tree only; it is not
in the repository and must not be pasted into tracked files (publish boundary, `PUBLISH.md`).

## 5. Evidence grade per claim

| claim | grade | artifact |
| --- | --- | --- |
| window ids/DT map | [V] | probe registration loops + module-id tables, LSW-SPEC 5.2; re-checked by access census |
| synthetic addressing + tab128 primitives | [V] | `hi_lsw_pub!hi_lsw_read/write/read_tab128/write_tab128` decompiled |
| table-manager cfg layout, hash/direct, aging | [V] fields; [I] semantics | `hi_tab_mgr_create`/`alloc_hash_unlock` + static cfgs resolved |
| table catalogue (ids/names/sizes/callbacks) | [V] | static cfg arrays (PFE pub_init/ifc_init, DP queue_init, mcc init) |
| IFC 24-byte data layout, field-id/operator enums, key word packing, action word | [V] (layout), [I] (mask/op semantics) | `ifc_write`, `ifc_dump`, `.rodata` tables |
| IFC seed entries 1..8 | [V] values from the init builder; [I] meaning | `hi_pfe_ifc_init` |
| VLAN tag attr + hw row layout | [V] | `tag_write`, `tag_dump`, `hi_tpid_get_idx` |
| tag op semantics | [U]/[I] | needs bench/GPL |
| L2: no software write path; learning→flow | [V] absence + [V] call path | full access census + `hi_cfe_lrn_l2_add` / `hi_adp_flow_add` chain |
| L2 hardware table format | [U] | not software-reachable in this build |
| qid map formulas/values | [V] | `qid_map_set`; matches the 2026-11-18 measurement (LSW-SPEC 7.3) |
| EQM engine addresses/cmd word | [V] | `hi_eqm_write_tab`/`read_tab` |
| queue handle = PIE ctx word 0, never written | [V] | `hi_net_queue_hook`, `hi_net_dev_probe`, `hi_net_dev_xmit`, `hi_pie_drv_xmit` |
| PIE TX request field map | [V] | `hi_pie_drv_xmit` disassembly (register writes + store offsets) |
| per-frame egress rule | [U] | not software-visible; bench item |
| DFX counter address→name map | [V] | decompiled dump functions |

## 6. Corrections/additions for LSW-SPEC.md (for the Lead to fold in; file not edited here)

1. **§8.2 IFC**: the classifier row encoding is now decoded (TABLE-FORMATS §3). It is a 20-byte
   key over **3** (id, op, value, mask) slots — not ~40 independent fields — plus a separate
   4-byte action word written through a 16-byte action RAM. The 44-entry field-id enum and the
   `{=, !=, <, >=}` operator enum come from `.rodata` tables, not just dump strings.
2. **§8.3 L2**: the [U] "hardware L2 table format" is not recoverable from the vendor software
   because **no software path writes the L2 window at all** — the only accesses are the DFX
   counters at `l2+0x40000`. The hardware L2 is self-learning; the FDB is offloaded through the
   flow tables (`0x70c`/`0x70d`), not an L2 row. This turns 13.2 item 9 from "unknown" into a
   "not software-programmable in this build" finding.
3. **§8.4 VLAN**: the [U] VLAN hardware table is the **tag-action table** (`tagact`, manager id
   `0x708`, hw `pub+0x54000`), format decoded here. There is *no* per-port PVID/membership table
   write in any module; VLAN filtering is an ingress-classifier/flow property.
4. **§7.8 queue handle**: resolved as [V] — the handle is PIE context word 0, it is architecturally
   carried in TX request byte 14 bits 7:4, and **nothing ever writes it** (0 in the shipped
   build). The claim stands, now with the full field chain.
5. **§5.3 register census**: extended with the full DFX counter map, the EQM engine data address
   table (`.rodata+0x220`: write `eqm+0x5c/60/64/68/70`, read `eqm+0x4c/50/54/58/6c`), the IFC
   command engine (`ifc+0x120/0x138..0x148`), and the tag/car/nhp/l3intf table bases in the
   `pub` window.
6. **§7.5 EQM command word**: the bit decode is confirmed exactly by `hi_eqm_write_tab`
   (`index[15:0] | tab<<20 | 0xc000<<16` for write, `0x8000<<16` for read; bit31 busy, bit29
   error, 1001 polls).
7. **§6.4 port table**: `hi_dev_queue_enable` semantics added (it links 12-byte
   `{next, prev, netdev}` nodes into the entry; the "queue handle" a netdev gets is its queue
   group), and `hi_eqm_get_que_port` is confirmed as the port-id → entry lookup used by the
   ingress-CAR path.
8. **Table-manager ids**: PFE's `hi_pfe_ifc_init` registers `0x70f` "ifc" with **119 entries and
   first id 9** (ids 0..8 are the vendor seed rules) — the earlier note "0x70f IFC table" is now
   exact. New ids found: `0x706` nhp, `0x707` l3intf, `0x708` tagact, `0x711` car, `0x800` (mcc).
