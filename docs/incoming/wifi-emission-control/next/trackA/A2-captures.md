# A2 — captured stock H2D runtime census + unexplained-message hunt

**Agent:** a2-captures (Track A-2, shared task task-2). **Date:** 2026-12-02.
**Mode:** HOST-ONLY capture analysis. No router contact, no fire, no git; writes only in
`next/trackA/`. **Files written:** this file + `A2-claims.json` (`claims.json` in this
directory is A1's; the two are disjoint — the Lead can merge them).

**Pins (read in place, nothing copied):**

| artifact | pin |
| --- | --- |
| **the stock H2D sampler log (the census ground truth)** | `build/wifi-stock-h2d-census/h2d-stock.log` (gitignored) — 335,359 B, sha256 `423ebf26434b926b95f3916753cb59bf2c56b2f10b85be7123a69894e83c186b`; 1,129 `M` records; 86.518 s (ts 68391..154909 ms); sampler header `# omo_h2dsampler v2 ts0=68391 window=0x583f2000 module=hi5622v100_plat duration=90 period_ms=10 access=mmap`; ETE channel 0 only; sha reproduced here and in `wifi-stock-h2d-census/evidence/LOG-SHA256.txt` **[V]** |
| vendor host module (stock driver) | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` — 3,564,728 B sha256 `de78ec07…c5fd9521` (operation-brief pin; ET_REL, symbols) |
| vendor module decompile dump | `/home/shibbityshwab/vendorassoc/ko25-dump.c` (7,704,224 B; 4,566 §-delimited functions; Ghidra addr = sym addr + 0x10000) |
| pinned firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e20…c3ef311b`; **CA = file offset + 0x40000** |
| our driver (buildable) | `/home/shibbityshwab/stockparity/tree` (stock-parity rung; accepted line in `wifi-stock-parity/FIRE-RECIPE.md` §1) |
| the earlier stock capture (derived artifacts only) | `wifi-f1-from-capture/evidence/FAMILY-TABLE.txt` + `evidence/DECODE-LOG.md` (raw `/tmp/h2d-capture.log` is gone; sha256 `970b8006…75b1679`, 1,716 records, 604 valid, 240 s, different boot) **[V\*]** |
| stock userspace | `rootfs-2.5.24/` (`etc/config/wireless`, `lib/netifd/wireless/mac80211.sh`, `etc/init.d/{hsan_start,hsan_appm,softapd,wpad}`, `usr/bin/{wifi_init.sh,hi5622v100_cal_init.sh}`, `usr/sbin/softapd`) |
| prior lanes cross-checked | `wifi-stock-h2d-census` (validity rules, log), `wifi-f1-from-capture` (earlier capture), `wifi-stock-diff` (T2/T3/T7), `wifi-vendor-mlme` (MESSAGE-CATALOG), `wifi-vendor-cmds`, `wifi-vendor-order`, `wifi-h2d-catalog` (fw receive tables), `wifi-5g-smac-keys` (key→worker effects), `wifi-h2d-send/REPORT-G0ID1-HANDLER.md` (g0 id1 dispatch), phase16–27 docs |

Grades: **[V]** re-derived this operation from the named artifact (regen in §9); **[V\*]** a
committed lane/bench datum cited, not re-derived; **[I]** inference; **[U]** needs a device read
or an undecoded object.

---

## 0. THE ANSWER (one paragraph)

The stock's captured H2D traffic around AP start is **two clearly separated streams**. (i) A
0–16 s bring-up block in which each AP VAP gets its per-VAP configuration in order:
`0x0000` set_mac → (`0x01CF`/`0x0124`/`0x015D`/`0x03E4`/`0x000B`/`0x003C`/`0x0052`
channel+band config) → `0x0005` SSID → `0x0069` mode → `0x0052`/`0x07E8` → `0x0073`
FSM state → `0x0065` VAP start → `0x0127` beacon config, with the 2.4 GHz VAPs additionally
getting `0x00F7` (country, 136-B), `0x0078`/`0x0079` keys, `0x000B`, `0x003C`, `0x006F`,
`0x00EC`, `0x02BD`/`0x02C2`, `0x011E`, `g0 id2` (alg/ATF), `g0 id36` (BSS color) and the
EDCA steady-state start. (ii) A post-AP-start runtime stream that contains **only three
families**: `g0 id29` EDCA-opt timeout (181 of the 332 length-valid frames), `g0 id1 key
0x00D8` AMSDU-MIB enable (39), and `g0 id1 key 0x0127` set_beacon re-posts with interval/DTIM 0
(8). Re-deriving the census independently (332 length-valid, 4 stale-head aliases, 793 torn; 26
config keys; 7 non-key families) and joining it against the 2.5.24 vendor module's senders and
against the firmware's two config-key dispatch tables (CA `0x10C23C` table A, 217 rows; CA
`0x103BF8` table B, 88 rows) accounts for **every captured message**: no captured
`(group,id,key)` lacks a named vendor sender or a firmware worker, and the only content anomaly
is stale host stack/heap — an IEEE 1905.1 Ethernet-header fragment inside the declared payload of
34/181 length-valid EDCA frames (frame+50) — not a message. **The stock therefore sends no
post-AP-start admission/RX-filter message that our driver omits**, so Track A's remaining
capture-proven differences are body/order values *inside* the bring-up block, headed by one that
is decisive for the "stock=one set_mac" model: **the stock posts exactly one key-`0x0000`
set_mac per VAP with the create-mode byte left 0 (SMAC chain-A branch only), while the accepted
line still posts it twice through a firmware-RAM `mctx[0x3E9]=2` poke (round 247's
single-post negative was a class-A variance, so the stock path is untested, not refuted)**;
then `0x0065` body[0]=1 / body[4..7]=a non-zero host pointer (ours 0/0), the forced early
`0x0073{3}` that neither captured 2.4 VAP ever posts, `0x0069` body[3]=0xC3 → `mctx[0x1D]`
(ours 0), the missing 136-B `0x00F7` on the 2.4 VAP, and the `0x0052` body (captured `0x07`
for ch6, our builder writes `0x06`). Ranked by plausibility of gating unicast mgmt RX:
single-set_mac/create-mode state > `0x0065` body bytes > the `0x0073` sequence/order > `0x0069`
body[3] > `0x00F7`-on-2.4 body > the never-posted 11k/11v/HE-GI/country-IE/ACS/DFS/EDCA/alg
families (all status/PHY/beacon, no MAC address/filter state) > the runtime families (status
traffic; cannot gate admission). The capture's decisive value is the negative: **there is no
"missing runtime H2D message" to find.**

---

## 1. Method — independent re-derivation of the census

I did **not** reuse the lane decoder's classifications. I wrote an independent parser
(`/tmp/a2/indep_census.py`, logic in §9) that parses the `M` records, applies the validity
rule from scratch, re-folds the aliases by content, and extracts bodies; then I compared the
counts against the committed lane tools (`wifi-stock-h2d-census/tools/decode_stock_census.py`,
which I also ran: selftest PASS, identical split) and against the committed
`wifi-stock-diff/evidence/STOCK-TIMELINE.txt`. Independent reproductions agree exactly.

### 1.1 Validity rule (re-derived)

A record is a real host send iff **node `len` == frame total (u16 at +4) == bytes read**,
`12 <= len <= 0x700`, and the transport tag `0x5A5A` sits at +10. 1,129/1,129 records carry
the tag; **793/1,129 (70.2 %) fail `len == total` and are torn** (stale node descriptor /
recycled buffer / sampler re-walk, incl. over-reads past the 16-B message buffer). Four records
are length-valid but have an out-of-space leading group nibble (`0x0c`); they are stale-head
aliases, not a family.

