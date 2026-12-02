# V-I1 — adversarial verification of the PHASE-2 read-only rx_attrib instrument, the pair-B constant fix and the g1-id13 size census

**Verifier:** v-i1 (independent; adversarial), shared task **task-20**. **Date:** 2026-12-02 (repo clock).
**Mode:** HOST-ONLY — no device contact of any kind (no rsh/rscp/ping/UART/TFTP/fire), no git, no writes
outside `next/verification/`. Builds/KATs were re-run locally (`tools/build.sh`, `tools/run-kat.sh`); that cleans
and rebuilds `/home/shibbityshwab/stockparity/tree` and overwrites the artifacts, as the task permits.
**Do not trust the A7 report or the brief pins:** every check below was re-derived from the source tree, the
driver headers, the pinned firmware (capstone via rizin), the built module, the archived UART logs and my own
independent build/KAT runs.

## 0. THE ANSWER (one paragraph)

**All six demanded checks PASS on the FINAL (V-ADDR-fixed) revision; the task brief's build/patch pins are
CORRECTED because they describe the pre-fix revision.** The brief pinned module `e1214549…` / strip-debug
`04f5c60a…` / patch `b0380a7f…` (35,066 B, 761 lines, 6 files) / KAT 79. During this verification the independent
address audit (`V-ADDR.md`) found a **blocker**: the census was wired into `hi5622_mgmt_deliver()`, which the
accepted `AP_MLME=1` fire line never reaches because `hi5622_ap_mlme_deliver()` claims every management g1-id13
frame first — so `id13_events`/`auth30` would have read 0 on the decisive boot (my own read of `hcc.c` +
`hi5622_ap_mlme.c` confirms that failure). The implementer reworked the revision: the census now runs once at
the TOP of `hi5622_hcc_deliver()` before every dispatch path; the instrument's V-ADDR corrections (no bogus
band-object-head expectation, no bogus control-register expectation, ladder derived from `rxctx+0xCC0`,
exact-base guards, ts-double-read snapshot stability flag) are applied; kbuild/host-KAT/patch were regenerated.
I rebuilt the final tree **twice independently**: both builds byte-identical — **module `ec178fd8…` (1,866,312 B,
93 params, CC=63, 0 warnings, ALL GATES PASS)** and **strip-debug `2f1fc652…` (535,976 B, .symtab kept)**; host
KAT **116/116 + 75/75 + 85/85 PASS**; tracked patch **`b467afed…` (41,352 B, 887 lines, 8 files)** regenerated
byte-identically from `tree.phase2base`→`tree`, applied cleanly with `patch -p1` to a fresh `cp -a` baseline,
and the patched sources are byte-equal to the built tree (8/8 files). I also re-derived the read set (202 address
entries: all inside region 3/region 5, none forbidden, no unaligned reads), re-derived the histogram semantics
from archived UART `D2H DIRECT` lines (`total=0x5a` → payload 78 = 48 + 30-B frame; `total=0xfb` → payload 239
= 48 + 191-B frame; **24 distinct totals archive-wide** — the probe class is a **sample**, not a class), ran an
independent classifier/snapshot/pair-B harness (**1,250 checks, 0 failed**, exhaustive wire_len sweep 0..1200),
and re-derived the key firmware addresses by capstone. Residual items are documentation/output-wording
corrections (§4), a pre-existing latent `hi5622_fw_ram_read()` range-bound weakness (V-ADDR C9, not introduced
here), and the publish-pin updates the Lead must land (§5). **Nothing in this revision writes a device register,
posts a frame, adds a module parameter, or changes a gate** — the new behaviour is one read-only sysfs
attribute, corrected read-only dmesg text (4 extra reads in the existing post-set_mac evidence path) and
counter-only census work.

## 1. THE VERDICT TABLE

| # | check | verdict | short evidence (this report's own) |
| :-: | --- | :---: | --- |
| 1 | DEFAULT-OFF BEHAVIOUR (no write/post/param/gate change) | **PASS** | source diff = 887 lines / 19 hunks / 8 files; **0** changed lines with `writel/writeb/writew/hi5622_reg_write/hi5622_fw_ram_write/hi5622_frame_post/module_param/readl/readb/readw`; scan.c write/post call sites 12/29 unchanged, whole tree 117/117; params 93 = 93 identical set; no new `.c` (CC=63); the only dispatch change is a `void` counter call (not gating) |
| 2 | RX_ATTRIB READ-ONLY, SAFE, CORRECT ADDRESSES | **PASS** (1 output-wording correction, non-blocking) | show region 231 lines: 0 write/lock tokens, 17 `hi5622_fw_ram_read` + 9 `hi5622_reg_read_ca`, `windows_programmed` guard first; loops bounded 2 bands × 16 slots × 16 words; worst-case output 3,132 B < PAGE_SIZE; 202-entry read-set audit all mapped / none forbidden / all aligned; V-ADDR C1/C2/C4/C5/W6/W7/W8 corrections present; slot rows still print zeros when the chain base is not the decoded base (see C1) |
| 3 | PAIR-B FIX | **PASS** | baseline probe = `CHAIN_B0(0x400420EC)+0xF4 = 0x400421E0` (band1 0x400621E0) exactly; `hi5622_scan_set_mac_twice_obs` reads `base+0x04` = pair-A word1 (0x400420F0) and was already correct; final constants `0x400420F4/0x400620F4`, probe reads both words/both pairs/both bands, labels fixed; no stale `0xF4`-on-chain read arithmetic remains; pair-B encoder CA 0xBC882 capstone-verified |
| 4 | HISTOGRAM / g1-id13 CENSUS | **CORRECTED** (initial revision **FAIL** — census starved at AP_MLME=1; final revision **PASS**) | initial: census only in `hi5622_mgmt_deliver`, never reached at `AP_MLME=1` (`build/lineA-box.sh:41`, `assoc-final-fire-lineA.sh:56`, `hcc.c` dispatch, `hi5622_ap_mlme.c` claim path) → reads 0; final: one call site at `hcc.c:110` before all dispatch, helper filters g1/id13 itself, no second call site; required KAT cases re-derived independently; archive: 24 distinct totals, `frame_len = wire_len-60` verified |
| 5 | BUILD / KAT / PATCH | **CORRECTED** (brief pins = pre-fix revision; final pins verified) | my two independent clean builds both: CC=63 warnings=0 errors=0, params=93, ALL GATES PASS, module `ec178fd8…` 1,866,312 B, strip-debug `2f1fc652…` 535,976 B (== implementer build8/9); KAT 116/116 + 75/75 + 85/85; patch `b467afed…` 41,352 B / 887 lines / 8 files: independently reproduced **byte-identical**, applies clean, 8/8 sources byte-equal |
| 6 | PUBLISH READINESS | **CORRECTED** (not ready as-is; exact list §5) | FIRE-QUEUE Q1 pins already final (18:21:45) but Q2/T2 text stale; STATUS.md, SESSION-HANDOVER.md, DECODE-PLAN.md still carry A5 pins; EVIDENCE-INDEX has no phase-2 row; REPORT §276.5 still says deploy `04f5c60a…`; A7 report/claims consistent with final pins; tracked rungs unchanged (wrapper `b6e412cd…`, rung `82b639cc…`) — no rung update needed |

