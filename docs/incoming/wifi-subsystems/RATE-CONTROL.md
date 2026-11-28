# Rate control / the `alg_` layer - the firmware implementation and the host interface

**Lane:** `wifi-subsystems` (host-only). **Basis:** the host-side `alg_cfg` engine decode is
inherited from `wifi-rate-ctl` (task-179) and the wire/fire surface from `wifi-rc-impl-2`
(task-RC-2, the `rc2` fire artifact); **everything in §3-§7 is new in this lane** (the
firmware side: the alg dispatch, the per-band `ar` context, the 26-knob map, the rate table,
the per-station rate state, and the `get_current_ration` readback path).

Status in one line: **SET/GET already fires PASS (R6), and this doc decodes the firmware
state behind it plus the per-station rate readback - and the readback is already firable
with the existing `rc2` artifact (`rc_ration_get`), no new build needed.**

---

## 1. The split

```
host (vendor .ko alg engine / our rc2 driver)              chip firmware
--------------------------------------------               ---------------------------------
alg_cfg blob (10-B hdr + value)                  --g0 id2/key 0x0101--> key table (3 keys)
  cfg 401 rate_mode / 402 fec / ... / 422                    -> alg handler 0xD5FA6
  cfg 409 ar_dev_param (26 knobs)                            -> 34-range cfg-id dispatch
  cfg 410/413 per-rate counters                              -> per-id handler
  cfg 421 get_current_ration (MAC in value[0..5])            -> per-station rate report
answer (blob with dev_ret / GET value filled)     <-g1 id3 syn 0x0101-  handler return ->
                                                               blob+4 (dev_ret), then the
                                                               response builder 0x85914
```

The vendor's default rate adaptation runs entirely in the firmware; the host never
configures it (inherited finding, unchanged). The host *can* select `auto`/`fixed`, set the
26 `ar_dev_param` knobs, and **query the per-station TX/RX rate** - which is the observable
this doc makes usable.

## 2. Host messages involved (inherited [V], re-checked)

| direction | message | shape | role |
| --- | --- | --- | --- |
| H2D | **g0 id 2, key 0x0101** | 12 B hdr + 8 B token + u16 key + u16 len + alg blob + 4 B pad | `alg_cfg` carrier (`hmac_config_alg_send_event`); one blob per command |
| D2H | **g1 id 3, tag 0x5A5A** | `cookie0 u32 | cookie1 u32 | u16 syn=0x0101 | u16 len | body | 4 B pad` | response; body = request blob with `dev_ret` updated (SET) / value filled (GET) |
| H2D | config event g0 id 1 (other keys) | config-event frame | not this subsystem (see `wifi-vendor-userspace` S20) |

alg_cfg blob (10-byte header + value; little-endian):

    +0  u16 cfg_id       +2 u8 cfg_type (0 SET / 1 GET)   +3 u8 pkt_type token (13 = none)
    +4  u32 dev_ret      +8 u8 need_w4 (1 = the device answers)   +9 u8 reserved
    +10 value[]

The full 401..422 command table (SET/GET, blob lengths, value fields, enums) and the TPC
family are in `../wifi-rate-ctl/TABLES.md` T1-T7; the `rc2` module sysfs (`rc_rate_mode`,
`rc_rate_mode_get`, `rc_ar_set`, `rc_ar_get`, `rc_tpc_pow`, `rc_tpc_get`, `rc_ration_get`,
`rc_send`, `rc_status`, `rc_log`) is the fire surface (`../wifi-rc-impl-2/REPORT.md`).

## 3. Firmware dispatch (new [V])

### 3.1 g0 id 2 handler CA `0xD6068` - the keyed command carrier

```
hdr = msg_header(msg); payload = hdr + 0xC
module = 0xBC5D6(hdr[3])                      # band module lookup
scan 8-byte rows {u16 key, u16 x, u32 fn} with the key taken from hdr+0x14 (= payload+8);
  sentinel key 0x1451 ends the table; the rows are CA 0x106EFC, 0x106F04, 0x106F0C:
    0x00FE -> 0xD5B40       0x0101 -> 0xD5FA6      0x0102 -> 0xD5F80
call fn(module, u16 hdr+0x16 /*len*/, hdr+0x18 /*blob*/, fn,
        hdr+0xC /*cookie0*/, hdr+0x10 /*cookie1*/)
```

