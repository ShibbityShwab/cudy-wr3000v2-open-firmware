# A5 — the stock identity path as a fail-closed INTERLOCK + READ-ONLY PROBE: driver parameter, build, KAT, patch, fire recipe

**Agent:** a5-impl (TrackA-5, shared task task-11). **Date:** 2026-12-02.
**Mode:** HOST-ONLY implementation. No router contact (no rsh/rscp/ping/UART/TFTP/fire), no git.
**Write scope:** `/home/shibbityshwab/stockparity/tree` (sole writer) + this lane's files under
`next/trackA/`. Nothing else tracked was modified.
**Baseline for the patch:** a pre-edit copy `/home/shibbityshwab/stockparity/tree.leadbase`
(copied before the first edit; build products are regenerated there, sources untouched).

**Post-verification revision (binding verifier fixes, next/verification/V-A2.md).** The first cut of
this change was re-worked to the verifier's six required fixes before this report was finalised:
(1) the rung is framed and implemented as an **interlock+probe, not new behaviour** — the captured
stock one-frame composition is already produced by `set_mac_twice=0 + vap_add_body6=0`, no posted
byte changes, and the fire moves `set_mac_twice=1 -> 0`; (2) the parameter/flow gate runs in
`start_ap` **before any frame**, and the probe guarantee is worded exactly "before the key-0x0000
set_mac frame and before any AP frame" (the key-0x0064 create is necessarily already on the wire
when the create-mode byte becomes readable); (3) a **zeroed probe is INVALID** — unresolved/nonzero-
impossible mctx (windows not programmed, module table unreadable, no create context) is refused
`-ENODEV` at BOTH stages instead of letting `gate3e9==0` pass trivially; (4) the role byte is
`u8[u32[mctx+0x4B0]+1]` (byte 1 of the word AT the per-link pointer), not `u8[mctx+0x4B0]`;
(5) `set_mode_pad_c3` was not implemented (groundless: the worker stores body[2]->mctx[0x1D]; body[3]
is never read; mctx[0x1D] already gets the bandwidth byte) and the optional `stock_2g_country` was
not implemented (if it ever is: stock count=8, body[3]=1, header field B = the VAP selector, and only
count/mode/body shape — never the vendor LA MAC); (6) the unstocked forced early `0x0073{3}` of
`stock_parity=1` was NOT bundled: a stock_parity fire also needs the `{3}` rung considered
separately, so this rung is described as the **identity-path test, not the sequence fix** (the
capture shows `{1}` directly before the 0x0065 and `{3}` only once, on chip 11). Build, KAT, patch
and every pin below are from the fixed revision.

**Pins (read/written in place; nothing vendor is copied):**

