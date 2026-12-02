# V-A5 — adversarial verification of the TrackA-5 `stock_setmac_once` driver change (task-11)

**Verifier:** v-a5 (independent; subagent of the Lead). **Date:** 2026-12-02.
**Task:** task-17 — independent verification of task-11 (agent a5-impl): the fail-closed module parameter
`stock_setmac_once` in `/home/shibbityshwab/stockparity/tree` (93 params).
**Mode:** HOST-ONLY. No router contact of any kind (no rsh/rscp/ping/UART/TFTP/fire), no git, no device
read or write. Writes: only this file and `next/verification/verdicts-A5.json`.
**Independence:** every verdict below is re-derived by commands I ran myself against the pinned trees and
tracked files; the implementer's report was read as a claim list, **not** trusted. I did not reuse the
implementer's evidence logs or scripts. My raw run logs are scratch under `/tmp/va5/` (not evidence; every
check carries its regeneration command). Grades: **[V]** re-derived here from a named artifact;
**[V\*]** committed datum cited, not re-derived; **[U]** not re-derivable from local artifacts.

## Pins re-verified in place

| artifact | pin (my independent re-derivation) |
| --- | --- |
| edited driver tree | `/home/shibbityshwab/stockparity/tree` |
| pre-edit baseline (patch base) | `/home/shibbityshwab/stockparity/tree.leadbase` |
| built module (both clean builds) | sha256 `65137ebd1d7acc7f84bce844f17de967b6fd918efcd8f7c25b7b77e13d050c5a`, 1,850,040 B, 93 params, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| strip-debug deploy artifact | sha256 `138553e8064961a261bb6ac0ff0326853844dd900510ca85bdd3dca87752bc65`, 527,488 B, 93 params, .symtab/.strtab present, no .debug_* sections |
| baseline rebuild in `tree.leadbase` | `b5e785cafaf8d490ad1fd60dd60da43c254a62baffa02af85b2236b423ee5dff`, 1,835,236 B, 92 params, .text sha256 `0f8ab03411f4f679828d62aca1a1f592d1e8811252a493868eb008435731acfc` (200,892 B) = the claimed pre-edit .text |
| edited module .text | sha256 `9345b5a40340c0de30006a4ef21275e3ed0a4af024260a75792b0a81e5bf17ae` (201,824 B) |
| tracked text-only patch | `next/trackA/patches/0001-stock-setmac-once.patch`: sha256 `78c85ecc0f7569410b849e94b1dcb14746a9adf2035f77eb604540f50ee333c4`, 35,233 B, 709 lines, 6 files, 0 binary hunks |
| new host KAT source | `next/trackA/tools/stockparity_kat_stock_setmac_once.c`: sha256 `01364a4c3c48c269fc9d605779c05e11fe774e2aa42b929d9aaad95e0e127826`, 17,639 B, 444 lines |
| tracked fire wrappers | `.../wifi-emission-control/tools/assoc-final-fire-lineA.sh` sha256 `b6e412cdecae0fbc376b1e0a773e5355601cbb7a03903c7c36ae2a66163a55f2`; `.../tools/lineA-box.sh` sha256 `82b639cc6811ad416ab0b58ac6ca60ef0034a6fab159234ffd4124e594ff4bb8` — both `cmp`-identical to the live `build/` copies |
| accepted-line KAT / new KAT | 116/116 PASS / 75/75 PASS, both compiled with `-Wall -Wextra -Werror`, 0 warnings |

**Baseline-pin limit [U]:** the implementer's claimed *full-file* pre-edit pin `d6fca473...` (1,834,676 B) is
**not re-derivable locally** — that artifact was overwritten and no file of that size exists under
`/home/shibbityshwab/stockparity` (checked). The meaningful *content* pin reproduces: the `tree.leadbase`
rebuild has the claimed pre-edit `.text` hash `0f8ab034...` and 92 params, and the full-file delta vs the
rebuilt artifact is exactly the DWARF `.debug_str` comp_dir path (build directory), as the implementer's
A5-14 states. This does not affect checks 1-6; it only means the historic 92-param artifact can no longer be
hashed in place.