## 2. REVISION AND PINS THIS VERIFICATION APPLIES TO

**Final revision (verified here):**

| pin | value |
| --- | --- |
| build | **CC=63, warnings=0, errors=0, params=93, ALL GATES PASS** |
| module (`tree/hi5622_wifi.ko` = `artifacts/hi5622_wifi.stockparity.ko`) | **sha256 `ec178fd8b43fc88852772bd82886b0c1b6a0ad904668b6cb0871a2ee4e40e051`, 1,866,312 B**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| strip-debug deploy artifact | **sha256 `2f1fc652675a3f13f582375b1b32cd0d7a1509c02536d29c15eb46177a43dd28`, 535,976 B**, 3,639 symtab symbols, 93 params, `.symtab/.strtab` kept, 0 `.debug_*` |
| tracked patch | **`b467afed7df342c54512c810f1079856e29e6ea2f40254ea40c6977dd847ecd0`**, 41,352 B, 887 lines, 8 files (`hcc.c`, `hi5622_cfg80211.c`, `hi5622_mgmt.c`, `hi5622_mgmt.h`, `hi5622_mgmt_logic.c`, `hi5622_mgmt_logic.h`, `hi5622_scan.c`, `hi5622_vap_set_mac.h`), text only |
| host KAT | accepted line **116/116**, TrackA-5 **75/75**, PHASE2 **85/85** (84 behaviour checks + pinned count assertion) |
| source sha256 | hcc.c `0d893fbe…`, hi5622_cfg80211.c `fc9663c3…`, hi5622_mgmt.c `c38b4205…`, hi5622_mgmt.h `8ebd5e76…`, hi5622_mgmt_logic.c `399ab5fa…`, hi5622_mgmt_logic.h `e7fb0060…`, hi5622_scan.c `3ce03e23…`, hi5622_vap_set_mac.h `902e6e67…` |
| baseline (`tree.phase2base`, A5) | module `65137ebd…` 1,850,040 B; strip `138553e8…` 527,488 B; patch `0001-…` `78c85ecc…` |

