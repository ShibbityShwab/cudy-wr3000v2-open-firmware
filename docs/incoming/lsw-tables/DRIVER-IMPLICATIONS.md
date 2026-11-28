# Driver implications — what the upstream LSW driver needs

**Lane:** `lswtables`, 2026-11-28. Host-only. This file turns
[TABLE-FORMATS.md](TABLE-FORMATS.md) / [REGISTERS.md](REGISTERS.md) into design statements for
the clean-room `net/lsw` driver in the 6.18 target skeleton
(`opensource/target-skeleton/target/linux/hisilicon/patches-6.18/016..059`). Markers as before.

## 1. The three layers a driver should (not) reproduce

| vendor layer | upstream decision |
| --- | --- |
| synthetic `{module_id, offset}` register indirection (`hi_lsw_pub`) | **do not reproduce.** Use `regmap`/`readl`+`writel` on the named DT windows. The windows are all 0x80000 and already in the skeleton DTS. |
| generic table manager (`hi_tab_mgr_*`: hash/direct objects, aging kthread, DFX dump) | **do not reproduce as a framework.** A driver needs at most one table object per real hardware table. If needed, implement per-table `struct` + list; no generic id space. |
| per-table hardware callbacks | **reproduce only the subset the driver programmes.** The callback→register mapping is the value of this lane: see TABLE-FORMATS §1.3 and §3/§4. |

Why: the vendor's indirection exists because five modules share one register layer; an upstream
switch driver is one module. The existing skeleton patches already chose direct windows — this
lane confirms that choice does not lose anything.

## 2. What the driver actually has to program, per object

### 2.1 D1 (no offload): nothing new

D1 forwards in software. The LSW must be out of the way: it already is by default (no driver
runs; the LSI was powered down and is left down by the existing probe gates). The only D1 concerns
are the CRG/reset/power steps already implemented in patch `022` (`arm=1`).

The **egress-selection question does not block D1**: a D1 frame goes from a netdev through
PIE/GEMAC, and if the LSW engine is not programmed, the wires are not in that path (or are in
unknown default state — bench fact, not driver work).

### 2.2 D2 (switchdev offload): four tables, in this order

1. **qid maps** (`opp+0x42800/0x43800`, formula in TABLE-FORMATS §6.2) — already implemented in
   patch `022` behind `qidmap=1`. Driver helper: `lsw_qidmap_set(port, slot, qid)`.
2. **EQM queue-manager init** (tables 16/17/19/32/34/35/37) — patch `032` behind `qminit=1`.
   The `sht` (share threshold) record per qid is written via EQM table 37:
   `max((buf_size*2000)/8000, min)` word0, 0 word1 (helper in `tools/lsw_tables.py`).
3. **VLAN tag actions** (`pub+0x54000`, §4 of TABLE-FORMATS): one row per tag operation a flow
   may need; referenced from flow actions. Driver model: pre-allocate a small pool
   (63 entries) of `lsw_tag_action` and a refcount per (mode, svlan/spri/tpid, cvlan/cpri/tpid).
4. **classifier/ACL + FDB offload**: IFC table (per-interface rules, per-port ingress bitmap,
   queue/CAR/statistics actions) and the flow tables (`0x70c`/`0x70d`) for learned MACs.
   **This is the only real D2 RE gap left:** the IFC format is decoded here, but the flow/NAPT
   entry format (0x70c/0x70d data words + hardware encoding) is only sketched
   (TABLE-FORMATS §5.2). Option A (safe): implement switchdev FDB offload as IFC entries that
   point a match to the egress port and let the L2 engine stay empty. The engine's
   port-forwarding semantics for such an entry are [U] (the IFC action has no egress-port field —
   only `pq/pq_en`, `car`, `statis_idx`; egress on the flow path comes from the NAPT action
   `egr_vport/ext_port`). Option B (vendor model): compile FDB into flow entries — needs the
   flow-table entry format RE'd (see §5).
5. **EPS channel map** (`eps+0xB00/0xB80`, patch `031`) — PIE channel→EPS queue port; needed when
   PIE is active.

### 2.3 D3 (flow offload / NAPT): out of scope, evidence collected

PFE dumps give the flow key/action field lists (`TABLE-FORMATS` intro and §5.2); the insert
engine registers are in REGISTERS §2. All semantics [U].

## 3. Concrete driver structure suggested by this decode

```c
struct lsw {
    struct device *dev;
    struct regmap *ifc, *l2, *napt, *mcc, *opp, *pa, *pe, *pfe_glb, *prbs, *pub;
    struct regmap *dp, *eps, *eqm, *fam, *ips;        /* DP block */
    spinlock_t eqm_lock;                              /* EQM indirect engine is shared */
    struct lsw_qidmap qidmap;                         /* port->qid allocation */
    struct lsw_tagact tagacts[LSW_TAGACT_MAX];        /* 63 hardware rows */
    ...
};
```

- **One lock for each command engine** (ifc engine, EQM engine, napt engine): the vendor serialises
  both with `_raw_spin_lock_bh` around a poll loop; the same is required upstream (a slow
  `readl_poll_timeout` under a mutex, not a spinlock, for the 1001-poll engines).