**Key 0x0101 = the whole `alg_cfg` family** (rate control, TPC, eq/otp/ns calibration
commands). The two 8-byte token words are forwarded to the handler - that is the response
cookie path.

### 3.2 key `0x0101` handler CA `0xD5FA6` - the alg engine (cfg-id range dispatch)

```
blob[4..7] = 0                                 # dev_ret = 0
scan 34 12-byte range rows at CA 0x106D4C+0x18: {u16 lo, u16 hi, u16 meta, ..., u32 fn @+0x20}
  -> find lo <= blob.cfg_id (u16 blob[0]) < hi
  -> dev_ret = fn(module, blob)                # fn(module, blob) -> int
if blob[8] (need_w4) == 1:
     0x85914(module, 0x101, len, blob, cookie0, cookie1)    # the g1 id3 response
```

This is the exact firmware half of the decoded host contract: **the response is sent iff
`need_w4 == 1`, and its body is the same blob with `dev_ret` replaced by the handler return.**
A GET handler fills the value bytes; a SET handler returns 0.

The 34 ranges (CA 0x106D4C + 0x18 + i*0xC; `meta` is a log class). The ones this subsystem
and its neighbours use:

| range (decimal) | handler CA | role |
| --- | ---: | --- |
| **`[400, 428)`** | **0x6B990** | **rate control 401..422** (this doc) |
| `[1800, 1815)` | 0x57E1C | TPC 1801..1809 |
| `[3500, 3530)` | 0x7243C | equipment/per-rate power 3501..3525 |
| `[1900, 1905)` | 0x79BAC | OTP 1901..1904 |
| `[2100, 2113)` | 0x7DF18 | cfg family 0x834.. |
| `[2500, 2507)` | 0x67680 | cfg family 0x9C4.. |
| `[2400, 2426)` | 0xC95F8 | cfg family 0x960.. |
| `[3500, 3530)` (eq) | 0x7243C | see above |
| `[4300, 4308)` | 0x9AB9C | ns rate 4304.. (from the host output table) |

### 3.3 the rate-control root CA `0x6B990` - per-cfg-id subhandler table

22 rows `{u16 cfg_id, u16 x, u32 fn}` at CA `0x10D1BC` (8-byte rows), dispatched by the
blob's cfg_id; the handler return becomes `dev_ret`:

| cfg id | firmware handler CA | command (host name) |
| ---: | ---: | --- |
| 401 | 0x6F864 | rate_mode |
| 402 | 0x6C048 | fec_coding |
| 403 | 0x6C404 | mu_fec_coding |
| 404 | 0x6BF78 | protect_mode |
| 405 | 0x6BEF8 | he_ltf_type |
| 406 | 0x6C340 | dcm_enable |
| 407 | 0x6BE60 | freq_bw_mode |
| 408 | 0x6B7DE | debug_log_switch |
| **409** | **0x6C4AC** | **ar_dev_param (26 knobs)** |
| **410** | **0x6BD3C** | **tx_cnt (per-rank rate index)** |
| 411 | 0x6F6D0 | hi_rate |
| 412 | 0x6C2E6 | he_sigb_rate |
| 413 | 0x6C28C | mu_tx_cnt |
| 414 | 0x6C20C | mu_rate |
| 415 | 0x6C160 | mu_rts_mode |
| 416 | 0x6F588 | legacy_rate |
| 417 | 0x6BCAA | preamble_type |
| 418 | 0x6F1F2 | gi_type |
| 419 | 0x6C53C | ar_probe |
| 420 | 0x6C0E8 | sigb_dcm |
| **421** | **0x6BB9C** | **get_current_ration (per-station rate report)** |
| 422 | 0x6C5E8 | ar_scen_mode |

## 4. The per-band `ar` (auto-rate) context (new [V])