| artifact | pin |
| --- | --- |
| accepted-line tree (pre-edit baseline) | `/home/shibbityshwab/stockparity/tree.leadbase`; the pre-edit buildable module there was `d6fca4739c79fb96f6b0216f1ea66f7dba9becac59729b9b3c868c21e70604a5`, 1,834,676 B, 92 params (recorded before the edit) |
| **TrackA-5 driver tree (edited, fixed revision)** | `/home/shibbityshwab/stockparity/tree`; module **`65137ebd1d7acc7f84bce844f17de967b6fd918efcd8f7c25b7b77e13d050c5a`, 1,850,040 B, 93 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| fire deploy artifact (strip-debug) | `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko` — **`138553e8064961a261bb6ac0ff0326853844dd900510ca85bdd3dca87752bc65`, 527,488 B, 93 params** |
| unstripped deploy artifact | `.../hi5622_wifi.stockparity.ko` — 1,850,040 B, sha256 = the kbuild output `65137ebd...` |
| **tracked text-only patch** | `next/trackA/patches/0001-stock-setmac-once.patch` — **`78c85ecc0f7569410b849e94b1dcb14746a9adf2035f77eb604540f50ee333c4`**, 35,233 B, 709 lines, 6 files |
| new host KAT source (tracked deliverable) | `next/trackA/tools/stockparity_kat_stock_setmac_once.c` (compiled by the lane's `tools/run-kat.sh`; see §3) |
| upstream evidence | `next/trackA/A2-captures.md` §4.3 C1 / §4.4 / §8; `next/verification/V-A2.md`; `build/wifi-stock-h2d-census/h2d-stock.log`; ledger/round-247 wave |

Grades used below: **[V]** re-derived this operation from a named local artifact (host-only);
**[V\*]** a committed lane/bench datum cited, not re-derived here; **[I]** inference; **[U]** needs
a device read/fire or an undecoded object.

---

## 0. THE ANSWER (one paragraph)

The one capture-proven stock identity path that has never had a valid bench test is armed as a new
fail-closed module parameter **`stock_setmac_once`** — an **interlock + read-only probe, not new
behaviour**: the captured stock one-frame composition is already what the accepted line posts with
`set_mac_twice=0 + vap_add_body6=0` (+ `vap_set_mac=1`), and the rung changes no posted byte and adds
no frame. Default **0** is wire- and device-access-identical to the accepted line (no extra device
access, no wire change, no step change); **`=1`** interlocks the flow (requires beacon_static=1,
vap_set_mac=1, set_mac_twice=0, vap_add_body6=0, vap_two_cycle=0, role_temp_write=0) and refuses the
AP start (`-EINVAL` on a bad parameter set, before any frame) unless two read-only probes can prove
the firmware chain-A configuration: an ENTRY probe before any frame and a definitive PRE_POST probe
after the key-0x0064 create that refuses before the key-0x0000 set_mac frame and before any AP frame
(`-ENODEV` on a zeroed/unreadable probe, `-EIO` when `u8[mctx+0x3E9] != 0` or
`u8[u32[mctx+0x4B0]+1] != 0`); `>1` is refused `-EINVAL` before any frame. A fresh-create
requirement also refuses a scan-latch/restart boot so the rung can never silently post zero set_mac
frames. The fixed revision builds with **ALL GATES PASS, 0 warnings, 63 CC, 93 params**
(`65137ebd...`, 1,850,040 B); the existing host KAT still passes **116/116** and the new KAT passes
**75/75** (74 behaviour checks + the pinned-count assertion); the text-only patch
`0001-stock-setmac-once.patch` (`78c85ecc...`) applies cleanly to a fresh `tree.leadbase` and
reproduces the edited tree exactly. The fire is booked as an attended, one-cold-boot,
hostapd-HT20-ch6 identity-path test with `STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0
STOCK_SETMAC_ONCE=1`; PASS = unicast mgmt delivery proven (dmesg `mgmt RX delivered` subtype 0x0b /
`ap-mlme wire: ... rx queued>0`, client authenticates) with readback `gate3e9=0`, one chain-A pair
programmed and an EMPTY admission table. Nothing about the bench outcome is claimed here: the fire is
the remaining **[U]**.

---

## 1. What the change is (code summary) — interlock + probe, no new behaviour

TrackA-2 (A2-captures.md §4.3 C1/§4.4/§8) established that the stock posts **one** key-`0x0000`
set_mac per VAP with create-mode body[6] = 0 (SMAC chain-A branch), i.e. exactly the accepted line's
existing one-frame composition `set_mac_twice=0 + vap_add_body6=0 + vap_set_mac=1`; the accepted
default line instead carries the `set_mac_twice=1` hybrid (mode-2 poke + second post + record wait +
restore). Round 247's `set_mac_twice=0` attempt is unusable as an A/B (class-A boot variance: no
frames received), so the stock composition is untested, not refuted. This change adds the explicit,
fail-closed **interlock + read-only probe** around that composition — it does not touch the default
path, any posted byte, or the frame builders.