- **Table sizes** (bounds the driver's arrays): ifc 127 ids (0..8 reserved), tagact 63, nhp 127,
  l3intf 31, car 63, car_profile 31, glb_attr 2, qid map A 16 ports × 8 slots (plus high class),
  qid map B 8 ports × 8 slots.
- **Queue model**: 46 port entries × 8 qids per port, qid 0 unused; qid allocation is contiguous
  from 1 in port order (the vendor's measured boot: ports 4..12 → 1..72, ports 40..43 → 73..104).
  A clean-room allocator should make this explicit and deterministic (`tools/lsw_tables.py`
  `port_qid_plan()`), not depend on the vendor's bootloader-provided `port_bitmap`.
- **No generic table manager**: hard-code the ~12 real tables as structs with their hardware
  callbacks, or skip tables the driver does not use (cnt/car/car_profile/nhp/l3intf for D2).

## 4. Things a driver must **not** do (from this decode)

- **Do not try to write an L2 MAC table.** There is no software write path in the vendor stack and
  no evidence the engine accepts one. A D2 FDB offload that needs hardware MAC entries must use
  the flow-table path (and its format must be decoded first). The [V] absence of any L2 write in
  five modules is strong evidence, not a gap in this search.
- **Do not rely on the vendor seed IFC entries.** Entries 1..8 exist in a vendor boot; a driver
  owns the table from reset and must define its own default policy (the vendor seeds are decoded
  in TABLE-FORMATS §3.6 only as a reference).
- **Do not assume the queue handle is usable.** PIE context word 0 is architecturally the queue
  handle but the vendor never writes it (0 in the shipped build). A driver that wants a per-port
  queue handle must write it itself (the write would be via the PIE netdev hook, i.e. a PIE-side
  change) and would then have to validate that the engine uses TX descriptor byte 14 bits 7:4.
- **Do not map `queue`/`flow` as MMIO.** They are reserved DDR windows (`0x80000000/4 MiB`,
  `0x80400000/1 MiB` live) the engine consumes; the kernel binding needs a reserved-memory
  (or `memory-region`/`dma-coherent`-style) story, not `ioremap`.
- **Do not copy the vendor's `0x100` qid-map enable bit semantics** without a bench check: the
  formula is decoded and the measured contents match, but *why* the bit is set on every entry and
  what happens without it is unverified (writing 0 may mark a slot disabled or invalid).

## 5. Remaining RE items this lane leaves (with the exact question and the fastest path)

| # | item | question | path |
| --- | --- | --- | --- |
| 1 | IFC `mask` and `map_pri`/`label`/`eof` semantics | what does the 5-bit mask compare (bit width? prefix length?) and what do label/eof do (CPU routing vs. termination)? | bench: read the vendor-seeded entries' *effect* (proc counters `ifc_hit/tocpu/cpycpu`) with traffic in known port/VLAN classes; or GPL source |
| 2 | tag op 1/3/4/5 semantics | which of push/pop/replace each op code means, and why `del` is `del+2` | bench: read a live `tagact` row after creating tagged/untagged interfaces on the vendor boot; correlate with packet captures |
| 3 | flow/NAPT entry format (`0x70c`/`0x70d`) | the entry words and the napt-window insert sequence are partially decoded (`FUN_00013bf4`) but not the field packing | decompile `FUN_0001384c` + `FUN_00013bf4` fully (next lane), then bench |
| 4 | egress selection rule | descriptor port/vport direct vs. qid/queue-deque state | the attended W7 boot + one ping (LSW-SPEC 7.8); this lane's descriptor field map tells the trace how to read TX descriptor bytes 0..1/14 |
| 5 | queue handle write path | if a driver sets PIE context word 0, does the engine use TX byte 14 bits 7:4 as a queue/qid selector? | requires a PIE-side experiment; no LSW-side evidence |
| 6 | L2 engine enable/config | is the L2 engine active by default, and can it be disabled so unknown-unicast is not silently dropped? | bench read of the L2 window + counters under traffic; D1 risk item |
| 7 | EQM table 38 / virtual-port class (ports 40..43) | entry format; what the VP class is for (Wi-Fi/DSL/voice) | out of wired-D2 scope; deferred |

## 6. Host-side validation already possible (no router)

1. `python3 tools/lsw_tables.py` — format self-test (synthetic KATs for every codec).
2. Cross-check the codecs against the existing skeleton driver: patch `022`'s qid-map writer and
   patch `032`'s EQM writer must agree with `lsw_tables.py` (they were derived independently by
   earlier lanes; a disagreement is a bug in one of them).
3. The ifc action/key encoders can be unit-tested in the kernel with KUnit-style tests before any
   bench run.
4. `checkpatch`/`make` the target skeleton as today; this lane changes no patch.

## 7. First bench read plan implied by this lane (attended, read-only)

1. Verify the window map and the L2 counter block (`l2+0x40000..0x4003c`) read sanely.
2. Read ifc+0x50000 (action RAM) and ifc+0x60000 (counters) with `read_tab128` semantics
   (16-byte rows). The vendor never reads the action RAM, so this is the first test of whether the
   block exposes it; expect zeros or the seed actions if it does.
3. Read the seed IFC entries' counters before/after traffic to test the §3.6 interpretation.
4. Only after those should any write gate be armed; the write sets are unchanged from
   LSW-SPEC 7.7/7.9 and patches 022/025/031/032.