`0xE166C(band_index)` returns `CA 0x18B184 + band_index*0xE4` for `band_index < 2` - a static
**2 x 0xE4 per-band ar context array in firmware RAM**. Every `ar_dev_param` knob lives in
this context, so the whole rate-adaptation configuration is a fixed observable address.

Known fields (from the handlers):

| offset | field | source |
| ---: | --- | --- |
| +0x02 | **rate mode** (0 auto / 1 fixed) | cfg 401 handler 0x6F864 |
| +0x01 | ar instance index | 0x6F864 -> `0xE0C00(0, ctx[+1])` |
| +0x0C..+0x78 | the 26 `ar_dev_param` knobs | 26-descriptor table, §4.1 |
| +0x94 + rank*0x14 | fixed per-rank rate descriptors (rank 0..3) | cfg 401 fixed-mode programming |
| +0x04 | [U] |

### 4.1 `cfg 409 ar_dev_param` - the complete firmware knob map (CA `0x1048F8`)

26 descriptor rows `{u8 knob, u8 width (1/2/3 = u8/u16/u32), u16 ctx_offset, u32 name_ptr}`
at CA `0x1048F8` (the `name_ptr` points at the firmware's own parameter-name strings that
follow the table). The handler matches `blob[10]` (knob id), then SET writes
`*(blob+0xB)` as u8/u16/u32 at `ar_ctx+offset`, GET reads the same width into `blob+0xB`
(4-byte value field). Machine output: `evidence/fw-rc-tables.txt`; the map:

| knob | width | ctx off | name |
| ---: | ---: | ---: | --- |
| 0 | u16 | +0x00C | sudden_good_delta_gdpt_ratio |
| 1 | u16 | +0x00E | sudden_bad_delta_gdpt_ratio |
| 2 | u16 | +0x01C | descend_protocol_pre_thrd |
| 3 | u16 | +0x01E | 11b_ascend_protocol_per_thrd |
| 4 | u16 | +0x020 | 11a_ascend_protocol_per_thrd |
| 5 | u8 | +0x022 | ascend_bw_rate_keep_cnt_thrd |
| 6 | u8 | +0x023 | descend_bw_min_pktcnt_thrd |
| 7 | u16 | +0x024 | ascend_bw_probe_pktcnt_min_thrd |
| 8 | u16 | +0x026 | descend_bw_probe_pktcnt_min_thrd |
| 9 | u16 | +0x02C | probe_gi_start_intvl_pktnum |
| 10 | u8 | +0x02E | probe_reduction_strategy |
| 11 | u8 | +0x02F | probe_per_init_strategy |
| 12 | u32 | +0x034 | tx_rate_aging_time |
| 13 | u32 | +0x038 | rx_rate_aging_time |
| 14 | u16 | +0x056 | descend_bw_event_trig_per_thrd |
| 15 | u8 | +0x068 | probe_update_best_opt_en |
| 16 | u16 | +0x06C | probe_update_best_same_nss_th |
| 17 | u16 | +0x06E | probe_update_best_diff_nss_th |
| 18 | u8 | +0x074 | vht_priv_rate_probe_switch |
| 19 | u8 | +0x075 | ht_priv_2_vht_probe_switch |
| 20 | u8 | +0x053 | suspect_collision_ppdu_cnt_th |
| 21 | u16 | +0x018 | cfg_vi_spec_per |
| 22 | u16 | +0x01A | cfg_vo_spec_per |
| 23 | u8 | +0x069 | gi1_with_2xltf_en |
| 24 | u16 | +0x076 | descend_bw_gdpt_better_thrd |
| 25 | u16 | +0x078 | ascend_bw_gdpt_better_thrd |

Note the table is **not** in host-order: rows 18-22 are firmware-order 20,21,22,18,19. The
host's own `g_ast_alg_cfg_ar_dev_param_tbl` uses the same ids (`wifi-rate-ctl` T3), so a
`rc_ar_set <id> <value>` round-trip is directly verifiable by reading `ar_ctx+offset`.

### 4.2 `cfg 401 rate_mode` handler (CA `0x6F864`)

