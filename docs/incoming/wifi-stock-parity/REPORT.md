# REPORT — the stock-parity rung: implementation, KAT, build, pins

**Lane:** `wifi-stock-parity` (HOST-ONLY, 2026-11-28). **No router contact, no fire, no flash,
no git, no firmware change.** Writes only under this directory and
`/home/shibbityshwab/stockparity/`. The reference is
[`../wifi-stock-diff/`](../wifi-stock-diff/) (REPORT/TABLES T2/T5/T7 + FIRE-RECIPE V1–V4: the
1,129-record stock capture's exact bodies). Grades: **[V]** re-derived here from the lane
artifacts; **[V\*]** a prior committed decode/measurement; **[U]** needs a device read.

---

## 0. THE ANSWER

The stock's own AP setup is implemented as **one fail-closed module parameter**, `stock_parity`
(**default 0 = every historic wire byte identical**; **1 = the stock-parity rung**), across three
fixes, all stock-observed values:

| # | fix | exact code point | stock value | our historic value |
| ---: | --- | --- | --- | --- |
| 1 | **the bandwidth byte** (both writers of `mctx[0x12]`) | key-`0x0069` body[2] — `hi5622_vap_fsm.c:hi5622_vap_set_mode_plan()` (the caller threads the real cfg80211 width) / key-`0x0065` body[3] — `hi5622_vap_start_g0.c` builder (`plan->bw`) | **2** @ 20 MHz (2.4 GHz), **7** @ 80 MHz (5G) | **0** (hard-coded) |
| 2 | **the VAP-FSM sequence** | new plan steps in `hi5622_scan_logic.c:hi5622_beacon_plan()` + the kernel poster `hi5622_scan.c:hi5622_scan_post_stock_parity_apup()` | early `0x0073{3}`; late `0x0124` re-post + `0x015D {bw,0,0,0}` + `0x0073{1}` immediately before `0x0065` | one early `0x0073{1}`, never repeated |
| 3 | **`0x0124` body[1]** | `hi5622_ap_frames.c:haf_build_body_chan()` (`p->chan_bw`) | the channel-width enum **1** @ 20 MHz, **7** @ 80 MHz (early post **and** the late re-post) | the VAP id (**0**) |

The real cfg80211 width is threaded from `struct hi5622_ap_start_params.width`
(`hi5622_scan_fill_ap_start()`, `set->chandef.width`) through the pure decision
`hi5622_stock_parity_plan()` into all four bytes; **any width the stock capture never showed is
refused `-EOPNOTSUPP` before any frame** (fail closed, never guessed). The existing dmesg
readback gains `mctx[0x0f]`/`mctx[0x12]`, i.e. the stock's `2` is visible after the mode step
**and** after the VAP start (`mctx[0x12]` is re-written to the channel enum by the early/late
`0x0124` in between, exactly as in the stock, and the `0x0065` is the last writer).

**Deploy defect fixed.** The accepted `wifi-ap-mlme` artifact (`332,540 B`, sha256 `7bd9efa2…`)
was **fully stripped** (no `.symtab`/`.strtab`): a kernel module in that form cannot be
relocated at load time. This lane's build produces **two loadable forms** — unstripped
(1,761,400 B, `9d964b53…`) and `strip --strip-debug` only (498,460 B, `495faeda…`) — and
**never** plain-strips. See [TABLES T7](TABLES.md) and `evidence/strip.txt`.

**Gates:** clean build **61 `CC [M]`, 0 warnings, 0 errors**; module params **89**; host KAT
**116/0**; pin **30/30**; patch reproduction **`.text`-identical**.

---

## 1. Inputs and the base-path correction

* **Base tree:** the mission brief names `/home/shibbityshwab/apmlme/build/tree-apmlme`. That
  path does not exist on this workstation; the real 88-param AP-MLME lineage is
  **`/home/shibbityshwab/apmlme/tree`** (artifact
  `/home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko`, 332,540 B,
  sha256 `7bd9efa2…`, 88 params; its unstripped sibling `d771e3a2…`). Identity was **proved**,
  not assumed: a clean build of a text-only copy of that tree gives `.text` sha256
  `87055ecf079d69a32379db1100ab69527345ea3fbe3a08d494a4e9b4cd79c676`, identical to the
  accepted artifact's `.text` (this is the same pin `../wifi-ap-mlme/tools/pin.sh` carries).
  The lane works on a copy at `/home/shibbityshwab/stockparity/tree` (the base tree itself is
  not modified).
* **Stock reference:** [`../wifi-stock-diff/`](../wifi-stock-diff/) — the 1,129-record H2D
  capture census and the ranked V1–V3 fixes ([`../wifi-stock-diff/FIRE-RECIPE.md`](../wifi-stock-diff/FIRE-RECIPE.md)).
  Its values are stock-observed frame bodies; no binary is copied anywhere.
* **Toolchain/kernel:** the OpenWrt lab tree
  `…/openwrt-lab-upstream-target/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60`
  with `toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi` (the same build line as the accepted
  apmlme artifact).
* **No vendor bytes in this lane:** only message ids, keys, lengths and derived field values
  (the stock-diff publication rule).

---

## 2. The implementation (file by file, grade **[V]** in this lane's build)

The patch is [`patches/0001-wifi-stock-parity.patch`](patches/0001-wifi-stock-parity.patch)
(14 files, text only). The new rung is `stock_parity=1` in
`hi5622_scan.c:hi5622_stock_parity` (`module_param_named(stock_parity, …)`, line 463).

### 2.1 The new pure module — `hi5622_stock_parity.[ch]`

* `hi5622_stock_parity_check()` — the fail-closed gate. `stock_parity > 1` refused; `= 1`
  requires **all** of: `beacon_static=1`, `vap_start_g0=1` (the `0x0065` whose body[3] carries
  the byte), `set_mode_event!=0` (the `0x0069` whose body[2] carries it),
  `vap_start_fsm_mode!=0` (the `0x0065` body[1] real mode), `state4_post_start=0` (the stock
  late state is `{1}`, not the state-4 rung), `vap_order_fix=0`, `vap_two_cycle=0`
  (the create-first order), and `vap_state_syn ∈ {0,1,3}`. `= 0` returns 0 without consulting
  anything else — the default path can never fail on this gate.
* `hi5622_stock_parity_plan()` — the width map: `NL80211_CHAN_WIDTH_20 → mode 2 / channel-enum
  1`, `NL80211_CHAN_WIDTH_80 → mode 7 / channel-enum 7`; every other width (20_NOHT, 40, 80+80,
  160, 5/10 MHz) is refused `-EOPNOTSUPP`. It also fills the forced FSM states
  (`early_state=3`, `late_state=1`).
* `hi5622_stock_parity_40m_build()` — the **key-`0x015D` 40 M-intolerance sync** frame builder:
  32 B on the g0-id1 carrier (12-B HCC header | 8-B inherited token | key | len 4 | body
  `{chan_bw,0,0,0}` | 4 × `FF` tail), exactly the family geometry of the sibling frames. Only
  the two stock-observed enums (1/7) are accepted; the module index is bounded.
* Width/value names + a verdict string for the dmesg evidence lines.

### 2.2 The bandwidth byte in both `mctx[0x12]` writers

* `hi5622_vap_fsm.[ch]`: `struct hi5622_vap_set_mode_plan` field `cfg` → **`bw`**, and
  `hi5622_vap_set_mode_plan()` takes the byte from the caller. The mislabelled constant
  `HI5622_VAP_SET_MODE_CFG` is renamed `HI5622_VAP_SET_MODE_BW_LEGACY` (0, alias kept) with the
  decoded meaning documented: the vendor emitter fills body[2] from `vap[0x12]`, the stock
  sends **2** for a 2.4 GHz 20 MHz AP and **7** for an 80 MHz 5G VAP (`../wifi-stock-diff`
  TABLES T2/T3). The builder writes `body[2] = plan->bw`.
* `hi5622_vap_start_g0.[ch]`: `struct hi5622_vap_start_g0_plan` gains `bw` (body[3]);
  `hi5622_vap_start_g0_plan()` takes the byte; the builder writes `body[3] = plan->bw`.
  `HI5622_VAP_START_G0_FIELD` keeps its value 0 as the historic/legacy alias.
* `hi5622_scan.c`: `hi5622_stock_parity_plan()` is called once, **before any frame**, with
  `p->width`; `spp.mode_bw` is passed to both plan calls
  (`hi5622_scan_post_vap_set_mode()` and the hoisted `hi5622_vap_start_g0_plan()`).
* The posted dmesg lines now print the real body byte:
  `vap_set_mode: posted … body {10,0,2,0} …` and
  `vap_start_g0: … body {00,0A,00,02,…}`. The `vap_start_g0 post` readback line gains
  `mctx[0x0f]`/`mctx[0x12]` (previously only `[0x0e]`/`[0x11]`).

### 2.3 The `0x0124` body[1] channel-width enum

* `hi5622_ap_frames.[ch]`: `struct haf_ap_params` gains `chan_bw`; `haf_build_body_chan()`
  writes `body[1] = chan_bw ? chan_bw : vap_id` and refuses any enum other than 1/7
  (the historic path is `chan_bw = 0` → vap_id, byte-identical). `haf_ap_params_validate()`
  carries the same bound.
* `hi5622_frames_api.h` + `hi5622_vapscan_provider.c`: `struct hi5622_chan_cfg_params` gains
  `bw_enum`, threaded into the provider's builder (`hp.chan_bw = p->bw_enum`), with the same
  1/7 bound.
* `hi5622_scan.c`: both channel posts set it — the early `ap_chan` step
  (`cp.bw_enum = spp.enabled ? spp->chan_bw : 0`) and the late re-post.

### 2.4 The FSM sequence (plan + kernel poster)

* `hi5622_scan_logic.[ch]`: three new plan steps —
  `HI5622_BEACON_STEP_AP_CHAN_REPOST`, `HI5622_BEACON_STEP_40M_SYNC`,
  `HI5622_BEACON_STEP_VAP_STATE_SYN_UP` — emitted **only** when `stock_parity == 1`, directly
  **after** `bcn_interval`/the bind-cycle slot and directly **before**
  `HI5622_BEACON_STEP_VAP_START_G0`. The early `VAP_STATE_SYN` step is emitted when
  `vap_state_syn != 0` **or** the rung is on (the stock posts it even if the historic knob is 0).
  All defaults are unchanged.
* `hi5622_scan.c:hi5622_scan_post_vap_state_syn()`: with the rung on, the early state is
  **forced to `{3}`** (the accepted line's `vap_state_syn=1` is superseded, and the gate only
  admits 0/1/3 so nothing is silently reinterpreted); the dmesg says so.
* `hi5622_scan.c:hi5622_scan_post_stock_parity_apup()` (new): the state-1 AP-UP unit, three
  g0-id1 config events in the stock's order:
  1. **key `0x0124` re-post** — the same 4-B body as the early channel post, `body[1]` = the
     stock enum. Then a **read-only** channel-context readback: `u32[mctx+0x10]` must show this
     channel (byte 0) and band (byte 1); bounded wait (`HI5622_SP_CHANCTX_WAIT_MS = 100 ms`);
     a mismatch aborts `-EIO` **before** the next step, like the stock's
     `hmac_chan_follow_reset_channel` gate.
  2. **key `0x015D`** — the 40 M-intolerance sync `{bw,0,0,0}` (`01` for 20 MHz, `07` for
     80 MHz on the wire body; the two magic bytes are the stock's).
  3. **key `0x0073` body `{1}`** — the AP-UP branch (the stock's `0x4F214`/`0x4E4DC` effects +
     the per-chip message `CA 0xB1E60` run firmware-side from this event). Then a read-only
     readback: `mctx[0x0E]` must become `1` (bounded wait `HI5622_SP_APUP_WAIT_MS = 300 ms`);
     if it does not, `-EIO` and no `0x0065` — never a fabricated state.
  The unit runs after the AP config frames and **immediately before** the `0x0065` block; it is
  skipped on a host-side stop restart (the AP start is not re-posted there either), and it is a
  complete no-op (no frame, no device read) when `stock_parity=0`.

All new steps/frames are gated so that the **default path is behaviourally byte-identical**:
no new plan step, no changed builder byte, no new frame. This is asserted by the KAT.

---

## 3. The plan order (2.4 GHz AP, accepted line values)

| # | default (`stock_parity=0`) | # | stock parity (`stock_parity=1`) |
| ---: | --- | ---: | --- |
| 1 | `vap_add` | 1 | `vap_add` |
| 2 | `vap_set_mac` | 2 | `vap_set_mac` |
| 3 | `vap_set_mode` (body[2]=0) | 3 | `vap_set_mode` (**body[2]=2**) |
| 4 | `vap_state_syn` `{1}` | 4 | `vap_state_syn` **`{3}`** |
| 5 | `desc_table` | 5 | `desc_table` |
| 6 | `dfs_mode` | 6 | `dfs_mode` |
| 7 | `ap_chan` (body[1]=0) | 7 | `ap_chan` (**body[1]=1**) |
| 8 | `chan_tx_cali` | 8 | `chan_tx_cali` |
| 9 | `ap_ssid` | 9 | `ap_ssid` |
| 10 | `ap_cfg` | 10 | `ap_cfg` |
| 11 | `bcn_interval` | 11 | `bcn_interval` |
| 12 | `vap_start_g0` (body[3]=0) | **12** | **`ap_chan_repost`** (body[1]=1) |
| 13 | `band_start` | **13** | **`40m_sync`** `{1,0,0,0}` |
| 14 | `ap_vap_start` | **14** | **`vap_state_syn_up` `{1}`** |
|  |  | 15 | `vap_start_g0` (**body[3]=2**) |
|  |  | 16 | `band_start` |
|  |  | 17 | `ap_vap_start` |

The late group is exactly `[ap_chan_repost, 40m_sync, vap_state_syn_up]` immediately before
`vap_start_g0` — the KAT asserts the indices (`i_40m == i_repost+1`,
`i_up == i_40m+1`, `i_start == i_up+1`).

---

## 4. The KAT (host, `tools/stockparity_kat.c` — 116 checks)

The KAT compiles the same portable sources the kernel module compiles
(`hi5622_stock_parity.c`, `hi5622_vap_fsm.c`, `hi5622_vap_start_g0.c`,
`hi5622_ap_frames.c`, `hi5622_scan_logic.c`) with `-std=c99 -Wall -Wextra -Werror` and asserts:

1. **Width map:** 20 → `mode_bw=2`, `chan_bw=1`, early 3, late 1; 80 → `7/7`; every other
   width `-EOPNOTSUPP`; `stock_parity=0` returns a disabled decision for **any** width.
2. **Gate:** the full stock flow accepted; every missing/conflicting flow condition
   (`beacon_static`, `vap_start_g0`, `set_mode_event`, `vap_start_fsm_mode`, state-4 rung,
   order/two-cycle, `vap_state_syn` 2/4) refused `-EINVAL`; `stock_parity=2` refused.
3. **`0x0069` body:** bw=2 → `{0A,00,02,00}` (wire 32 B, total field `0x20`, key `0x0069`,
   len 4, 4 × `FF` tail); 80 MHz → `{0A,01,07,00}`; **default bw=0 → `{0A,00,00,00}`**.
4. **`0x0065` body:** bw=2/mode 10 → `{00,0A,00,02,cookie,0}` (wire 40 B, total `0x28`);
   80 MHz → `{00,0A,01,07,…}`; **default bw=0 → body[3]=0**.
5. **`0x0124` body:** `{00,01,06,00}` for 20 MHz ch6, `body[1]=1`; 80 MHz → `body[1]=7`;
   default `body[1]` = the historic vap_id 0; enums 2/6 refused.
6. **`0x015D`:** 32-B wire, key `0x015D`, len 4, body `{01,0,0,0}` (20 MHz) / `{07,0,0,0}`
   (80 MHz), 4 × `FF` tail; bad enum/module/short buffer/NULL refused.
7. **FSM order:** `stock_parity=0` reproduces the exact historic 14-step sequence (and no new
   step); `stock_parity=1` yields the 17-step sequence with the late group immediately before
   the `0x0065`; with `vap_state_syn=0` the early `{3}` step is injected.
8. **Default identity:** the kernel source's `hi5622_stock_parity` is an uninitialised
   `unsigned int` (C default 0) registered via `module_param_named(stock_parity, …)`.

Run: `bash tools/run-kat.sh` → `116 passed, 0 failed` + the default-identity gate
(`evidence/kat.txt`, `evidence/kat-compile.log`).

---

## 5. Build, patch reproduction and pins

* **Clean build** (`tools/build.sh`): fresh tree, `make ARCH=arm CROSS_COMPILE=… -C $KDIR
  M=$TREE modules`. Gates: **61 `CC [M]`** (the 60-file base + `hi5622_stock_parity.o`),
  **0 warnings**, **0 errors**, **89 params**, vermagic
  `6.18.60 SMP mod_unload ARMv7 p2v8`, `depends cfg80211`. Log:
  `evidence/02-clean-build.log`.
* **The strip fix:** the script keeps the kbuild output **unstripped** and produces a second
  deploy form with **`strip --strip-debug` only**; it asserts `.symtab`/`.strtab` and
  relocation records survive in both, that the `--strip-debug` form has no `.debug_*`
  sections, and runs a negative control proving a **plain** strip drops `.symtab` (the
  `7bd9efa2` failure mode). Evidence: `evidence/strip.txt`.
* **Patch + reproduction** (`tools/mk-patch.sh`, `tools/repro.sh`): the 14-file text patch is
  applied to a **fresh copy** of the base tree; every text file then matches the lane tree, the
  clean rebuild passes the same gates, and the rebuilt module's **`.text` sha256 is identical**
  (`061de68e…`) to the lane build. Evidence: `evidence/repro.txt`, `evidence/repro-patch.log`,
  `evidence/repro-build.log`.
* **Pins** (`tools/pin.sh`, **30 PASS / 0 FAIL**): module sha256/size, params, vermagic,
  depends, the 5 required params present incl. `stock_parity`, both deploy artifacts'
  sha256/size, the strip gates + negative control, `.text` sha256, patch sha256 + 14 files +
  text-only, the **base lineage** `.text` (`87055ecf…`), the KAT 116/0, and the patch
  reproduction. Evidence: `evidence/pin.log`.

---

## 6. Limits (honest)

* **No router contact in this lane** [V]: the fire line and the expected readbacks are
  specified in [FIRE-RECIPE.md](FIRE-RECIPE.md); the auth/assoc outcome is the bench datum, not
  a host result.
* The width map covers exactly the two stock-observed pairs (20/80 MHz); anything else is
  refused by design. If the bench AP is configured 40/160 MHz the start_ap refuses (logged) —
  that is the fail-closed contract, not a defect.
* The `0x0124` `body[1]` firmware consumer is still undecoded [U] (`../wifi-stock-diff`
  TABLES T2/T7 rank 3); the rung carries the stock-exact value because parity is the point.
  The `0x015D` worker effects (`ctx+1324`, band object +564) are the stock-diff decode [V\*],
  not re-derived here.
* The stock's state-1 transition "only if the channel follow succeeded" is mirrored by the
  driver's **read-only** channel-context check (band/channel bytes of `u32[mctx+0x10]`); the
  valid-byte (`mctx[0x13]`) is logged but not gated, because the historic 2.4 path never gated
  on it and the worker's `body[3]` is not that byte.
* The rung is additive: it does not touch the association per-user family (stock-diff V4),
  the `0x0127` field rules, or the country/steady-state keys — those stay separate rungs.
* The `0x0064` create body length (20 B vs the stock's 24 B) is unchanged; stock-diff T7 #10
  shows the worker consumes the same fields.

---

## 7. Regeneration (host-only)

```bash
L=opensource/docs/incoming/wifi-stock-parity
bash $L/tools/build.sh      # clean build + deploy artifacts + strip gates
bash $L/tools/run-kat.sh    # KAT 116/0 + default identity
bash $L/tools/mk-patch.sh   # patch from /home/shibbityshwab/apmlme/tree
bash $L/tools/repro.sh      # patch applied to a fresh base copy -> .text-identical
bash $L/tools/pin.sh        # ALL PINS PASS
```
