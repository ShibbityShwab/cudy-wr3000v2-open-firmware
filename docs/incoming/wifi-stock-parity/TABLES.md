# TABLES — stock-parity rung: pins, bodies, vectors, readbacks, contract

All facts are host-derived from the artifacts pinned in T1 (clean-room driver sources + this
lane's build). No vendor binary bytes are reproduced: message ids, config keys, lengths and
derived field values only. Grades: **[V]** re-derived in this lane; **[V\*]** a prior committed
decode/measurement; **[U]** needs a device read.

---

## T1. Pins (read in place; the lane never modifies the base)

| item | pin |
| --- | --- |
| base tree (the 88-param AP-MLME lineage) | `/home/shibbityshwab/apmlme/tree`; its accepted module `…/apmlme/artifacts/hi5622_wifi.apmlme.ko` **332,540 B sha256 `7bd9efa247c3e1078aca12a461ca18a5ecbc9b760c74dbc530b9d348a521aacb`, 88 params**; **fully stripped (no `.symtab`) - failed to load** [V] |
| base lineage proof | a clean build of a text-only copy of the base tree has `.text` sha256 **`87055ecf079d69a32379db1100ab69527345ea3fbe3a08d494a4e9b4cd79c676`**, identical to the accepted artifact's `.text` (the sibling apmlme pin) [V] |
| lane tree | `/home/shibbityshwab/stockparity/tree` = base + [`patches/0001-wifi-stock-parity.patch`](patches/0001-wifi-stock-parity.patch) (14 files, 1,490 lines, sha256 `428ddc30d40110733fdf22bae0a772a79f3c00659cc97391d34475a4097145cb`, text only) [V] |
| kernel/toolchain | OpenWrt lab `linux-6.18.60`, `arm-openwrt-linux-muslgnueabi-` (gcc 14.4.0, musl) - the same build line as the accepted apmlme artifact [V] |
| built module (kbuild output, unstripped) | **1,761,408 B sha256 `52268834f3441cffb5285abc5cbafe90d26dd1d4aba618c6d97f498d0cccf8eb`**, 89 params, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, `depends=cfg80211` [V] |
| deploy artifact A (unstripped, verbatim) | `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.ko` — same sha256 as above; **3,451 symbols, 34,414 relocations** [V] |
| deploy artifact B (`--strip-debug` only) | `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko` — **498,464 B sha256 `7e0b12094337b2845b8f6dde650153ff8a06afd95fe0dd007f06d21cb32bd3a7`**; **3,392 symbols, 8,436 relocations**, no `.debug_*` [V] |
| `.text` | sha256 `0b897abba51acb3c649ade2b4c01462e6105b1ca9516b377d4925771ba36143a` (the patch-reproduction `.text` is identical) [V] |
| gates | clean build **61 `CC [M]`, 0 warnings, 0 errors**; KAT **116/0**; pin **30/30**; `.text`-identical patch reproduction [V] |
| stock reference | [`../wifi-stock-diff/`](../wifi-stock-diff/) TABLES T2/T3/T7 + FIRE-RECIPE V1-V3 (the 1,129-record capture's exact bodies) [V] |

---

## T2. The implemented stock bodies (2.4 GHz 20 MHz AP · 5 GHz 80 MHz AP)

g0-id1 config-event carrier: `12-B HCC header | 8-B token | key u16 @20 | len u16 @22 | body @24 | 4 × FF`.
`module` = hdr[3] (the VAP/module index, `vap_add_index`; 0 on the fire line).

| message | body (2.4/20) | body (5G/80) | wire | implemented at | grade |
| --- | --- | --- | ---: | --- | --- |
| `0x0069` set_mode_event | `{0A, 00, 02, 00}` (mode 10 HE, band 0, **bw 2**) | `{0A, 01, 07, 00}` | 32 B (`total=0x20`) | `hi5622_vap_fsm.c` builder, `plan->bw`; plan from `hi5622_stock_parity_plan()` | [V] stock-observed pair [V\*] |
| `0x0065` vap_start_g0 | `{00, 0A, 00, 02, 00,00,00,00, 00,00,00,00}` (arg 0; the stock shows arg 0 and 1) | `{00, 0A, 01, 07, …}` | 40 B (`total=0x28`) | `hi5622_vap_start_g0.c` builder, `plan->bw` | [V] |
| `0x0124` channel (early) | `{00, 01, 06, 00}` (band 0, **enum 1**, ch6, 0) | `{01, 07, 24, 00}` | 32 B | `hi5622_ap_frames.c:haf_build_body_chan()`, `p->chan_bw` | [V] |
| `0x0124` channel (late AP-UP re-post) | `{00, 01, 06, 00}` (same body) | `{01, 07, 24, 00}` | 32 B | `hi5622_scan_post_stock_parity_apup()` (new) | [V] |
| `0x015D` 40 M-intol sync | `{01, 00, 00, 00}` | `{07, 00, 00, 00}` | 32 B (`total=0x20`) | `hi5622_stock_parity_40m_build()` (new) | [V] stock body [V\*] |
| `0x0073` early state | `{03}` | `{03}` | 29 B (`total=0x1D`) | the existing `vap_state_syn` builder, state forced to 3 on the rung | [V] |
| `0x0073` late AP-UP state | `{01}` | `{01}` | 29 B | the same builder, posted by the new late poster | [V] |

The stock's `mctx[0x12]` writer order (and ours on the rung): `0x0069` writes **2/7**; the early
`0x0124` writes the channel enum (**1/7**) in between; the late `0x0124` re-post writes it
again; the `0x0065` is the **last writer** and re-writes **2/7**. Final per-VAP context =
**2** (20 MHz) / **7** (80 MHz), as in the stock.

---

## T3. KAT byte vectors (host, `tools/stockparity_kat.c`; all asserted literally)

| frame | vector (2.4/20) | vector (5G/80) | default (`stock_parity=0`) |
| --- | --- | --- | --- |
| `0x0069` body | `0A 00 02 00` | `0A 01 07 00` | `0A 00 00 00` (byte-identical) |
| `0x0065` body | `00 0A 00 02 00 00 00 00 00 00 00 00` | `00 0A 01 07 00 00 00 00 00 00 00 00` | body[3] = 0 |
| `0x0124` body | `00 01 06 00` | `01 07 24 00` (ch36) | `00 00 06 00` (body[1] = vap_id 0) |
| `0x015D` body | `01 00 00 00` | `07 00 00 00` | — (frame absent) |
| `0x0073` bodies | `{03}` early, `{01}` late | same | — (rung absent; the historic `vap_state_syn` value applies) |
| plan order | default 14 steps / stock parity 17 steps (README §3, REPORT §3) | — | exact historic sequence asserted index-by-index |

Other asserted invariants: wire totals/`total` fields (`0x20`/`0x28`), key offsets (20), body
lengths (4/12), the inherited 4 × `FF` tail, refusal codes (`-EINVAL`, `-ENOSPC`,
`-EOPNOTSUPP`, `-ENOENT`, `-EFAULT`, `-ENODEV`, `-EIO` at the right steps), and the width map
refusing every non-stock width.

---

## T4. Readbacks and PASS criteria (the fire evidence)

| # | expected dmesg line (abridged) | what it proves |
| ---: | --- | --- |
| 1 | `start_ap stock parity ON: width=1 ("20 MHz HT") -> key-0x0069 body[2] / key-0x0065 body[3] = 2 (mctx[0x12]), key-0x0124 body[1] / key-0x015D body[0] = 1; FSM 3 (early) -> 1 (AP-UP, …) immediately before the key-0x0065` | the rung is armed with the right mapped bytes before any frame |
| 2 | `vap_set_mode: posted … body {10,0,2,0} … body[2]=2 is the stock bandwidth byte (mctx[0x12])` | the `0x0069` body is the stock's |
| 3 | `vap_set_mode post: mctx[0x0e]=… mctx[0x0f]=10 mctx[0x11]=0 mctx[0x12]=2 (mode landed …)` | **`mctx[0x0f]=10`, `mctx[0x12]=2` after the mode step** |
| 4 | `vap_state_syn: posted … body {3} … (stock parity: the stock's early {3} …)` + `vap_state_syn post: mctx[0x0e]=3 …` | **FSM 3** early |
| 5 | `start_ap beacon_static plan (17 steps): … ap_chan_repost 40m_sync vap_state_syn_up vap_start_g0 …` | the stock's order |
| 6 | `ap_chan_repost: posted … body {0,1,6,0} …` then `ap_chan_repost post: mctx[0x10..0x13]=0x… (channel=6 band=0 bw=1 …) - the channel context holds this band/channel` | the state-1 channel follow succeeded (the stock's precondition for the state sync) |
| 7 | `40m_sync: posted … body {1,0,0,0} …` | the `0x015D` 40 M-intol sync |
| 8 | `vap_state_syn_up: posted … body {1} …` + `vap_state_syn_up post: mctx[0x0e]=1 … state 1 landed at mctx[0x0E] (the AP-UP branch ran)` | **FSM 3 → 1** and the AP-UP branch (`0x4F214`/`0x4E4DC`, CA `0xB1E60`) ran before the start |
| 9 | `'vap_start_g0' posted (40 B, … body {00,0A,00,02,…})` | the `0x0065` carries the stock's mode/band/bw |
| 10 | `vap_start_g0 post: mctx[0x0e]=1 mctx[0x0f]=10 mctx[0x11]=0 mctx[0x12]=2 … (G12 pass …)` | **`mctx[0x12]=2` after the VAP start** (the stock's final per-VAP context) |
| 11 | the accepted `ap-mlme wire:`/hostapd lines: `authenticated` / `associated` / 4-way / DHCP | the bench datum: the unicast auth that used to drop |

Any fail-closed abort line (`stock parity REFUSED (-EIO/-ENODEV): …` / `stock_parity=… is not a
valid stock-parity parameter set`) means **no `0x0065` was posted**; capture the pack and
power-cycle instead of re-running.

---

## T5. The parameter contract (`stock_parity`)

| value | effect |
| ---: | --- |
| **0 (default)** | rung off: every historic byte/step unchanged; the pure plan returns disabled without consulting the width; every other parameter's historic semantics are untouched |
| **1** | rung on: only with `beacon_static=1`, `vap_start_g0=1`, `set_mode_event!=0`, `vap_start_fsm_mode!=0`, `state4_post_start=0`, `vap_order_fix=0`, `vap_two_cycle=0`, `vap_state_syn ∈ {0,1,3}` and a **stock-observed width (20/80 MHz)**; otherwise the start_ap is refused **before any frame** |
| **>1** | refused `-EINVAL` (fail closed) |

The rung supersedes (and logs) the accepted line's early `vap_state_syn=1`, forcing the stock's
`{3}`; it never silently reinterprets a state outside the stock's observed AP states.

---

## T6. The strip facts (why the accepted artifact was dead on arrival)

| form | size | `.symtab`/`.strtab` | relocations | loadable |
| --- | ---: | --- | ---: | --- |
| accepted apmlme artifact (`7bd9efa2…`, a **plain strip**) | 332,540 B | **0** (the `.rel.*` sections remain but the symbols they reference are gone) | present but unresolvable | **no** - the loader cannot resolve relocations |
| apmlme unstripped sibling (`d771e3a2…`) | 1,740,748 B | present | present | yes |
| **this lane, deploy form A (unstripped)** | 1,761,408 B | present | 34,414 | **yes** |
| **this lane, deploy form B (`--strip-debug`)** | 498,464 B | present | 8,436 | **yes** |
| this lane, plain-strip negative control | 343,524 B | **0** | present but unresolvable | **no** (never produced/deployed) |

The build script only ever runs `strip --strip-debug`; `evidence/strip.txt` records the section
tables and the negative control, and `tools/pin.sh` fails the gate if `.symtab` or the
relocations are missing from a deploy artifact.

---

## T7. Default identity (the "byte-identical" contract, method)

The default path is proved three ways: (1) the pure plan/builder KAT asserts the historic
bytes/step sequence and the absence of every new step with `stock_parity=0`; (2) the new frames
are constructed only inside branches gated on `spp.enabled` (the late poster returns before any
build/read when disabled); (3) the kernel source's `hi5622_stock_parity` is an uninitialised
`unsigned int` (C default 0) with its `module_param_named`, checked by `tools/run-kat.sh`.
Nothing in the lane changes a builder's default byte: `0x0069`/`0x0065` write 0 and `0x0124`
keeps `body[1] = vap_id` when the rung is off.