## Verdict summary

| # | check | verdict | headline evidence |
| --- | --- | --- | --- |
| 1 | DEFAULT-OFF BYTE-IDENTITY | **PASS** | text diff is exactly 6 files and every added statement is gated on the param; no new `hi5622_fw_ram_write()` / `hi5622_frame_post()` call sites (12/29 in both trees; 17/54 tree-wide); accepted-line KAT 116/116 |
| 2 | BUILD DETERMINISM | **PASS** | two consecutive clean builds both: CC=63 warnings=0 errors=0, module `65137ebd...` 1,850,040 B 93 params, strip `138553e8...` 527,488 B, ALL GATES PASS |
| 3 | KAT | **PASS** (wording note) | 116/116 accepted-line KAT + 75/75 new KAT; KAT source tracked; `-Werror` clean. There is no `--selftest` CLI mode in this KAT (main(void)); its self-test runs on every invocation — with `--selftest` as argv it still runs 75/75 and exits 0 |
| 4 | PATCH REPRODUCTION | **PASS** | `patch -p1` on a fresh `cp -a tree.leadbase` applies all 6 files; resulting source tree SOURCES_IDENTICAL to the built tree (diff empty); patch regenerated from the two trees is **byte-identical** to the tracked patch |
| 5 | THE SIX v-A2 FIXES | **PASS** (a,b,c,d,e,f) | source + KAT evidence in the matrix below; no `set_mode_pad_c3`/`stock_2g_country` anywhere; no 0x0073 change |
| 6 | FIRE RECIPE + TRACKED COPIES | **PASS** (one report-text correction) | tracked wrapper/rung byte-identical to `build/` copies with full STOCK_SETMAC_ONCE plumbing + 2026-12-02 era-correction comment; recipe prerequisites and PASS/FAIL observables verified present; the report's §7/§8.7 claim that the tracked copies are pre-change is stale |

---

## Check 1 — DEFAULT-OFF BYTE-IDENTITY: **PASS**

**Text diff (only sources; build products excluded) [V]:** `diff -rq` between `tree.leadbase` and `tree`
(excluding `*.o *.ko *.mod* .tmp_versions modules.order Module.symvers .*.cmd`) is exactly 6 files:
`hi5622_scan.c` (modified), `Kbuild` (modified), `vapstart_frames.c/.h` (modified) and the two new
`hi5622_stock_setmac_once.c/.h`. No other source differs.

