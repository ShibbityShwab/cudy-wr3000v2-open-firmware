# LSW table formats — the decoded reference

**Lane:** `lswtables`, 2026-11-28 (repo clock). Host-only static RE of the vendor LSW modules.
Markers: **[V]** verified by a named artifact/reproducible check, **[I]** inferred,
**[U]** unknown/not established here. All disassembly offsets are module-relative `.text`
offsets of the pinned fixture (`rootfs-2.4.15/lib/hisilicon/ko/*.ko`, sha256 equal in 2.5.24).

The single most important structural finding:

> The LSW is programmed through **two layers**. A generic *table manager* in `hi_lsw_pub` owns
> software table objects (hash/direct, aging, DFX dump) and calls per-table hardware
> callbacks. The hardware side is reached by **three access primitives only**:
> (a) `hi_lsw_read/write` on the synthetic `{module_id, offset}` address, (b) the 16-byte row
> primitive `hi_lsw_read_tab128/write_tab128`, and (c) per-block **command engines**
> (ifc/eqm/napt/nhp/...). There is no DMA, no doorbell and no per-frame LSW register write.

---

## 1. The table-manager layer (`hi_lsw_pub`)

### 1.1 Objects and identification

`hi_tab_mgr_create(id, cfg)` (`hi_lsw_pub@0x1b58`) validates and clones a cfg into a 100-byte
control object; `g_tab_ctrl` is an 8192-byte array of one pointer per id. Constraints decoded
from the create path [V]:

- `id < 8192` and `(id & 0xc0) == 0` (so the id space is 0x000-0x03f, 0x100-0x13f, ... —
  the block prefixes 0x0..0x3f, 0x100.., 0x700.., 0x800.. all satisfy it);
- cfg name non-NULL, count non-zero, data size non-zero and `data_size >= key_size`;
- if the type/aging bits are set, `data_size >= 16`;
- the slot must be free; a duplicate id fails with `0x8fffffd5`.

### 1.2 cfg structure (52 bytes, offsets verified from create + the static cfgs)

