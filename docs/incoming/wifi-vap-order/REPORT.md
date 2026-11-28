# REPORT - wifi-vap-order: the 0x0064 VAP-create reorder, the G1/G2 bind gate and the field-B fix

**Lane:** `wifi-vap-order`, HOST-ONLY build lane (no device contact, no
write, no fire; the Lead fires). Builds the fix named by the `wifi-5g-gates`
lane ([REPORT](../wifi-5g-gates/REPORT.md) §4, ledger 2026-11-28 13:30):
the 5G beacon-staging skip is the key-0x0065 worker's **G1**
(`u32[mctx+0x4B8] == 0`, CA `0x463D4`, log id `0x51E`, return 100) /
**G2** (`u32[mctx+0x4B0] == 0`, CA `0x46450`, log id `0xFA`) pair, because the
R5 plan posts the key-0x0064 VAP create as **step 1**, before the 5G
bring-up publishes `u32[bandobj+0x1A00]`; the create's conditional bind
(CA `0x44BBC`/`0x44BC2`) then skips and its own memset (CA `0x44A80`) wipes
pre-start writes.

**Deliverables:** [FIRE-RECIPE.md](FIRE-RECIPE.md) (the attended rung with
the exact line + the readbacks), [PROBE-PACK.json](PROBE-PACK.json) (the read
map), [patches/0001-wifi-vap-order.patch](patches/0001-wifi-vap-order.patch)
(the 6-file source delta), `tools/` (the host KAT + plan-equivalence +
pin scripts), `evidence/` (the build log, KAT output, pins, default-plan
equivalence, symbol/param deltas).

The artifact stays local (gitignored by policy):
`/home/shibbityshwab/vaporder/artifacts/hi5622_wifi.vaporder.ko` (pins in
[evidence/pins.txt](evidence/pins.txt); see §5). No vendor byte is reproduced
in this document; addresses are decoded facts from the committed lanes.

---

## 0. THE ANSWER (one paragraph)

Build a drop-in replacement of the current fire module (the `641518c5`
lineage, 82 params) with **one new fail-closed parameter,
`vap_order_fix`** (default 0 = the historic R5 order, byte-identical;
`tools/run-kat.sh` proves the default plan is identical to the unmodified
base tree over all 2048 knob combinations). With `vap_order_fix=1` the
start_ap ladder moves the whole key-0x0064 VAP-create group (the create, its
vendor-ordered identity/mode/state messages, the deferred user_add and the
`ctx+0x190` readback) from **plan step 1** to **after the channel bring-up
(`desc_table -> dfs_mode -> ap_chan`) and immediately before the AP config
frames** - so the create's conditional bind sees the published band object
and stores it into `ctx+0x4B8` and the per-link into `ctx+0x4B0`; the
`vap_start_g0` step then adds a **bounded 300 ms G1/G2 bind gate**
(`u32[mctx+0x4B8] != 0 && u32[mctx+0x4B0] != 0`, 10 ms polls, both words
plus the decision logged, `-EIO` fail-closed on timeout) before the 0x0065
post; and `vapscan_vap_start()` now sets **`gp.field_b = (u8)p->module`**
(the g0-id1 dispatcher resolves the worker ctx from `hdr[3]` via
`0xFE578(0,hdr[3])`, so a start with a non-zero module index no longer
resolves a pristine ctx). Build: 0 warnings / 0 errors; 74/74 host KAT
checks + 17/17 runner gates; 83 params (base 82 + `vap_order_fix`); vermagic
`6.18.60 SMP mod_unload ARMv7 p2v8`.

## 1. The three changes, exactly

The base tree is the current fire module: clean copy of
`/home/shibbityshwab/rxchanfix/build/tree-rxchanfix` (the `641518c5` build,
82 params, the rx_chan_check + doublemac/h2/role knobs). A clean build of the
unmodified copy reproduces the pinned fire artifact's **loadable sections
byte-for-byte** (`.text/.rodata/.data/.text.unlikely/.rodata.str1.4/.modinfo/
__param` sha-identical to `hi5622_wifi.rxchanfix.ko`; only `.symtab` differs,
which is a different-binutils strip - see [evidence/pins.txt](evidence/pins.txt)).
The build is therefore the same environment as the fired module.