**Every new code path is inert at the default 0 [V]:**
* `hi5622_stock_setmac_once_plan(0, ...)` returns 0 with `out->enabled=false` before examining any other
  argument, for every flow (source `hi5622_stock_setmac_once.c:33-39`; KAT cases "gate: default 0
  accepted for any flow" / "default 0 never turns another knob into a refusal").
* All other executable additions in `hi5622_scan.c` are inside `if (hi5622_stock_setmac_once ==
  HI5622_SSO_PARM_MAX)` (PRE_POST probe at :2898, one-post counter at :2943, fresh-create refusal at
  :4446) or `if (sso.enabled)` (ENTRY probe at :5219, only reachable when the plan armed). The only
  unconditional additions are the pure plan call (:5199), a pure accessor (`hi5622_vap_add_body6_param()`,
  returns a module-parameter value; no device access) and a sysfs text line (:6750). None touches the
  device or the wire.
* The new pure module has **no** device access and **no** frame builder: grep for
  `hi5622_fw_ram_write|hi5622_frame_post|writel|readl|ioremap` over
  `hi5622_stock_setmac_once.c/.h` = NONE.
* No frame-post or firmware-RAM-write call exists between `hi5622_scan_op_start_ap()` entry
  (`hi5622_scan.c:4765`) and the ENTRY gate (:5199): `awk` over the span reports none. The only
  functions called before the gate are state-only/pure (`hi5622_ap_mlme_ap_down()` sets FSM state and
  logs "no wire frame"; `hi5622_scan_fill_ap_start()` is a pure fill; the stability gate is a pure
  switch), so "before any frame" holds.

**Call-site census vs the pre-edit baseline [V]:** `hi5622_scan.c` has **12** `hi5622_fw_ram_write(` and
**29** `hi5622_frame_post(` occurrences in *both* `tree.leadbase` and `tree` (whole tree over all `*.c`:
17 and 54 in both). The new module has zero of each. The one set_mac post remains the accepted line's
existing `hi5622_frame_post(ctx, wire, len, "vap_set_mac", &out0)` at `hi5622_scan.c:2921`; the new
one-post counter/log is after it and changes no byte.

**Accepted-line KAT re-run [V]:** `bash /home/shibbityshwab/stockparity/tools/run-kat.sh` →
`stockparity host KAT: 116 passed, 0 failed, 116 total` (unchanged).

**Binary caveat (not a wire/device delta) [V]:** default-off identity is *behavioural*, not binary:
the baseline rebuild's `.text` is `0f8ab034...` (200,892 B) and the edited module's is `9345b5a4...`
(201,824 B) — the expected delta for the added gated interlock/probe code. The module file therefore
cannot be the historic 92-param artifact; what is proven is that with the param at 0 no posted byte, no
device access and no step changes.

## Check 2 — BUILD DETERMINISM: **PASS**

I ran the lane's own clean-build script twice (it deletes `*.o/*.ko/*.mod*`, `.tmp_versions`,
`modules.order`, `Module.symvers` and the two stale cmd files first, then rebuilds *only* the lane tree):

~~~
bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/va5/build1
bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/va5/build2
~~~

Both runs (exit 0, logs `/tmp/va5/build{1,2}/02-clean-build.log`) printed identically [V]:

~~~
CC=63 warnings=0 errors=0
artifact: .../artifacts/hi5622_wifi.stockparity.ko
  size=1850040 sha256=65137ebd1d7acc7f84bce844f17de967b6fd918efcd8f7c25b7b77e13d050c5a
  symtab_symbols=3652 params=93
artifact: .../artifacts/hi5622_wifi.stockparity.strip-debug.ko
  size=527488 sha256=138553e8064961a261bb6ac0ff0326853844dd900510ca85bdd3dca87752bc65
  symtab_symbols=3591 params=93
ko=/home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
sha256=65137ebd... size=1850040 params=93 vermagic=6.18.60 SMP mod_unload ARMv7 p2v8
ALL GATES PASS
~~~

Independent post-build hashes match the task pins [V]: `tree/hi5622_wifi.ko` = unstripped artifact =
`65137ebd...` / 1,850,040 B / 93 params; `hi5622_wifi.stockparity.strip-debug.ko` = `138553e8...` /
527,488 B / 93 params; the strip-debug artifact keeps `.symtab`/`.strtab` and has no `.debug_*`
sections; `modinfo` lists `parm: stock_setmac_once:uint`. The build gate itself enforces the new counts
(`tools/build.sh` `EXPECT_CC=63`, `EXPECT_PARAMS=93`), so the pin cannot silently drift.

Note [V]: determinism is per build path. The full-file sha is stable when rebuilding at the script's
default `TREE=/home/shibbityshwab/stockparity/tree`; a build at another directory changes the DWARF
`.debug_str` comp_dir and therefore the full-file hash (the same reason the *baseline* rebuild full hash
differs from the claimed pre-edit full hash while its `.text` matches).

## Check 3 — KAT: **PASS** (wording note on "--selftest")

`bash /home/shibbityshwab/stockparity/tools/run-kat.sh` [V]:

~~~
KAT compile: PASS (0 warnings)
stockparity host KAT: 116 passed, 0 failed, 116 total      <-- accepted-line KAT, unchanged
KAT: PASS
default identity: PASS (stock_parity is uninitialised -> 0; the rung is off by default)
TrackA-5 KAT compile: PASS (0 warnings)                    <-- -Wall -Wextra -Werror
stock_setmac_once host KAT: 75 passed, 0 failed, 75 total
TrackA-5 KAT: PASS (the pinned 74 core checks + the count assertion)
~~~