| class | n |
| --- | ---: |
| total M records | 1,129 |
| **length-valid sends** | **332** |
| stale-head aliases (`g12 id1` → canonical) | 4 |
| torn | 793 |

### 1.2 Family and key census (332 valid) [V]

| family | n | frame geometry (protocol bytes as text) |
| --- | ---: | --- |
| `g0 id29` | **181** | 72 B = 12-B HCC header (`00 01 00 <fb> 48 00 1d 00 00 00 5a5a`) + 60-B payload |
| `g0 id1` | **142** | config event: 12-B hdr \| 8-B preamble (byte +4 = 0x01) \| key u16@+20 \| dlen u16@+22 \| body@+24 \| 4-byte tail; total = 28+dlen |
| `g0 id2` | 4 | 39 B = hdr + 27-B payload (alg cfg: u32 word, u32 word, key u16@+8=0x0101, len u16@+10, 11-B data) |
| `g0 id32` | 2 | 23 B = hdr + 11-B app-IE payload (`dlen=0`, flag word 4) |
| `g0 id36` | 1 | 20 B = hdr + 8-B BSS-color bitmap |
| `g0 id12` | 1 | 520 B = hdr + 508-B scan request (5 GHz channel list) |
| `g0 id22` | 1 | 52 B = hdr + 40-B channel-sync struct (5 GHz ch36) |

26 distinct config keys (counts, desc): `0x00D8`=39, `0x0073`=11, `0x0069`=9, `0x07E8`=9,
`0x0127`=8, `0x01CF`=6, `0x0052`=6, `0x07D9`=5, `0x0124`=5, `0x000B`=5, `0x0000`=4,
`0x0005`=4, `0x015D`=4, `0x0065`=4, `0x003C`=4, `0x07E7`=3, `0x03E4`=3, `0x00F7`=3,
`0x011E`=2, `0x0078`=2, then 1 each: `0x0079`, `0x02BD`, `0x02C2`, `0x00EC`, `0x006F`,
`0x00E8`.

The four aliases fold onto `g0 id1 key 0x00D8` (48-B, len 48) ×1 and `key 0x0127` (184-B)
×3 — byte-identical from +4 onward except stale preamble bytes on two (confirmed by content
comparison, not just length).

### 1.3 Torn records still carry real content — handled but not trusted

793 torn records: 382 `g2 id29` HCC-timer class (16-B message, payload = host kernel pointer;
the firmware has **no** group-2 id-`0x1d` handler), 143 `g4 id0` D2H OAM log, 93 `g4 id4`
D2H heartbeat, 101 `g0 id1` torn/over-read (40 of them have a complete config geometry behind
the stale node — I re-extracted those keys: they duplicate the valid-key set **plus one key,
`0x01EE`**), 33 `g0 id29`, 12 `g2 id0`, and the rest D2H residue classes. The one
torn-only key `0x01EE` is STA power-save (see §3) — no H2D message was found only in torn
records otherwise.

### 1.4 CORRECTION: the IEEE 1905.1 fragment is also *inside* valid EDCA payloads