* look up the ar ctx; `GET` -> `blob[10] = ar_ctx[2]`; return 0.
* `SET`: if `ar_ctx[2] == 0` and `blob[10] == 1` -> enter fixed mode: `ar_ctx[2] = 1`, then
  get the phy rate table `0xE0C00(0, ar_ctx[1])` and for rank 0..3, if the table entry
  `u16(entry+6) & 0x780` is nonzero, program `0x6F43C(entry+4+rank*4, ar_ctx+0x94+rank*0x14)`.
  If `ar_ctx[2] == 1` and `blob[10] == 0` -> back to auto (`ar_ctx[2] = 0`).
* A fixed-rate rank that cannot be programmed leaves the mode set but the rank unchanged -
  the GET readback is the truth.

### 4.3 `cfg 410 tx_cnt` handler (CA `0x6BD3C`) - the per-rank rate index

Resolves the phy rate table via `0xE0C00(type, band[0xD70])` with the `type` byte taken from
`blob[3]` (`0 -> 0`, `1/2 -> 1`, `5 -> 5`, `6/7 -> 7`, `12 -> 0x13`; other -> `0x8B2D`).
GET: `blob[10..13] = ((u16(table+6/+0xA/+0xE/+0x12) & 0x7FF) >> 7)` - **4 per-rank 4-bit rate
indexes**. SET: writes the nibble back into bits 7..10 of the same words. This is the
"per-rate stats/TX rate" observable for the fixed-mode rung.

## 5. The rate table (new [V], runtime BSS)

`0xE0C00(type, rank)` = `CA 0x16F9B0 + block + rank*0x14`:

| type | block offset | meaning `[I]` |
| ---: | ---: | --- |
| 0 | 0x00 | default/legacy rank block (2 ranks) |
| 1, 2 | 0x28 | 11b / 11ag rank block |
| 5, 6 | 0x50 | HT rank block |
| 7, 8 | 0x78 | VHT rank block |
| 9, 10, 11 | 0xA0 | HE rank block |
| 12 | 0xC8 | HE extended |
| 0x0F | 0xF0 | MU/OFDMA block |
| 0x10 | 0x118 | MU extended |
| 0x0D,0x0E,0x11..0x16 | 0x140 | common/other block |

Each 20-byte entry carries four u16 rate words at `+6, +0xA, +0xE, +0x12` with a 4-bit rate
index in bits 7..10 plus validity/flags in the low bits (`& 0x7FF` is used by cfg 410).
The table is in **firmware RAM and built at runtime** (`CA 0x16F9B0` is outside the image),
so its *contents* are boot state, not constants - the layout is what a probe needs.

## 6. The per-station rate state (new [V])

`0xE106C -> 0xE1030` gives the per-station rate-state element:

    rate_state(idx) = CA 0x18B34C + idx*0x514          idx < 0x40
    per-station TX rate descriptor:  rate_state + 0x47C   (6 bytes, +0x4FC for the class-6 copy)
    per-station RX rate records:     rate_state + 0x40 + 0x10*k   (k = 0..3)

Field use (offsets `[V]`, names `[I]` from the host formatter):

* TX descriptor `+0x47C..+0x481` = `{phy_code, bw/nss_code, ?, mcs_code, ?, ?}`; the report
  builder `0x9D4A0` reads `+0x47C` (phy), `+0x47D` (mapped enum), `+0x47E`, `+0x47F` (mcs via
  `0xE43E4`), `+0x480`, `+0x481` and packs 8 bytes; a **second copy at `+0x4FC`** is used for
  the class-6 ("MU") report.
* RX record path `0xE53C4`: reads `ar_ctx[2]` first - **the source depends on the rate mode**:
  * auto mode (`ar_ctx[2]==0`): object lookup of the station index (pool object, requires
    `obj[0x204] & 0x20`), then `0xE1494(sta, class)` -> `rate_state(idx) + (class+4)*0x10`
    (the four RX records; `class` from the map at CA `0x10650C`),
  * fixed mode: re-derives the report from the band rate table (`0xE0C00`) instead.
  It then validates/decodes the rate via `0xE34E8` (protocol/bw/nss/gi validity) and
  `0xE43E4` (mcs/protocol map).