* The new KAT source is tracked exactly where required:
  `next/trackA/tools/stockparity_kat_stock_setmac_once.c` (17,639 B, 444 lines, sha above); run-kat.sh
  compiles that tracked file against `tree/hi5622_stock_setmac_once.c` + `tree/hi5622_vap_set_mac.c`
  with `-std=c99 -Wall -Wextra -Werror -O2` and runs it from the tree CWD (needed for its source-level
  identity checks). 0 warnings, no diagnostics.
* I reviewed the KAT body: it pins the expected check count (`pass_n + fail_n == 74` then + 1 count
  assertion = 75), and covers default identity (including hostile flows), the full interlock matrix,
  extractor shifts, the probe matrix (zeroed mctx → `-ENODEV` at BOTH stages, zero VAP object at
  PRE_POST → `-ENODEV`, dirty create/role byte → `-EIO`), the verdict/status strings, the unchanged
  36-B g0-id1 key-0x0000 frame bytes, and the source-level no-write/no-new-post counts.
* Wording note: this KAT has **no** `--selftest` option — `main(void)` runs the self-test on every
  invocation and ignores argv. Running the built binary from the tree CWD both with no arguments and with
  a literal `--selftest` argument gives `75 passed, 0 failed, 75 total` and exit 0 [V]. So the
  "-Werror clean / self-test clean" requirement is satisfied; a literal `--selftest` flag is not
  implemented (unnecessary, not a defect).

## Check 4 — PATCH REPRODUCTION: **PASS**

* Patch pins [V]: sha256 `78c85ecc0f7569410b849e94b1dcb14746a9adf2035f77eb604540f50ee333c4`, 35,233 B,
  709 lines, exactly 6 `---` file headers (`hi5622_scan.c`, `/dev/null` → new
  `hi5622_stock_setmac_once.c`, `/dev/null` → new `hi5622_stock_setmac_once.h`, `Kbuild`,
  `vapstart_frames.c`, `vapstart_frames.h`), 0 binary hunks.
* Fresh-dir apply [V]:
  `rm -rf /tmp/va5/patchcheck; cp -a tree.leadbase /tmp/va5/patchcheck; cd /tmp/va5/patchcheck; patch -p1 < .../0001-stock-setmac-once.patch`
  → `patching file` for all 6, exit 0, no `.rej`/`.orig` files. Source comparison against the built
  tree excluding build products: `diff -rq ... /tmp/va5/patchcheck tree` → **empty output, rc 0 =
  SOURCES_IDENTICAL**.
* The patch is the tracked representation of the change [V]: regenerating it from the two trees with the
  documented recipe (`diff -Nur` with the build-product excludes; drop the 6 `diff` command lines;
  normalise headers to `a/`/`b/` and `/dev/null` for the two new files) produces a file **byte-identical**
  to the tracked patch (same sha256, same 35,233 B, same 709 lines). The only step that is easy to get
  wrong is the `/dev/null` substitution for the two added files (GNU `diff -N` prints the missing-file
  path); the documented normaliser covers it.

## Check 5 — THE SIX v-A2 FIXES: **PASS** (all six)

