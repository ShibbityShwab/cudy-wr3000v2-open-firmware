# D1-VAPWAIT - the create-continuation wait + the create-body byte-6 gate + the admission probe

**Lane:** wifi-fw-admit (D1 extension), 2026-11-29 (repo-ledger clock).
**HOST-ONLY**: built and verified on the host; no device contact. The Lead
fires with [FIRE-RECIPE.md](FIRE-RECIPE.md) H11.

## 0. Result

The PD13R probe confirmed **branch A** and the exact chain: the key-0x0000
set_mac worker ran with **`u8[mctx+0x3E9] = 0`** and **`ctx494 = 0`**
(`cfg80211: vap_set_mac post: vap=0x01010f18 fw_mac=02:00:68:69:35:01
ctx494=0x00000000 gate3e9=0 smac band0 idx0=0x00000200/0x00000000 (...)`), so
the worker's `0x840E4 cmp #2` branch was not taken and the 12-byte admission
record was never built.

**D1 is implemented, built and verified:**
`/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko`
**418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`**
(**79 params** = the 77 combined params + `vap_wait_valid` + `vap_add_body6`;
vermagic unchanged), built on the **current combined tree** (the same tree
reproduces the deployed `2d7287df` artifact byte-exactly before the delta;
0 warnings / 0 errors). Device-free KAT: **38/38 PASS**
([evidence/d1-vapwait-kat.txt](evidence/d1-vapwait-kat.txt)).

**The decisive new finding (and the likely real fix):** the create worker's
success continuation copies the **create body byte `[r7+6]`** into
`u8[mctx+0x3E9]` (`CA 0x44C68 ldrb` / `0x44C6C strb`), and our VAP-add
builder has always sent **`data[6] = 0`** (the memset). The set_mac worker's
`==2` branch is the **admission-record** branch; the `!=2` branch is the
**SMAC chain-A encoder** (`CA 0xBD038`/`0xBC830`) and it returns without the
record. So with `data[6]=0` the record branch is *unreachable no matter how
long anyone waits*. D1 therefore carries two default-inert knobs:

| param | default | effect when set |
| --- | ---: | --- |
| `vap_add_body6` | **0** | `2` = write `data[6] = 2` in the key-0x0064 VAP-create body (only 0 or 2 accepted; >2/1 -> builder `-EINVAL`, fail closed, no frame). With 2 the create continuation sets `[mctx+0x3E9]=2` and the set_mac worker takes the admission-record branch |
| `vap_wait_valid` | **0** | `1` = before the key-0x0000 frame, bounded-wait (500 ms, 5 ms steps) for `[mctx+0x190] != 0 && [mctx+0x4B0] != 0 && u8[mctx+0x3E9] == 2` and log the observed values; then read the **admission table** (CA `0x01067260`, 128 x 12 B) and its **allocator bitmap** (CA `0x001ADA40`, 16 B) right after the set_mac frame (`admission post-set_mac: ...`) and after the AP start (`admission post-ap: ...`) |

Both default to 0: the default module performs **no** new read, sends the
**same wire bytes** (the memset already wrote 0 at `data[6]`) and adds no new
dmesg line. The two new code paths are the only behavior change.

## 1. Why both knobs are needed

1. **`vap_add_body6=2` is the host-message fix** for branch A: it is the only
   way to make `[mctx+0x3E9]` become 2 (the create continuation's store is
   unconditional and takes the body byte), which is the precondition of the
   `CA 0xF4744` admission record.
2. **`vap_wait_valid=1` is the ordering guarantee and the evidence probe**:
   the create continuation runs asynchronously after the bind store, so the
   host must not post the set_mac frame until `[mctx+0x3E9]==2` is observed.
   Without the wait the record branch could still race the continuation; with
   it the fire observes the gate value.
3. **The admission probes** read the record (`00 02 01 35 69 68` at row
   +6..+11) and the allocator bitmap, so the fire decides PASS and the
   candidate-D (record overwritten after the plan) in the same boot.

**Branch-semantics correction (for the record):** the `==2` branch is the
admission-record branch (it re-copies the identity, applies `0xF4744` and
returns); the `!=2` branch is the SMAC chain-A encoding branch. The earlier
lane note "`[vap+0x3E9]==2` = the SMAC chain-A branch (live-verified = 2)" was
inverted on both counts: the live value has always been 0 (the probe now
proves it), and `==2` selects the record branch. The chain-A words that the
F1 fires verified (`0x68693501`) therefore came from the `!=2` path; with
`vap_add_body6=2` the set_mac call takes the record branch and **skips the
chain-A calls** - the fire must record `smac band0/1` in the
`vap_set_mac post:` line (the vendor's chain-A/SMAC programming also exists
on the `0x0065` VAP-start worker path, CA `0xBD114` per the sibling lane; our
plan posts 0x0065). This is the one identified risk of the body6=2 route and
the reason the fire also keeps the chain-A readbacks.

## 2. Where the code changed (two files, additions only)

* `hi5622_scan.c` (169 added lines, 0 removed):
  * new `vap_wait_valid` param (default 0, `0444`) + `struct
    hi5622_vap_gate_obs`;
  * `hi5622_scan_vap_gate_wait()` - the bounded read-only poll of
    `[mctx+0x190]`/`[mctx+0x4B0]`/`u8[mctx+0x3E9]`;
  * in `hi5622_scan_post_vap_set_mac()`: the `>1` refusal and the `==1`
    gate wait/log before the frame;
  * `hi5622_scan_admission_probe()`/`_log()` - the read-only admission-table
    + bitmap dump (region-checked reads only);
  * the two probe call sites (`post-set_mac` right after the frame,
    `post-ap` after `start_ap committed`).
* `vapstart_frames.c` (34 added lines, 0 removed):
  * new `vap_add_body6` param (default 0, `0444`) + the include for
    `module_param`;
  * in `vsf_build_vap_add()`: the fail-closed 0|2 check and
    `data[6] = (u8)hi5622_vap_add_gate6;` - the **only** body byte written
    by the delta (the default 0 is byte-identical to the memset).

## 3. Verification / gates (host-only)

| check | result |
| --- | --- |
| build environment reproduces the deployed combined artifact from the copied tree | **PASS**: baseline build = **415,996 B sha256 `2d7287df...`** |
| patched build | **0 warnings / 0 errors**; stripped **418,488 B sha256 `0cbc9e57...`**; unstripped 1,608,448 B sha256 `23e3e2c3...` |
| parameter identity | **79** params; the set is exactly the baseline 77 + `vap_wait_valid` + `vap_add_body6`; vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| delta census | **two files**, additions only (169 + 33 added, 0 removed); every other combined-tree file byte-identical; both patches apply to fresh base copies and reproduce the patched files byte-exactly |
| default-inert gates | both params declared without initializer (=0) and `0444`; every new runtime path guarded (`== 1`, 3 sites) or the builder's 0|2 check; **no other frame/wire byte changed**; the existing VAP-object precheck unchanged |
| body6 gates | only 0/2 accepted; the only body byte written is `data[6]`; the default keeps the memset's 0 |
| wait/probe gates | gate condition `vap && perlink && gate3e9 == 2`; reads via the mctx offsets; table CA `0x01067260`/128 slots/bitmap CA `0x001ADA40`; tags `post-set_mac`/`post-ap` |
| artifact identity | new strings present; exported/global defined symbol set **unchanged** vs the baseline; `hi5622_scan_admission_probe`, `hi5622_vap_wait_valid`, `hi5622_vap_add_gate6` + both param descriptors present |
| deployed baseline untouched | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko` still `2d7287df...` |
| KAT total | **38/38 PASS** ([evidence/d1-vapwait-kat.txt](evidence/d1-vapwait-kat.txt)); build log [evidence/d1-vapwait-build.txt](evidence/d1-vapwait-build.txt) |