The census lane reported the fragment `01 80 c2 00 00 13 … 89 3a` (IEEE 1905.1 Multi-AP
Ethernet header; SA = the device radio MAC) as a sampler over-read from adjacent DRAM. That is
true for the torn 16-B timer reads, **but 34 of the 181 length-valid `g0 id29` frames carry the
fragment inside their declared 60-B payload at frame+50** (e.g. ts_rel 21.293 s, node
`0x84ac9e40`, chip 10: 20 × 00, 18 × ff, then the fragment ending `… 00 1f 00 80`; the
fragment's last two bytes vary 0x1f/0x20/0x23/0x29/0x32). There are six distinct EDCA payloads:
147 × (20 × 00 + 40 × ff), 34 × (20 × 00 + 18 × ff + 22-B 1905 fragment). This means the EDCA
payload's tail is **not deterministic protocol data** — it is stale host stack/heap copied into
the message (the vendor builder memsets the payload but the captured frames show otherwise in
this build/boot). Consequence for every lane: **do not attribute meaning to `g0 id29` payload
bytes beyond the first 20**, and the census's "fragment = over-read only" phrasing needs this
amendment. It is *not* an H2D message.

---

## 2. The reconstructed captured sequence

### 2.1 Phases (all times = seconds after capture start; t0 = 68.391 s device uptime) [V]

| phase | t (s) | valid records | content |
| --- | --- | ---: | --- |
| P1 bring-up | 0.0 – 16.0 | 119 | teardown residue (chips 0/1/3/5 `0x0073{0}` at 0.7–2.2 s), then the VAP bring-up block (5.8–14.5 s) |
| P2 steady | 16.0 – 64.0 | 129 | `g0 id29` ×111, `0x00D8` ×16, `0x0127` re-post ×2 |
| P3 restart churn | 64.0 – 76.0 | 43 | `g0 id29` ×37, `0x00D8` ×3, `0x0127` re-post ×3 |
| P4 5 GHz re-post/restart | 76.0 – 77.0 | 11 | `0x0052, 0x0065, 0x0069, 0x0073, 0x07D9×4, 0x07E7, 0x07E8×2` (chip 10/9) |
| P5 tail | 77.0 – 86.5 | 30 | `g0 id29` ×27, `0x00D8` ×3 |

The capture starts after the VAP contexts exist: **no `0x0064` VAP-create frame is present**
(valid or torn) in the whole 86.5 s — the creates happened before t0 (or on a manager path not
sampled). This is the single biggest coverage hole for the "around AP start" question and is
stated again in §7.

### 2.2 Per-VAP bring-up sequences (exact captured order/values) [V]

The captured VAP instances are identified by the HCC header field B (sampler "`chip`"). Prior
lanes map 7/8 to the 2.4 GHz AP VAPs; 9/10/11 are the other (5 GHz/hidden/guest) VAPs; 0/1/3/5
are non-AP/teardown instances. The two 2.4 GHz AP VAPs (the mission's targets):

```
chip 7 (2.4 AP), t_rel:
  5.790  0x0000 set_mac    body = <generated LA MAC> 00 00        (e8 11 52 c5 17 6b 00 00)
  5.934  0x01CF mib_by_bw  body = 00 01
  5.934  0x0124 channel   body = 00 01 06 00
  5.934  0x0005 SSID      body = 09 8d bf "Cudy-1C73" 00 …     (len 9; bytes 1–2 are stack junk)
  5.934  0x000B uapsd     body = 01
  7.273  g0 id36 bss-color payload = 09 00 01 02 00 00 00 04
  7.283  0x00D8 amsdu     body = 01 00×19
  7.283  0x0069 set_mode  body = 0a 00 02 c3
  7.283  0x0052 set_freq  body = 07
  7.283  0x07E8 tx_cali   body = 00
  7.284  0x0073 state_syn body = 01
  7.284  0x0065 vap_start body = 01 0a 00 02 | 74 0c 06 c0 | 00 00 00 00
 11.930  0x00D8 + 0x0127 set_beacon (change_beacon form: interval 0, DTIM 0, start 0)
  8.186  0x02BD 11v       body = 01
  8.186  0x02C2 11k       body = 01
(chip 8, the second 2.4 AP VAP, additionally: 0x011E "idle_scan 0" 7.003, 0x00F7 country
 136-B 7.059, 0x0078 key 7.090, 0x0079 default-key 7.090, 0x003C short-preamble 8.212,
 g0 id2 alg ×2 8.222, 0x00EC country-IE 8.222, 0x006F HE-GI 8.222, hidden flag set in its
 0x0127 bodies; its 0x0124/0x015D pair is posted 7.090 and again AFTER its 0x0065 at
 7.779/7.809)
```

```
chip 10 (5 GHz AP), t_rel:  0x0000? (set_mac before t0) ; 0x00F7 10.117 ; 0x01CF 10.159 ;
  0x07E8 10.159 ; 0x0124 01 07 24 c3 ; 0x015D 07 ; 0x0005 0c 00 00 "Cudy-1C73-5G…" ;
  0x000B ; 0x00D8 ; g0 id12 508-B 5G scan request ; second 0x0124/0x015D at 12.3/12.5 ;
  0x0069 0a 01 07 c3 @13.212 ; 0x07E8 02/03 ; 0x07E7 01 ; g0 id22 40-B ch36 sync 13.212 ;
  then NOTHING until the P4 restart at 76.214: 0x07E7{00}, 5×0x07D9 (chip 9), 0x07E8{00},
  0x0052{24}, 0x0069{0a 01 07 c3}, 0x0073{01}, 0x0065{01 0a 01 07 | 2c 19 65 c3 | 0}
chip 11 (5 GHz AP/hidden): 0x0000 @10.015 ; 0x00F7 13.273 ; 0x01CF 13.304 ; 0x0005 13.304 ;
  0x000B ; 0x00D8 ; 0x0127 START form (interval 100, DTIM 2, privacy 1, RSN+WMM IEs,
  [0x8A]=[0x8B]=[0x8C]=[0x8D]=1, mode 0x0A, start flag [0x93]=1) ; 0x0073{03} 13.304 ;
  0x0078 key 13.304 ; 0x003C 14.406 ; g0 id2 ×2 14.417 ; 0x0005 re-post 14.427
chip 9 (5 GHz AP):        0x0000 @9.800 ; 0x003C 14.442 ; 0x0073{04} 14.452 ;
  0x0065{00 0a 01 07 | 17 00 00 00 | 0} 14.452 ; 0x00E8{00 00} 14.463
```

Facts that matter later:
* **`0x0065` body**: 3 of 4 captured starts carry **body[0]=1** and a **non-zero body[4..7]**
  (chip7 `74 0c 06 c0`, chip8 `8c da 64 c3`, chip10 `2c 19 65 c3`; chip9 has arg 0 and
  `17 00 00 00`). Every body is 12 B, mode 0x0A, band/bw as expected, body[8..11]=0.
* **`0x0073` body values**: {0}×5 (chips 0/1/3/5), **{1}×4 (chips 7, 8, 8, 10)**, **{3}×1
  (chip 11)**, **{4}×1 (chip 9)**. **No `{3}` precedes either 2.4 GHz `0x0065`** — the 2.4
  VAPs post `{1}` immediately before their `0x0065` (t=7.284 for both). The only `{3}`
  belongs to chip 11, the VAP whose `0x0127` is the only start-form body in the capture.
* **`0x0124` bodies**: 2.4 = `00 01 06 00` (×3); 5 GHz = `01 07 24 c3` (×2).
* **`0x0069` bodies**: `0a 00 02 c3` (2.4, ×6), `0a 01 07 c3` (5 GHz, ×2), `0d 01 07 c3`
  (5 GHz mode 13, ×1). The 4th byte is **0xC3 in all 9 frames** — see §4.3 for why (stack
  padding).
* **`0x0127` bodies**: 8 captured; the five fields are interval/DTIM = (0,0) on every 2.4
  body and on the three re-posts, and (100,2) only on the chip-11 start form. All eight carry
  privacy=1 with the RSN IE, [0x8A]=1, **[0x8B]=1 even on 2.4**, [0x8C]=[0x8D]=0 on 2.4 and 1
  on the chip-11/5 GHz bodies, [0x8E]=0x0A (HE), [0x93]=1 only on the start form.
* **`0x0052` bodies**: 2.4 = **`07` for a channel-6 VAP** (3 sends at t=7.283/7.284);
  5 GHz = `24` (36). Semantics of the 2.4 value are not documented by any lane [U] — see §4.3.
* **`0x0000` bodies**: 4 total, one per VAP (chips 7,8,9,11), all the vendor's generated
  locally-administered MAC pattern `?? 11 52 ?? ?? ??` + `00 00` (e.g. `e8 11 52 c5 17 6b
  00 00`). **Exactly once per VAP.**
* `0x01F7` (DFS country mode) is **not** in this capture; it is stock-observed once in the
  earlier 104-s capture (see §6) — do not call it a project-only extra.

### 2.3 The post-AP-start runtime stream (the decisive census for Track A) [V]

From t > 16 s (after the bring-up block; also true after each later start), **every** captured
H2D send is one of:

| message | n (P2/P3/P5) | body | role (firmware worker) |
| --- | ---: | --- | --- |
| `g0 id29` EDCA-opt timeout (`hmac_edca_opt_timeout_fn`) | 111/37/27 = **175** | 60-B payload, first 20 B stats; tail non-deterministic (§1.4) | per-chip EDCA/MAC context sync (writes ctx +0x4aa/+0x533/+0xdb bit2); **not** an RX-ring or TRX enable; no D2H reply |
| `g0 id1 key 0x00D8` AMSDU MIB (`hmac_config_mib_amsdu_aggregate_ative`) | 16/3/3 = **22** | 20 B `01 00×19` (enable=1) | writes the per-VAP MIB enable byte (`[ctx+0x190]+0x4c`) |
| `g0 id1 key 0x0127` set_beacon re-post | 2/3 + the P4 ones | 156 B, interval 0, DTIM 0, start flag 0 | beacon-template refresh (change_beacon form) |

The t=76.214 s (P4) cluster is the only later live configuration: `0x07E7{00}`, five
`0x07D9` 116-B channel-status maps (chip 9), `0x07E8{00}`, `0x0052{24}`, `0x0069{0a 01 07
c3}`, `0x0073{01}`, `0x0065{01 0a 01 07 …}` for chip 10 — a 5 GHz VAP (re)start. It contains
**no** `0x0124`, `0x0005`, `0x0127` or `0x0000` (those had been posted earlier in P1).

**Therefore: there is no captured post-AP-start message that programs an RX filter, an
admission record, a mgmt-subtype mask or the MAC address block. The only post-start traffic is
periodic TX/EDCA/AMSDU status plus beacon-template refresh.** This is the central negative for
Track A: any "runtime message" hypothesis is dead on the capture evidence.

---

## 3. Explanation census — every captured message, twice

### 3.1 The full join: captured key/family → vendor host sender → firmware worker [V]

Two independent derivations: (a) the 2.5.24 vendor module decompile (I scanned all 4,566
§-delimited functions for `hmac_config_send_event`/`hcc_msg_tx` call sites with literal key
immediates and mapped the enclosing symbol); (b) the pinned firmware's own dispatch data: the
g0 id1 handler `0x43D59` linear-searches **table A CA `0x10C23C` (217 × 8 B
{key u16, pad, worker u32})** then **table B CA `0x103BF8` (88 × 8 B)**, and the (group,id)
tables CA `0x10CCFC` (g0, 40 × 12 B) / CA `0x10CC18` (g2, 19 × 12 B). I decoded all four
tables from FIRMWARE.bin myself (sanity: table-A row 92 = key `0x00F7` → worker `0x45A31`,
matching the committed `wifi-fw-desc-table` claim).

| captured key/family | n in 1129 log | vendor sender (2.5.24 module) | firmware worker | our current line posts it? |
| --- | ---: | --- | --- | --- |
| `g0 id1 key 0x0000` | 4 | `hmac_config_set_mac_addr` (0x83668) ← add_vap / ndo_set_mac | A17 → 0x840B5 | **yes** (`vap_set_mac=1`) but **twice** + mode poke (see §4.3) |
| `0x0005` | 4 | `wal_config_set_ssid`/`hmac_config_set_ssid` | A18 → 0x82879 | yes |
| `0x000B` | 5 | `hmac_config_set_uapsden` / `wal_config_set_uapsd_en` | A52 → 0xA09F1 | yes (stock_parity bandcfg) |
| `0x003C` | 4 | `hmac_config_set_shpreamble` / `wal_config_set_shpreamble` | A46 → 0x811B9 | yes (stock_parity bandcfg) |
| `0x0052` | 6 | `hmac_config_set_freq` / `wal_config_set_freq` / `hmac_config_priv_iter_vap_set_channel` | A9 → 0x42045 | yes (stock_parity bandcfg) — **body differs, §4.3** |
| `0x0064` | 0 (not captured) | `hmac_config_add_vap_sync_all` | A1 → 0x449E5 | yes (20-B g0 body; stock WAL body 24 B) |
| `0x0065` | 4 | `hmac_config_start_vap_event` | A2 → 0x46395 | yes — **body differs, §4.3** |
| `0x0069` | 9 | `hmac_set_mode_event` | A5 → 0x839B5 | yes — **body[3] differs, §4.3** |
| `0x006F` | 1 | `hmac_config_set_he_gi` / `wal_config_set_he_gi` | A106 → 0x81C45 | **no** |
| `0x0073` | 11 | `hmac_config_vap_state_syn` ← `hmac_fsm_change_state` | A20 → 0x84921 | yes — **sequence differs, §4.3** |
| `0x0078` | 2 | `hmac_config_11i_add_key` / `wal_config_add_key` | A78 → 0xA5825 | yes (only when a key is added) |
| `0x0079` | 1 | `hmac_enc_11i_default_key_msg` | A80 → 0xA5C9D | yes (key path) |
| `0x00D8` | 39 | `hmac_config_mib_amsdu_aggregate_ative` | A41 → 0x81039 | yes at init only (stock repeats it at runtime) |
| `0x00E8` | 1 | `hmac_config_sync_cmd_common(cmd 0xE8)` ← `hmac_config_set_sta_pm_on` | A124 → 0x42F89 | **no** (STA PS) |
| `0x00EC` | 1 | `hmac_config_add_cuntry_ie` / `wal_config_add_cuntry_ie` | **B10 → 0x80FF5** | **no** |
| `0x00F7` | 3 | `hmac_config_set_country` / `wal_config_set_country` | A92 → 0x45A31 | band 1 only, **different body**; **never on 2.4** (§4.3) |
| `0x011E` | 2 | `hmac_config_acs` / `wal_config_acs` | **B35 → 0xA1A59** | **no** |
| `0x0124` | 5 | `hmac_config_set_channel` / `hmac_chan_follow_reset_channel` | A108 → 0x841B9 | yes |
| `0x0127` | 8 | `hmac_config_set_beacon` ← `wal_config_set_beacon` | A110 → 0x84DA5 | yes (start form; capture 2.4 bodies are re-posts) |
| `0x015D` | 4 | `hmac_40M_intol_sync_event` ← `hmac_40M_intol_sync_data` | A115 → 0xB2411 | yes (stock_parity) |
| `0x01CF` | 6 | `hmac_config_set_mib_by_bw` | A109 → 0x84D15 | yes (stock_parity bandcfg) |
| `0x01EE` | 0 valid / 1 torn | `hmac_config_sync_cmd_common(cmd 0x1EE)` ← STA PM | A121 → 0x4213D | **no** (STA PS) |
| `0x01F7` | 0 (1 in 104-s capture) | `hmac_config_set_country_for_dfs` | A93 → 0xB5B9D | band 1 yes |
| `0x025F` | 0 (1 in 104-s capture) | `hmac_config_set_cus_rf` | A147 → 0x82851 | **no** |
| `0x02BD` | 1 | `hmac_11v_cfg_bsst_switch` / `wal_11v_cfg_bsst_switch` | A138 → 0x438F1 | **no** |
| `0x02C2` | 1 | `hmac_config_set_11k_switch` / `wal_config_set_11k_switch` | A212 → 0x427D1 | **no** |
| `0x03E4` | 3 | `hmac_check_ap_channel_follow_sta` | A8 → 0x84261 | yes (stock_parity bandcfg) |
| `0x07D9` | 5 | `hmac_config_ch_status_sync` | A23 → 0x4366D | **no** |
| `0x07E7` | 3 | `hmac_dfs_cac_stop/start/timeout` | A94 → 0xB58FD | **no** |
| `0x07E8` | 9 | `hmac_chan_tx_cali_sync` | A96 → 0x429B1 | yes |
| `0x0004` | 0 in either capture | `hmac_config_set_module_flag`-class (module-flag write) | A0 → 0x811CD | **no** (not observed stock) |
| families | | | | |
| `g0 id2` | 4 | `hmac_config_alg_send_event` ← `wal_config_alg_cfg_param_host_entry` (alg WID `0x101`) | g0 table id 2 → 0xD6069 | **no** |
| `g0 id12` | 1 | `hmac_enc_scan_send_req` | g0 id 0x0C → 0x6494D | scan path only (not AP start) |
| `g0 id22` | 1 | `hmac_chan_do_sync` | g0 id 0x16 → 0x62D89 | **no** |
| `g0 id29` | 181 | `hmac_edca_opt_timeout_fn` | g0 id 0x1D → 0xB568D | only one-shot via the sysfs `h2d_send` lab path; not in the AP plan |
| `g0 id32` | 2 | `hmac_config_h2d_send_app_ie` ← `hmac_config_set_app_ie_to_vap` | g0 id 0x20 → 0x85631 | **no** |
| `g0 id36` | 1 | `hmac_scan_config_bss_color` ← `hmac_scan_proc_scan_comp_event` | g0 id 0x24 → 0xB55E1 | **no** |

Conclusions:
1. **Every captured message is explained twice** (named host sender + firmware worker). There is
   no captured "unexplained message".
2. **22 captured config keys and all 6 captured non-key families are absent from
   `wifi-vendor-mlme/MESSAGE-CATALOG.md`** (the catalog covers only the AP admission path:
   `0x0000,0x0064,0x0065,0x0069,0x0072,0x0073,0x0124,0x0127,0x07E8,0x00B2,0x0140` + the per-user
   family). Missing from the catalog but captured: `0x0005,0x000B,0x003C,0x0052,0x006F,0x0078,
   0x0079,0x00D8,0x00E8,0x00EC,0x00F7,0x011E,0x015D,0x01CF,0x01EE,0x01F7,0x025F,0x02BD,
   0x02C2,0x03E4,0x07D9,0x07E7` + families `g0 id2/12/22/29/32/36`. This is a **catalog
   coverage gap, not an unexplained-message gap** — this report closes it (§3.1).
3. **The WAL-only auth-mode message `0x006D` has no row in table A or B** (checked) → it cannot
   be dispatched on the g0 carrier; the prior lanes' claim holds. In contrast, **our invented
   `0x02EA` mgmt-filter key DOES have a worker** (table B row 60 → 0x49E55): the stock never
   sends it, but if we do, the firmware acts on it. Round 246's on/off equality therefore tested
   a live-but-ineffective message, not a dead one.
4. **g2 id 0x18 (MAC-ISR status forward, `shuangta_irq_host_all`)** has no witness in either
   stock capture (86.5 s + 104 s of radio-up operation) **and no group-2 handler in the
   firmware** (the g2 table has no 0x18 row; the g0 table has id 0x18 → 0x5F8BD, which only the
   "destination nibble selects the table" hypothesis would route). Either it is not posted in
   normal AP operation or it rides a path the sampler doesn't see. Not an admission candidate
   (probes are delivered on our boots where it is also never posted).

---

## 4. The unexplained / diff hunt

### 4.1 (a) Messages NOT explained by the vendor-mlme MESSAGE-CATALOG

None is unexplained by the module/firmware — all 22 keys + 6 families are explained in §3.1.
The catalog simply never enumerated them. The only *content* that is genuinely unexplained is
the IEEE 1905.1 fragment embedded in 34/181 valid EDCA payloads (§1.4): stale host memory, not
a message; do not decode it as one.

### 4.2 (b) Captured messages our current driver never posts

Against the accepted line (`wifi-stock-parity/FIRE-RECIPE.md` §1, which arms
`stock_parity=1` and therefore the five band-config frames `0x01CF/0x03E4/0x000B/0x0052/0x003C`
and `0x015D`):

| captured message | captured body (stock) | why it might matter |
| --- | --- | --- |
| `0x00F7` **on band 0** | 136 B, 8 records, CC "US", identical on all bands | the only bring-up message posted on the 2.4 VAP that we omit entirely (our desc_table is band-1-only and a **40-B / 2-record** body) |
| `0x006F` HE-GI | `01 00 00 00` | HE guard-interval config (PHY) |
| `0x00EC` country IE | `01 00 00 00` | add-country-IE switch (beacon IE) |
| `0x02BD` 11v BSS-transition | `01` | 802.11v enable (writes ctx+348) |
| `0x02C2` 11k switch | `01` | 802.11k enable |
| `0x011E` ACS | ASCII `idle_scan 0` | ACS/idle-scan trigger |
| `0x07D9` channel status | 116-B 29 × u32 map (values 1/2/3) | channel-status sync (no device write in its worker) |
| `0x07E7` DFS CAC | `00`/`01` | DFS CAC start/stop (writes the band-1 SMAC sub-base 0x4010E000…) |
| `g0 id2` alg | payload key `0x0101`, len 0x0b, 11-B data (ATF mode / min-prop, per rootfs) | vendor userspace "alg" config; **host words in payload** (handler may deref — do not synthesize blindly) |
| `g0 id22` chan sync | 40-B struct (ch36, bw7) | channel switch sync (5 GHz in this capture) |
| `g0 id29` EDCA runtime | 60-B payload | periodic per-chip EDCA/MAC status; **status, not config** |
| `g0 id32` app IE | 11 B, dlen 0 | beacon app-IE slot |
| `g0 id36` BSS color | 8-B bitmap | HE BSS-color set from a scan completion |
| `0x00E8` / `0x01EE` | 2 B / 1 B | **STA** power save (device has STA vap1/vap9) — irrelevant to an AP |
| `0x025F` custom RF | (1 in 104-s capture) | custom-RF copy; worker does no device write |
| `0x0004` | never captured | module-flag write; no stock witness in either capture |

Also *counts/roles* differ: the stock repeats `0x00D8` at runtime (39 sends over 86.5 s); our
driver posts it **once at init**. That is the AMSDU-MIB enable per-VAP; the stock re-posts it
whenever it (re)configures the VAP, ours only at load.

### 4.3 (c) Messages both sides post, with different body length/value/order

These are the only capture-proven deltas of the kind Track A is hunting (all values are
stock-captured; ours are from the current tree):

| # | message | stock captured | ours (current tree/line) | evidence |
| ---: | --- | --- | --- | --- |
| **C1** | `0x0000` set_mac **count + create-mode** | **exactly 1 per VAP** (4 posts for 4 VAPs), body = generated LA MAC + 2 uninit bytes (e.g. `e8 11 52 c5 17 6b 00 00`), create-mode body[6]=0 (vendor hipriv add path) → SMAC chain-A branch only | `set_mac_twice=1` in the accepted line: first frame, then host writes firmware RAM `u8[mctx+0x3E9]=2`, **posts the SAME frame a second time** (admission-record branch), then restores 0. Stock sends it once and never leaves mode 2 | §2.2; `hi5622_scan.c` set_mac_twice block (`u8[mctx+0x3E9]=2` RMW); wifi-vendor-order §1.2/§3; **round 247's `set_mac_twice=0` negative was a class-A variance → this stock path is untested, not refuted** |
| **C2** | `0x0065` body | `[0]=1, [1]=0x0A, [2]=band, [3]=bw, [4..7]=non-zero host pointer` (e.g. `74 0c 06 c0`), [8..11]=0 | `HI5622_VAP_START_G0_ARG=0`; body[4..7]=0 (`WORD=0`); body[1] = mode (0x0A via `vap_start_fsm_mode=1`), [2]/[3] now stock bandwidth | §2.2; `hi5622_vap_start_g0.c/.h`; worker stores [2]→mctx[0x11], [3]→[0x12], [4..7]→mctx[0x444]; [0]/[1] handling per decode: [1] feeds CA 0xD4048 |
| **C3** | `0x0073` sequence | 2.4 APs post **`{1}` directly before `0x0065`**; `{3}` observed only for a different VAP (chip 11); `{4}` for chip 9. No `{3}` in the 86.5 s for chips 7/8 | `stock_parity=1` forces **early `{3}`**, then the late state-1 after the `0x0124` re-post + `0x015D` | §2.2; the prior lane's "stock 2.4 drives {3}→{1}" is **not supported by the capture** (§7) |
| **C4** | `0x0069` body[3] | **0xC3 in all 9 frames** → worker stores it into `mctx[0x1D]` | 0x00 | §2.2; vendor source: `hmac_set_mode_event` sets only bytes 0..2 of a 4-byte stack struct (`local_18/17/16`) and sends 4 B → byte 3 is uninitialized stack padding; the firmware worker still stores it (stock=mctx[0x1D]=0xC3, ours=0) |
| **C5** | `0x0124` body | 2.4 `00 01 06 00`; 5 GHz `01 07 24 c3` | 2.4 `00 01 06 00` (match); 5 GHz our body[3]=0 vs stock 0xC3 (→mctx[0x13]) | §2.2 |
| **C6** | `0x0127` body | privacy=1/RSN; [0x8A]=[0x8B]=1 on 2.4 too; [0x8C]=[0x8D]=0 on 2.4; [0x8E]=0x0A; [0x93]=1 only on the start form (chip 11); 2.4 bodies captured are the interval/DTIM-0 change_beacon form | builder copies hostapd HT/VHT IE bits into [0x8A..0x8D]; start/interval from hostapd; the 2.4 **start form is not captured**, so interval/DTIM parity on 2.4 is unproven | §2.2/§2.4 evidence; `hi5622_ap_frames.c haf_build_body_ap_cfg` |
| **C7** | `0x0052` body | **0x07 for the ch6 2.4 VAPs**, 0x24 for 5 GHz ch36 | builder writes the channel number → 0x06 on ch6 (matches 5 GHz, **differs on 2.4**) | §2.2; `hi5622_stock_parity.c: hi5622_stock_parity_bandcfg_build` (`body[0]=channel`); field semantics [U] (could be a 1-based/index value: stock 6→7, 36→36) |
| **C8** | `0x00F7` body/placement | 164-B wire / **136-B body**, `CC="US"`, header byte [4]=8 record count, 8 × 16-B records; same body on 2.4 and 5 GHz VAPs | our `desc_table` = **68-B wire / 40-B body**, 2 records (2G+5G synthetic words), band-1 only; hdr field B = 0 (stock = the VAP selector) | §2.2; `hi5622_desc_table.h` (`WIRE_LEN=68`, `RECS=2`); stock-diff T7 row 6 already flagged the size gap, this report adds the exact stock body shape and the 2.4 placement |
| **C9** | `0x0005` body | [0]=SSID len, [1..2]=stack junk, [3..]=SSID buffer (e.g. `09 8d bf "Cudy-1C73"`) | [1..2]=0 | harmless (worker reads [0] len, copies from [3]) |
| **C10** | extras ours, not in either stock capture | — | `0x0006` beacon interval (stock: interval rides in 0x0127), `0x0242` band start (stock never posts it; the MAC arm happens elsewhere), `0x02EA` mgmt filter (stock never posts it), the extra early `0x0065` is already suppressed by the single-post rule | §3.1; A1 §5; wifi-vendor-cmds T2; round 246/247 |

### 4.4 Ranked by plausibility of gating unicast mgmt RX (the deliverable)

The failure signature is: broadcast probes delivered; unicast auth (DA = AP MAC) never
ACKed/delivered; every host-writable hard-MAC/class surface read correct. The capture supports
this ranking (highest → lowest):

1. **C1 — the single-set_mac / create-mode state (untested stock path).** The stock's AP VAP is
   created with mode body[6]=0, gets **one** `0x0000` (chain-A branch: writes the VAP identity
   and the SMAC per-chain MAC words), and never takes the admission-record branch. Our accepted
   line takes the record branch and then reverts the mode byte. Round 242–246 fires ran this
   hybrid; round 247 (single set_mac) was invalidated by a class-A variance (no frames received
   at all). **This is the only capture-proven stock path that has never had a valid fire test** —
   and it is the path that programs the MAC address state, the exact class of state the failure
   is about. Fail-closed rung: `stock_setmac_once=1`.
2. **C2 — `0x0065` body[0]=1 and body[4..7]=stock pointer.** The VAP-start worker is the last
   writer of `mctx[0x0F]/[0x11]/[0x12]`, stores the body word into `mctx[0x444]`, runs the
   SMAC VAP-start `0x94518` and copies the VAP MAC into `ctx+0x494`. A body byte the vendor
   deliberately sets to 1 (its `wal_start_vap`) versus our 0 is a byte-exact, cheap rung
   (`vap_start_arg=1`; cookie remains [U]).
3. **C3 — the forced early `{3}` and the late `{1}`/`0x0124`/`0x015D` ordering.** Our
   stock-parity rung introduces a VAP-FSM transition the captured 2.4 VAP never makes; the
   0x0073 worker's state branches have different side effects (state 1 = AP-UP 0x4F214/0x4E4DC +
   per-chip msg 0xB1E60; state 3 = another branch). Remove `stock_parity`'s forced `{3}` on the
   2.4 VAP (fail-closed when the state does not match the capture) and post `{1}` once.
4. **C4 — `0x0069` body[3]=0xC3 → `mctx[0x1D]`.** The firmware stores the byte; the stock
   value is stack padding, not protocol, but `mctx[0x1D]` is a per-VAP context field whose
   consumers are undecoded [U]. A byte-exact stock replay (send 0xC3) is a one-constant rung.
5. **C8/C7 — the `0x00F7` 2.4 placement + body and the `0x0052` body.** The only bring-up
   message missing on the 2.4 VAP (country/descriptor install, worker writes ctx+3776) and a
   one-byte value delta in a channel/freq message whose worker calls the channel check and RF
   programme. Both are RF/PHY-adjacent, not address-filter state; a stock-2.4 body rung is cheap
   but low-probability.
6. **The never-posted 11k/11v/HE-GI/country-IE/ACS/DFS/EDCA/alg family** (§4.2): every one of
   these workers writes beacon/PHY/status state, none writes the SMAC address/filter state or a
   mgmt-subtype mask (the "stock-only keys → worker effects" census in `wifi-5g-smac-keys`
   T2 found no chain/address/attach write except `0x07E7`'s 5 GHz SMAC sub-base). E.g.
   `0x00EC` adds a beacon IE; `0x006F` sets the HE GI; `0x02BD/0x02C2` enable 11v/11k;
   `0x07D9` is a status map with no device write; `g0 id2` is the vendor userspace ATF/alg
   config (host words in payload — do not synthesize).
7. **The runtime families (`g0 id29`, `0x00D8`, `0x0127` re-posts)** — status/traffic and
   beacon refresh only; they cannot gate admission and the stock's own post-start stream proves
   the firmware does not expect a per-run admission message.
8. **g2 id 0x18 / 0x02EA / 0x006D** — no capture witness (0x18), stock never sends it (0x02EA),
   impossible on the g0 carrier (0x006D). No capture evidence ties any of them to the drop.

---

## 5. Userspace side (stock 2.5.24 rootfs) — what triggers the stock-only messages

The stock H2D surface is driven by three userspace layers; every stock-only captured message has
a named trigger. This answers "might a userspace config trigger a host message the driver then
posts": yes — **all of them are config-driven**, and the stock's own config is what makes them
appear.

* **VAP creation / identity**: `/lib/netifd/wireless/mac80211.sh` does
  `echo "Hisilicon0 create $ifname $type $band" > /sys/hisys/hipriv` →
  `wal_hipriv_add_vap` → WAL cmd `0x0064` (24-B body, body[0]=2 AP, body[6]=0) → create +
  `0x0000`; `hsan_start` → `/usr/bin/wifi_init.sh` insmods `hi5622v100_wifi.ko`;
  `S18softapd` + `S19wpad(hostapd)` run the AP managers. `rootfs` `/etc/config/wireless`:
  radio0 `country 'CN'`, `channel '0'` (ACS), `htbw 'auto'`, wlan00 `ieee80211k '1'`,
  `bss_transition '1'`, `encryption 'none'`; wlan03 `psk2`, `hidden '1'`; radio1 5G
  `ht160 '1'`. **[V]**
* **The per-AP hipriv/iwpriv config** (`mac80211_prepare_vif`, `drv_setup_vif`) that produces
  the stock-only keys: `iwpriv $ifname shpreamble` → `0x003C`; `echo "$ifname 11k_switch 1"`
  → `0x02C2`; `echo "$ifname 11v_cfg_bsst 1"` → `0x02BD`; `echo "$ifname
  add_country_ie_switch 1"` → `0x00EC`; `iwpriv $ifname he_gi 1` → `0x006F`;
  `iwpriv $ifname alg "atf_mode 2"/"atf_min_prop 1"` → **`g0 id2`**; `iwpriv $ifname alg
  "set_*_power_param …"` (`/usr/bin/hi5622v100_cal_init.sh`) → alg family at load;
  `iwpriv $ifname txpower` → power; `frag_th/rts_th` → MIB keys. `softapd` adds
  `iwpriv %s set_ie/dt​im_period/bintval/usernum/kick_user/set_priv_scan/resp_hide`,
  `nlwifi_set_country` → `0x00F7`/`0x07D9`, `nlwifi_set_11k_neighbor`, `nlwifi_set_acl`,
  `nlwifi_set_auth`. **[V]**
* **hostapd/cfg80211** (`S19wpad`): `.start_ap` → `0x0124 → 0x0005 → WAL 0x006D → 0x0127 →
  0x0065`; regdomain/country → `0x00F7` 136-B + `0x07D9`; channel switch → `0x0052`/`0x0124`/
  `0x03E4`; ACS → `0x011E`; DFS CAC → `0x07E7`; per-channel start → `0x07E8`. **[V]**
* **What our driver has**: cfg80211 ops + a synthetic g0 carrier; it implements the cfg80211
  half and none of the vendor hipriv/iwpriv/netlink ALG surface. Hence the never-posted list is
  exactly the hipriv/private-ioctl + periodic-status set — **no hidden trigger, no init magic**.

Implication for Track A: if we wanted parity for one of these, it is a driver addition (a
cfg80211/private path), not a userspace config we are missing. None of them is an admission gate
(§4.4).

---

## 6. Reconciliation with the phase16–27 vendor captures and the earlier stock capture

What each capture actually proves, and its limits. **Do not overclaim from a partial ring
capture.**

| capture | what it is | what it proves | limits (what it cannot prove) |
| --- | --- | --- | --- |
| **phase 25 `live-vendor-ring-ground-truth.md`** (2026-10-03) | read-only `devmem` of the running vendor's live SR ch0 (descriptor array at `0x848F6000`), pooled/loose reads | the vendor's SR ring was active; the descriptor format `{buf, (len<<16)|flag}`; **message lengths 48/72/184 all appear in one ring** (the three shapes the stock census later resolved to `0x00D8` 48 B, `g0 id29` 72 B, `0x0127` 184 B) | pooled buffer reads; no timestamps; no bound descriptor→buffer capture (the lane itself says single reads are not individually trustworthy); no key attribution — its "type/proto word `0x04000100`" reading is the **g0 id29 header misread as a type word** (under the stock census those bytes are group 0, id `0x1d`, total 72); do not reuse the type/proto interpretation |
| **phase 25 `type-tally-and-correction.md`** | 13 stable pairs from the live ring | 72 B dominated (11/13); the lane retracts its own "type-1 header" inference; "the payload is the question" | same pooled-read limits; sample too small for a distribution (the lane says so) |
| **phase 25 `difference-is-in-the-body.md` / `bound-capture-single-difference.md`** | first bound capture (wptr+descriptors in one ssh call) | three different buffers carried the **same 72-B vendor frame** = the EDCA `g0 id29` family (later confirmed: 147 identical zero-body copies in the 1129 census); the port-era module's frame differed only in body bytes | port-vs-vendor comparison of the *old port*, not our driver; header fields were partially misparsed (the "type `0x04000100`"/"+6=0x001d" is the g0-id29 header) |
| **phase 27 `vendor-live-ring-shape.md`, `dr-ring-*.md`** | ring-shape reads | vendor uses SR/DR ch0 only, depth 32; ring geometry matches ours; DR ring moves but carries nothing when idle (retires "no deposit ⇒ blocked") | idle sampled instants; no H2D content; does not name the gate |
| **phase 23 `h2d-blocker.md`, phase 21/22 `sr-pump`/`h2d-accept`** | takeover-era register/service experiments | pre-boot H2D announce must be pending at release; a raw takeover never enters the firmware's H2D dispatcher | **takeover property, not the stock driver's**; the later stock driver boots and its H2D frames are consumed (our stock-parity fires post frames and read firmware state back) — do not use "the dispatcher is never entered" as a current fact |
| **phase 24 `handler-table.md`, phase 25 `full-event-vocabulary`** | plat.ko/ko handler tables | D2H mailbox id map; the 79 named host-side D2H handlers; id-domains over one id space | D2H, not H2D; no AP-start sequence |
| **the earlier 104-s stock capture** (`wifi-f1-from-capture`, raw `/tmp/h2d-capture.log` now gone) | 1,716 M records / 604 valid / 240 s / different boot | valid families: `g0 id29` 329, `0x00D8` 104, `0x000B` 57, `0x0127` 38, `0x07E8` 17, `0x07D9` 7, `0x0069` 7, `0x0005` 5, `0x0052` 5, `0x0073` 4, `0x0065` 4, `0x01CF`/`0x0124`/`0x015D`/`0x07E7` 3 each, `0x0000` 2, `g0 id2` 2, and 1 each `0x01F7, 0x025F, 0x011E, 0x00F7, 0x0078, 0x02BD, 0x006F, 0x03E4, 0x003C, 0x01EE`; `0x0004` absent; **no `0x0064` either** | raw log is not recoverable now (only derived FAMILY-TABLE/DECODE-LOG committed); no bodies preserved except the family doc; different boot/regime; the census and this capture disagree on `0x0079/0x00EC/0x02C2/0x00E8` (only in the 1129 log) and on `0x01F7/0x025F/0x01EE` (only in the 104-s log) — treat both as boot-dependent samples, not one exhaustive set |

Union of the two stock captures: **29 distinct valid config keys** + 7 families; overlap 26 keys
with the 1129 census. Every key in the union is explained (§3.1). The phase16–27 live-ring reads
therefore corroborate the *runtime vocabulary and frame shapes* of the 1129 census (EDCA 72 B
dominates; 48/184-B config frames), and nothing more; they cannot give the AP-start ordering, the
keys, or the bodies — the 1129-record sampler log is the only complete census, and even it lacks
the creates.

---

## 7. Prior-lane claims that fail / need amendment after re-derivation

1. **`wifi-stock-diff` T3/T7 #2:** "`0x0073` stock 2.4: {03} pre-up, then the state-1
   transition posts `0x0124`+`0x015D`+`{1}` immediately before `0x0065`". **Fails for the
   captured 2.4 VAPs.** The 11 `0x0073` records are {0}×5 (chips 0/1/3/5), {1}×4 (chips 7,8,8,10),
   {3}×1 (chip 11 at t=13.304, the VAP with the only start-form `0x0127`), {4}×1 (chip 9 at
   14.452 before its `0x0065`). Chips 7/8 post `{1}` at t=7.284 immediately before their
   `0x0065`; **no `{3}` exists anywhere in the 86.5 s for them** (all records checked valid +
   torn). Chip 7's only `0x0124` is 1.35 s before its `0x0065` and it has no `0x015D` at all;
   chip 8's second `0x0124`/`0x015D` pair is 0.5 s **after** its `0x0065`. Whether the stock
   would post `{3}` in a different manager path is [U], but the claim as written is not what the
   capture shows, and the stock-parity rung's forced early `{3}` is an unstocked extra on the
   2.4 VAP.
2. **`wifi-stock-h2d-census` REPORT/TABLES:** "the 1905.1 fragment … exposed only because the
   stale node length makes the sampler read past the message buffer". **Incomplete:** 34 of 181
   length-valid EDCA frames carry the fragment **inside their declared 60-B payload** (§1.4); the
   EDCA payload tail is stale stack/heap. The "not a message" conclusion stands; the mechanism
   and the "distance payload is not protocol" consequence need the amendment.
3. **`wifi-vendor-cmds` T3:** lists `0x01F7` = 0 in the 104-s capture, while the lane's own
   committed generated artifact `wifi-f1-from-capture/evidence/FAMILY-TABLE.txt` lists
   `key 0x01f7 n=1` (and `0x025F n=1`, `0x01EE n=1`). The generated FAMILY-TABLE is the
   stronger datum; `0x01F7` is stock-observed and must not be called a project-invented extra
   (A1's §0 phrasing "project-invented extras (`0x00F7`, `0x01F7`, `0x0242`)" is wrong for
   `0x00F7` and `0x01F7` as *keys*; both are stock keys — the project-invented part is the
   2-record synthetic body of our `0x00F7` frame, and `0x0242` has no stock witness).
4. **`wifi-vendor-cmds` REPORT §1.5 / T2:** "`g2 id 0x18` MAC-ISR status forward is posted per
   MAC IRQ". **No capture witness** in either stock H2D census, and the firmware's group-2
   receive table has no id-`0x18` row. It is either not sent in normal AP operation or not on
   the sampled ring — it cannot be used as a "missing message" without new evidence.
5. **`wifi-stock-diff` T8 / general:** `0x02EA` "refuted as a stock path" remains true as a
   *stock send* fact — but the firmware **does** have a worker for key `0x02EA` (table B row 60,
   `0x49E55`), so "the firmware has no handler" reasoning must not be used for it; the refutation
   is only "the stock userspace never sends it".
6. **A1 (same track) caveat:** A1's summary says the stock-observed `0x0065` cookie is zero (so
   our zeros are "byte-equal in practice"). The 1129 census shows **non-zero body[4..7]** in 3 of
   the 4 captured starts (`74 0c 06 c0`, `8c da 64 c3`, `2c 19 65 c3`; the 4th is
   `17 00 00 00`) — A1's zero-cookie statement does not hold for this log. Whether the firmware
   reads `mctx[0x444]` back is [U], so this may still be harmless, but it is a byte difference.
7. Exact capture-derived numbers that conflict with shortcuts taken elsewhere: the accepted line
   still carries `set_mac_twice=1` (two `0x0000` posts + a firmware-RAM mode write) even though
   the stock posts one per VAP — the stock-parity fire rounds 242–246 were therefore **not fully
   stock on the identity message** (see C1). This is not a refutation, it is an untested-path
   observation; round 247 was explicitly invalid (class-A variance).

---

## 8. What this changes for the bench, and limits

**Bench change:** the H2D runtime hypothesis is dead. Do not spend another fire looking for a
post-start message: the stock's post-start stream is EDCA/AMSDU status + beacon refresh. The
next capture-grounded Track A rung, if the Lead wants one, is C1 (stock single set_mac, no
record branch) — and only on a boot where the class-A condition is shown absent.

**Proposed fail-closed driver change (capture-grounded; A2's recommendation to the Lead):**

```
param  stock_setmac_once=0|1          (default 0 = byte-identical current behaviour, >1 refused)
  =1  requires: vap_set_mac=1 AND set_mac_twice=0 AND vap_add_body6=0 AND
      vap_two_cycle=0 AND role_temp_write absent/0
      effect: exactly ONE key-0x0000 set_mac after the create (the chain-A branch the stock
      takes), NO firmware-RAM u8[mctx+0x3E9] write, NO second post, NO record wait;
      refuse the start_ap (-EINVAL/-EIO) before any frame if the pre-post probe already shows
      mctx[0x3E9]!=0 or u8[per-link] != 0.
optional capture-parity knobs, each default 0 and fail-closed (one value only):
  vap_start_arg=1        post the captured 0x0065 body[0]=1 (stock's wal_start_vap flag)
  stock_2g_country=1     post the captured 136-B / 8-record key-0x00F7 body on a band-0 AP
                         before the 0x0124 channel post (the stock's own 2.4 order), and
                         suppress our 68-B band-1 desc_table on that path
  set_mode_pad_c3=1      set 0x0069 body[3]=0xC3 (stock-observed stack padding -> mctx[0x1D])
```

Fire recipe (attended, one boot): bench-link PASS + recovery card READY + `check-init-shadow.sh`
PASS; load the accepted H2 line with `stock_parity=1 set_mac_twice=0 stock_setmac_once=1`
(plus only one of the optional knobs as a separate rung); hostapd HT20 ch6; client auth
stimulus; PASS = hostapd `authenticated` + dmesg `mgmt RX delivered` subtype 0x0B (or
`g1 id 0x0d` > 0), and the readback `gate3e9==0`, one chain-A pair programmed, no admission
record. STOP/refuse on any flag mismatch; power-cycle, never `rmmod`.

**Limits (stated plainly):**
* The capture **does not contain the VAP create (`0x0064`)**; its body (body[6]=0, body[12..]
  band/type) is known only from the vendor source. The "stock create-mode=0" premise is [V\*]
  from the module + `wifi-vendor-order`, not from this log.
* 70.2 % of ring reads are torn; valid counts are lower bounds (the 104-s capture suggests the
  true rate is ~3× the valid count). A 0 in a family can mean "not sampled".
* 10 ms sampling and two AP managers (hostapd start_ap + the vendor daemon path) make inter-burst
  ordering uncertain; only the within-burst order shown here is directly observed.
* The 2.4 `0x0127` **start form is not captured** (all 2.4 bodies are interval-0 re-posts); the
  only start form is the 5 GHz chip-11 body. Interval/DTIM parity on 2.4 is unproven by capture.
* No client associatied during the capture → no per-user family, no evidence about the assoc
  path.
* "chip" (HCC field B) is not mapped to netdev/VAP names here; the 7/8=2.4-AP mapping is
  inherited from prior lanes.
* `0x0052` body semantics (2.4 `0x07` for ch6) are [U]; the vendor source shows the body is
  caller-supplied, so the value comes from the stock userspace's channel/freq representation.
* `mctx[0x1D]` / `mctx[0x13]` / `mctx[0x444]` consumers are [U]; the ranking is causal
  proximity, not a proven gate.
* The raw 104-s capture is gone; only its derived artifacts are committed.

---

## 9. Regeneration (host-only, read-only)

```
# capture identity (matches wifi-stock-h2d-census/evidence/LOG-SHA256.txt)
sha256sum build/wifi-stock-h2d-census/h2d-stock.log
#   423ebf26434b926b95f3916753cb59bf2c56b2f10b85be7123a69894e83c186b

# the committed lane decoder (independent cross-check; selftest PASS)
python3 opensource/docs/incoming/wifi-stock-h2d-census/tools/decode_stock_census.py --selftest
python3 opensource/docs/incoming/wifi-stock-h2d-census/tools/decode_stock_census.py \
    --input build/wifi-stock-h2d-census/h2d-stock.log | head -40

# A2's independent parser/analysis (scratch, host-local /tmp/a2):
#   indep_census.py      parse M records, own validity rule, bodies, ordered timeline
#   analyze2.py          per-key timestamps, t>50 s, per-chip lifecycle markers
#   state_scan.py        every 0x0065/0x0069/0x0073/0x0124/0x0000 record valid+torn
#   body_fields.py       exact body field extraction for every config key/family
#   edca_frag.py         the 1905 fragment census inside valid EDCA payloads
#   ko_keys.py           key -> enclosing vendor sender symbol (ko25-dump.c)
#   ko_callers.py        vendor sender call-site census
#   sync_cmd.py          hmac_config_sync_cmd_common callers (0x00E8/0x01EE)
# A2's exact commands: see the tool headers; every number in this report comes from them
# or from the decode below.

# firmware key tables A/B and (group,id) receive tables (independent of the lane tool):
python3 - <<'EOF'
import struct
d=open('/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin','rb').read(); B=0x40000
def rows(ca,n): 
    o=ca-B; return [struct.unpack('<HHI',d[o+8*i:o+8*i+8]) for i in range(n)]
A=rows(0x10C23C,217); Bt=rows(0x103BF8,88)
print('row92', A[92])            # (0x00F7, 0, 0x45A31)
for k in (0x0000,0x011E,0x00EC,0x02EA,0x006D):
    print(hex(k), [r for r in A+Bt if r[0]==k])
def ids(ca,n):
    o=ca-B; return [struct.unpack('<HHII',d[o+12*i:o+12*i+12])[:2] for i in range(n)]
print('g0 ids', ids(0x10CCFC,40)); print('g2 ids', ids(0x10CC18,19))
EOF

# the earlier capture's committed derivation (raw log gone)
cat opensource/docs/incoming/wifi-f1-from-capture/evidence/FAMILY-TABLE.txt
```

---

## 10. Files

| file | content |
| --- | --- |
| [A2-captures.md](A2-captures.md) | this report |
| [A2-claims.json](A2-claims.json) | machine-readable claims (array of `{id,claim,grade,evidence,regen,confidence}`) |
| (cross-track, not modified) | `claims.json` (A1's), `A1-vendor-h2d.md`, `tools/`, `evidence/` |