| fix | verdict | independent source evidence |
| --- | --- | --- |
| (a) interlock+probe only; fire line moves SET_MAC_TWICE 1→0; param adds no posted frame | **PASS** | The plan only accepts the one-frame stock composition (`set_mac_twice=0, vap_add_body6=0, vap_set_mac=1, beacon_static=1, vap_two_cycle=0, role_temp_write=0`) and refuses everything else (`hi5622_stock_setmac_once.c:24-64`). No frame builder, no new post, no new device write (12/29 call sites in both trees; new module has 0/0). The ONE post is the existing accepted-line call at `hi5622_scan.c:2921`; the fire recipe passes `SET_MAC_TWICE=0` while the wrapper default stays 1 (`build/assoc-final-fire-lineA.sh` defaults + §6.2 env line). |
| (b) parameter/flow gate hoisted to start_ap entry, before any frame; guarantee worded "before the key-0x0000 set_mac frame and before any AP frame" | **PASS** | The plan gate runs at `hi5622_scan.c:5199` inside `hi5622_scan_op_start_ap()`, before the `if (hi5622_beacon_static)` ladder and **before any frame** (no `hi5622_frame_post`/`hi5622_fw_ram_write` between the function entry :4765 and the gate; the pre-gate calls are state-only/pure). The ENTRY probe follows at :5219 and refuses with "nothing sent (BEFORE ANY FRAME)". The exact guarantee wording is present at `hi5622_scan.c:505` and `hi5622_stock_setmac_once.h:83`/`:181` ("before the key-0x0000 set_mac frame and before any AP frame"); the PRE_POST probe sits immediately before the ONE post (:2887-:2921), i.e. after the key-0x0064 create that makes the byte readable — the wording is the physically correct one (V-A2 fix 3). |
| (c) zeroed/unresolved probe is INVALID: -ENODEV at ENTRY and PRE_POST, no trivial gate3e9==0 pass | **PASS** | `hi5622_stock_setmac_once_probe()`: `if (!obs->mctx) return -ENODEV;` for BOTH stages, and `if (stage == PRE_POST && !obs->vap_object) return -ENODEV;`; only a resolved mctx/VAP object reaches the `gate3e9 == 0` test (`hi5622_stock_setmac_once.c:80-108`). The observer leaves the struct zeroed when the windows are unprogrammed or mctx is unresolved, so the zeroed case can never pass. KAT exercises exactly these cases at both stages (and NULL observation / unknown stage → -EINVAL). |
| (d) role byte uses u8[u32[mctx+0x4B0]+1] | **PASS** | The observer reads the word `u32[mctx+0x4B0]` (`HI5622_SSO_PERLINK_OFF 0x4b0`; `hi5622_scan.c:2323-2324`) and the extractor returns bits 8..15 (`>> HI5622_SSO_PERLINK_BYTE_SHIFT`), i.e. byte 1 of the word AT the per-link pointer, not the byte at mctx+0x4B0. KAT vectors: 0x100 → 1; 0xff00 → 0xff; 0 → 0. A zero per-link pointer is allowed/logged as "role not observable" (chain-A does not need it) exactly as specified. |
| (e) no set_mode_pad_c3 | **PASS** | `grep -rn 'set_mode_pad_c3\|stock_2g_country'` over the whole edited tree and over the tracked patch = NONE. The optional knobs were not implemented (report §8.6 documents why: the worker stores body[2]->mctx[0x1D], body[3] is never read). |
| (f) the unstocked forced 0x0073{3} is not bundled | **PASS** | The patch touches only 6 files; the `0x0073` path (`hi5622_stock_parity.c` / the vap FSM rungs) is untouched — the only `0073` match in the patch is a pre-existing context comment line in a hunk header. The new module contains no `0073` reference. `stock_parity=1` still forces the early {3} exactly as before; the rung is described as the identity-path test, not a sequence fix (report §6, §8.2). |

Supporting fail-closed detail also present [V]: the fresh-create requirement refuses a scan-latch/restart
start with `-EIO` before the create branch would silently skip the ONE set_mac
(`hi5622_scan.c:4436-4457`), and the flow gate is `-EINVAL` before any frame.

## Check 6 — FIRE RECIPE + TRACKED COPIES: **PASS** (with one report-text correction)

**Tracked copies are byte-identical to the live `build/` copies and carry the plumbing [V]:**