## 4. Pins

| item | pin |
| --- | --- |
| **D1 module (fire this)** | `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko` **418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`**, 79 params |
| D1 unstripped (symbols) | `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.unstripped.ko` 1,608,448 B sha256 `23e3e2c3a8fc0a4e839f14c5632b3c63a8cad6c0922d15d1d8d2ced8cd88aed1` |
| baseline / rollback module | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko` 415,996 B sha256 `2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3` (unchanged) |
| firmware under test | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (no firmware change for D1) |
| source patches (applicable) | `/home/shibbityshwab/admitpatch/patches/0001-vap-wait-valid.patch` sha256 `cce1303fe69343cb148115f32d1f59adf17969703a38a4b65d4a5867eb7d74c1`; `.../0002-vap-add-body6.patch` sha256 `a58d2dccf890588a40fd59cd589535c8f89f96f5a62efbe1d2f7284f261b6c84` |
| build tree copy | `/home/shibbityshwab/admitpatch/build/tree-vapwait/` (the combined tree + both patches; base `hi5622_scan.c` sha `92a56be7...`, base `vapstart_frames.c` sha `7dc7bc35...`) |
| KAT/gates tool | `/home/shibbityshwab/admitpatch/tools/kat_vapwait.py` |

## 5. Fire

[FIRE-RECIPE.md](FIRE-RECIPE.md) **H11**: the F1-closed R1 line + the D1
module with **`vap_add_body6=2 vap_wait_valid=1`** on the PD13R/PD4 firmware
(slot zero, guard AP, client auth).

PASS = (1) `cfg80211: vap_wait_valid: create-continuation gate READY after
N ms (... gate3e9=2 ...)`; (2) `cfg80211: admission post-set_mac: ...
rows_nonzero=1 first_slot=N row=...` with `+6..11 = 00 02 01 35 69 68`;
(3) `admission post-ap:` still shows the row; (4) the client's auth
(subtype `0x0b`) delivered; (5) hostapd `IEEE 802.11: authenticated`; with
the golden page/mask. Also record the `smac band0/1` words in the
`vap_set_mac post:` line (the chain-A risk of the body6=2 route).

Rollback = the combined `2d7287df` module with the same line without the two
new params; no flash, no firmware change.

## 6. Honest limits

* `vap_add_body6=2` changes one host wire byte of the create body. Its
  semantics are inferred from the firmware continuation (`0x44C68`/`0x44C6C`)
  and the set_mac branch (`0x840E4`), not from a vendor capture of the same
  body byte; the fire's `gate3e9=2` + record + auth are the acceptance test.
  The known trade-off: the body6=2 set_mac call skips the chain-A encoder
  calls, so the fire must record the chain-A words.
* The wait is evidence-grade on timeout (logs the observed values, plan
  continues); the probes are read-only but the admission scan performs
  128 x 3 region-2 MMIO reads at two points per AP start (gated, start_ap
  context only).
* No device was contacted; the module must be deployed like the other
  combined artifacts (same path, fresh boot, one load, never rmmod).