| file | change |
| --- | --- |
| `hi5622_stock_setmac_once.h` (new) | the rung's contract: parameter/flow gate, the two probe stages, the observation struct, the byte extractors, verdict + sysfs status-line helpers. Pure C99, no kernel dependency beyond types/errno. |
| `hi5622_stock_setmac_once.c` (new) | the pure decisions: `hi5622_stock_setmac_once_plan()` (interlock), `hi5622_stock_setmac_once_probe()` (ENTRY / PRE_POST read-only probe gate, zeroed-probe-invalid), `..._gate3e9()` / `..._perlink_byte()`, verdict + status-line strings. No device access, no frame builder, no posted-byte change. |
| `hi5622_scan.c` (modified) | the parameter + counters + status line; a read-only observe helper (module-table mctx → `u32[mctx+0x3E8]`, `u32[mctx+0x190]`, `u32[mctx+0x4B0]`); the ENTRY gate in `hi5622_scan_op_start_ap()` (before any frame); the definitive PRE_POST probe inside `hi5622_scan_post_vap_set_mac()` immediately before the ONE post; the one-post evidence line; the fresh-create refusal in `hi5622_scan_post_vap_create_group()`; the sysfs status line. |
| `vapstart_frames.c/.h` (modified) | a read-only accessor `hi5622_vap_add_body6_param()` so the AP-start interlock sees the effective `vap_add_body6` value the create builder will write (never a copy). |
| `Kbuild` (modified) | adds `hi5622_stock_setmac_once.o` (62 → 63 objects; module params 92 → 93). |
| `tools/build.sh` (local, untracked working copy) | `EXPECT_CC=62 → 63`, `EXPECT_PARAMS=92 → 93` (the lane's build pin), so the build gate itself enforces the new count. |
| `tools/run-kat.sh` (local, untracked working copy) | second KAT block: compiles `next/trackA/tools/stockparity_kat_stock_setmac_once.c` + `tree/hi5622_stock_setmac_once.c` + `tree/hi5622_vap_set_mac.c` and runs it (tree CWD) with `-Wall -Wextra -Werror`. |
| `build/assoc-final-fire-lineA.sh`, `build/lineA-box.sh` (local fire wrappers) | `STOCK_SETMAC_ONCE` env + preflight + rung env + insmod `stock_setmac_once=$STOCK_SETMAC_ONCE` + rung param proof + dmesg evidence block + admission readback + wrapper verdict line. Default 0 = historic behavior (see §7). |

No wire byte of the accepted line changes when the param is 0: the new code is behind
`hi5622_stock_setmac_once == HI5622_SSO_PARM_MAX` / `sso.enabled`, and the pure interlock returns
`enabled=false` for 0 for every flow. With the param 0 the new dmesg/sysfs *text* is the only
addition; no device access is added.

**No device writes and no new frame-post call sites are introduced** [V]: `hi5622_scan.c` still has
the accepted line's **12** `hi5622_fw_ram_write()` call sites and **29** `hi5622_frame_post()`
call sites (the rung reuses the existing set_mac post call; asserted by the new KAT too). The pure
new module contains zero calls to either.

---

## 2. Gate semantics matrix

### 2.1 Interlock / parameter gate (`hi5622_stock_setmac_once_plan`, `start_ap` entry, BEFORE any frame)

| `stock_setmac_once` | beacon_static | vap_set_mac | set_mac_twice | vap_add_body6 | vap_two_cycle | role_temp_write | result |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 0 (default) | any | any | any | any | any | any | **0, rung disabled** — every historic byte/access stays |
| 1 | 1 | 1 | 0 | 0 | 0 | 0 | **0, interlock+probe armed** |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 | -EINVAL (no create/set_mac ladder) |
| 1 | 1 | 0 | 0 | 0 | 0 | 0 | -EINVAL (no ONE frame to post) |
| 1 | 1 | any>1 | — | — | — | — | -EINVAL |
| 1 | 1 | 1 | >=1 | — | — | — | -EINVAL (never a second post / mode-2 write) |
| 1 | 1 | 1 | 0 | >=1 | — | — | -EINVAL (create body[6] would take the record branch) |
| 1 | 1 | 1 | 0 | 0 | 1 | — | -EINVAL (not the historic create-first ladder) |
| 1 | 1 | 1 | 0 | 0 | 0 | 1 | -EINVAL (record role window is contradictory here) |
| >1 | any | any | any | any | any | any | **-EINVAL, before any frame** |

`vap_add_body6` reaches the gate through the builder's own accessor, so the gate and the create body
can never drift. The gate runs BEFORE the `if (hi5622_beacon_static)` block: nothing has been built
or posted when it refuses. A refusal sets `hi5622_stock_setmac_once_refusals/last_rc` and returns the
negative errno from `start_ap` (hostapd sees the start fail).

### 2.2 Read-only probe gate (`hi5622_stock_setmac_once_probe`)

Observed words (all read-only): mctx = the driver's module-table derivation (the derivation validates
the firmware-RAM window); `gate_word` = `u32[mctx+0x3E8]` (byte 1 = `u8[mctx+0x3E9]`, the
create-mode byte: 0 = chain-A/beacon config, 2 = admission-record mode); `perlink_word` =
`u32[mctx+0x4B0]` = the per-link pointer (the role byte is `u8[u32[mctx+0x4B0]+1]`, byte 1 of the
word AT that pointer — NOT the byte at mctx+0x4B0); `vap_object` = `u32[mctx+0x190]`.

| stage | when | zeroed probe (mctx 0) | VAP object 0 | create-mode != 0 | observable role != 0 | per-link pointer 0 | clean |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `HI5622_SSO_STAGE_ENTRY` | in `start_ap`, **before any frame** | **-ENODEV (refuse: zeroed probe is invalid)** | n/a | **-EIO (refuse start)** | **-EIO (refuse start)** | allowed (role byte not observable) | 0 |
| `HI5622_SSO_STAGE_PRE_POST` | after the key-0x0064 create, **before the key-0x0000 set_mac frame and before any AP frame** | **-ENODEV (refuse)** | **-ENODEV (refuse)** | **-EIO (refuse, no frame)** | **-EIO (refuse, no frame)** | allowed (logged) | 0 |