### 1.1 Change 1 - the plan order (`hi5622_scan_logic.{c,h}` + `hi5622_scan.c`)

`hi5622_beacon_plan()` gains a `vap_order_fix` argument and a pure
fail-closed parameter check `hi5622_beacon_order_fix_check()`:

* `vap_order_fix=0` (default): `vap_add, vap_set_mac, vap_set_mode,
  vap_state_syn` are emitted as steps 1..4 exactly as before.
* `vap_order_fix=1`: the four-step create group is emitted **after
  `desc_table -> dfs_mode -> ap_chan (+ chan_tx_cali)` and immediately
  before the AP config frames**:

  ```
  desc_table dfs_mode ap_chan chan_tx_cali
  vap_add vap_set_mac vap_set_mode vap_state_syn
  ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
  ```

  (14 steps with the full fire line). The kernel side executes the same
  order: `hi5622_scan_post_vap_create_group()` (a new helper containing the
  old create block verbatim - create + set_mac/admission probe + set_mode +
  state_syn + deferred user_add + the bounded `ctx+0x190` readback) is
  called at the historic step-1 site for `vap_order_fix=0`, and after
  `hi5622_scan_post_ap_chan_step()` / before
  `hi5622_scan_post_ap_seq_frames()` for `vap_order_fix=1`.
* the parameter is **fail-closed**: `vap_order_fix > 1` is refused
  `-EINVAL` before any frame; `1` additionally requires
  `beacon_static=1` and `vap_start_g0=1` (the reorder only has a meaning
  around the 0x0065 step).