**Pre-fix revision (the task brief's pins) — CORRECTED, superseded:** module `e1214549…` 1,865,184 B, strip-debug
`04f5c60a…` 534,748 B, patch `b0380a7f…` 35,066 B / 761 lines / 6 files, KAT 79/79. It fails check 4 on the
accepted fire line (census starved by the AP-MLME claim path; §3.4) and carries the two V-ADDR C1/C2 wrong
expectations. Anything that still quotes those pins is stale.

## 3. CHECK EVIDENCE (own evidence + regeneration)

### 3.1 Check 1 — DEFAULT-OFF BEHAVIOUR: PASS

Artifact: `next/verification/evidence/V-I1-static-checks.txt`. Regeneration: §7 R1.

* **File census.** `tree.phase2base` and `tree` each have 124 files outside build products; exactly **8** differ
  (the patch's 8 files). No new `.c`/`.h`; `.c` count 62 both sides; `CC [M]` = 63 both.
* **Diff census.** source diff = **887 lines, 19 hunks, 8 files**. Added/removed (`^[+-]`) lines containing
  `writel(` / `writeb(` / `writew(` / `hi5622_reg_write` / `hi5622_fw_ram_write(` / `hi5622_frame_post(` /
  `module_param` / `readl(` / `readb(` / `readw(` = **0**.
* **No new write/post site.** `hi5622_scan.c`: `hi5622_fw_ram_write(` = **12** and `hi5622_frame_post(` = **29**
  in baseline and tree; whole-tree write/helper call lines = **117** both sides. The diff adds no call site —
  only read-only probe reads and dmesg format strings in `hi5622_scan.c` (check 3).
* **No new module parameter.** `modinfo` param-name sets identical: **93 = 93**, diff empty (baseline A5 module vs
  final phase-2 module). No `rx_attrib`/`rx_audit` param exists.
* **No gate/post-path change.** The only changes outside new functions/format strings are: (a) `hcc.c` +8 lines —
  comment + `hi5622_mgmt_id13_census(hdr, wire_len);`: the helper returns `void`, its return value is unused, and
  the hunk removes no line (dispatch/gating code byte-identical); (b) `hi5622_mgmt.c` +12 comment lines in
  `hi5622_mgmt_deliver()` saying the census is NOT called there; (c) `hi5622_scan.c` probe field renames, extra
  read-only reads and pairA/pairB dmesg labels (no control flow); (d) `hi5622_vap_set_mac.h` constants consumed
  only by the read-only probe (baseline consumers verified: `SMAC_IDX0_HI_OFF` 2 read-only probe consumers,
  `SMAC_F0_OFF` 1 read-only pair-A read).
* **New behaviour enumeration:** read-only `DEVICE_ATTR_RO(rx_attrib)` (registered once in `hi5622_cfg11_attrs[]`),
  corrected read-only dmesg text (probe now 8 device reads instead of 4, same post-set_mac evidence path),
  counter-only census (+ status format). **No device write, no frame post, no new param, no gate change.**

### 3.2 Check 2 — RX_ATTRIB READ-ONLY, SAFE AND CORRECTLY ADDRESSED: PASS
(one output-wording correction C1 in §4; one inherited latent helper weakness in §6)

Artifacts: `V-I1-static-checks.txt` §5, `V-I1-map.py`/`V-I1-map.out`, rizin spot-checks below. Regeneration: §7 R2.

**(a) Read-only / safe (own grep of the built sources).**
* `rx_attrib_show()` region (231 lines, from `static ssize_t rx_attrib_show` to
  `static DEVICE_ATTR_RO(rx_attrib);`): **0** `writel(/writeb(/writew(/hi5622_fw_ram_write(/hi5622_reg_write/
  mutex_lock(/spin_lock/down(`; **17** `hi5622_fw_ram_read(` + **9** `hi5622_reg_read_ca(` call sites; no
  `/dev/mem`; no raw `readl(`.
* **Fail-closed guard first:** `if (!ctx || !ctx->windows_programmed) return sysfs_emit(buf, "rx_attrib: windows
  not programmed; no reads\n");` — returns before any device access (string present in the built module).
* **Bounded loops:** `for (band = 0; band <= HI5622_RX_ATTRIB_BAND_MAX; band++)` with `BAND_MAX=1` (2 bands);
  slot loops `i < HI5622_RX_ATTRIB_SLOTS` (16) with `j < 4`; RX-mode `i < 16`; all counts compile-time constants.
* **Output ≤ PAGE_SIZE:** independent weighted simulation of the exact format strings (worst-case widths, every
  `%s` given 58 chars) = **3,132 B**, margin 964 B below 4,096. (A7's figure is 3,818 B — a different conservative
  simulation; the property holds either way; `sysfs_emit_at` is bounded regardless.)
* **No lock taken** — the show function takes none; the helpers are plain `readl()` through the range-checked
  iATU windows, so the attribute cannot deadlock the AP/scan state machine.

**(b) Read-set audit (independent mapping script; 202 entries).** Host phys = `0x40000000 + 0x6B8000 + cpu` for
firmware-RAM CPU CAs (`hi5622_fw_ram_bar0() = 0x6b8000 + cpu`, `hi5622_driver.h:139-145`; **the helper takes the
CPU value AS-IS — no `-0x100000` in the final code**); host phys = `CA + 0x3B8000` for device/IO CAs (region 3).
Result: **unmapped NONE, problems NONE, unaligned base CAs NONE**. Re-derived mappings: band0 bandobj `0x15CA08`
→ phys **0x40814A08**; band1 bandobj `0x15E570` → 0x40816570; rxctx `bandobj+0x1A00` (band0 CPU 0x15E408 →
0x40816408); snapshot words CPU `0x15E4CC/D0/D4/D8` → phys `0x408164CC/D0/D4/D8`; gate word `0x171328` →
0x40829328 (byte 1 = `0x171329` = 0x40829329); ladder words `rxctx+0xCC0/+0xCC4/+0xCCC` = CPU
`0x1758B0/B4/BC` → phys `0x4082D8B0/B4/BC`; C2 words `0x17D398/0x17D4F4/0x17D50C` → `0x40835398/F4/50C`;
chain `0x40042000/0x40062000`; pair A `0x400420EC/F0` → phys `0x403FA0EC/F0`; pair B `0x400420F4/F8` → phys
`0x403FA0F4/F8`; mode `+0x50/+0x54`; RX-mode `0x40044000+0x54+i*0x40` → phys `0x403FC054+0x40i`; controls
`0x40080800/0x400B0800` → phys `0x40438800/0x40468800`; band1 = band0+0x20000 (`[I]`, never bench-read —
labelled informational). **Forbidden checks:** CA `0x400392F0` not targeted; RC-misc window
`0x10160000..0x1016FFFF` contains no computed phys; intc `0x40160000` is outside every inbound region and not
targeted. Every u8/u16 field is read through its enclosing aligned u32 (gate word 0x171328 >> 8; ladder words
0x1758B0/B4/BC; snapshot SA from 0x15E4D0 high half + 0x15E4D4; the byte CAs 0x171329, 0x1758B1/BD/B5/BE,
0x15E4D2 are never read as raw unaligned words). All targets are 4-byte aligned and inside region 5
(cpu ≤ 0x17D50C < 0x218000) or region 3 (CA 0x40042000..0x400B0800 < 0x4011FFFF).

**(c) Address-convention re-derivation (not trusted from A7).**
* `hi5622_driver.h:139-145` `hi5622_fw_ram_bar0(cpu) = 0x6B8000 + cpu` (refused only when cpu > HI-LO);
  `transport.c:166-173` `hi5622_fw_ram_read()` = `readl(bar0 + off)`; the existing in-tree read
  `hi5622_fw_ram_read(ctx, 0x171458)` uses the same convention. **No `-0x100000` anywhere in the final probe.**
* Firmware capstone (rizin; pinned image sha256 `7fc87e20…` 928,920 B, CA = file offset + 0x40000):
  CA `0xA4FC8` → `movw r1,0x1b68 ; ldr r0,[0xA4FF4]=0x15ca08 ; mla` (bandobj accessor);
  CA `0xF4F48` → `movw r0,0xe28 ; ldr r3,[0xF4F60]=0x174bf0 ; mla` (per-link/rxctx accessor);
  CA `0xBC882/0xBC8A2` = pair-B encoder `ldr r2,[r0,0x2a0] ; add slot<<7 ; str [r2,0xf4]/[r2,0xf8]`;
  CA `0xBD08C/0xBD0AC` = pair-A encoder `str [r2,0xec]/[r2,0xf0]` from the same `[r0,0x2a0]` chain word;
  CA `0x8F800` = `ldrb r3,[r3,0x501]` gate read with `[0x943C8]=0x170e28` chip instance → gate = fw-RAM
  `0x171329`; CA `0x8F888..0x8F954` = snapshot writer (u32 store at `+0x1AC4`, bytes at `+0x1ACA..+0x1ACF`,
  halfword stores at `+0x1AC8` and `+0x1AD0` — exactly the decoded layout); CA `0xD20F4/D20F8` literals
  0x40042000/0x40062000 and CA `0xD22E4/D22E8` 0x40080000/0x400B0000 appear in the per-band device-base init.
* **V-ADDR corrections present in the final show function** (re-read): head word printed with label
  `(band-VAP list head; not a pointer)` and **no** expectation; the only `0x00174BF0` expectation is
  `rxctx@+0x1a00` (band1 `0x00175A18 [I]`); control **pointer** `rxctx+0x2CC` expected
  `0x40080800/0x400B0800 [I]`; the control **register** read prints `(control register; value not the pointer)`
  with no expectation; ladder derived from `rxctx+0xCC0/CC4/CCC` only when `rxctx == exp_rxctx[band]`; slot/mode
  loops only when `chain == 0x40042000/0x40062000`, RX-mode loop only when `rxtab == 0x40044000/0x40064000`
  (otherwise `UNEXPECTED … no reads` / `SKIPPED`); snapshot read ts → seq/SA/dur → ts with
  `[SNAPSHOT CHANGED during read - NOT trustworthy]` flag; band1 rows marked informational/[I].
* Pair-B constants are exercised read-only by the instrument (`himg_vap_set_mac_pairb_constants_ok()` prints
  `pairB consts=OK`); both explicit CAs `0x400420F4/0x400620F4` map inside region 3 (phys
  `0x403FA0F4/0x4041A0F4`; word1 `0x403FA0F8/0x4041A0F8`), matching `V-B1`/`V-ADDR` and the round-86 read.

### 3.3 Check 3 — PAIR-B FIX: PASS

Artifact: `V-I1-static-checks.txt` §1/§7. Regeneration: §7 R3.

* **Baseline bug reproduced.** `tree.phase2base/hi5622_vap_set_mac.h` had `SMAC_CHAIN_B0 0x400420EC` /
  `SMAC_CHAIN_B1 0x400620EC` and `SMAC_IDX0_HI_OFF 0x00F4`; the probe
  (`tree.phase2base/hi5622_scan.c:2246-2253`) read base+F4 = **0x400421E0** (band1 **0x400621E0**) — an
  unrelated word — while the struct comments claimed `CA 0x400420F4`. That is the false `pair B = 0` line of
  rounds 242..247.
* **The ONLY mis-addressed pair-B site was the probe.** Baseline census: the two `CHAIN_* + IDX0_HI_OFF` read
  expressions are the only pair-B reads; their consumers are the `vap_set_mac post` and `set_mac_twice post2`
  dmesg lines. `hi5622_scan_set_mac_twice_obs` (baseline lines 2399/2514) reads `base + 0x04` = **pair-A word1
  0x400420F0** (comment: "band0 CA 0x400420EC/0x400420F0") and was already correct — the brief's second
  "pair-B site" is mis-aimed; A7's correction is confirmed.
* **Final fix.** `HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA 0x400420F4u` / `_B1_CA 0x400620F4u` /
  `_PAIR_B_W1_OFF 0x0004u`; `SMAC_IDX0_HI_OFF` corrected to `0x0004u` (pair-A word1). The probe reads pair A
  word0/word1 (`chain+0x00/+0x04`) and pair B word0/word1 (explicit CA / CA+4) for both bands (8 reads) and both
  dmesg lines print `pairA idx0=… pairB idx0=…`; `hi5622_scan_set_mac_twice_obs` keeps its pair-A read (macro
  aliases the same 0x04). The only remaining `CHAIN_B0 + 0x00f4` arithmetic in the tree is the pure KAT
  regression guard in `hi5622_mgmt_logic.c:533-539` plus explanatory comments — no read site.
* **Firmware re-derivation.** Pair-B encoder CA 0xBC882 (`ldr r2,[r0,0x2a0]; add r2,r2,slot<<7;
  str [r2,0xf4]/[r2,0xf8]`) and pair-A encoder CA 0xBD08C (`str [r2,0xec]/[r2,0xf0]`) independently confirm the
  explicit CAs and offsets. Expected bench value for `02:00:68:69:35:01` at band0 idx0 =
  `0x00000200/0x68693501` for both pairs (`[V*]` round-86 direct read; the corrected probe can now show it).

### 3.4 Check 4 — HISTOGRAM / CENSUS: CORRECTED (initial revision FAIL → final revision PASS)

Artifacts: `V-I1-kat.txt`, `V-I1-indep-kat.c/.out`, `V-I1-id13-totals.txt`, `V-I1-static-checks.txt` §6.
Regeneration: §7 R4.

**(a) The initial revision's blocker (FAIL — why the brief's pins are superseded).** The first revision called
the census only at the top of `hi5622_mgmt_deliver()`. The accepted fire line runs **`AP_MLME=1`**
(`build/lineA-box.sh:41`, `build/assoc-final-fire-lineA.sh:56`; wrapper sha `b6e412cd…`), and
`hi5622_hcc_deliver()` calls `hi5622_ap_mlme_deliver()` **first**; that hook claims every management g1-id13
MPDU (`hap.rx_queued++ … return 1`; `hi5622_ap_mlme.c:986-1051`), so `hi5622_mgmt_deliver()` — and its
census — is never reached for the probe/auth events Q2/T2 measures. `id13_events/auth30/...` would have read
**0** on the decisive boot. This is V-ADDR C3/W1; I re-read the same three sources and confirm it independently.

**(b) Final revision placement — exactly once, dispatch-independent.** `grep hi5622_mgmt_id13_census`:
**one call site** `tree/hcc.c:110`, **one definition** `tree/hi5622_mgmt.c:411`, one declaration
`tree/hi5622_mgmt.h:75`; the old `hi5622_mgmt_deliver()` call is gone (only an explanatory comment; KAT
asserts single call site + removal). Order inside `hi5622_hcc_deliver()`: `ctx->hcc` guard → **census** →
`hi5622_scan_deliver` → `hi5622_ap_mlme_deliver` → (`hi5622_mgmt_deliver`, `hi5622_rx_parse_deliver` if not
claimed) → `hcc_core_deliver_hdr`. Every device→host frame goes through `hi5622_hcc_deliver()`
(`d2h.c:364` direct reader; `service.c:307` engine path), so each g1/id13 frame is counted exactly once
regardless of `AP_MLME`. The helper filters `(hdr[0]&0x0F)==HIMG_RX_GROUP(1)` and
`hi5622_mgmt_get16(hdr+6)==HIMG_RX_ID(13)` itself and is a `void` counter function (not gating).
*Caveat (documented, not a blocker):* the synthetic escalation in `hi5622_dp_txrx.c:1509` also calls
`hi5622_hcc_deliver()` with a synthetic g1/id13 header (only inside the user-triggered `rx_drain` ladder with
`rx_enable=1`); those frames carry `wire_len = MPDU+12` (no 48-B RX-info), so they would land in `b_other` /
skew `min_wire`. Q1 does not arm `rx_enable`/`rx_arm`; a fire that runs the DP RX ladder must not mix the
census interpretation.

**(c) Semantics re-derived independently.** `HIMG_RX_FRAME_OFF = HIMG_HCC_HDR_LEN(12) + HIMG_RX_INFO_LEN(48) =
60` (`hi5622_mgmt_logic.h:123-126`); `wire_len` is the HCC total passed from the readers. Archived UART lines
prove the convention end-to-end: `total=0x5a` → `payload[78]` = 78 = 48 + 30-B frame; `total=0xfb` →
`payload[239]` = 48 + 191-B frame. Archive census: **232 id13 events / 24 distinct totals** (`0x5a` 69×,
`0xfb` 48×, `0x19d` 26×, `0x91` 22×, … up to `0x2c3` = 647-B frames) → the "probe class" is **variable**;
`probe191` is a **sample**, `auth30` is an **auth-shaped size class** (also matches a 30-B auth response / the
canned keepalive class) — keep `KEEPALIVE_MS=0` and the on-air observer precondition.

**(d) Classifier correctness (pure functions, independently re-derived).** Guard `wire_len < 60 ||
wire_len > 0xffff` → `-EINVAL` → `b_other`; `wire_len == 60` → frame_len 0 → `b_other`; `frame_len =
wire_len-60` cannot underflow (guarded) and maxes at 65,475 (u32); buckets are total & ordered:
24-39 / 40-79 / 80-159 / 160-511 / other; 30 B is in `b24_39` and additionally `auth30`; 191 B is in
`b160_511` and additionally `probe191`. **Required KAT cases present and passing:** 30→AUTH30, 191→B160_511,
42→B40_79, 24→B24_39, 600→OTHER, wire 60→OTHER, wire 59→-EINVAL; plus 511/512 and 0xffff/0x10000 boundaries.
The tracked KAT pins 84 checks + count assertion → **85/85**. My independent harness (`V-I1-indep-kat.c`,
compiled against the same portable `hi5622_mgmt_logic.c` with `-Wall -Wextra -Werror`) runs **1,250 checks,
0 failed**: exhaustive `wire_len` sweep 0..1200 with class/bucket consistency, all bucket boundaries, snapshot
decode/re-assembly + MAC formatting, pair-B constants. Counters are `u32` in the static (zero-initialised)
`mgmt_state`; min/max update without underflow; only 2^32 events could wrap them.

**(e) Exposure.** `hi5622_mgmt_status()` appends `| id13_events=%u auth30=%u probe191=%u b24_39=%u b40_79=%u
b80_159=%u b160_511=%u b_other=%u min_wire=%u max_wire=%u` to the existing `mgmt:` line (verbatim in the built
module strings); counter names `rx_id13_events/auth30/probe191/b24_39/b40_79/b80_159/b160_511/other/min_wire/
max_wire` in `hi5622_mgmt.c:93-113`; no behaviour/parse change (deliver body gating untouched).

### 3.5 Check 5 — BUILD / KAT / PATCH: CORRECTED (final pins verified)

Artifacts: `V-I1-build-a.txt`, `V-I1-build-b.txt`, `V-I1-kat.txt`, `V-I1-patch.txt`. Regeneration: §7 R5.

* **Build (two independent clean builds by me, after the final edits).** Both `CC=63 warnings=0 errors=0`,
  params=93, `ALL GATES PASS`; module **`ec178fd8…` 1,866,312 B** both; strip-debug **`2f1fc652…` 535,976 B**
  both (3,639 symtab symbols, 93 params, `.symtab/.strtab` present, 0 `.debug_*`). Byte-identical to the
  implementer's build8/9 (`A7-build8-gates.txt`, `A7-build9-gates.txt`) — determinism holds across implementer
  and independent builds.
* **KAT (independent run).** accepted 116/116, TrackA-5 75/75, PHASE2 85/85, all compiles `-Werror` clean.
* **Patch.** Tracked `b467afed…` = 41,352 B / 887 lines / 8 files / 0 binary hunks. I regenerated it from
  `tree.phase2base`→`tree` myself (normalised `a/`/`b/`) and got **PATCH_BYTE_IDENTICAL** (same sha/size).
  `patch -p1 --dry-run` then real `patch -p1` on a fresh `cp -a tree.phase2base` copy: all 8 files OK, apply
  rc=0; patched sources **byte-equal to the built tree for all 8 files** (`SOURCES_IDENTICAL`). Text-only — no
  `GIT binary patch`/`Binary files` hunks, no vendor bytes.
* **CORRECTION to the brief's expected pins.** `e1214549…` / `04f5c60a…` / `b0380a7f…` (35,066 B, 761 lines,
  6 files) / KAT 79 are the **pre-V-ADDR-fix revision**, not the current deliverable. They reproduce the
  pre-fix tree (that revision existed and built) but must not be published as the final pins (check 4 FAIL).

