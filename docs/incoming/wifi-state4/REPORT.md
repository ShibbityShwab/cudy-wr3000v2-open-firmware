# REPORT - the post-start key-0x0073 body-{4} ordering fix (`state4_post_start`)

**Lane:** `wifi-state4` (HOST-ONLY build lane, bounded). **Written:** 2026-11-28 (repo
ledger clock). **Base:** the fired two-cycle tree
`/home/shibbityshwab/twocycle/build/tree-twocycle` (artifact `320cba6c...`, 84 params),
**unmodified**. **Delta:** 5 source files + 1 fail-closed parameter; the tracked patch is
[patches/0001-wifi-state4.patch](patches/0001-wifi-state4.patch). **No device contact, no
git, no vendor byte** - the frames are our own clean-room protocol bytes.

Grades: **[V]** re-derived from the pinned artifacts by the earlier lanes (cited);
**[V\*]** bench-observed by an earlier attended lane; **[I]** inference; **[U]** needs the
device.

---

## 0. THE ANSWER (one paragraph)

The vendor's per-VAP RX enable is the key-`0x0073` `vap_state_syn` with body `{4}` - the
**AP-UP state** whose firmware worker (CA `0x84920`) runs the per-VAP start CA `0x971D8`
and the band start CA `0xB1E60` [V: `../wifi-vendor-ap/REPORT.md` sec. 0 R2 / 2.5]. It only
acts when it is the **last state word**: the key-`0x0065` VAP-start worker (CA `0x46394`)
calls the same VAP FSM (CA `0xD4048`) and its AP branch stores `mctx[0x0E] = 1` at
CA `0x46418-0x4641A` [V: `../wifi-band1-start-send-3/REPORT.md`], so our early state-1 sync
is always overwritten and the state-4 branch never runs. This lane adds the one ordering
step that fixes it: `state4_post_start=1` re-posts the **existing 29-byte key-`0x0073`
frame** with **body `{4}`** directly after the `0x0065` VAP start and directly before the
`0x0242` band start / the trailing `ap_vap_start`, behind a fail-closed parameter
(default 0 = every default plan byte-identical, proven over 8,192 knob combinations). The
module is built clean (58 CC, 0 warnings), host-KATed (54/54), pinned (85 params, slim
sha256 `059f07f9...`) and reproduced from the tracked patch (same slim sha). The H1 2.4
fire line + the one new knob, and the readbacks (plan line, `mctx[0x0E]=4`,
`mctx[0x0F]`=mode, RX counters, `g1 id13`/subtype `0x0b`, hostapd `authenticated`), are in
[FIRE-RECIPE.md](FIRE-RECIPE.md).

---

## 1. The decode this implements, and what was already in the tree