**Placement note (a documented refinement of "immediately before
`vap_start_g0`").** The create group runs *immediately after the channel
bring-up and before the AP config frames*, i.e. `vap_add` is after `ap_chan`
(the band publish point) and before `vap_start_g0`, but not after the
`0x0006` interval re-stage that the plan lists directly before
`vap_start_g0`. This is required by the tree's own pre-gates: the G15c
interval gate reads `band+0xDB8` **through `u32[mctx+0x4B8]`**, and the
0x0127 AP-config worker writes the beacon template into the VAP object the
create makes/binds. Placing the create after them would leave G15c reading an
unbound `+0x4B8` and the ladder would fail closed *before* the create ever
ran on any boot where no earlier context create had bound it. With the
chosen placement every consumer runs against the bound context.

### 1.2 Change 2 - the G1/G2 bind gate (`hi5622_vap_start_g0.{c,h}` + `hi5622_scan.c`)

The 0x0065 worker's pre-allocation gates are G1 = `u32[mctx+0x4B8] != 0`
(CA `0x463D4`, log `0x51E`, return 100) and G2 = `u32[mctx+0x4B0] != 0`
(CA `0x46450`, log `0xFA`, silent skip to the tail). Both words are the key-
0x0064 create's conditional-bind stores, so with the reorder they can land a
few milliseconds after the create returns (asynchronous firmware task). The
driver therefore absorbs the race with a bounded, pure-decision gate:

* `hi5622_vap_start_g0_bind_gate(b4b8, b4b0, waited_ms)`:
  `0` = both words live (post the 0x0065), `-EAGAIN` = keep polling,
  `-EIO` = the 300 ms budget is spent with a zero word (fail closed - do NOT
  post: that is exactly the G1/G2 skip).
* `HI5622_VAP_START_G0_BIND_WAIT_MS = 300`, `..._POLL_MS = 10`
  (30 polls x 10 ms; KAT-asserted).
* Kernel loop (only with `vap_order_fix=1`): probe, log
  `vap_start_g0 bind gate: start b4b8=... b4b0=...`, poll the two words,
  refresh the full probe pack when open, log
  `vap_start_g0 bind gate: b4b8=... b4b0=... after N ms -> OPEN/CLOSED ...`,
  then run the existing G1..G16 precheck. The existing `vap_start_g0 pre:`
  dmesg line now prints `b4b8=0x%08x` in addition to `b190`/`perlink`.
  With `vap_order_fix=0` the historic immediate precheck is unchanged.

### 1.3 Change 3 - field B (`hi5622_vapscan_provider.c`)

`vapscan_vap_start()` (the g0-id1 key-0x0065 provider builder) now sets
`gp.field_b = (u8)p->module;`. The dispatcher resolves the worker context
from `hdr[3]` (`0xFE578(0,hdr[3])`, CA `0x43D72-0x43D76`); the default 0 is
only correct while the module index is 0. `p->module` is already validated
`<= VSF_MODULE_MAX` at the top of the function and the builder refuses
`field_b > VSF_MODULE_MAX` (-EINVAL), so the bound is fail-closed on both
sides. With `vap_start_module=0` (the fire line) the 40-byte frame is
byte-identical to the committed R5 KAT; for any non-zero index only `hdr[3]`
changes (KAT-asserted for every index 1..0x12).

## 2. Why this is the right ladder (the dependency chain)

1. The key-0x0064 bind stores `ctx+0x4B8 = band object` and
   `ctx+0x4B0 = u32[bandobj+0x1A00]` only when that publish word is
   non-zero at create time; otherwise it logs `0x2CC`, returns `0x8B2D`
   and stores nothing. Its own memset (CA `0x44A80`, `ctx+0x490` for
   `0x6B0` B) runs first, so no host write before the create survives.
2. The band-1 publish word is produced by the 5G bring-up the plan posts
   (`desc_table -> dfs_mode -> ap_chan`); the R5 plan posts the create
   *before* all of them, which is the bug.
3. The 0x0065 worker's G1/G2 read the two bind words; with a zero word the
   AP branch returns 100 before the allocations and the staging tail
   (CA `0x46714`, the only writer of `entry1+0x48`) never runs.
4. Everything after the create in the ladder consumes the bound context:
   the 0x0127 AP config (beacon template), G15c (interval mirror through
   `+0x4B8`), the 0x0065 prechecks and the 0x0242 band start. The reorder
   is therefore self-consistent: channel bring-up -> create/bind -> AP
   config -> 0x0065 -> 0x0242.

## 3. Host test evidence (all device-free)

| evidence | result |
| --- | --- |
| full clean build (`evidence/02-full-build.log`) | exit 0, **0 warnings, 0 errors** |
| `tools/run-kat.sh` | **17/17 gates PASS** |
| host KAT (`evidence/kat.txt`) | **74 checks, 0 failures** |
| default inertness: base tree vs new tree, `vap_order_fix=0`, 2048 knob combinations | **identical plan output** |
| 40-byte key-0x0065 R5 KAT (both builders) | **byte-identical** (`000100002800010000005a5a...ffffffff`) |
| field B, module index 1..0x12 | `hdr[3] == index`, **only byte 3 changes**; >0x12 refused |
| bind gate | open/retry/refuse decisions + the exact 30 x 10 ms = 300 ms bound |
| base reproduction | clean copy build's `.text` et al. sha-identical to the pinned `641518c5` fire artifact |
| end-to-end patch reproduction | a FRESH clean copy of the base tree + `patches/0001-wifi-vap-order.patch` (`patch -p1`) rebuilds to the **same artifact sha256** (`1ec0f32e...`, 0 warnings/0 errors) |

Reproduce: `bash tools/run-kat.sh` (expects the tree at
`/home/shibbityshwab/vaporder/build/tree-vaporder`; the base comparison tree
at `/home/shibbityshwab/rxchanfix/build/tree-rxchanfix`), then
`bash tools/pin.sh`.

## 4. What the fire must show

One fresh boot, the unchanged PD4/PD13R firmware, the accepted R5 5G line
plus **`vap_order_fix=1`**. PASS = `entry1+0x48` (host phys `0x401D65E0`)
non-zero **and the ch40 5200 MHz beacon on air**, with both bind words
non-zero (`0x407D1C10` / `0x407D1C08`), the publish word non-zero
(`0x40817F70`), the per-link dword `+0x6C4` = `0x00010010` (`0x4082E0DC`),
and no `0x51E`/`0xFA` in the UART capture. Full read map and verdict table:
[FIRE-RECIPE.md](FIRE-RECIPE.md) / [PROBE-PACK.json](PROBE-PACK.json).

Expected new dmesg lines:

```
cfg80211: start_ap beacon_static=1 plan (14 steps): desc_table dfs_mode ap_chan chan_tx_cali vap_add vap_set_mac vap_set_mode vap_state_syn ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
cfg80211: start_ap beacon_static: vap_order_fix=1 - key-0x0064 VAP create group posted AFTER desc_table/dfs_mode/ap_chan and BEFORE the AP config frames ...
cfg80211: vap_start_g0 bind gate: start b4b8=0x... b4b0=0x... - waiting up to 300 ms for BOTH bind words ...
cfg80211: vap_start_g0 bind gate: b4b8=0x... b4b0=0x... after N ms -> OPEN - both bind words are live ...
cfg80211: vap_start_g0 pre: ... b190=0x... b4b8=0x... ... perlink=0x... pub=0x...
cfg80211: vap_start_g0 post: mctx[0x0e]=1 ... (G12 pass ...)
```

## 5. The pins

| item | value |
| --- | --- |
| artifact (fire this) | `/home/shibbityshwab/vaporder/artifacts/hi5622_wifi.vaporder.ko` |
| sha256 | `1ec0f32e53483d3dda853ed339b5121b96692326ef68ac73250c315caf2ef4ae` |
| size | 430,532 B |
| params | 83 (base 82 + `vap_order_fix`; nothing dropped) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` |
| depends | `cfg80211` |
| unstripped twin | `hi5622_wifi.vaporder.unstripped.ko` sha256 `2e872097cd0d704374408545e55f43864d9d6a47b7eba9fd2a28d2332737d522`, 1,628,240 B |
| `.text` sha256 | `70b02429a237e64b9197d14606fbcc8a87fd7a5330f213f0cbbcd63e68049312` |
| `.rodata` sha256 | `71be2a15f5e4b47a24f084d1e6c73a9f5996521abe85bb7feac9ccf082b76497` |
| strip recipe | `arm-...-strip --strip-unneeded -R .comment -R .note.gnu.build-id -R .note.GNU-stack` |
| source delta | `patches/0001-wifi-vap-order.patch` sha256 `b2e7a30d29cb568a2cf0242cc3c71c872e1f53d6068d0901eb68140bd4799e1f` |
| tree | `/home/shibbityshwab/vaporder/build/tree-vaporder` (clean copy of the `tree-rxchanfix` base) |

The stripped artifact is reproducible: two independent full clean builds of
the same sources produced the same stripped sha256 (comment edits change only
the debug sections, which `--strip-unneeded` removes), and a fresh base-tree
copy with only `patches/0001-wifi-vap-order.patch` applied rebuilds to the
identical artifact (`evidence/03-patch-rebuild.log`, `evidence/patch-apply.txt`).

## 6. Limits / honest unknowns

* **G1 vs G2 is still the ghidra5g lane's ranked inference, not a live read.**
  This lane implements the fix for that diagnosis and adds the observable
  that was missing (the two bind words + the bind-gate decision are now in
  dmesg and in the readback map). If the fire shows both words live yet
  `entry1+0x48` stays 0, G1/G2 was not the skip and the next culprit is the
  worker's later gates (G3 `+0x6C6`, G4/G5 allocations) - see the verdict
  table.
* **The reorder depends on the accepted ladder's C2 context create**
  (`h2d_ctx_create`, run before hostapd): keep it. It is part of the accepted
  R5 line; the create group itself is what binds after the band publish.
* **If the bind gate logs CLOSED at 300 ms** the create's conditional bind
  did not land (the publish word was still zero when it ran). That is a
  clean, fail-closed negative (no 0x0065, no partial staging): capture both
  words and the publish word (`0x40817F70`) - it means the `ap_chan` step did
  not publish the band object on that boot, and the next step is a
  pre-create wait for the publish word, not a further reorder.
* **field B** is a latent general-case fix; on the fire line
  (`vap_start_module=0`, `vap_add_index=0`) it changes no wire byte. It is
  not behind `vap_order_fix` because it is a correctness fix for any VAP
  index; at index 0 the frames are identical.
* No device was contacted, nothing was written, no firmware was changed. The
  kernel side is compiled but not loaded on the box by this lane.