Both stages only read; neither ever writes firmware RAM or posts anything. A **zeroed probe is
INVALID**: if the runtime mctx cannot be read (windows not programmed, module table unreadable, or the
key-0x0064 create has not produced a context) then gate3e9==0 would pass trivially and prove nothing,
so the start is refused at BOTH stages. The parameter gate is before any frame; only the PRE_POST
probe is physically after the key-0x0064 create — the guarantee is exactly "before the key-0x0000
set_mac frame and before any AP frame". The new-boot state the stock composition needs is gate3e9 = 0
and role = 0 [V\*: D1/PD13R bench probe measured gate3e9=0 on the body6=0 line].

### 2.3 Fresh-create requirement (no silent zero frame)

The ONE set_mac is posted inside the `!base_was_posted && !restart_plain` branch of the VAP-create
group. If the VAP base was already posted earlier in the boot (a scan latch) or the start is a
restart after a host-side stop, that branch does not run. With the rung armed those two cases now
**refuse the start (-EIO)** instead of silently posting no set_mac at all (fail closed; the stock
composition is a cold-boot one-shot).

### 2.4 What the rung does NOT do

* No posted-byte change and no new frame: the ONE frame is the accepted line's existing 36-byte
  g0-id1 key-`0x0000` frame (`hi5622_vap_set_mac_build()`), proven unchanged by KAT vectors.
* No `u8[mctx+0x3E9] = 2` firmware-RAM write, no second post, no admission-record wait, no role-byte
  window (`role_temp_write` must be 0; `set_mac_twice` must be 0).
* No sequence fix: it does not touch the unstocked forced early `0x0073{3}` that `stock_parity=1`
  still emits (see §8).
* No change at all when `stock_setmac_once=0`.

---

## 3. Host KAT evidence

`bash /home/shibbityshwab/stockparity/tools/run-kat.sh` (host, no device):

```
== wifi-stock-parity KAT
KAT compile: PASS (0 warnings)
stockparity host KAT: 116 passed, 0 failed, 116 total      <-- the accepted line's KAT, UNCHANGED
KAT: PASS
default identity: PASS (stock_parity is uninitialised -> 0; the rung is off by default)
== TrackA-5 stock_setmac_once KAT compile
TrackA-5 KAT compile: PASS (0 warnings)                     <-- -Wall -Wextra -Werror
stock_setmac_once host KAT: 75 passed, 0 failed, 75 total  <-- 74 behaviour checks + the pinned-count assertion
TrackA-5 KAT: PASS
```

New KAT (`next/trackA/tools/stockparity_kat_stock_setmac_once.c`, full text tracked) asserts:
1. **default identity**: `stock_setmac_once=0` → rc 0, `enabled=false`, for every (including hostile)
   flow; the plan stays all-zero; the accepted line's bytes/accesses are unchanged by construction.
2. **the interlock matrix** of §2.1 (every single-condition refusal, `>1`, NULL).
3. **the byte extractors**: `u8[mctx+0x3E9]` and `u8[u32[mctx+0x4B0]+1]` are bits 8..15 of the u32
   words (the role byte is explicitly the byte AT the per-link pointer).
4. **the probe matrix** of §2.2: clean pass; dirty create-mode byte → -EIO; dirty role byte → -EIO;
   **a zeroed probe (unresolved mctx, or an unresolved VAP object at PRE_POST) → -ENODEV at BOTH
   stages**; a zero per-link pointer is allowed only as "role not observable".
5. **the verdict/status strings** the dmesg/sysfs evidence relies on (off/armed as interlock+probe,
   named dirty byte, "invalid" for a zeroed probe, "unresolvable" for a zero VAP object).
6. **the ONE frame is the unchanged historic builder**: 36 B total field 0x24, key 0x0000, body
   len 8, body = the VAP MAC + `00 00` (create-mode 0 composition), inherited 4x FF tail,
   field B = module.
7. **source-level no-write/no-new-post property**: `hi5622_scan.c` has exactly the accepted line's
   **12** `hi5622_fw_ram_write(` and **29** `hi5622_frame_post(` call sites; the new pure module has
   neither; the parameter is an uninitialised `unsigned int` with exactly one `module_param_named`
   and exactly one plan call; the armed path has exactly 3 `HI5622_SSO_PARM_MAX` sites
   (pre-post probe, one-post counter, fresh-create refusal).

The new KAT pins its own check count: a silently lost/gated case fails instead of passing with fewer
assertions. (This is the "KAT expectation count" for this rung: **75** total = 74 behaviour checks +
the count assertion. The accepted line's KAT stays **116**; the lane's combined run is `116 + 75`.)

---

## 4. Build pins and gates

`bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a5/build-v2b`:

```
CC=63 warnings=0 errors=0
artifact: /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.ko
  size=1850040 sha256=65137ebd1d7acc7f84bce844f17de967b6fd918efcd8f7c25b7b77e13d050c5a
  symtab_symbols=3652 params=93
artifact: /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
  size=527488 sha256=138553e8064961a261bb6ac0ff0326853844dd900510ca85bdd3dca87752bc65
  symtab_symbols=3591 params=93
ko=/home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
sha256=65137ebd1d7acc7f84bce844f17de967b6fd918efcd8f7c25b7b77e13d050c5a size=1850040 params=93 vermagic=6.18.60 SMP mod_unload ARMv7 p2v8
strip fix: --strip-debug ONLY (keeps .symtab); never a plain strip
ALL GATES PASS
```

* Param count driven by the build gate: `tools/build.sh EXPECT_CC=63 EXPECT_PARAMS=93` (updated here
  from 62/92). The parameter list contains `parm: stock_setmac_once:uint` plus the knobs the
  interlock requires.
* **Build determinism [V]**: two consecutive clean builds of the fixed tree gave the identical
  module pin `65137ebd...` / 1,850,040 B / 93 params.
* **Deploy form**: both artifacts keep `.symtab`/`.strtab` (the strip-debug form is the only
  stripped form deployed by the fire wrapper; `ALL GATES PASS` includes those checks).
* **Fire-line parameter check [V]**: every parameter name parsed out of the updated
  `build/lineA-box.sh` insmod line exists in the built module (72 parsed names, 0 missing,
  `stock_setmac_once` included) — the rung cannot die on an unknown parameter.
* **Default-identity evidence [V]**: pre-edit module `.text` and a fresh baseline rebuild of
  `tree.leadbase` both hash `0f8ab03411f4f679828d62aca1a1f592d1e8811252a493868eb008435731acfc`;
  the edited module's `.text` is `9345b5a40340c0de30006a4ef21275e3ed0a4af024260a75792b0a81e5bf17ae`
  (the expected delta for the added interlock/probe code). A full-file sha comparison between builds
  at *different directory paths* differs only through the DWARF `.debug_str` comp_dir string, so the
  accepted-line pin above is the pre-edit `tree/` build (`d6fca473...`).
* Evidence copies: `next/trackA/evidence/A5-{pins,build,build-gates,kat,default-identity,patch-verify}.txt`.

---

## 5. Tracked text-only patch

| field | value |
| --- | --- |
| path | `next/trackA/patches/0001-stock-setmac-once.patch` |
| sha256 | **`78c85ecc0f7569410b849e94b1dcb14746a9adf2035f77eb604540f50ee333c4`** |
| size / lines | 35,233 B / 709 lines, text only (no binary hunks, no vendor bytes) |
| files | `hi5622_scan.c`, `hi5622_stock_setmac_once.c` (new), `hi5622_stock_setmac_once.h` (new), `Kbuild`, `vapstart_frames.c`, `vapstart_frames.h` |
| generation | `diff -Nur` of `tree.leadbase` → `tree`, build products excluded (`*.o *.ko *.mod* .tmp_versions modules.order Module.symvers .*.cmd`), headers normalised to `a/`/`b/` (`/dev/null` for the two new files), raw diff command lines dropped |
| verification | applies cleanly with `patch -p1 --dry-run` to a fresh copy of `tree.leadbase` (all 6 files check OK); a real apply + source comparison against `tree` reports **SOURCES_IDENTICAL** (the patch reproduces the edited tree exactly). Evidence: `next/trackA/evidence/A5-patch-verify.txt`. |

Regeneration:

```bash
cd /home/shibbityshwab/stockparity
diff -Nur -x '*.o' -x '*.ko' -x '*.mod' -x '*.mod.c' -x '*.mod.o' -x '.tmp_versions' \
  -x 'modules.order' -x 'Module.symvers' -x '.*.cmd' tree.leadbase tree > /tmp/raw.patch
# normalise (drop 'diff -Nur' lines; --- -> a/ or /dev/null, +++ -> b/) and write
# opensource/docs/incoming/wifi-emission-control/next/trackA/patches/0001-stock-setmac-once.patch
```

The exact normaliser used is a one-off Python loop; any equivalent sed/awk produces the same file
(the raw diff has 6 file headers).

---

## 6. Fire recipe (attended bench; do NOT run host-only) — the identity-path test

This fire tests the **identity path**, not the 0x0073 sequence: it changes the set_mac route
(`set_mac_twice=1 -> 0`) and arms the interlock+probe. The unstocked forced early `0x0073{3}` of the
stock-parity rung is OUT of scope and remains in the line for this fire (a stock_parity fire also
needs a separate `{3}` rung considered; the capture shows `{1}` directly before the 0x0065 and `{3}`
only once on chip 11).