| file | sha256 | size/lines | vs live `build/` |
| --- | --- | --- | --- |
| `opensource/docs/incoming/wifi-emission-control/tools/assoc-final-fire-lineA.sh` | `b6e412cdecae0fbc376b1e0a773e5355601cbb7a03903c7c36ae2a66163a55f2` | 26,560 B / 357 lines | `cmp` identical |
| `opensource/docs/incoming/wifi-emission-control/tools/lineA-box.sh` | `82b639cc6811ad416ab0b58ac6ca60ef0034a6fab159234ffd4124e594ff4bb8` | 23,118 B / 312 lines | `cmp` identical |

Plumbing present in both tracked copies [V]: the STOCK_SETMAC_ONCE parameter is defaulted to 0 and
exported; the env/preflight line prints `stock_setmac_once=`; a non-zero rung REQUIRES the
`stock_setmac_once` module parameter in the deploy artifact (stale-artifact preflight, `exit 10`);
the rung env passes `STOCK_SETMAC_ONCE` to the box; the box insmod line carries
`stock_setmac_once=`; the param-proof loop includes `stock_setmac_once`; the dmesg
evidence block and the read-only admission bitmap/table readback (host phys `0x40865A40` /
`0x4023F260`) run when armed; the wrapper's RUN VERDICT gains the `STOCK_ONCE` evidence + gate line
(`POSTED ONCE / REFUSED / NOT OBSERVED`). The 2026-12-02 era-correction comment is present in both
(wrapper line ~52, box line ~42). `bash -n` / `sh -n` are clean.

**Recipe correctness [V]:** §6.1 lists all 8 prerequisites (recovery door READY; `tools/bench-link.sh`
PASS; `tools/check-init-shadow.sh` PASS + STATUS delivery plan; one cold boot; the deploy artifact
`138553e8...`; hostapd HT20 ch6 fixture; pinned client BSSID `02:00:68:69:35:01`; fire from repo root).
The §6.2 env line is `STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=1` +
`CLIENT=1 CLIENT_EARLY=1`, and every one of those values is actually plumbed through to the insmod line
and satisfies both source-level flow gates when checked against the insmod defaults:
* stock_parity gate needs beacon_static=1, vap_start_g0=1, set_mode_event!=0, vap_start_fsm_mode!=0,
  state4_post_start=0, vap_order_fix=0, vap_two_cycle=0, vap_state_syn in {0,1,3} and a 20/80 MHz chandef —
  the box insmod sets all of them and the HT20 ch6 fixture gives the 20 MHz chandef (verified fixture:
  `hw_mode=g`, `channel=6`, `ht_capab=[HT20][SHORT-GI-20]`).
* stock_setmac_once gate needs beacon_static=1, vap_set_mac=1, set_mac_twice=0, vap_add_body6=0,
  vap_two_cycle=0, role_temp_write=0 — all satisfied by the fire line (role_temp_write is absent from
  insmod, C-default 0; vap_add_body6=0 hard-coded).
The wrapper machine-enforces the recovery door (`recovery-card.sh --arm`, exit 4 otherwise), the fresh
cold boot (uptime < 300 s AND `hi5622_wifi` not loaded, exit 3 otherwise), and the deployed-rung hash
gate; the hostapd fixture selection and the pinned client BSSID are implemented as described.

**PASS/FAIL observables [V]:** §6.3 is complete and every dmesg string it relies on exists in the
driver: `cfg80211: mgmt RX delivered (subtype 0x%02x ...)` (`hi5622_mgmt.c:460`), the in-driver MLME
counter line `ap-mlme wire: auth_rsp_tx=%u ... rx queued=%u ...` (`hi5622_ap_mlme.c:1227`), the
probe/post/refusal lines added by this rung, and the existing `vap_set_mac post:` readback line; the
box prints the READ-ONLY admission bitmap/table; the wrapper prints the STOCK_ONCE gate and the
VALID RUN / INVALID classification. The FAIL classes are correct (bad parameter set / fail-closed probe
or fresh-create refusal = not a result; POSTED ONCE with no unicast delivery = valid negative;
class-A / RUN INVALID = re-fire).