### 6.1 `cfg 421 get_current_ration` - the readback path (CA `0x6BB9C`) [V]

Request: blob with `cfg_type = GET` and `value[0..5] = the station MAC`.
Firmware:

```
module = 0x961AE(*module)
idx = 0xFFF; 0x1028F4(module, blob+10, 6, &idx)      # MAC -> station index (0xFFF = absent)
if idx != 0xFFF:
    rec8 = 0; 0xE53C4(idx, 0, &rec8)                 # RX report (see above)
    blob[0x15..0x19] = RX phy, bw, nss, mcs, gi      # value[11..15]
    if 0x9D4A0(idx, 0, &rec8) != 0:                  # TX report
        blob[0x1A]=0x2D; blob[0x1B]=0x8B; blob[0x1C]=0; blob[0x1D]=0   # u16 0x8B2D status
        return 0
    blob[0x10..0x14] = TX phy, bw, nss, mcs, gi      # value[6..10]
    blob[0x1A..0x1D] = 0
    return 0
return 0x8B2D                                        # -> dev_ret, response still sent
```

Answer layout in the g1 id3 body (value = body+10):

| value off | width | field |
| ---: | ---: | --- |
| 0..5 | MAC[6] | the request MAC (echo) |
| **6** | u8 | TX phy-mode enum (`0xABB00` mapping) |
| **7** | u8 | TX bandwidth enum (fw code 3/4/5/6 -> 0/1/2/3, else 4) |
| **8** | u8 | TX nss |
| **9** | u8 | TX mcs |
| **10** | u8 | TX gi |
| **11** | u8 | RX phy-mode enum |
| **12** | u8 | RX bandwidth enum |
| **13** | u8 | RX nss |
| **14** | u8 | RX mcs |
| **15** | u8 | RX gi |
| 16..17 | u16 | status: `0` when both records exist, `0x8B2D` when the TX record is missing |
| 18..19 | - | 0 |

`dev_ret` in the response = `0` (records present) or `0x8B2D` (station absent / lookup failed).
The field ordering matches the host formatter's `tx_phymode/tx_bw/tx_nss/tx_gi/tx_mcs` and
the RX mirror (`wifi-rate-ctl` T7); the exact nss/mcs/gi byte assignment between value[8..10]
is `[I]` - the fire recipe resolves it by setting a known fixed rate and reading back.

## 7. What the host must set, and what it can read back

### 7.1 State the host must set

1. The corrected C2 (TYPE-1 context create) plus the ordered `txq_sync72` - the `rc2`
   fail-closed preconditions (`rc_precond_check`; the earlier type-3 defect).
2. `SET 401 rate_mode = auto (0)` - the deterministic-enable frame (11-byte blob,
   39-B frame). Optional: `SET 401 = fixed (1)` for the fixed-mode rung.
3. Optional `SET 409 ar_dev_param <knob> <value>` for any of the 26 knobs.
4. `GET 401` / `GET 409` / `GET 410` / `GET 421` for readback.

### 7.2 Observable readback

**Primary (already firable, `rc2` artifact):** `echo <mac> > /sys/.../rc_ration_get` sends the
30-byte `cfg 421 GET`; the D2H `g1 id3` answer lands in `rc_status` (`last_blob=...`) and
`rc_log`. This is the firmware's own per-station TX/RX rate report, i.e. the rate-selection
observable the R6 rung lacked. **No new build is required** - the firepack `rc2` module
already registers `rc_ration_get` (`../wifi-rc-impl-2/src/hi5622_rate_ctl.c`).

**Independent firmware-RAM readback** (`bar0read3 <phys>`; map from
`tools/fw_tables.py --readback`):

