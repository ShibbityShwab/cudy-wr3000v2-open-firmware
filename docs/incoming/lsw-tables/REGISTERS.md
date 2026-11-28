# LSW register map and register/counter census

**Lane:** `lswtables`, 2026-11-28. Host-only static RE. Markers: [V] verified, [I] inferred,
[U] unknown. Everything below is a **call-site constant** from the pinned vendor modules, i.e.
`{module_id, offset}` pairs in the vendor's synthetic addressing (see TABLE-FORMATS.md §2). They
are *not* physical addresses; resolve them against the DT window of the matching module id.

> **Do not write any of these from a 6.18 kernel without the LSW-SPEC §12.3 attended procedure.**
> This file is a map, not a write set. The reviewed write set is patches `021`/`022`/`025`/`031`/
> `032` and LSW-SPEC 7.7/7.9.

## 1. Module id → DT window (LSW-SPEC 5.2, re-verified by the access census)

| id | module | DT reg-name | DT window | size |
| --- | --- | --- | --- | --- |
| `0x00` | PFE | `ifc` | `0x12100000` | `0x80000` |
| `0x01` | PFE | `l2` | `0x12180000` | `0x80000` |
| `0x03` | PFE | `napt` | `0x12280000` | `0x80000` |
| `0x05` | PFE | `mcc` | `0x12380000` | `0x80000` |
| `0x06` | PFE | `opp` | `0x12400000` | `0x80000` |
| `0x07` | PFE | `pa` | `0x12080000` | `0x80000` |
| `0x08` | PFE | `pe` | `0x11180000` | `0x80000` |
| `0x09` | PFE | `pfe_glb` | `0x12000000` | `0x80000` |
| `0x0a` | PFE | `prbs` | `0x11380000` | `0x80000` |
| `0x0b` | PFE | `pub` | `0x12480000` | `0x80000` |
| `0x40` | DP | `dp` | `0x11000000` | `0x80000` |
| `0x41` | DP | `eps` | `0x11280000` | `0x80000` |
| `0x42` | DP | `eqm` | `0x11200000` | `0x80000` |
| `0x43` | DP | `fam` | `0x11100000` | `0x80000` |
| `0x44` | DP | `ips` | `0x11080000` | `0x80000` |

The DP driver registers ids `0x40..0x44`; the PFE driver registers `0,1,3,5,6,7,8,9,0xa,0xb`
(ids 2 and 4 unused). The two unregistered `lsw_dp` DT windows `queue`/`flow` are DDR, not MMIO
(live `0x80000000/4 MiB` and `0x80400000/1 MiB` after the loader fixup; LSW-SPEC 5.4).

## 2. Access primitives

| primitive | module | detail |
| --- | --- | --- |
| `hi_lsw_read/write(addr, val)` | `hi_lsw_pub` | `id = addr>>24`, `off = addr & 0xffffff`; window bounds check; 32-bit access |
| `hi_lsw_read_tab128/write_tab128(addr, idx, row)` | `hi_lsw_pub` | four u32 at `addr + idx*16`, each word bounds-checked separately |
| `hi_lsw_read_bits/write_bits` | `hi_lsw_pub` | read-modify-write of a field |
| `hi_lsw_wait_set/clr(ptr, mask, retries)` | `hi_lsw_pub` | poll a bit with `arm_delay_ops`; timeout `0x8fffffd8` |
| IFC command engine | `hi_lsw_pfe` | `ifc+0x120` cmd, data `ifc+0x138/13c/140/144/148` (TABLE-FORMATS §2.2) |
| EQM indirect engine | `hi_lsw_dp` | `eqm+0x48` cmd, write data `eqm+0x5c/60/64/68/70`, read `eqm+0x4c/50/54/58/6c` |
| NAPT flow-insert engine | `hi_lsw_pfe` | `napt+0xa8/ac/b0/b4..d0/180/240/244/248` data, `napt+0x8c` cmd, status `napt+0x90` |
| 4-word "tab128" table bases | both | ifc+0x50000/0x60000, pub+0x53000/0x54000/0x55000/0x59000/0x5b000/0x5c000, napt+0x40000, eps+0x4d000/0x50000 |

## 3. Table bases decoded in this lane

| table | base | stride | words | content |
| --- | --- | --- | --- | --- |
| IFC key/action engine | `ifc+0x120` (cmd) / `ifc+0x138..0x148` (data) | – | 5 data words | 20-byte classifier key |
| IFC action RAM | `ifc+0x50000` | 16 B | 4 (only word1 used) | action word per entry id |
| IFC counters | `ifc+0x60000` | 16 B | 4 (u64 @0, u64 @8) | frame/byte counters per entry id |
| tag-action rows | `pub+0x54000` | 16 B | 4 (words 0,1 used) | VLAN tag push/pop/replace |
| car rows | `pub+0x55000` | 16 B | 4 | per-entry CAR state |
| car profiles | `pub+0x53000` | 16 B | 4 | CAR profile records |
| NHP rows | `pub+0x59000` | 16 B | 4 | next-hop records |
| L3 interface rows | `pub+0x5b000` and `pub+0x5c000` | 16 B × 2 | 8 | two 16-byte halves per entry |
| flow counters v4 | `napt+0x40000` | 16 B | 4 | u64 frame/byte per flow |
| L3 counters | `eps+0x50000` | 16 B | 4 | u64 counters per l3intf |
| NHP counters | `eps+0x4d000` | 16 B | 4 | u64 counters per nhp |
| qid map A | `opp+0x42800` | 4 B (ports ≤15, ≥48) | 1 | `0x100 | qid` |
| qid map B | `opp+0x43800` | 16 B (ports 40..47) | 4 identical | `0x100 | qid` |