**Correction (report text only, not the deliverable):** the implementer's report §7 and §8.7 state that
the tracked copies under `.../tools/` "are still the pre-change byte-identical copies" and "the tracked
copies are pre-change". That is stale: the tracked copies are now the synced, plumbing-bearing versions
(the state check 6 requires) and match the live `build/` files byte-for-byte. No action needed on the
deliverable; the record should use the synced copies and not repeat the stale sentence.

---

## Adversarial findings (non-blocking)

1. **Stale report text (§7/§8.7)** — tracked copies claimed pre-change, actually synced. Deliverable state
   is the required one. [V]
2. **"--selftest"** — no such CLI option in the new KAT; its self-test is `main()`. `-Werror` compile and
   the 75/75 self-test run are clean. Wording only. [V]
3. **Two recipe gates are manual** — `tools/bench-link.sh` PASS and `tools/check-init-shadow.sh` PASS are
   documented prerequisites but are **not** invoked by the wrapper (only the recovery door + cold boot +
   deploy hash are machine-enforced). This matches the pre-existing line-A wrapper practice, but it is an
   operator-error surface for an attended fire; the run record must state both were run. [V]
4. **Old-binary rollback is not plug-and-play** — the synced rung unconditionally passes
   `stock_setmac_once=$STOCK_SETMAC_ONCE` to insmod. With a rebuilt *92-param* accepted-line module
   (the §6.4 rollback path) this is an unknown module parameter; kernel 6.18.60 ignores it with a dmesg
   warning (`unknown_module_param_cb`, `kernel/module/main.c:3334` — non-fatal), but the rung's
   `stock_setmac_once` param-proof/readback would be vacuous. For a clean exact-old-binary rollback,
   also restore the pre-change rung. [V]
5. **Build-path coupling of the module sha** — the full-file `65137ebd...` pin is reproducible only when
   building at the script's default `TREE` path; a build in another directory changes
   `.debug_str` comp_dir and hence the full-file hash (the `.text` content pin is stable). The record
   should pin the build path too. [V]
6. **Historic 92-param artifact is gone** — the claimed pre-edit full-file pin `d6fca473...` cannot be
   re-hashed locally (overwritten; no 1,834,676 B file found); the pre-edit `.text` pin `0f8ab034...`
   and the 92-param count do reproduce from `tree.leadbase`. [V] for .text/params; [U] for the old full
   hash.

## DECISIVE NOTE — is this safe to put in the record as the staged Track-A fire?

**Yes — stage it, with the module pin recorded.** The change is a fail-closed interlock + read-only probe
with a provably inert default: at `stock_setmac_once=0` the plan returns disabled before any other
effect, every added device read sits behind `== HI5622_SSO_PARM_MAX`, no new frame or posted byte is
added (12/29 call sites unchanged), the accepted-line KAT is 116/116, and two clean builds are
byte-identical. Nothing in this change can alter a `STOCK_SETMAC_ONCE=0` fire's wire bytes or device
accesses. The six V-A2 binding fixes are implemented, the patch is the exact tracked representation of
the change, and the tracked wrapper/rung carry the plumbing and reproduce the stated env line.

**Residual risks are record-level, not wire-level**, and must be handled when writing the fire up:

* **R1 (binary identity):** a future `STOCK_SETMAC_ONCE=0` fire runs the new 93-param module
  (`65137ebd...`) — behaviourally identical to the accepted line, but *not the historic accepted-line
  binary* (claimed `d6fca473...`, 92 params; artifact overwritten). The record must say which module sha
  (and build path) was deployed and must not claim the accepted-line binary was reproduced. If the exact
  92-param artifact is ever needed, rebuild `tree.leadbase` with a 62/92-pinned build script (the current
  `build.sh` is pinned 63/93) — and see finding 4 about the rung's param list.
* **R2 (env identity):** `STOCK_SETMAC_ONCE=0` is inert and cannot compensate for other changed knobs.
  A fire that sets `STOCK_SETMAC_ONCE=0` but keeps the identity-fire env (`SET_MAC_TWICE=0`,
  `STOCK_PARITY=1`, `VAP_TWO_CYCLE=0`, `CLIENT_EARLY=1`, ...) is **not** the historic accepted line;
  the accepted env must be restored separately and recorded verbatim.