### 6.1 Prerequisites (all must hold BEFORE staging)

1. **Recovery door READY** — `tools/recovery-card.sh --arm` succeeds (the wrapper gates on this
   itself and refuses otherwise); **a human is at the router** for the cold boot / RESET-hold.
2. **Bench link PASS** — `tools/bench-link.sh` PASS (router LAN `eth2` ↔ the host USB-Ethernet
   identified by MAC `00:e0:4c:68:02:14`, 192.168.1.88/24 TFTP + 192.168.10.44/24 vendor LAN;
   never the phone tether).
3. **`tools/check-init-shadow.sh` PASS** (source guard) and `STATUS.md` names the delivery plan —
   the standard pre-fire gates apply unchanged.
4. **One cold boot** — the wrapper waits for uptime < 300 s with `hi5622_wifi` not loaded; the
   interlock is a one-shot per module load (one committed start_ap per load, no re-post after an
   aborted sequence; power-cycle, never `rmmod`).
5. **Module artifact**: the wrapper deploys
   `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko`
   (**sha256 `138553e8...`, 527,488 B, 93 params**). Its preflight refuses if
   `STOCK_SETMAC_ONCE!=0` and the artifact lacks `parm: stock_setmac_once`.
6. **hostapd HT20 ch6 fixture** — with `STOCK_PARITY!=0` the wrapper selects
   `build/hostapd-fixtures/hostapd-wpa2-ht20.conf` (the stock 20 MHz HT chandef; the NOHT vendor
   fixture would be refused by the stock_parity width gate). ch6, open/WPA2 as that fixture defines.
7. **Pinned client** — `CLIENT=1 CLIENT_EARLY=1` pre-starts the host `wpa_supplicant` with the BSSID
   pinned to `02:00:68:69:35:01` (the round-244 phantom-BSSID fix); the client is the auth stimulus.
8. Fire from `/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2` (the wrapper uses repo-relative
   `tools/` and `build/` paths).

### 6.2 The exact fire line

```bash
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=1 \
CLIENT=1 CLIENT_EARLY=1 \
W=build/linux-kbuild/waves/round258-stock-setmac-once \
bash build/assoc-final-fire-lineA.sh
```

* The **required rung env line is exactly** `STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0
  STOCK_SETMAC_ONCE=1` (the fire moves `SET_MAC_TWICE` from 1 to 0; `STOCK_SETMAC_ONCE=1` only
  interlocks/probes — it changes no posted byte). `CLIENT=1 CLIENT_EARLY=1` are the auth stimulus
  (recommended for this fire); `AP_MLME` stays at its default `1` (the in-driver MLME is the current
  path — the `ap-mlme wire` counters are then the delivery observable); use `AP_MLME=0` only if the
  run is deliberately the hostapd-SME association-era variant.
* `W=` selects a fresh wave directory (the wrapper also deploys the PD13R firmware, the load helper,
  the uci/hostapd fixtures, the boot-class probe and the read-only `bar0read3`; the deploy hash gate
  refuses a stale rung).
* The wrapper/rung were extended for this rung: `STOCK_SETMAC_ONCE` env is exported to the rung and
  reaches the insmod line as `stock_setmac_once=$STOCK_SETMAC_ONCE`; the rung prints the module param
  proof, the `start_ap`/`stock_setmac_once` dmesg evidence block and a READ-ONLY admission
  bitmap/table readback (host phys `0x40865A40` / `0x4023F260`) when the rung is armed; the wrapper
  prints the env line, a stale-artifact preflight and a `STOCK_ONCE GATE: POSTED ONCE / REFUSED /
  NOT OBSERVED` verdict line. **With `STOCK_SETMAC_ONCE` unset (0) the insmod line only gains the
  zero-valued param — identical device behaviour to the accepted line, still ALL GATES-safe.**

### 6.3 PASS / FAIL observables (read them out of the wave dir; do not adjudicate from memory)

**PASS (the stock identity composition works and the firmware delivers the unicast auth):**
* dmesg (box): `cfg80211: stock_setmac_once: entry probe ... gate3e9=0 ... - pass` and
  `cfg80211: stock_setmac_once: pre-post probe ... gate3e9=0 ... - pass` (read-only);
* dmesg: `cfg80211: start_ap stock_setmac_once ON (interlock+probe, no posted-byte change)` and
  `cfg80211: stock_setmac_once: posted the stock's ONE g0 id1 key 0x0000 set_mac ...` exactly once
  (plus the normal `vap_set_mac: posted g0 id1 key 0x0000 body ...` frame line); **no**
  `set_mac_twice: mode byte write` / `vap_set_mac_2` / `admission set_mac_twice-post2` lines in
  that boot;