## 4. CORRECTIONS THE LEAD MUST APPLY (C1-C3 publish-blocking docs; C4 pins; C5 optional code; C6 note)

* **C1 (publish-blocking, output wording / fail-closed interpretation).** When `chain[band]` is not the decoded
  base, `rx_attrib_show()` prints `… no slot/mode reads` and then still prints the 4 zero-filled slot rows per
  band because the slot-row loop sits outside the `chain_ok` branch. No device read happens and the attribute is
  safe, but the output contradicts itself and zeros can be misread as slot data. Fix: print slot rows only in the
  `chain_ok[band]` branch (or a single `SKIPPED` line). If changed: rebuild, regenerate the patch, re-run KAT,
  re-pin (the module bytes will most likely be unchanged; verify).
* **C2 (publish-blocking, stale code comment).** `hi5622_mgmt_logic.h` §2d (lines ~285-288) still says "The
  round-242..247 fires showed only wire_len 251 nodes; a 90 node in the client's auth window proves the firmware
  delivered the unicast auth to the host" — contradicted by the INTERPRETATION paragraph in the same block
  (V-ADDR W11/W12: 24 distinct totals; 30 B is auth-shaped, also the AP auth-response/keepalive class). Reword.
  (The A7 report already has the corrected wording; this is the last stale copy in tracked text.)
