# REPORT - the post-bind key-0x0000 set_mac: make the FIRMWARE's own unicast-admission writer run

**Lane:** `wifi-setmac-order` (host-only build lane, bounded). **Written:** 2026-11-28 (repo
ledger clock). **No router contact, no writes outside the lane and
`/home/shibbityshwab/setmacorder/`, no git action, no vendor byte in tracked text.**

**Deliverables:** [FIRE-RECIPE.md](FIRE-RECIPE.md) (the fire), [TABLES.md](TABLES.md) (the
pins/values), [patches/0001-wifi-setmac-order.patch](patches/0001-wifi-setmac-order.patch)
(the 7-file source delta vs `wifi-two-cycle`), [tools/](tools/) (the host KAT, the plan
dumper, the KAT runner, the pin script), [evidence/](evidence/).

Grades: **[V]** asserted by this lane's KAT from the shipped sources, **[V\*]** committed
sibling-lane/bench datum, **[I]** inference, **[U]** needs a device read.

---

## 0. THE ANSWER (one paragraph)

The 2.4 GHz unicast-admission record is written by the **firmware's own** writer: the
key-0x0000 set_mac worker CA `0x840B4` takes its `u8[mctx+0x3E9] == 2` branch, builds the
12-byte record and calls **CA `0xF4744` only when `u32[mctx+0x4B0] != 0`** (lane
`wifi-class-route` REPORT §3.1). The fired `wifi-two-cycle` ladder posts the key-0x0000
frame at plan step 2, while the create's conditional bind has not landed (its own bind is
skipped and this lane's `bind_cycle` step completes it only later), so `u32[mctx+0x4B0]`
is still 0 and CA `0xF4744` is never called - the admission record only ever appeared via
the host-side workarounds (the `set_mac_twice` double-post and direct table writes). This
lane adds **one fail-closed parameter, `set_mac_post_bind` (default 0)**, and the 85-param
artifact `6f57531e…`: with `set_mac_post_bind=1` the driver repeats the SAME 36-byte
key-0x0000 frame **after** the `bind_cycle` step, with the live gate words read and
asserted (`u32[mctx+0x4B0] != 0`, `u32[mctx+0x4B8] == bandobj`, mode byte 2 through a
temporary window), and the mode byte restored to 0 before the 0x0065. The firmware's
writer then allocates the PKTRAM pool slot and links the entry into the MAC hash bucket -
so the PASS datum is a firmware-written admission row plus the client's auth arriving
(`rx_parse` subtype `0x0b`, the `+0xCC0/+0xCC1` counters) and hostapd authenticating.
Default 0 leaves the fired two-cycle artifact behaviour **byte-identical** (plan equality
over all 4096 knob combinations, no frame, no device write, no dmesg line).

---

## 1. The firmware path this lane drives [V\*]

Decoded instruction-level by lane `wifi-class-route` (REPORT §3.1-3.2) from the pinned PD4
image; this lane reproduces only the host-side messages and reads, never a firmware byte:

* **CA `0x840B4`** is the key-0x0000 (g0-id1) set_mac worker. It writes the 6-byte MAC
  into `[VAP]+0` (`VAP = u32[mctx+0x190]`) and branches at `0x840E4` on
  `u8[mctx+0x3E9]` (the create-mode byte, sole writer the key-0x0064 create continuation
  CA `0x44C6C`, from create-body byte 6):
  * `!= 2`: the SMAC chain-A identity encoder (CA `0xBD038`/`0xBC830`) - the
    beacon-compatible body6=0 configuration;
  * `== 2`: build the 12-byte record `{MAC[0..5], u16[VAP+0x522], 1, band, 0…}` at CA
    `0x8415C` and, **only if `u32[VAP+0x4B0] != 0`**, call **CA `0xF4744(bandobject,
    record)`**; else firmware log `0x25E` and skip.