* **unicast mgmt delivery**: dmesg `cfg80211: mgmt RX delivered (subtype 0x0b ...)` (the client's
  auth), and/or the in-driver MLME counter line `ap-mlme wire: ... auth_rsp_tx>0 ... rx queued>0 ...`
  (sysfs `cfg80211_status`); with `AP_MLME=0` the equivalent is hostapd's own
  `authenticated`/`AP-STA-CONNECTED` event. The client association result is in
  `supplicant.log`/`client.log`;
* **readback (dmesg, read-only)**: the immediate `cfg80211: vap_set_mac post: ...` line shows
  `gate3e9=0` and the chain-A pair for the AP MAC `02:00:68:69:35:01`:
  band0 idx0 `+0xEC/+0xF0 = 0x00000200/0x68693501` (band1 may be its own pair if that band was
  programmed); **and** the rung's admission readback prints bitmap `0x00000000` and table slots
  0..3 all zero = **no admission record** (the chain-A branch ran, the record branch did not);
* `AP_START=OK`, rung deploy hash verified, boot class recorded as usual.

**FAIL / NEGATIVE (record, do not refit in the same boot):**
* `start_ap REFUSED ... stock_setmac_once ... not a valid stock-identity parameter set` → the env
  line was wrong (e.g. `VAP_TWO_CYCLE`/`SET_MAC_TWICE` left at 1, or `beacon_static` off); nothing
  was sent. Re-arm with the exact line above on a fresh cold boot.
* `start_ap REFUSED ... the read-only entry probe cannot prove the chain-A state` / the pre-post
  equivalent / `... needs the fresh key-0x0064 VAP create` → the probe is zeroed/unreadable, the boot
  is not a clean chain-A boot, or the VAP base pre-existed (scan latch/restart). **This is a
  fail-closed refusal, not a result** — power-cycle and record the probe line; do not re-post in the
  same boot.
* `POSTED ONCE` but dmesg still shows only subtype 0x04 `mgmt RX delivered` and
  `ap-mlme wire: ... rx queued=0` → VALID NEGATIVE for the stock identity composition (the set_mac
  branch is not the lever); record it as such (this is the outcome round 247 could never deliver).
* Any `RUN INVALID` / class-A boot / zero AP sightings → class-A variance: do **not** record a
  negative; re-fire on a valid cold boot.

### 6.4 Rollback

* **Default params = the historic line.** The same module with `STOCK_SETMAC_ONCE=0` (omit the env
  var) is the accepted line: the interlock is disabled, adds no wire byte and no device access; the
  wrapper's other defaults (`STOCK_PARITY=0 VAP_TWO_CYCLE=1 SET_MAC_TWICE=1`) reproduce the accepted
  fire configuration.
* If a previous accepted-line module is wanted: rebuild it from `tree.leadbase` (the patch base) with
  a build script pinned to `EXPECT_CC=62 EXPECT_PARAMS=92` (the current `tools/build.sh` gate is
  pinned to 63/93 for this change) and deploy that artifact. The pre-edit artifact was overwritten by
  this lane's build (see the baseline pin in the header table).
* **Never re-post in the same boot after a refusal/abort**: power-cycle is the reset (the interlock is
  one-shot per module load; the firmware-RAM state the probes read is RAM-only).

---

## 7. Wrapper/rung plumbing (what the operator should know; local build/ working copies)

Edited local (gitignored) fire tools — the tracked copies under
`opensource/docs/incoming/wifi-emission-control/tools/` are still the pre-change byte-identical
copies and should be re-synced by the integrator if the repo is to carry the plumbing:

* `build/assoc-final-fire-lineA.sh`: `STOCK_SETMAC_ONCE=${STOCK_SETMAC_ONCE:-0}` + export; stale-
  artifact preflight for the param (exit 10); env line prints `stock_setmac_once=`; the rung env
  passes `STOCK_SETMAC_ONCE`; the RUN VERDICT gains the `STOCK_ONCE` evidence + gate line.
* `build/lineA-box.sh`: `STOCK_SETMAC_ONCE=${STOCK_SETMAC_ONCE:-0}`; the insmod line gains
  `stock_setmac_once=$STOCK_SETMAC_ONCE`; the param proof loop includes `stock_setmac_once`; the
  AP-start evidence grep includes `stock_setmac_once`; when armed, a READ-ONLY admission
  bitmap/table readback is printed. Both scripts pass `bash -n`/`sh -n`.

---

## 8. Limits / what remains [U]

1. **No bench fire was run in this operation** (HOST-ONLY): whether the stock ONE-frame chain-A
   composition restores unicast mgmt delivery is **[U]** — the fire of §6 is the decisive datum.
   Round 247's invalid run remains the only prior attempt.