* **C3 (publish-blocking, fire-queue interpretation).** `FIRE-QUEUE.md` Q2/T2 (lines 49-57) still says "Today's
  fires show id13 events in the 251-B (191-B frame = probe) class only" and calls a non-zero `auth30` "the
  first-ever proof that the firmware delivered the unicast auth": the archive has **24 distinct totals** and
  `auth30` only localises an auth-shaped 30-B frame (keep the on-air observer + `KEEPALIVE_MS=0`; ideally record
  the 30-B frame's FC/SA). Also pin `AP_MLME=1` explicitly in the Q1 env block (wrapper default; record it) and
  add the V-ADDR rules to Q3 (head/control-register no expectation; band1 `[I]`; honour `SNAPSHOT CHANGED`).
* **C4 (publish-pins; Lead-only docs).** Update stale A5 pins to the final revision: `STATUS.md` header + §0
  item 1 (lines ~2, ~59-60) and the Q1 recipe (~line 1254); `SESSION-HANDOVER.md` fire-tools/pins section
  (~line 87; A5 patch/artifact mention ~line 51); `DECODE-PLAN.md` line 17; `REPORT.md` §276.5 line 8178
  (`04f5c60a…` → `2f1fc652…`). Stale strings to replace: `65137ebd…`, `138553e8…`, `78c85ecc…`, `e1214549…`,
  `04f5c60a…`, `b0380a7f…`, "KAT 75/75", "KAT 79/79". (A5 report/claims/evidence and the V-* records are
  historical — keep them as A5 history.)
* **C5 (optional code-comment polish, would re-pin the patch).** C2 is the only code-comment correction; if
  C1/C2 are applied, regenerate `A7-pins.txt`, the patch, the builds and the KAT, and re-run §7 R4/R5.
* **C6 (do not mis-read).** A7-14's worst-case-output figure is 3,818 B; my independent simulation bound is
  3,132 B. Both are < PAGE_SIZE — two conservative simulations, not a contradiction.

## 5. PUBLISH CHECKLIST (exact, for the Lead)

1. **Fire queue (`next/FIRE-QUEUE.md`, updated 18:21:45).** Q1 module/deploy/patch/KAT pins already the final
   ones (`ec178fd8…` / `2f1fc652…` / `b467afed…` / 116+75+85) — verify, then apply **C3** (Q2/T2 wording;
   explicit `AP_MLME=1` in Q1; V-ADDR interpretation rules in Q3). No bar0read helper needed for Q3.1-Q3.3/Q3.5;
   Q3.4 (firmware log ring) stays UART-only; the standing on-air-observer precondition and
   `KEEPALIVE_MS=0` stand.
2. **`STATUS.md`.** Refresh the head/§0 ("Updated" line and item 1) and the Q1 fire recipe to final module
   `ec178fd8…` (1,866,312 B) / deploy `2f1fc652…` (535,976 B) / patch `b467afed…` / KAT 116+75+85; describe the
   phase-2 instrument + dispatch-independent census; update EV/ledger references.
3. **`SESSION-HANDOVER.md`.** Refresh the "THE FIRE TOOLS AND PINS" paragraph (deploy artifact →
   `2f1fc652…`) and the phase-2 patch pin (`b467afed…`); A5 history may stay labelled as A5.
4. **`next/DECODE-PLAN.md` line 17.** Mark the A5 pins superseded by the phase-2 revision (or replace).
5. **`EVIDENCE-INDEX.md`.** Append an EV row for A7/PHASE2 (+V-ADDR and V-I1) with the regen commands
   (build, KAT, sha256 pins, patch reproduction) — current tail is EV-443; nothing phase-2 exists yet.
6. **`mem-entries.md`.** Append the dated ledger entry (host-only, nothing fired, final pins, census blocker fix).
7. **Lane `REPORT.md`.** §276 exists (18:21:50) with final pins — fix §276.5's stale `04f5c60a…` (C4) and soften
   the §276.3 "Dec-2 probe class"/"first-ever proof" wording (C3-equivalent).
8. **A7 report/claims (`next/trackA/A7-rx-attrib-instrument.md`, `A7-claims.json`).** Verified consistent with
   the final pins (33 claims; A7-15/16/22/23/24/25/27 match). Optional harmonisation only (A7-14 figure;
   A7-16's "both receive paths (d2h.c, service.c, hi5622_dp_txrx.c)" — dp_txrx is the synthetic escalation,
   not a receive path). No factual correction required.
9. **Tracked rungs.** No change needed — `build/assoc-final-fire-lineA.sh` == tracked copy (`b6e412cd…`) and
   `build/lineA-box.sh` == tracked copy (`82b639cc…`) as in A5; phase 2 does not touch them. The wrapper
   preflights only the *presence* of the `stock_setmac_once` param (not a sha) and logs the deployed module sha
   — rebuild the artifacts from the final tree immediately before the fire and record `ec178fd8…`/`2f1fc652…`
   in the wave fire log; do not deploy a stale artifact.
10. **Artifacts / baseline.** `/home/shibbityshwab/stockparity/artifacts/` currently holds the final
    `ec178fd8…` + `2f1fc652…` (after the verified rebuilds); `tree.phase2base` remains the A5 baseline
    (`65137ebd…`) as the patch base — keep it.
11. **Verification records.** `next/verification/V-I1.md` (this file), `next/verification/verdicts-I1.json`,
    `next/verification/evidence/V-I1-*` (static checks, two build logs, KAT, independent harness source+out,
    mapping script+out, patch reproduction/apply, id13 totals). `V-ADDR.md`/`verdicts-ADDR.json` already record
    the audit that forced this revision.

## 6. LIMITS / NOTES

* **No device contact was made**; every live value in `rx_attrib` and the census remains **[U]** until the
  attended fire. The AP_MLME=1 census wiring is proven source-level; the live confirmation ("`id13_events` moves
  during a probe burst with AP_MLME=1") remains [U].
* **Pre-existing latent weakness (not introduced by phase 2, V-ADDR C9).** `hi5622_fw_ram_bar0()`'s bound is
  `CPU_HI-CPU_LO = 0x207FFFF` while the region-5 window is `0x218000`, so a corrupted runtime `rxctx` word in
  `0x218000..0x207FFFF` is not refused by the helper. The instrument guards `rxctx != 0` before the
  `rxctx+0x2A0/2A4/2CC` reads but does not require `rxctx == exp_rxctx[band]` there (the exact-match guards
  apply to the loops). Read-only, no write risk; flag for driver hygiene / later hardening.
* **The census is a localiser, not proof** (V-ADDR W11/W12): `auth30` = 30-B auth-shaped class (both 30-B auth
  directions + canned keepalive class), `probe191` = a sample; keep `KEEPALIVE_MS=0` + the on-air observer and
  prefer a follow-up FC/SA capture. The synthetic DP-escalation path can pollute `b_other`/`min_wire` if the DP
  RX ladder runs in the same boot (default-off).
* **Host-only scope:** the tree contains other lanes' instrumentation (`set_mac_twice`, `role_temp_write`,
  `ap_mlme`, …) that this patch does not touch; the default-off argument covers the phase-2 delta under the
  accepted fire env, not every possible module-param combination.

## 7. REGENERATION (exact; run from `/home/shibbityshwab/stockparity` unless shown)

```bash
# R1 - check 1: default-off identity
( cd tree.phase2base && find . -type f ! -name '*.o' ! -name '.*.cmd' ! -name '*.ko' ! -name '*.mod' \
  ! -name '*.mod.c' ! -name '*.mod.o' ! -name 'modules.order' ! -name 'Module.symvers' ! -name '.tmp_versions' \
  ! -name '*.d' ! -name '.*.d' ! -name '*.cmd' ! -name '.*.cmd' -print0 | sort -z | xargs -0 sha256sum ) > /tmp/base.sha
( cd tree && find . -type f ! -name '*.o' ! -name '.*.cmd' ! -name '*.ko' ! -name '*.mod' ! -name '*.mod.c' \
  ! -name '*.mod.o' ! -name 'modules.order' ! -name 'Module.symvers' ! -name '.tmp_versions' ! -name '*.d' \
  ! -name '.*.d' ! -name '*.cmd' ! -name '.*.cmd' -print0 | sort -z | xargs -0 sha256sum ) > /tmp/tree.sha
diff /tmp/base.sha /tmp/tree.sha          # exactly the 8 files of the patch
for f in hcc.c hi5622_cfg80211.c hi5622_mgmt.c hi5622_mgmt.h hi5622_mgmt_logic.c hi5622_mgmt_logic.h hi5622_scan.c hi5622_vap_set_mac.h; do diff -u tree.phase2base/$f tree/$f; done > /tmp/src.diff
grep -E '^[+-]' /tmp/src.diff | grep -cE 'writel\(|writeb\(|writew\(|hi5622_reg_write|hi5622_fw_ram_write\(|hi5622_frame_post\(|module_param|readl\(|readb\(|readw\('   # 0
grep -c 'hi5622_fw_ram_write(' tree/hi5622_scan.c; grep -c 'hi5622_frame_post(' tree/hi5622_scan.c   # 12 / 29
modinfo tree.phase2base/hi5622_wifi.ko | sed -n 's/^parm:[[:space:]]*\([^:]*\):.*/\1/p' | sort > /tmp/p0
modinfo tree/hi5622_wifi.ko | sed -n 's/^parm:[[:space:]]*\([^:]*\):.*/\1/p' | sort > /tmp/p1; diff /tmp/p0 /tmp/p1 && echo PARAMS_IDENTICAL_93

# R2 - check 2: show-function read-only + read-set mapping
awk '/^static ssize_t rx_attrib_show/{f=1} f{print} /^static DEVICE_ATTR_RO\(rx_attrib\);/ {f=0}' tree/hi5622_cfg80211.c > /tmp/rx.c
grep -cE 'writel\(|writeb\(|writew\(|hi5622_fw_ram_write\(|hi5622_reg_write|mutex_lock\(|spin_lock|down\(' /tmp/rx.c   # 0
grep -oE 'hi5622_fw_ram_read\(|hi5622_reg_read_ca\(' /tmp/rx.c | sort | uniq -c          # 17 / 9
python3 /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/verification/evidence/V-I1-map.py   # 202 entries, all mapped, no problems
# optional firmware spot-checks (rizin; CA = file offset + 0x40000):
rizin -q -b 16 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true -m 0x40000 \
  -c 's 0xa4fc8; pd 6; pxw 4 @ 0xa4ff4; s 0xf4f48; pd 6; pxw 4 @ 0xf4f60; s 0xbc870; pd 20; s 0x8f800; pd 3' \
  /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin

# R3 - check 3: pair-B fix
grep -n 'SMAC_PAIR_B0_CA\|SMAC_PAIR_B1_CA\|SMAC_IDX0_HI_OFF\|PAIR_B_W1_OFF' tree/hi5622_vap_set_mac.h
sed -n '2241,2260p' tree.phase2base/hi5622_scan.c          # baseline: CHAIN_B0 + IDX0_HI_OFF = 0x400421E0
grep -n 'SMAC_F0_OFF' tree.phase2base/hi5622_scan.c tree/hi5622_scan.c   # pair-A word1 base+0x04 only
grep -rn 'CHAIN_B0 + 0x00f4' tree/*.c                        # only the KAT guard in hi5622_mgmt_logic.c

# R4 - check 4: census placement + histogram + KAT
grep -rn 'hi5622_mgmt_id13_census' tree/hcc.c tree/hi5622_mgmt.c tree/hi5622_mgmt.h    # 1 call site in hcc.c
grep -n 'ap_mlme_deliver\|hi5622_mgmt_deliver(' tree/hcc.c                                # census (hcc.c:110) before both
sed -n '411,458p' tree/hi5622_mgmt.c                                                        # helper filters g1/id13
OUT=/tmp/v-i1/kat-regression bash /home/shibbityshwab/stockparity/tools/run-kat.sh          # 116 / 75 / 85
gcc -std=c99 -Wall -Wextra -Werror -O2 -I tree \
  /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/verification/evidence/V-I1-indep-kat.c \
  tree/hi5622_mgmt_logic.c -o /tmp/indep && ( cd tree && /tmp/indep )                      # INDEP: 1250 checks, 0 failed
grep -rh 'hdr g=1 id=13' /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/uart-logs 2>/dev/null | grep -o 'total=0x[0-9a-f]*' | sort | uniq -c | sort -rn | head
  # 24 distinct totals; 0x5a 69x (30-B frame), 0xfb 48x (191-B frame)

# R5 - check 5: build twice, KAT, patch
bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/v-i1/build-check-a
sha256sum tree/hi5622_wifi.ko artifacts/hi5622_wifi.stockparity.strip-debug.ko   # ec178fd8… / 2f1fc652…
bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/v-i1/build-check-b
sha256sum tree/hi5622_wifi.ko artifacts/hi5622_wifi.stockparity.strip-debug.ko   # identical
OUT=/tmp/v-i1/kat-check bash /home/shibbityshwab/stockparity/tools/run-kat.sh     # 116/116 + 75/75 + 85/85
P=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/0002-rx-attrib-instrument.patch
sha256sum "$P"; wc -c -l "$P"                                                    # b467afed… ; 41,352 B / 887 lines
: > /tmp/raw.diff; for f in hcc.c hi5622_cfg80211.c hi5622_mgmt.c hi5622_mgmt.h hi5622_mgmt_logic.c hi5622_mgmt_logic.h hi5622_scan.c hi5622_vap_set_mac.h; do diff -u tree.phase2base/$f tree/$f >> /tmp/raw.diff || true; done
sed -E 's#^--- tree\.phase2base/#--- a/#; s#^\+\+\+ tree/#+++ b/#' /tmp/raw.diff > /tmp/repro.patch
cmp "$P" /tmp/repro.patch && echo PATCH_BYTE_IDENTICAL
rm -rf /tmp/pbase && cp -a tree.phase2base /tmp/pbase && ( cd /tmp/pbase && patch -p1 --dry-run < "$P" && patch -p1 < "$P" )
for f in hcc.c hi5622_cfg80211.c hi5622_mgmt.c hi5622_mgmt.h hi5622_mgmt_logic.c hi5622_mgmt_logic.h hi5622_scan.c hi5622_vap_set_mac.h; do cmp /tmp/pbase/$f tree/$f || echo "DIFF $f"; done; echo SOURCES_IDENTICAL
```

**Evidence files written by this verification (all under `next/verification/evidence/`):**
`V-I1-static-checks.txt`, `V-I1-build-a.txt`, `V-I1-build-b.txt`, `V-I1-kat.txt`, `V-I1-indep-kat.c`,
`V-I1-indep-kat.out`, `V-I1-map.py`, `V-I1-map.out`, `V-I1-patch.txt`, `V-I1-id13-totals.txt`.