* **CA `0xF4744`**: first-zero-bit allocator on the 16-bit slot bitmap
  (`CA 0x1ADA40`), writes the group-reverse MAC and the flags (bit0 VALID, bits1..2 band,
  bit3 = 1, bits4..15 the role) into the 16 × 12-byte pool (`CA 0x01067260`), hashes the
  MAC (`(mac[0]+…+mac[5]) & 0x1FF`) into the 512-bucket head array (`CA 0x01066A60`), walks
  the bucket to its last node, links the entry and sets VALID.

The two gate words are exactly the key-0x0064 create's conditional bind stores
(`CA 0x44BBC`/`0x44BC2`, decoded by lane `wifi-two-cycle`): `u32[mctx+0x4B0] =
u32[bandobj+0x1A00]` and `u32[mctx+0x4B8] = bandobj`. That is why the **ordering** is the
lever: the same frame means "identity only" before the bind and "identity + admission
record" after it.

## 2. The defect this rung fixes [V\* + V]

The fired `wifi-two-cycle` ladder (artifact `320cba6c`, 84 params) keeps the original
create-first order and runs the `bind_cycle` step late (after the 0x0006 interval re-stage,
immediately before the 0x0065). Its plan posts **`vap_set_mac` at step 2**, i.e. before the
bind: the worker's record branch (if it were armed) would hit `u32[mctx+0x4B0] == 0` and
firmware log `0x25E`. The D1 lane's read-only probe on such a boot shows the same state
(`vap_wait_valid: create-continuation gate TIMEOUT … perlink=0x00000000 gate3e9=0`). The
admission rows that have appeared on the bench so far were made by host-side machinery:
the `set_mac_twice` double-post (which opens the mode byte and re-posts at the early step)
and the direct host table writes of the earlier lanes. The firmware's own writer has never
been given an open gate at a set_mac post time.

## 3. The rung [V]

### 3.1 One new step, after the bind

`set_mac_post_bind=1` adds plan step **`vap_set_mac_bind` directly after `bind_cycle` and
immediately before `vap_start_g0`** (16-step plan, TABLES T3). The early `vap_set_mac`
stays: it is the vendor's post-create identity message and the chain-A/beacon path
(`mode=0`), exactly what the H1 beaconing fire used. The new step:

1. resolves the module context (`module-table slot0 + module*4`, table base low16), the
   band object (`CA 0x15CA08 + 0x1B68*band`) and the VAP object (`u32[mctx+0x190]`);
2. reads the live gate values `u8[mctx+0x3E9]`, `u32[mctx+0x4B0]`, `u32[mctx+0x4B8]`,
   `u32[bandobj+0x1A00]`, `u16[mctx+0x522]` and logs them (`set_mac_post_bind pre:`), then
   asks the pure `hi5622_vap_set_mac_post_bind_plan()` whether the record gate is open;
3. refuses (no frame, AP start aborts before the 0x0065) unless `mode ∈ {0,2}`,
   `u32[mctx+0x4B0] != 0`, `u32[mctx+0x4B8] == bandobj` and `b4b0 == published`;
4. opens the create-mode byte to **2** through the existing gated firmware-RAM RMW
   (`hi5622_fw_ram_write()` on `u32[mctx+0x3E8]`, byte 1) and verifies the readback - the
   same h2-proven window mechanics the `set_mac_twice` lane used;
5. builds the SAME 36-byte frame with the same builder and posts it through the single
   wire path (label `vap_set_mac_bind`, one extra `(*posted)++` so the dmesg step labels
   stay aligned);
6. bounded-waits 200 ms on the allocator bitmap, then reads the pool row + bucket and
   compares them with the expected group-reverse encoding (`record=PRESENT/ABSENT`,
   `row=MATCH/mismatch`, `link=OK/mismatch`);
7. restores the create-mode byte to 0 **before the 0x0065** and verifies the readback; a
   restore that does not land aborts the AP start (a persistent mode 2 is the proven beacon
   suppressor).

No host write touches the admission table: the row/link are the firmware's own CA `0xF4744`
stores; the driver only reads them back. The temporary mode-2 window is the one RAM write
the route needs, and it is undone before the next plan step.

### 3.2 Why the mode byte comes from a temporary window, not `vap_add_body6=2`