## 4. Engine registers and probe/init words

| block | offset | direction | decode |
| --- | --- | --- | --- |
| ifc | `0x120` | r/w | cmd: bit31 start/busy, bit30 write, bit29 error, bits 6:0 id |
| ifc | `0x138/13c/140/144/148` | w | key words 0..4 |
| eqm | `0x48` | r/w | indirect cmd: bits15:0 index, 26:20 table, bit30 write, bit31 start, bit29 error |
| eqm | `0x18` | r/w | probe init: `(w & 0x7fffc000) | 0x80000000 | ((w&0x3fff)+0x3d00)&0x3fff` (R3) |
| eqm | `0x38` | r/w | `(w & 0xffffc000) | (eqm+0xa4 & 0x3fff)>>2` (R3) |
| eqm | `0x40` | r/w | `|= bit31` (R3) |
| eqm | `0xa4` | r | queue/cell comparison source (R3) |
| fam | `0x504` | r | low14 = cells = `(queue_size/cell_size) & ~7` (R4 read-only conformance) |
| dp | `0x68` | r/w | memory number = 0 (R1) |
| dp | `0x64` | r/w | cell-size selector: 1 = 0x200-byte cells (R1) |
| dp | `0x1c` | r/w | `(u16 queue DDR base) | BIT(16)` (R1) |
| ips | `0x10` | r/w | `|= 0x10000` (R5) |
| ips | `0x08` | r/w | `= 42` (R5) |
| napt | `0x54` | r/w | bit8 = flow_age_en ("glb_attr" attr 1) |
| pfe_glb | `0x2c` | r/w | bits 31:16 = up_port bitmap ("glb_attr" attr 0) |
| pfe_glb | `0x204` | w | `= 1` (PFE init) |
| pe | `0x400` | w | `= 2` (PFE init) |
| opp | `0x110` | w | `= 0` (opp init) |
| mcc | `0xc` | w | `= 0` |
| napt | `0x160` | w | `= 0x223` |
| napt | `0x170` | w | `= 1` |
| port mirror | `opp+0xb4/b?` | r/w | `hi_port_set_mirror` uses `opp+0xb4/0xc0/0xd8/0xdc` |
| ifc counters | `ifc+0x1000..0x1024` | r | 10 "ifc_point0..15" style counters (see §5) |
| l2 counters | `l2+0x40000..0x4003c` | r | §5, the only L2 window accesses in the build |

## 5. Register/counter census (address → vendor DFX name)

Auto-extracted from the decompiled `hi_pfe_dfx_dump_cnt` and `hi_dp_dfx_dump_cnt` /
`hi_dp_diag_dump_cnt` (the vendor prints `name=value` for each read). 
### `ifc` (id `0x00`, window `0x12100000`)

| offset | counter/name |
| --- | --- |
| `0x001000` | rx_total |
| `0x001004` | rx_drop |
| `0x001018` | ifc_drop |
| `0x001008` | ifc_hit |
| `0x00100c` | ifc_mhit |
| `0x001010` | ifc_unhit |
| `0x001014` | ifc_tocpu |
| `0x00101c` | ifc_cpycpu |
| `0x001020` | ifc_spec_send |
| `0x001024` | ifc_napt |

### `l2` (id `0x01`, window `0x12180000`)

| offset | counter/name |
| --- | --- |
| `0x040000` | rx_total |
| `0x040008` | rx_drop |
| `0x040004` | tx_total |
| `0x04003c` | tx_drop |
| `0x04000c` | port_move |
| `0x040010` | age_drop |
| `0x040014` | sport_clash |
| `0x040018` | search_ok_mc |
| `0x04001c` | search_fail_mc |

### `napt` (id `0x03`, window `0x12280000`)