* **R3 (bench-outcome honesty):** the fire is the first valid test of the stock identity composition, and
  it remains the identity-path test, not the sequence fix — `stock_parity=1` still forces the unstocked
  early `0x0073{3}`; the armed rung's refusal classes (bad parameter set / zeroed or dirty probe /
  scan-latch) are **not results** and must be recorded as fail-closed refusals, with a cold-boot re-fire.
* **R4 (manual gates):** bench-link and check-init-shadow must be run and recorded by the operator
  (finding 3).

Nothing in this verification contradicts the staged Track-A design; no [U] from the implementer's report
is claimed as resolved here (the bench outcome is still [U]).

## Regeneration (host-only; exact commands run for this verification)

~~~
# check 1: source identity + call-site census + accepted-line KAT
cd /home/shibbityshwab/stockparity
diff -rq -x '*.o' -x '*.ko' -x '*.mod' -x '*.mod.c' -x '*.mod.o' -x '.tmp_versions' \
  -x 'modules.order' -x 'Module.symvers' -x '.*.cmd' tree.leadbase tree
grep -o 'hi5622_fw_ram_write *(' tree.leadbase/hi5622_scan.c | wc -l   # 12 (tree: 12)
grep -o 'hi5622_frame_post *('  tree.leadbase/hi5622_scan.c | wc -l   # 29 (tree: 29)
bash /home/shibbityshwab/stockparity/tools/run-kat.sh                  # 116/116 + 75/75
OC=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-objcopy
$OC -O binary --only-section=.text tree.leadbase/hi5622_wifi.ko /tmp/base.text; sha256sum /tmp/base.text
$OC -O binary --only-section=.text tree/hi5622_wifi.ko /tmp/edit.text; sha256sum /tmp/edit.text

# check 2: two consecutive clean builds (deterministic pins)
bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/va5/build1
bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/va5/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
  /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity*.ko
modinfo -F vermagic /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko

# check 3: KAT self-test
( cd /home/shibbityshwab/stockparity/tree && /home/shibbityshwab/stockparity/tools/host_kat_stock_setmac_once --selftest )

# check 4: patch reproduction against a fresh baseline copy
rm -rf /tmp/va5/patchcheck && cp -a /home/shibbityshwab/stockparity/tree.leadbase /tmp/va5/patchcheck
cd /tmp/va5/patchcheck
patch -p1 < /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/0001-stock-setmac-once.patch
diff -rq -x '*.o' -x '*.ko' -x '*.mod' -x '*.mod.c' -x '*.mod.o' -x '.tmp_versions' \
  -x 'modules.order' -x 'Module.symvers' -x '.*.cmd' /tmp/va5/patchcheck /home/shibbityshwab/stockparity/tree
# regeneration of the tracked patch: diff -Nur (excludes) leadbase -> tree; drop 'diff ' lines;
# normalise ---/+++ to a/ b/ and /dev/null for the two new files -> sha256 78c85ecc...

# check 6: tracked copies vs live build copies + plumbing
L=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/tools
sha256sum $L/assoc-final-fire-lineA.sh /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/assoc-final-fire-lineA.sh
sha256sum $L/lineA-box.sh /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/lineA-box.sh
bash -n $L/assoc-final-fire-lineA.sh && sh -n $L/lineA-box.sh
grep -n 'STOCK_SETMAC_ONCE' $L/assoc-final-fire-lineA.sh $L/lineA-box.sh
~~~

## Artifacts written

| path | content |
| --- | --- |
| `next/verification/V-A5.md` | this verification (checks 1-6, findings, staging note) |
| `next/verification/verdicts-A5.json` | machine-readable verdicts for checks 1-6 + the staging recommendation |

Nothing else was written under the repository; no device was contacted; no git command was run.