The create continuation writes `u8[mctx+0x3E9]` from create-body byte 6; the vendor's
create body carries 2. Our H1 beaconing line keeps byte 6 = 0 because a persistent 2 was
proven to suppress the 2.4 beacon (lane `wifi-fw-admit` D1: "body6=2 flips the mode for
every reader and the PD4 beacon dies with it"). The h2 fire then proved the temporary
window + restore. So this rung **refuses `vap_add_body6=2`** (and refuses
`set_mac_twice=1`): the fire line keeps the H1 line's `vap_add_body6=0`.

### 3.3 Default inertness and fail-closed surface [V]

* `set_mac_post_bind=0` (default): no code path, no device write, no dmesg line; the plan is
  **byte-identical** to the wifi-two-cycle plan over all 4096 knob combinations
  ([evidence/06-plan-equivalence.txt](evidence/06-plan-equivalence.txt)).
* `>1`, or `1` without `vap_set_mac=1`/`beacon_static=1`/`vap_two_cycle=1`, or with
  `vap_add_body6=2`/`set_mac_twice=1`: **REFUSED before any frame** (`start_ap` gate).
* Every runtime refusal aborts the AP start **before the 0x0065**; the record's absence after
  the bounded wait is evidence, not an abort (the boot still yields the auth datum).
* A pre-existing VAP base or a host-side restart performs the step as a logged SKIP (no
  create in that call, no new record; the live VAP keeps its identity).

## 4. What was built [V]

The tree is a copy of the fired `wifi-two-cycle` tree
(`/home/shibbityshwab/twocycle/build/tree-twocycle`, artifact `320cba6c`, 84 params) in
`/home/shibbityshwab/setmacorder/build/tree-setmacorder`. The delta is exactly 7 files,
Kbuild unchanged (no new object; 58 CC):

| file | change |
| --- | --- |
| `hi5622_scan.c` | the parameter, counters, the fail-closed start_ap gate, the armed banner, the plan call argument, the `hi5622_scan_post_set_mac_post_bind()` step + its call site after `bind_cycle`, the admission readback, the sysfs status line, the `vapstart_frames.h` include |
| `hi5622_scan_logic.{c,h}` | the new enum step `HI5622_BEACON_STEP_VAP_SET_MAC_POST_BIND` (16), `HI5622_BEACON_STEP_MAX` 17, the plan parameter + emission, the step name `vap_set_mac_bind`, the `hi5622_vap_set_mac.h` include |
| `hi5622_vap_set_mac.{c,h}` | the parameter contract `hi5622_vap_set_mac_post_bind_check()`, the pure gate `hi5622_vap_set_mac_post_bind_plan()` + verdicts, the admission hash/bucket/row/encoding helpers, the status line |
| `vapstart_frames.{c,h}` | the read-only `hi5622_vap_add_body6_get()` accessor for the fail-closed gate check |

Artifact: `/home/shibbityshwab/setmacorder/artifacts/hi5622_wifi.setmacorder.ko`,
sha256 `6f57531ee43d1f3fd7e4ea2914f541574b341b6bc0c3eb396bc89b973830d966`, 447,728 B,
**85 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, depends `cfg80211`; pins
[TABLES T1](TABLES.md#t1-artifact-pins-the-fire-artifact).

## 5. Verification (host-only, no device) [V]

* **clean OpenWrt 6.18.60 build: 0 warnings / 0 errors / 58 CC** - full log
  [evidence/01-clean-build.log](evidence/01-clean-build.log), env
  [evidence/00-build-env.txt](evidence/00-build-env.txt);
* **host KAT 44/44**, `-Wall -Wextra -Werror`: the parameter gates; an exhaustive 2^14 plan
  matrix (presence/position/uniqueness, early identity step stays before the bind, the
  0x0065 immediately follows the new step); the gate values (open = mode 0/2 + b4b0!=0 +
  b4b8==bandobj + b4b0==published; every other state refuses with the documented errno);
  the admission row addresses/encoding vs the class-route committed values; the status
  line; the bind-cycle contract - [evidence/03-kat.txt](evidence/03-kat.txt);
* **KAT runner 23/23** incl. the source wiring and the line-order proof
  `bind_cycle call < post-bind set_mac call < 0x0065 post` -
  [evidence/04-run-kat.txt](evidence/04-run-kat.txt);
* **pins: ALL GATES PASS** (85 params, prior params kept, vermagic, 0 warnings, 58 CC,
  deterministic rebuilt module, plan equality, post-bind step only in the armed plan dump,
  exact 7-file source delta) - [evidence/07-pins.txt](evidence/07-pins.txt);
* **tracked-patch reproduction**: the 7-file patch applies CLEAN to a fresh copy of the
  two-cycle tree and rebuilds the **byte-identical** slim sha
  `6f57531e…` - [evidence/08-reproduce.txt](evidence/08-reproduce.txt).

The bench verdict itself is pending: this lane does not fire. [FIRE-RECIPE.md](FIRE-RECIPE.md)
is the one-boot plan; its PASS is the firmware-written row + the auth delivered + hostapd
authenticated.

## 6. Falsifiers / limits

* The causal claim "the CA `0xF4744` row is the unicast admission the MAC searches" is
  **[I, strong]** in the sibling lane (only per-address MAC table, hash-indexed, never read
  back by firmware). This lane's PASS/fail on the client auth is the bench test of it.
* The `[VAP+0x4B0]` gate value is read from the module context the *driver* resolved
  (module-table slot0/base). On a boot whose slot/base derivation drifts, the driver's own
  `set_mac_post_bind pre:` line prints the live mctx and the host phys to read; the fire
  recipe uses that line, not a static address, whenever they disagree.
* The mode window is a RAM-only write (power-cycle undone) through the existing region-5
  helper; if the readback does not confirm 2, no frame is posted.
* The expected row/bucket addresses are the class-route lane's committed values for the
  bench MAC `02:00:68:69:35:01`; a different AP MAC shifts the bucket (the driver computes
  and logs the live bucket CA and compares it with the row it found).
* If the bench shows the record PRESENT and the row MATCHing but the client's unicast auth
  still not delivered, that is the class-route M2 verdict (SMAC hard comparator), not a
  failure of this rung's mechanism; the decision table in the fire recipe says how to
  record it.

## 7. Reproduce (host-only)

```
TREE=/home/shibbityshwab/setmacorder/build/tree-setmacorder \
BASE=/home/shibbityshwab/twocycle/build/tree-twocycle \
WORK=/home/shibbityshwab/setmacorder \
    opensource/docs/incoming/wifi-setmac-order/tools/run-kat.sh
TREE=... BASE=... WORK=... opensource/docs/incoming/wifi-setmac-order/tools/pin.sh
# or from the tracked patch:
cp -a /home/shibbityshwab/twocycle/build/tree-twocycle /home/shibbityshwab/setmacorder/verify/t
cd /home/shibbityshwab/setmacorder/verify/t
patch -p1 < <repo>/opensource/docs/incoming/wifi-setmac-order/patches/0001-wifi-setmac-order.patch
/home/shibbityshwab/setmacorder/tools/build.sh   # TREE override, KDIR/STAGING_DIR as pinned
```

## 8. Provenance / writing-rule compliance

Inputs: the fired `wifi-two-cycle` tree and artifact (local, gitignored), and the committed
lanes `wifi-class-route` (the CA `0xF4744` decode, the table addresses/encoding),
`wifi-two-cycle` (the bind stores and the ladder), `wifi-double-setmac` (the temporary
mode-window mechanics), `wifi-fw-admit` (the create-mode byte and its beacon effect),
`wifi-vendor-order` (the H1 fire line and the measured role-0 row). No vendor source,
object code, firmware byte, calibration value, MAC or secret is reproduced in tracked text;
the module, the tree and the unstripped artifact stay local under
`/home/shibbityshwab/setmacorder/` (the lane's own directory), and the tracked patch is
this lane's own clean-room source. No router contact, no flash, no `mem-entries.md`/
`STATUS.md` edit, no git action.