| fact | source | marker |
| --- | --- | --- |
| key `0x0069` set_mode_event: body `{mode,band,cfg}` -> `mctx+0x0F/+0x11/+0x12`; mode > 4 runs the large VAP-start path (incl. the RF programme CA `0x40684`); the stock n=7 | `../wifi-vapmac-fire/REPORT.md`, `../wifi-vendor-ap/REPORT.md` sec. 2.5 | [V] |
| key `0x0073` vap_state_syn: body `{state}` -> `mctx+0x0E`; **state 4 = AP-UP -> per-VAP start CA `0x971D8` + band start CA `0xB1E60`**, stock n=4 | `../wifi-vendor-ap/REPORT.md` sec. 2.5 / 3 | [V] |
| the key-`0x0065` VAP-start worker CA `0x46394` calls the VAP FSM CA `0xD4048` and stores `mctx[0x0E] = 1` (AP branch CA `0x46418-0x4641A`) | `../wifi-band1-start-send-3/REPORT.md`; the G12 gate (`hi5622_vap_start_g0_postcheck`) | [V] |
| the `0x0242` band-start pre-start resolver CA `0x4AE7C` requires `mctx[4]==2` and `mctx[0x0E] in {1,2,3}` (the reason the state-4 rung's `0x0242` may be skipped - sec. 6) | `../wifi-band-start-prestart/TABLES.md`, `hi5622_vap_start_g0.h` | [V] |
| the pre-existing early `vap_state_syn` step (state 1, the AP-up branch) is in the plan behind its own parameter | this tree, `hi5622_scan_logic.c` | [V] |
| the earlier ledger fires posted `vap_state_syn=4` but **before** the `0x0065`, so the `0x0065` rewrote the byte to 1 - the state-4 start never ran (the 2026-11-28 14:30/14:45 entries) | `mem-entries.md` (append-tail) | [V\*] |

The earlier `hi5622_vap_fsm.h` decode says "for an AP (type 2), state 1 takes the dedicated
AP-up path (0x84A04); every other state only sends the per-chip message"; the vendorap lane's
decode says the state-4 branch runs the per-VAP start + band start. Both agree on the
load-bearing datum this lane uses: **the worker stores 4 at `mctx+0x0E` only if the frame
arrives after the `0x0065`**, and the state byte is the ordering-sensitive control. The
fire decides what the state-4 branch does on our create type (sec. 6/7).

---

## 2. The source delta (5 files, +state4_post_start)

| file | change |
| --- | --- |
| `hi5622_vap_fsm.h` / `.c` | the lane's section: the state-4 `#define`s, `hi5622_vap_state4_plan()` (the fail-closed gate + decision) and `hi5622_vap_state4_status_line()`. The **frame builder is untouched** (`hi5622_vap_state_syn_build` already emits the exact 29-byte frame for any state 1..7). |
| `hi5622_scan_logic.h` / `.c` | `HI5622_BEACON_STEP_VAP_STATE_SYN4 = 16` (MAX 16 -> 17), the new argument of `hi5622_beacon_plan()`, the plan emission **directly after** the `vap_start_g0` step and **directly before** the `band_start` step, and the step name `"vap_state_syn4"`. |
| `hi5622_scan.c` | the `state4_post_start` module parameter (0444, default 0), the fail-closed parameter gate before any frame, the plan argument, the runtime post (`hi5622_scan_post_vap_state4`) directly after the `0x0065` block and before the `0x0242` block, the bounded `mctx[0x0E]=4` readback, the restart/`G12` flow conditions and the sysfs status line. |

No `Kbuild` change (the builder lives in an existing object). Nothing else in the tree
differs (pin gate: `other source diffs: 0`).

### 2.1 The parameter contract (fail-closed)

```
state4_post_start=0   default: no new step, no device access - every plan byte identical
state4_post_start=1   the rung: re-post key-0x0073 body {4} after the 0x0065, before the
                      0x0242 / ap_vap_start; needs ALL of:
                        beacon_static=1     (the vendor AP-start ladder the 0x0065 lives in)
                        vap_start_g0=1      (the 0x0065 step it must follow)
                        vap_start_fsm_mode!=0  (the flow's mode byte: the 0x0065 body[1] must
                                                carry the wireless mode, not the historic 1;
                                                the vendor's large VAP-start path is mode > 4)
state4_post_start>1   refused (-EINVAL) before any frame
```

The `vap_start_fsm_mode != 0` condition is the "when the mode byte/flow allows" clause:
with the historic byte 1 in the `0x0065` body[1] the firmware FSM argument is reset to the
pre-AP-UP value, so a state-4 sync on top of it would be a guess - the driver refuses it
instead. The accepted H1 line carries `vap_start_fsm_mode=1` (derive HE -> 10).

### 2.2 The runtime sequence (the kernel layer, `hi5622_scan.c`)

```
plan (dmesg, 15 steps with the rung armed):
  vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan
  chan_tx_cali ap_ssid ap_cfg bcn_interval vap_start_g0 vap_state_syn4
  band_start ap_vap_start
...
key-0x0065 vap_start_g0 post -> msleep(300) -> G12: mctx[0x0E] == 1 pass
key-0x0073 vap_state_syn4 post (29 B, body {4})              <-- THE NEW STEP
  -> bounded poll u8[mctx+0x0E] (300 ms, 10 ms stride):
       == 4  -> PASS, the state-4 start is the LAST state word
       != 4  -> REFUSED (-EIO), sequence aborts BEFORE the 0x0242 / ap_vap_start
key-0x0242 band_start post (the driver's G12 latch was captured BEFORE the state-4 sync,
  so the step is still attempted; see sec. 6 for the firmware-side state byte)
trailing ap_vap_start: skipped by the single-post rule when vap_start_g0=1
```

A host-side stop restart (`restart_plain`) never re-posts the VAP start, so it never
re-posts the state-4 sync either (logged). The sysfs page gets
`vap_state4: param=1 (post-start state 4) last_rc=... posted=... refused=...`.

---

## 3. The frame (the KAT's byte evidence)

The lane reuses the existing builder; `state4_post_start=1` only changes `body[0]`:

```
0x0073 body {4} (29 B):
  00 01 00 00 1d 00 01 00 00 00 5a 5a 00 00 00 00
  01 00 00 00 73 00 01 00 04 ff ff ff ff
  ^hdr group0/id1/fa0/fieldB=0, ^total 0x001d, ^msg id 1, ^tag 0x5a5a
  ^token byte 0x01, ^key 0x0073, ^len 1, ^body 4, ^inherited 0xff tail
```

The early state-1 step's frame is byte-unchanged (`... 01 ff ff ff ff`); the KAT checks both
against hard literals, the total field `0x001D`, the node word1 `0x001D6D2B`, field B =
module index, and `-ENOSPC` on a short buffer.

---

## 4. The plan: the new step's position (KAT + inertness proof)

* With the H1 2.4 line's knobs and `state4_post_start=0`: the accepted **14-step** plan,
  byte-for-byte the two-cycle plan (`vap_add vap_set_mac vap_set_mode vap_state_syn
  desc_table dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval vap_start_g0
  band_start ap_vap_start`).
* With `state4_post_start=1`: **15 steps**, `vap_state_syn4` directly after `vap_start_g0`
  and directly before `band_start`; with `band_start=0` directly before `ap_vap_start`; with
  `vap_start=0` it is the last step.
* **Inertness:** the default plan is byte-identical to the unmodified base tree's plan for
  **all 8,192** boolean knob combinations (2^13; the new argument fixed to 0), and
  `state4_post_start=1` adds exactly one step (at the right position) in exactly the flow
  combinations where it is armed, for all 8,192 (KAT exhaustive loop + `plan_base.txt` vs
  `plan_new.txt` `cmp`).
* The existing early `vap_state_syn` step is untouched and still present with both
  parameters set (the KAT asserts both steps appear).

---

## 5. Build, KAT, pins, reproducibility

| gate | result | evidence |
| --- | --- | --- |
| clean OpenWrt 6.18.60 build (`KDIR=.../linux-6.18.60`, the OpenWrt toolchain) | **58 CC [M], 0 warnings, 0 errors** | [evidence/02-clean-build.log](evidence/02-clean-build.log) |
| host KAT (`hi5622_vap_fsm.c` + `hi5622_scan_logic.c`, `-Wall -Wextra -Werror`) | **54/54 checks, 0 failures** | [evidence/kat.txt](evidence/kat.txt) |
| run-kat (KAT + inertness + the kernel wiring greps/line orders) | **ALL GATES PASS (20)** | [evidence/run-kat.txt](evidence/run-kat.txt) |
| parameter delta | **only `+ state4_post_start`** (84 -> 85; none dropped) | [evidence/pins.txt](evidence/pins.txt), [evidence/params-*.txt](evidence/) |
| source delta | exactly the 5 files, 0 others | [evidence/pins.txt](evidence/pins.txt) |
| reproducibility | a fresh copy of the two-cycle base + [the tracked patch](patches/0001-wifi-state4.patch) rebuilds the **same slim sha256** `059f07f9...`, 58 CC, 0/0 | [evidence/09-reproduce.txt](evidence/09-reproduce.txt) |
| pins | **pin: ALL GATES PASS** | [evidence/pins.txt](evidence/pins.txt) |

The artifact (fire this): `/home/shibbityshwab/state4/artifacts/hi5622_wifi.state4.ko`,
**441,948 B, sha256 `059f07f97d61d36c972731c3c4fb7cdc58b2d1eabe9ef501962faf6e260ca158`**,
85 params, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, `.text`
`f24c63daf0f9598d17a44b7bb4d00028ad117047d7b05461a9864181b66b87e9`. The unstripped build
(not for deploy) is `85359967...` / 1,650,924 B.

---

## 6. Limits, risks and the expected interplay with the 0x0242

* **The 0x0242 band start on the state-4 rung.** The plan places the state-4 sync before
  the `0x0242` (per the mission). The driver's band-start gate uses the **G12 latch captured
  before** the state-4 sync, so the `0x0242` is still posted; but the firmware resolver
  CA `0x4AE7C` is decoded to require `mctx[0x0E] in {1,2,3}`, and the live byte is now **4**.
  The `0x0242` worker may therefore log its skip (`band_start post: ... state[4]=0xFF`).
  **That is the expected interplay, not a driver failure**: the vendor's own state-4 branch
  runs the per-VAP start + the band start itself (CA `0x971D8`/`0xB1E60`), which is exactly
  what this rung asks for. The FIRE-RECIPE treats the `band_start` line as a diagnostic and
  gives an optional second rung with `band_start=0` (pure vendor parity: the stock sends no
  `0x0242`) to isolate the state-4 path if the primary line disagrees.
* **The beacon.** The H1 rung's beacon came from the same boot class (role-0 record +
  body6=0 + the `0x0242` arm). If the state-4 rung's `0x0242` is skipped and the beacon is
  absent, that is the expected trade-off the rung measures - not a reason to re-roll (the
  state byte changed the boot, unlike ordinary variance). The FIRE-RECIPE's decision table
  covers it.