| offset | counter/name |
| --- | --- |
| `0x001000` | tx_total |
| `0x001004` | dn_drop |
| `0x001008` | up_drop |
| `0x00100c` | dn_tocpu |
| `0x001010` | up_tocpu |
| `0x001014` | dn_match |
| `0x001018` | up_match |
| `0x00101c` | ctrl_tocpu |
| `0x001020` | option_tocpu |
| `0x001024` | option_drop |
| `0x001028` | flag_tocpu |
| `0x00102c` | flag_drop |
| `0x001030` | age_per_err |
| `0x001034` | age_spc_err |
| `0x001038` | sip_chk_drop |
| `0x00103c` | sip_chk_tocpu |
| `0x001040` | mtu_chk_drop |
| `0x001044` | mtu_chk_tocpu |
| `0x001048` | ddr_xor_err |
| `0x001060` | rx_total |
| `0x001064` | rx_drop |
| `0x001068` | rx_unip |
| `0x00106c` | rx_tocpu |
| `0x001070` | rx_napt |
| `0x001078` | rx_sa |
| `0x00107c` | rx_gro |
| `0x001080` | in_tunnel |
| `0x001084` | out_tunnel |
| `0x00108c` | sa_tocpu |
| `0x001090` | pre_drp |
| `0x001098` | sa_drop |
| `0x001074` | rx_mc |
| `0x001088` | mc_fail_tocpu |

### `mcc` (id `0x05`, window `0x12380000`)

| offset | counter/name |
| --- | --- |
| `0x00100c` | rx_total |
| `0x001014` | rx_drop |
| `0x001010` | tx_total |
| `0x001018` | tx_drop |
| `0x001000` | rx_uc |
| `0x001004` | rx_mc |
| `0x001008` | rx_bc |
| `0x001020` | mc_drop |
| `0x001024` | bc_drop |
| `0x001028` | egr_cpy |
| `0x00102c` | ll_cpy |
| `0x001030` | cap_tocpu |
| `0x001034` | fwd_tocpu |
| `0x001038` | ll_egr_iso |
| `0x001044` | up_car_drop |
| `0x00104c` | dn_car_drop |
| `0x001050` | fwd_mc |
| `0x001054` | fwd_bc |
| `0x001058` | fwd_unk_nc |

### `opp` (id `0x06`, window `0x12400000`)

| offset | counter/name |
| --- | --- |
| `0x001000` | rx_total |
| `0x001004` | rx_drop |
| `0x001014` | igr_mrr |
| `0x001018` | egr_mrr |
| `0x00101c` | ifc_mrr |

### `pa` (id `0x07`, window `0x12080000`)

| offset | counter/name |
| --- | --- |
| `0x001000` | rx_total |
| `0x001008` | rx_drop |
| `0x001004` | tx_total |
| `0x00100c` | tx_drop |
| `0x001010` | ipfrag |
| `0x00101c` | dslite |
| `0x001014` | header_over_128 |
| `0x001018` | unknown_header |
| `0x001028` | cpu_spec_send |
| `0x00102c` | pa_to_cpu |

### `pe` (id `0x08`, window `0x11180000`)

| offset | counter/name |
| --- | --- |
| `0x001000` | rx_total |
| `0x001004` | rx_uc |
| `0x001008` | rx_unuc |
| `0x001018` | tx_total |
| `0x00100c` | unuc_drop |
| `0x001014` | unuc_rls |
| `0x001100` | tag_act_err |
| `0x001104` | ppp_act_err |
| `0x00110c` | pkt_overflow |
| `0x001110` | edit_overfolw |
| `0x001114` | leaf_over_drop |
| `0x001118` | pfe_drop |
| `0x001120` | pkt_underflow |
| `0x001124` | no_mcid_drop |
| `0x001150` | flen_chk_noedit |
| `0x001170` | func_en_drop |

### `eps` (id `0x41`, window `0x11280000`)

| offset | counter/name |
| --- | --- |
| `0x002084` | port3(prbs) |
| `0x002080` | port4(pie0) |
| `0x0020ac` | port5(pie1) |
| `0x0020b0` | port6(pie2) |
| `0x0020b4` | port7(pie3) |
| `0x002088` | port8 |
| `0x00208c` | port9 |
| `0x002090` | port10 |
| `0x002094` | port11 |
| `0x002098` | port12 |
| `0x0020a0` | port13 |
| `0x001008` | err_echid_drop |

### `eqm` (id `0x42`, window `0x11200000`)

| offset | counter/name |
| --- | --- |
| `0x002030` | rx_total |
| `0x002004` | drop_total |
| `0x002008` | to_eps |
| `0x002034` | rx_q2_total |
| `0x002038` | q2_drop |
| `0x00203c` | in_q2 |
| `0x00200c` | over_share_drop |
| `0x002010` | qtail_drop |
| `0x002014` | gtail_drop |
| `0x002018` | gchip_drop |
| `0x00201c` | cong_drop |
| `0x002024` | qmc_drop |
| `0x002028` | sch_drop |


Notes: the same dump routine prints block banners between groups; several entries are
`rx_total`/`tx_total`-style per-block duplicates, not aliases. Some names are printed through a
`.LC` string that this static extraction could not resolve to text (shown as `—`); the vendor
DFX dump order is preserved.

## 6. Register windows not covered by the census

- `lsw_dp` `queue`/`flow` windows: DDR (see §1), engine-consumed; layout [U].
- `lsw_woe`: no `reg` property and no driver module in either rootfs; 5 SPIs (84..80) only [V absence].
- All `0x80000`-sized windows: the census above lists only the offsets the vendor code touches;
  the rest is [U] and must be read-only inventoried before any write.