2. **This is the identity-path test, not the sequence fix.** The capture shows `0x0073{1}` directly
   before the 0x0065 on the 2.4 VAPs and `{3}` only once (chip 11); the verifier could not confirm the
   "capture shows {3} on 2.4" claim. `stock_parity=1` still forces the unstocked early `{3}` and that
   was deliberately NOT bundled here — a stock_parity fire also needs the `{3}` rung considered
   separately. Do not read this fire as an ordering fix.
3. **The probe's ENTRY readability depends on the boot state [U]**: at `start_ap` entry the runtime
   mctx is expected to be readable (the rung's own C2 `h2d_ctx_create` posts a key-0x0064 create with
   body[6]=0 before hostapd, and the module table is a firmware boot table). If it is NOT readable the
   rung NOW REFUSES (-ENODEV, zeroed probe is invalid) by design — that is a fail-closed boot
   rejection, not a test result; power-cycle and record the probe line.
4. **A zero per-link pointer at PRE_POST** means the role byte is not observable at all (the chain-A
   branch does not need it); it is allowed and logged. If the per-link is bound, the dirty-role
   refusal is active. Whether the per-link is always bound at that point on the bench is **[U]**.
5. **The chain-A readback byte semantics** (`+0xEC/+0xF0`) are from the committed decode; the expected
   values for the bench MAC are stated above ([V\*] decode, [U] runtime confirm — the fire's
   post-read line is the confirmation).
6. **Optional capture-parity knobs were NOT implemented** (per the verifier and the task):
   * `set_mode_pad_c3` — **groundless**, do not implement: the worker stores body[2]->mctx[0x1D];
     body[3] is never read, and mctx[0x1D] already gets the bandwidth byte.
   * `stock_2g_country` — if ever implemented: stock count=8, body[3]=1, header field B = the VAP
     selector; only count/mode/body shape may be reproduced, never the vendor LA MAC.
   * `vap_start_arg` (0x0065 body[0]=1) — a separate one-value rung; not merged here.
7. **Tracked-tool sync**: the local build gate (`EXPECT_CC=63 EXPECT_PARAMS=93`), the local
   `run-kat.sh` second-KAT block, and the two fire scripts live in the workstation lane; the tracked
   copies are pre-change. The driver change itself is fully captured by the patch.
8. The status line addition changes `cfg80211_status` text only (read-only sysfs), never the wire.

---

## 9. Regeneration (host-only; no device)

```bash
# 1. build (pins + gates)
bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a5/build-final
#    expect: CC=63 warnings=0 errors=0, params=93, ALL GATES PASS

# 2. host KAT (the accepted line's 116 + this rung's 75)
bash /home/shibbityshwab/stockparity/tools/run-kat.sh

# 3. patch regeneration + verification
cd /home/shibbityshwab/stockparity
diff -Nur -x '*.o' -x '*.ko' -x '*.mod' -x '*.mod.c' -x '*.mod.o' -x '.tmp_versions' \
  -x 'modules.order' -x 'Module.symvers' -x '.*.cmd' tree.leadbase tree > /tmp/raw.patch
# normalise to a/ b/ (see §5) -> next/trackA/patches/0001-stock-setmac-once.patch
rm -rf /tmp/verify && cp -a tree.leadbase /tmp/verify && cd /tmp/verify
patch -p1 --dry-run < .../next/trackA/patches/0001-stock-setmac-once.patch   # all 6 files OK

# 4. pins
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
modinfo /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko | grep -c '^parm:'
sha256sum .../next/trackA/patches/0001-stock-setmac-once.patch

# 5. the fire (attended; §6.2) — NOT host-only
```

---

## 10. Artifacts written

| path | content |
| --- | --- |
| `next/trackA/A5-stock-setmac-once.md` | this report |
| `next/trackA/A5-claims.json` | machine-readable claims/pins (A1's `claims.json` untouched) |
| `next/trackA/patches/0001-stock-setmac-once.patch` | the tracked text-only driver patch |
| `next/trackA/tools/stockparity_kat_stock_setmac_once.c` | the new host KAT source (75 checks incl. the pinned count) |
| `next/trackA/evidence/A5-pins.txt` | module/artifact/patch pins + .text hashes |
| `next/trackA/evidence/A5-build.log`, `A5-build-gates.txt`, `A5-build.err` | the clean-build log + gate counts |
| `next/trackA/evidence/A5-kat.txt` | the combined KAT run output |
| `next/trackA/evidence/A5-default-identity.txt` | no-new-write/no-new-post + determinism + baseline .text identity |
| `next/trackA/evidence/A5-patch-verify.txt` | patch sha/files, dry-run and apply/source-identical proof |