| off | field | evidence |
| --- | --- | --- |
| `0x00` | `char *name` | [V] |
| `0x04` | first entry id | [V] (`ifc` base = 9, `glb_attr` base = 0) |
| `0x08` | entry count (total) | [V] |
| `0x0c` | key size; **0 = direct-alloc table** | [V] (create's `param_2[3]==0` branch) |
| `0x10` | data size (must be >0 and >= key size) | [V] |
| `0x1a` (byte) | type/flags: bit0 direct mode; bits1..6 aging/type class (aging needs data>=16) | [V] checks; semantics [I] |
| `0x20` | hardware set/write callback `(id, data)` | [V] (`nhp_write`, `tag_write`, `ifc_write`, ...) |
| `0x24` | optional read/update callback (e.g. `read_glb_attr`) | [V] |
| `0x28` | delete callback (e.g. `car_del`) | [V] |
| `0x30` | dump callback (e.g. `*_dump`, `ifc_dump`) | [V] |

Control object layout (100 B) [V]: `[0]` name ptr, `[1]` first id, `[2]` count, `[3]` key size,
`[4]` data size, `[5..]` cfg words, `[0xd]` hash bucket array (count × 8 B), `[0xe]` entry
headers (count × 32 B), `[0xf]` data array (count × data_size). Hash bucket index =
`hash(key, key_size) % count`; **a hash allocation groups `key_size / data_size` data records
under one key** (this is how an interface gets two 24-byte IFC records under one key).

Aging: `tab_mgr_kthread` + `hi_tab_mgr_get_age` + module parameter `mgr_thread_time`; the
per-table del/dump callbacks drive the hardware. Aging applies to hash tables with the aging
type bits; [V] thread/API, [U] the exact per-table policy.

### 1.3 Table catalogue decoded from the static cfgs (`hi_pfe_pub_init`, `hi_pfe_init`, `hi_pfe_ifc_init`, `hi_pfe_mcc_init`, `hi_dp_tab_init`, `hi_queue_init`) [V]

| id | module | name | count | key | data | hw set callback | hw access |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `0x700` | pfe | `glb_attr` | 2 | – | 4 | `write_glb_attr` | `pfe_glb+0x2c` bits 31:16 = up_port; `napt+0x54` bit8 = flow_age_en |
| `0x701` | pfe | `cnt` | 255 | – | 4 | – (DFX only) | – |
| `0x705` | pfe | `ifc_cnt` | 63 | – | 16 | read/dump counters | `ifc+0x60000+id*16` (u64 frame @0, u64 byte @8) |
| `0x706` | pfe | `nhp` | 127 | 16 | 16 | `nhp_write` | `pub+0x59000` 16-byte row |
| `0x707` | pfe | `l3intf` | 31 | 16 | 16 | `l3intf_write` | `pub+0x5b000` + `pub+0x5c000` (two 16-byte rows) |
| `0x708` | pfe | `tagact` | 63 | 12 | 12 | `tag_write` | `pub+0x54000` 16-byte row (§4) |
| `0x70c` | pfe | (v6/l2 flow) | – | – | 0x1c | `pfe_napt_v6_write_flow` | napt window engine (§7.2) |
| `0x70d` | pfe | (v4 flow) | – | – | 0x34 | `pfe_napt_v4_write_flow` | napt window engine (§7.2) |
| `0x70f` | pfe | `ifc` | 119 | 20 | 24 | `ifc_write` / `ifc_del` | ifc engine + ifc+0x50000 (§3) |
| `0x711` | pfe | `car` | 63 | 0 | 4 | `car_write` / `car_del` | `pub+0x55000` (row) + `car_profile` table 6 |
| `0x712` | pfe | (mcc user link list) | – | – | 4 | mcc writers | `mcc` window |
| `0x800` | pfe | (mcc group) | – | – | – | mcc writers | `mcc` window |
| `0x702` | pfe | flow counters | – | – | – | `hi_tab_write_flow_cnt` | `napt+0x40000+id*16` |
| `0x703` | dp | L3 counters | – | – | – | `hi_tab_write_l3_cnt` | `eps+0x50000+id*16` |
| `0x704` | dp | NHP counters | – | – | – | `hi_tab_write_nhp_cnt` | `eps+0x4d000+id*16` |
| `0` | dp | `eqm_sht` (share threshold) | 63 | – | 4 | `hi_eqm_set_sht` | EQM table 37 per qid (§6.3) |
| `6` | pfe | `car_profile` | 31 | 16 | 16 | `car_profile_write` | `pub+0x53000` |
| `0x800`* | dp | `queue` buffer DFX | – | – | – | DFX | – |

\* `0x800` is also registered by PFE's MCC init; the id space is shared by the whole module
set (one `g_tab_ctrl` in `hi_lsw_pub`), so the mcc and the dp userland DFX ids conflict only if
both are created — the vendor creates one of them per configuration [I].

## 2. The hardware access primitives

### 2.1 Synthetic addressing [V]

`hi_lsw_reg_module(base = module_id << 24, iomem, size)`; every access decodes
`id = addr >> 24`, `offset = addr & 0xffffff`, bounds-checks offset against the window size and
touches `*(u32 *)(iomem + offset)`. `hi_lsw_read_tab128(addr, idx, row)` touches
`addr + idx*16` as four separately bounds-checked words. Volatile barriers and a mutex wrap it.

### 2.2 The IFC command engine (`hi_lsw_pfe!FUN_00010500@0x500`, called by `ifc_write`/`ifc_del` and by the seed path) [V]

Registers in the **ifc** window (`0x12100000`, id 0, size 0x80000):

~~~
+0x120  command/status word
+0x138  data word 0      +0x13c word 1      +0x140 word 2
+0x144  data word 3      +0x148 word 4
~~~

Write sequence: write the five data words, then
`cmd = (cmd & 0x3fffff80) | 0xc0000000 | (id & 0x7f)`; poll `+0x120` until bit31 (busy) clears;
bit29 set = error (`0x90000000`); 1001 polls then timeout (`0x8fffffd8`).
So: **bit31 start/busy, bit30 write, bits 6:0 entry id, bits 29:7 preserved**. Read-back status:
`(uVar >> 0x18) & 0x20` is the error bit (bit29).

### 2.3 The EQM indirect engine (`hi_lsw_dp!hi_eqm_write_tab@0x1cdc`, `hi_eqm_read_tab@0x1e18`) [V]

EQM window (`0x11200000`, id 0x42):

~~~
+0x48  command/status word
write data: +0x5c, +0x60, +0x64, +0x68, +0x70   (words 0..4)
read  data: +0x4c, +0x50, +0x54, +0x58, +0x6c   (words 0..4)
cmd = (index & 0xffff) | ((tab & 0x7f) << 20) | bit31(start) | [bit30 = write]
status: bit31 busy, bit29 error; 1001 polls; delays via arm_delay_ops (~1 ms)
~~~

Up to 5 data words per command. The read/write address table is the `.rodata+0x220`
5×8-byte `{read_addr, write_addr}` array of `hi_lsw_dp`.

Decoded EQM table ids in use: **16** per-qid tag row, **17** scheduler profile, **19** queue
cell-count record, **32** per-queue-port deque record, **34** per-qid deque map, **35** per-qid
buffer record, **37** per-qid share threshold ("sht"), **81** per-qid drop counters (read).
(Entry *shapes* of 16/17/19/32/34/35 are decoded in the W7 patch `032`; this lane adds the
engine addresses above and the `sht` record, §6.3.)

## 3. IFC — the ingress classifier / ACL / FDB-offload key

### 3.1 What it is

`ifc` table manager id `0x70f` ("ifc", 119 entries, key 20 B, data 24 B, first id 9; ids 0..8
carry the vendor seed rules). The **same table** is the ACL engine and the ingress-flow
classification stage: a 3-slot match over an L2-L4 field space, with an action. The CFE stack
compiles interface/flow attributes into it (`hi_cara_intf_set_stat` allocates a key of 48 B =
two 24-byte records, i.e. two classifier rows per interface) and the CFE flow compiler fills
field ids `0xf`(ip_protocol), `0x16`(next_hd), `0x17`(dport), `0x18`(sport) into slots A/B.

MAC learning does **not** write this table directly (see §5); learned MACs are compiled into the
NAPT flow tables. The IFC table is the *filter/classify* stage (CAC/stats/queue selection/CPU
exception), not the FDB.

### 3.2 Software entry (24 bytes: key = bytes 0..19, action = bytes 20..23) [V]

| off | size | field | notes |
| --- | --- | --- | --- |
| `0x00` | u32 | `valA` | match value, slot A (up to 32-bit fields: dmac/smac/ipv4/ipv6-halves) |
| `0x04` | u16 | `valB` | match value, slot B |
| `0x06` | u16 | `valC` | match value, slot C |
| `0x08` | u16 | `igr_bitmap` | ingress port bitmap (bit *p* = LSW port *p*) |
| `0x0a` | u8 | `fidA` | field id, slot A (enum below) |
| `0x0b` | u8 | `fidB` | field id, slot B |
| `0x0c` | u8 | `fidC` | field id, slot C |
| `0x0d` | u8 | `[7:6] opA, [5:4] label, [3:0] map_pri` | |
| `0x0e` | u8 | `[4:0] maskA` | 5-bit compare mask/length |
| `0x0f` | u8 | `[7] eof, [6:5] opB, [4:0] maskB` | |
| `0x10` | u8 | `[6:5] opC, [4:0] maskC` | hardware packs only 4 bits of maskC (vendor/dump mismatch) |
| `0x11..0x13` | – | reserved (zero) | |
| `0x14` | u32 | action | `[5:0] car_id, [7] car_en, [9:8] pq_en, [12:10] pq, [18:13] statis_idx` |

Field-id enum (resolved from the `.rodata` pointer table used by `ifc_dump`; 44 entries) [V]:

~~~
0 none        1 dmac        2 smac        3 stpid       4 spbit
5 svlan       6 ctpid       7 cpbit       8 cvlan       9 etype
10 session_id 11 ppp_protocol 12 dipv4     13 sipv4      14 tos
15 ip_protocol 16 sipv6_l   17 sipv6_h    18 dipv6_l    19 dipv6_h
20 tc         21 fl          22 next_hd    23 dport      24 sport
25 icmpv6_type 26..31 rsv    32 eth_encp  33 ppp_encp   34 frm_type
35 tag_sum_rf5 36 tag_type  37 ip_frame   38 pkt_tunnel 39 ip_frag
40 l4t        41 ptype       42 flength    43 ip_length
~~~

Operator enum (slot A/B/C, 2 bits) [V]: `0 = "=", 1 = "!=", 2 = "<", 3 = ">="` — i.e. each
slot is an (id, operator, value, mask) comparison, three per key. `mask` is printed by the
vendor dump as `%u`; it is most plausibly a compare width/bit count (32-bit slot A vs 16-bit
slots B/C) [I].

### 3.3 Hardware key — 20 bytes via the command engine [V]

| word | bits | content |
| --- | --- | --- |
| w0 | 31:0 | `valA` |
| w1 | 15:0 / 31:16 | `valB` / `valC` |
| w2 | 7:0 / 15:8 / 23:16 / 28:24 | `fidA` / `fidB` / `fidC` / `maskA` |
| w3 | 4:0 / 8:5 / 11:10 / 13:12 / 15:14 / 31:16 | `maskB` / `maskC`(4b) / `opA` / `opB` / `opC` / `igr_bitmap` |
| w4 | 6:0 / 17 / 14:12 / 16 / 19:18 | entry `id` / const 1 / `map_pri`(3b) / `eof` / `label`(2b) |

Note `map_pri` is 4 bits in the software struct but only 3 bits reach hardware; `maskC` is
5 bits in the dump but 4 in the word.

### 3.4 Hardware action — 16-byte row at `ifc+0x50000 + id*16`, word1 [V]

~~~
[4]      car_en
[11:5]   car_id (6 bits, from software bits [5:0] shifted)
[12]     constant 1 (set on add *and* on delete: bit 0x1000)
[18:13]  statis_idx (same bit position as the software word)
[21:20]  pq_en
[24:22]  pq
words 0, 2, 3: zeroed by every vendor add/delete path; the *seed* entries put
0x100800 or 0x1d00|(tagact-id) in word0 (semantics [U], §3.6)
~~~

Add sequence [V]: (1) write the action row (word1 = action | 0x1000, other words 0);
(2) write the 5-word key through the command engine. Delete sequence: (1) action row
word1 = 0x1000, others 0; (2) command with 20 zero key bytes (fidA..C = "none").

### 3.5 Per-entry counters — `ifc+0x60000 + id*16` [V]

16-byte row: u64 frame count at byte 0, u64 byte count at byte 8 (read paths use words 0 and 2;
write path `hi_tab_write_ifc_cnt` writes word0 = data[0], word1 = data[2]).

### 3.6 The vendor seed entries 1..8 [V values / I semantics]

`hi_pfe_ifc_init@0x794` writes ids 1..8 before publishing table 0x70f, then creates the table
manager objects. Decoded from the builder (key words / control word / action-row word0):

| id | igr_bitmap | slot A field / value | mask | ctrl (map_pri,eof,label) | row word0 |
| --- | --- | --- | --- | --- | --- |
| 1 | `0x0010` | – | – | 3,1,3 | 0 |
| 2 | `0xffff` | `frm_type` (34) | 0 | 2,1,3 | `0x100800` |
| 3 | `0xffff` | `l4t` (40) | 0 | 1,1,3 | `0x1d00 | tagact_id` |
| 4 | `0xffff` | `l4t` (40), valA=2 | 0 | 1,1,3 | `0x1d00 | tagact_id` |
| 5 | `0xffff` | `dipv4` (12), valA=`0xe0000000` | 28 | 1,1,3 | `0x1d00 | tagact_id` |
| 6 | `0xffff` | slot B `sipv6_h` (17), valC=`0xff00` | maskB=24 | 1,1,3 | `0x1d00 | tagact_id` |
| 7 | `0xffff` | `ip_frame` (37) | 0 | 1,1,3 | `0x1d00 | tagact_id` |
| 8 | `0xffff` | – | – | 0,1,3 | `0x100800` |

The exact seed values are the strongest evidence that the engine's "no match = 0" convention
holds (ids 1/8 have `fidA..C = none` so they match by ingress bitmap only). `tagact_id` is
allocated from table 0x708 in the same function. Interpretations (reserved-address/CPU/broadcast
classification) are [I]; a driver must not depend on the seeds without a bench read.

### 3.7 CFE-side builder (`hi_kcara!hi_cara_intf_set_stat@0x1124c`) [V code shape]

Per-interface rule construction observed: `igr_bitmap = 1 << port`, `fidA/fidB` from the
interface attributes (e.g. field `0x22`=frm_type, `0x24`=tag_type), a 12-bit VLAN value, and
`statis_idx` allocated through `hi_cara_get_stat_idx(4, 0x705, ...)` then packed at word bits
18:13; a second record (`local_28`) is the same rule with bit31 of its first word set — i.e. one
key, two records (the 48-byte allocation). The two-record grouping is [V] (key size 48 B /
data size 24 B → group of 2 in the table manager); which two semantics the records carry is
[I]. This is the vendor model a clean-room `ndo_set_rx_mode`/bridge/VLAN port-attribute path
would have to reproduce.

## 4. VLAN — the tag-action table

### 4.1 Where a VLAN is programmed

Three vendor mechanisms exist; only one is a hardware *table*:

1. **tag-action table** = table-manager id `0x708` "tagact" (63 entries, 12-byte key/data);
   hardware row **`pub+0x54000 + id*16`**. This is the packet-editor tag push/pop/replace
   descriptor a flow refers to. [V]
2. **VLAN filter items** (`hi_cfe_tag_filter_add`, `hi_adp_vlan_filter_item_add`) — per-interface
   VLAN filter enable/list. The CFE layer keeps the list; the hardware realisation is via the
   classifier/flow compilation [I] (no separate VLAN filter table was found).
3. **sub-interfaces** (`hi_cfe_add_subif`) — userspace/netdev model, "no second-layer untag subif
   yet" [V string].

No per-port PVID/VLAN-membership *hardware table* was found in the write census. If the engine
has one, it is either inside the L2 block (not software writable, §5) or baked into reset
defaults. This is a **negative result** that matters for the driver: VLAN membership on this
switch is an ingress-classification/flow property, not a simple per-port vector.

### 4.2 Software tag attribute (12 bytes consumed by `tag_write`) [V]

| off | size | field |
| --- | --- | --- |
| `0x00` | u16 | outer tag word: `[11:0]` svlan, `[12]` scfi, `[15:13]` spri |
| `0x02` | u16 | stpid (outer TPID) |
| `0x04` | u16 | inner tag word: `[11:0]` cvlan, `[12]` ccfi, `[15:13]` cpri |
| `0x06` | u16 | ctpid (inner TPID) |
| `0x08` | u16 | flags: `[1:0]` add command, `[3:2]` del command |
| `0x0a` | u16 | reserved |

The vendor dump (`tag_dump`) prints exactly these fields (`add=`, `del=`, `stpid=`, `svlan=`,
`spri=`, `scfi=`, `ctpid=`, `cvlan=`, `cpri=`, `ccfi=`).

### 4.3 Hardware row (16 bytes at `pub+0x54000 + id*16`) [V]

~~~
word0: [11:0] svlan   [14:12] spri   [17:16] stpid_index+1   [18] 1
       [31:20] cvlan            (only when the add command == 2, the "replace" form)
word1: [0]     1 if add command != 0
       [3:2]   ctpid_index+1   (only when add == 2)
       [6:4]   cpri            (only when add == 2)
       [8]    1                (only when add == 2, part of constant 0x500)
       [10]   1                (only when add == 2)
       [14:12] tag operation    (add command, or del command + 2 when a del is present)
       [15]   1
word2, word3: 0
TPID index: 0x8100 -> 0, 0x88a8 -> 1, 0x9100 -> 2, anything else -> 3 (prints "not support tpid")
and the stored field is index+1 (1..3; 0 = none).
~~~

Two vendor quirks a driver must reproduce (or deliberately not): scfi/ccfi are printed by the
dump but **not packed** into the row for the add path, and the `del` form is encoded as
`op = del + 2` in the same 3-bit field as the add form, with `word1[0] = 0` and `word0 = 0`.
Tag semantics of op 1/3/4/5 are **[U]** (bench-dump of a live tagged flow needed).

## 5. L2 / MAC learning — what actually exists

### 5.1 The write census (the negative result) [V]

All synthetic-address accesses in every vendor LSW module were enumerated
(`hi_lsw_read/write/read_tab128/write_tab128/read_bits/write_bits` constants in the decompiled
`hi_lsw_pub`, `hi_lsw_dp`, `hi_lsw_pfe`, `hi_kcara`). The L2 window (id 1, `0x12180000`) appears
**only as DFX counter reads**:

| offset | counter |
| --- | --- |
| `l2+0x40000` | rx_total |
| `l2+0x40004` | tx_total |
| `l2+0x40008` | rx_drop |
| `l2+0x4000c` | port_move |
| `l2+0x40010` | age_drop |
| `l2+0x40014` | sport_clash |
| `l2+0x40018` | search_ok_mc |
| `l2+0x4001c` | search_fail_mc |
| `l2+0x4003c` | tx_drop |

There is no L2 table write, no L2 indirect command engine, no hash/aging register programming
in any module. The L2 block is a **self-contained learning/search engine** whose state software
only observes through counters; the `hi_lsw_pfe` DFX also counts `l2_unknown_pkt`,
`igr_filter_l2`, `hw_fail_learn`, `hw_port_change_l2`, `sw_fail_learn`, `sw_port_change_l2`.

### 5.2 Where a learned MAC actually goes [V call path]

`hi_kcfe_lrn_l2!hi_cfe_lrn_l2_add` (called by the CFE learning core):

1. checks the flow does not already exist (`hi_cfe_lrn_check_flow_exist`), reads the skb MAC/VLAN
   (`dmac`, `smac`, `vid`, port);
2. builds a ~0xf4-byte flow spec via `hi_cfe_acc_set_mac`, `_set_dir`, `_set_qos`,
   `_set_tagact`, `_set_stat` and `hi_cfe_lrn_set_net_port`;
3. when the learning threshold is reached (`g_lrn_pkt_num`), calls
   **`hi_adp_flow_add(flow_spec, net_port)`** → `hi_kcara!hi_cara_flow_add` → the CFE ADP
   flow compiler (`hi_kcara!FUN_000100f0@0x100f0`) which allocates tag-act/profile records and
   inserts a **flow table entry** (table manager `0x70c`/`0x70d`, i.e. the v4/v6 flow tables)
   whose hardware program path is the napt-window engine (`pfe_napt_v4_write_flow@0x13e8c` →
   `FUN_00013bf4`: write key/action words to `napt+0xa8, +0xac, +0xb0, +0xb4..+0xd0,
   +0x180, +0x240..+0x248`, then `napt+0x8c = word0 | 0x1000001`, poll, read the flow id from
   `napt+0x90 & 0x7ffff`).

So the hardware realisation of a learned MAC is a **flow entry with MAC/VLAN in its key**, not a
row in an L2 MAC table. The vendor's software FDB dump (`hi_cfe_intf_get_br_fdb`) walks the
Linux bridge FDB (`dst[...] updated[..] used[..] flag[..] vid[..]` per entry), it is not a
hardware dump.

### 5.3 Consequence for the driver

An upstream driver that wants hardware MAC learning has two options: (a) let the L2 engine learn
autonomously (no software program path found — unknown whether it learns at all without
configuration), or (b) install flows as the vendor does (the flow-table path, whose v4/v6 entry
format is only partially decoded here and is the natural D2 work item). A D1 switchdev driver
can ignore L2 hardware entirely (software bridge learns; ports forward through the default path),
matching LSW-SPEC's D1/`D2` split.

## 6. Queues, qid maps and queue handles

### 6.1 The queue handle [V]

There is exactly one "queue handle" in the software: **PIE per-port context word 0**.

- `hi_lsw_dp!hi_queue_init` installs `hi_net_queue_hook(hi_dev_queue_enable)`; `hi_kpie`
  stores the hook at `DAT+0x24` and `hi_net_dev_probe` calls it as
  `hook(netdev, desc8)` on every netdev probe.
- The PIE per-port context (`g_api_priv[desc8[0..1]]`, 64 bytes) is allocated in
  `hi_net_dev_probe`: `[0] = 0` (the queue handle), `[1] = desc8 word0`-ish, `[2] = netdev`,
  `[8] = desc8 word0`, `[12] = desc8 word1` (layout words).
- `hi_net_dev_xmit` passes `context[0]` as the 2nd argument of `hi_pie_drv_xmit`; that argument
  becomes **PIE TX request byte 14 bits 7:4**.
- **No vendor code writes `context[0]`.** It is zero in the shipped build, so the descriptor's
  queue-handle nibble is 0 for every frame. That is the [V] resolution of the "LSW queue handle
  [U]" residue: the field exists, is architecturally the queue handle, but this stack leaves it
  unused.

### 6.2 Ports → qids (the qid map, `hi_lsw_pfe!qid_map_set@0x25dc`) [V]

`port_qid_map_set(port)` calls `hi_queue_get_qid(port)` / `hi_queue_get_q_num(port)` then for
slot 0..7 `qid_map_set(port, 0, slot, qid + slot/(8/q_num))`. `hi_pfe_opp_init` runs it for ports
0..0x5f. The write targets:

| port class | table | address formula | written value |
| --- | --- | --- | --- |
| 0..15 | A: `opp+0x42800` | word index `slot + port*8` (u32) | `0x100 | qid&0xff` |
| 40..47 | B: `opp+0x43800` | byte offset `(slot + (port-40)*8)*16`; four u32 | `0x100 | qid&0xff` |
| >=48 | A: `opp+0x42800` | word index `slot/2 + port*4 - 64` (u32, written twice per pair) | `0x100 | qid&0xff` |
| 16..39 | – | prints "invalid" and returns success | – |

`0x100` is the enable bit. The measured stock boot has table A ports 4..12 with qids 1..72 and
table B ports 40..43 with qids 73..104 (LSW-SPEC 7.3, measured 2026-11-18); this lane's formula
reproduces that layout and is encoded in `tools/lsw_tables.py:qid_map_slot()`.

### 6.3 The 46-entry DP port table and the per-qid records [V]

`hi_lsw_dp` `.data+0xd0`, 46 × 56 bytes (`hi_eqm_get_que_port`, `hi_queue_get_qid`,
`hi_queue_get_q_num`, `hi_queue_port_cnt_get`, `hi_dev_queue_enable` all walk it, `cmp #46`).
Fields (current decode):

| off | field |
| --- | --- |
| `+0` | valid |
| `+4` | port id (search key) |
| `+8` | qid base |
| `+12` | qid count (initialised to 8 for hwver < 0x200) |
| `+16/+20` | shaping profile base / selector (>7 = per-slot) |
| `+24` | scheduler id |
| `+28` | rate |
| `+32..` | buffer/shaping state, list heads (+44 = device list head, +52 = count) |

`hi_dev_queue_enable` (the PIE hook): resolves the port table entry for the netdev's desc8 port,
initialises the entry, calls the registered qid-map hook for all 8 slots, and links a 12-byte
node `{next, prev, netdev}` into the entry's device list — i.e. the "queue handle" a netdev gets
is really its LSW queue group. `hi_queue_notify_callback` (netdev unregister) unlinks the node.

Per-qid EQM records (write shapes; see patch `032` for the entry words): 16 = 5-bit tag row,
17 = scheduler profile, 19 = cell-count record (the vendor writes entry 0 with a 1000-cell
threshold, `hi_eqm_set_sht` fills table 37 per qid with
`max((buf_size*2000)/8000, 2*<constant>)`), 32 = per-queue-port deque record, 34 = per-qid deque
map (queue-port, slot, valid), 35 = per-qid buffer record.

### 6.4 EQM direct registers touched by the queue init [V]

`hi_queue_init@0x507c`:
`eqm+0xa4` read → `eqm+0x18 = (word&0x7fffc000) | 0x80000000 | ((word&0x3fff)+0x3d00)&0x3fff`;
`eqm+0x38 = (word&0xffffc000) | (word_a4&0x3fff)>>2`; `eqm+0x40 |= 0x80000000`; EQM table 19
entry 0 gets the 1000-cell record; then the port_bitmap walk initialises the queue groups.
(These are the R3 rows of LSW-SPEC 7.7.)

## 7. Egress selection — the per-frame decision

### 7.1 There is no per-frame LSW write [V]

The only `hi_lsw_write*` call sites in `hi_lsw_dp`/`hi_lsw_pfe` are probe/init/DFX/table-manager
paths; `hi_kpie`'s TX path writes PIE ring doorbells and DMA descriptors only. A frame reaches
the LSW as the **32-byte PIE TX descriptor** built by `hi_pie_tx_set_desc@0x10530` (two variants
for hwctrl generations) from a 32-byte request built by `hi_pie_drv_xmit@0x42ac`.

### 7.2 The TX request → descriptor field map [V, `hi_pie_drv_xmit` disassembly]

Request (32 bytes at sp+4 in `hi_pie_drv_xmit`):

| request bytes | source |
| --- | --- |
| `8..9` | `desc8[0..1]` (the MAC netdev descriptor's port/vport word) |
| `10..11` | `desc8[2..3]` |
| `14` bits 7:4 | **queue handle** (`context[0]`, zero in this build) |
| `14` bits 3:0 | netdev private byte 0x9a bits 1..4 + caller type |
| `16` | netdev private word 0x98 bits 8..16 |
| `19` | netdev private byte 0xb6 bit 1 |
| `24..27` | frame length (4 or netdev private byte 0xb7) |

The builder that fills the 32-byte hardware descriptor is hwver-selected through the PIE
hwctrl ops table; the board (hwver 0x250) uses the v250 builder, whose complete byte image is
already decoded in [PIE-DATAPATH.md](../../PIE-DATAPATH.md) §5.2 (do not re-derive it here). What
matters for the LSW question is only *which request fields carry the LSW identity*: the 8-byte
`desc8` (port/vport/type, the MAC netdev's contract with PIE) travels in `request[8..11]`, and
the queue handle travels in `request[14] bits 7:4`. Everything else in the descriptor is
PIE/GEMAC framing (length, buffer address, checksums, TSO/VLAN flags). The LSW-side egress
identity a frame therefore carries is the descriptor's **port/vport pair plus the queue-handle
nibble**.

### 7.3 What then selects the egress port

The init-time state that gives a descriptor port/vport an egress path:

1. **qid maps** (`opp+0x42800/0x43800`): per port, 8 slots mapping to qids (§6.2);
2. **EPS channel map** (`eps+0xB00/0xB80`): PIE GRO/WoC channels → EPS queue ports (patch `031`);
3. **EQM queue tables 16/17/19/32/34/35/37**: per-qid deque/queue-port/slot/scheduler records
   (patch `032`), programmed by `hi_queue_init` at probe time (not per frame);
4. **PFE classifier action** for a classified frame: `igr_bitmap`, `pq`/`pq_en`, `label`, `eof`
   and, on the flow path, the flow action fields `egr/vport`, `ext_port`, `tagact_id`,
   `l3intf_id`, `nhp_id`, `shaping_idx`, `gro_id`, `dscp` (decoded from the PFE flow dump
   strings) — the flow action carries an explicit **egress vport + external port pair**
   (`,egr_vport=%u,ext_port=%u`).

Which of "descriptor port direct" vs "qid/EQM dequeue state" wins for a frame is still **[U]**:
it is not software-visible (no per-frame writes, queue handle 0). The **first experiment that can
answer it** is the attended W7 boot (queue state programmed) plus a single ping, as LSW-SPEC 7.8
already says; this lane adds the field-level descriptor map needed to interpret that trace.

## 8. Register/DFX census

Every register constant decoded from the fixtures, grouped per block with the DFX counter names
the vendor prints, is in [REGISTERS.md](REGISTERS.md). The L2 counter block and the
ifc/eqm/napt/nhp engine addresses above are the parts relevant to the tables in this document.