* **What the fire decides.** (a) `mctx[0x0E]=4` + the unicast auth arrives + cfg80211
  delivery + hostapd `authenticated` -> **the ordering was the decisive vendor gate; the
  state-4 per-VAP start is the RX enable**; make `state4_post_start=1` the released default
  and retire the role-1/record-role route. (b) `mctx[0x0E]=4` but the auth still drops ->
  the state byte landed but the state-4 branch did not enable RX for this create type; the
  next rung is `band_start=0`, then the create-type/CA `0x84920` branch decode. (c) the
  readback never reaches 4 -> the `0x0073` worker did not consume the post-start frame;
  capture the pack and power-cycle (the driver fails closed before the `0x0242`).
* **Not touched:** the early `vap_state_syn` step, the frame builders, the
  `vap_start_g0`/`band_start`/`bind_cycle` logic and every default. The change is additive
  and parameter-gated; the two-cycle 5G line stays valid on the same artifact with the new
  parameter at its default.
* **No vendor bytes:** only CAs, derived offsets and our own protocol bytes appear in this
  lane's text.

---

## 7. Reproduction

```
TREE=/home/shibbityshwab/state4/build/tree-state4        # copy of the two-cycle base
bash opensource/docs/incoming/wifi-state4/tools/build-state4.sh
bash opensource/docs/incoming/wifi-state4/tools/run-kat.sh
bash opensource/docs/incoming/wifi-state4/tools/pin.sh
# or from scratch: cp -a <two-cycle tree> /some/fresh/copy && patch -p1 < patches/0001-wifi-state4.patch
```

The KAT, plan dumper, host shim and runners are in [tools/](tools/); everything the commands
print is captured under [evidence/](evidence/), with the artifact pins in
[evidence/pins.txt](evidence/pins.txt).