| observable | CA | phys | width | expected |
| --- | ---: | ---: | ---: | --- |
| ar ctx band0 (mode at `+0x02`, knobs at §4.1 offsets) | 0x18B184 | 0x40843184 | 0xE4 B | mode = last SET 401 value; knob bytes = last SET 409 |
| ar ctx band1 | 0x18B268 | 0x40843268 | 0xE4 B | same for band 1 |
| rate table | 0x16F9B0 | 0x408279B0 | runtime | per-rank rate words at `block+rank*0x14+6/+0xA/+0xE/+0x12` |
| per-station rate-state array | 0x18B34C | 0x4084334C | 0x40 x 0x514 | TX descriptor at `+idx*0x514+0x47C`; RX recs at `+0x40+0x10*k` |
| rx fallback record table | 0x151CC0 | 0x40809CC0 | - | used only when the per-user state is absent |

Readback caveats: the `ar` ctx and rate table are **runtime BSS** - read them after the AP
is up; a zeroed ar ctx means the rate-control object was never initialised (band down).
Do not read the RC misc window; use the same BAR0/iATU window the other lanes use.

### 7.3 Log / dmesg observables

The firmware logs through its own log ring for the two root paths (line ids: g0 id2 entry
`0x14a`/`0x163`/`0x172`, alg range `0x1a8`, cfg 409 `0x6d9`, cfg 410 `0x758`, cfg 401
`0x518`/`0x530`, cfg 421 none). Our driver prints the `RATE_CTL:` lines and the `rc_status`
parser output; a `dev_ret=0x8B2D` in the answer is the firmware's "user not exist"
refusal, not a wire error.

## 8. What a fire needs (the rungs)

**Rung RC-R6R (re-confirm, exists):** `firepack/rc2` load line + C2 TYPE-1 + `txq_sync72`,
2.4 GHz AP, `echo auto > rc_rate_mode`, `cat rc_status rc_log`,
`echo 1 > rc_rate_mode_get`. PASS = existing R6 markers **plus** the new readback:
`bar0read3 0x40843184` byte at `+0x02` = 0 after the auto SET; `rc_status last_blob` =
`91 01 00 0d 00 00 00 00 01 00 00` (SET) / `91 01 01 ...` GET. This proves the fw `ar`
context decoded here is the one the mode lands in.

**Rung RC-R6b (the rate-selection readback - the new capability):**

1. same load/preconditions; AP up; if possible associate **one** client (or use the AP's own
   MAC for the absent-station negative control);
2. `echo <client-mac> > rc_ration_get` (exactly one frame; the class is one-per-boot);
3. read `rc_status`/`rc_log`; decode the 30-byte body per §6.1 (value[6..15] = TX then RX
   report, value[16..17] = status);
4. **PASS (with client)** = one `g1 id3` syn 0x0101 answer, `dev_ret=0`, value[16..17]=0,
   and the reported TX/RX phy/bw/mcs are *plausible and non-zero* for the band;
   **PASS (without client)** = `dev_ret=0x8B2D` / value[16..17]=`0x8B2D` - the refusal path.
5. fixed-mode cross-check (optional, fresh boot): `SET 401 = 1` then `GET 401` = 1 and
   `bar0read3 0x40843184+0x02` = 1; the 421 report source switches to the rate table
   (documented in §6) - record both.
6. **STOP** on: a second rate message class on the same boot, a stalled frame never
   re-sent, a page != golden, or any exception.

**Never:** send a rate message before the corrected C2 attestation; use `h2d_ctx_create=3`;
expect `rc_ration_get` to fill a parsed struct (it captures the raw blob - that is enough).

## 9. Gaps (parked, with the reason)

| gap | status |
| --- | --- |
| exact nss/mcs/gi byte identity inside `value[6..10]` / `[11..15]` | [I] - resolved by RC-R6b with a known fixed rate |
| `0x1028F4` MAC->index internals and the `0x58E2C` index used by `0xE1030` | [U] - both are decodable with one more pass; not needed to fire |
| rate-table **contents** (runtime-built) | [U] by design - only the layout is static; a probe can snapshot it |
| `FUN_00058e2c` user/who derivation | [U] |
| the `+0x4FC` class-6 (MU) report copy | [V offset, I meaning] |
| `cfg 407 freq_bw_mode`, `cfg 422 ar_scen_mode` value semantics | partially [U] in `wifi-rate-ctl`; not on the critical path |
