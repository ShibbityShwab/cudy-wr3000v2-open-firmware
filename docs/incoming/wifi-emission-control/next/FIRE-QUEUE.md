# THE NEXT FIRE QUEUE (2026-12-02, HOST-ONLY PREP) - the Mode-B decode's staged experiments

**Status:** the queue RAN at the bench on 2026-12-02 (attended; five fires; lane REPORT §277 and
`next/trackA/A8-bench-session.md`). **Q1 is CLOSED as a valid negative** (the stock identity path is
not the gate), and two more candidate levers are closed (the auth-block gate bypass and the host
filter removal). **PHASE 3 (host-only, 2026-12-02 21:25) then decoded the drop to the CPU0 forward
block's final class-object tail gate (lane REPORT §278, `next/trackA/A9-post-snapshot-decode.md`),
built the read-only `authclass` class-state probe (A11, patch 0005) and relaxed the TrackA
interlock (A10, patch 0004).** The CURRENT next work is the L1-L4 staging in the last section.
Every item is attended (a human at the router), with the recovery door armed first.

## DECISION PACKET (frozen 2026-12-03 16:06, real clock) - Fire A + P2 in one attended session

**This is the only fire plan that is current. Older sections are history.**
Prereqs (all must PASS before the first read): `tools/bench-link.sh` PASS; recovery door READY
(`tools/recovery-card.sh`); `tools/check-init-shadow.sh` PASS; one cold boot (uptime < 300 s), one
module load; `KEEPALIVE_MS=0`; bench operator present. Record the evidence class of the run
("on-air" if the client's auth is captured: DA=02:00:68:69:35:01 subtype 0x0b; else "box-side only").
The probe-audit verdict (`build/audit/probe-audit.md`) must be folded in before the fire.

### Fire A - read-only, any boot class (highest information, zero writes)
1. Deploy the current module (6dfda93d... / deploy b1f4790d...) - NOTE: never fired yet; this is its
   first hardware use. Stock-parity config as in the last accepted line.
2. Pre-client reads (read-only): `rx_attrib`; `authuser`; `authclass`; `poststate` (all rows,
   including the new smac/mask/saved/state/worklist/smacother/template rows); filter/gate bytes
   **0x407C40F0** (expect 0x01), 0x407C4120 (old address, for the record), and the other three
   log-filter gates **0x4082A000 byte0/byte1 and 0x4082A03B byte3** (a null store read is
   uninterpretable without all four; A14 section 12.5); log-store triage **0x407D01B4/B8/BC**
   (head/tail/current-chunk; if chunk != 0 and list non-empty, dump the chunk payload and parse with
   the A14 section 12.6 recipe); PKTRAM admission: bitmap **0x40865A40**, hash bucket for the AP MAC
   sum 0x109 at **0x4023EE84**, and the pool as **16 slots x 12 B = 0x4023F260..0x4023F31F** (the
   firmware says 16 slots - the driver's HI5622_ADMISSION_SLOTS=128 can false-positive; the rung
   build/lineA-box.sh now prints all 16 slots, sha 3a7b4b3d...).
3. Client window: pinned client connects to cudy-ap-test; capture supplicant log (SME auth attempts)
   and, if a monitor radio is available, the on-air auth.
4. During-window poll (tight loop, read-only): log-store triage words + cc0/cc1 + lastauth; after the
   window: the full pre-read set again, plus `poststate` (checks whether +0x50/state change after
   auth - reverse causality).
5. PASS/FAIL: entry witness (lastauth snapshot) present -> R1/R2/R3 read from poststate; absent ->
   W1/W3 still open but P1 data (filter/logs/admission) narrowed. Any read fault or page alarm ->
   STOP, record, teardown.

### P2 - host-side admission fire (only with owner approval; fresh boot)
Config: accepted line + **`SET_MAC_TWICE=1` alone** (module param; the line already uses
vap_set_mac=1, beacon_static=1, vap_add_body6=0, vap_two_cycle=0). **`ROLE_TEMP_WRITE=1` is NO-GO**
(probe audit: the firmware copies the band byte u8[perlink+1]=0x4082CBF1 into admission-entry band
bits, not a role; the role field comes from a dead writer; arming it would tag the 2.4 GHz record
band=1). `VAP_WAIT_VALID` stays off. Same read pack as Fire A.
PASS = the client's auth reaches the host AND the client associates (or at minimum the lastauth
entry witness appears where the accepted line shows none); FAIL = no change (closes the
record/role axis); INVALID = no client scan/on-air proof. Revert: reboot (params are load-time);
stop on AP-start refusal, page/mask anomaly, or module fault.
### Probe-audit verdict (independent, 2026-12-03, folded in)
Patches 0002-0010: read-only / no-new-param / bounds+alignment+primitive usage OK; patch 0010's
addresses were re-derived from the pinned firmware and are correct (first look - never fired).
Fire A gaps fixed: 3 extra log-filter gate bytes, the hash bucket, 16-slot pool read (rung updated,
sha 3a7b4b3d...). Known risk: `rx_attrib` predicted worst case can exceed PAGE_SIZE with >=4-5
allocated user rows (truncation only; vscnprintf bounded; live 3,617/3,894 B).
Record in `BENCH-LOG.md` (one line) and update `DECISIONS.md` D1/D5.

### Fire C (optional, separate packet) - firmware cave or mode-word RMW
Only if the owner authorizes after Fire A/P2 results. The cave design is not implementation-ready
(needs the S9/E5 fix + lint/qualification boot, >=2 boots). The mode-word RMW is withdrawn (false
premise) and would be a last-resort shot on a verified WORK-type2 boot only.

## AUDIT CORRECTIONS (2026-12-03, adversarial audits) - READ BEFORE THE NEXT FIRE

Two independent adversarial audits (claims/evidence + technical) ran on 2026-12-03. Summary of what
changes for the bench line:

1. **The staged mode-word RMW (old Option B) is WITHDRAWN.** Its premise was wrong: both entry boots
   (round259, round268) read the WORK-type2 mode word 0xF3BD027B, exactly like the no-entry boots;
   IDLE 0xF3BF037B is the not-started value (invalid round258 boot, band1). Do not write band0+0x50.
2. **The strongest untested host-side lever is the pre-stamp admission surface**, and the current
   module already carries three never-fired admission mechanisms: **set_mac_twice=1** (chain-A pair
   + record branch + admission readback), **role_temp_write=1** (role 0x000B record), **
   vap_wait_valid=1** (ordering wait + admission probe). Every accepted-line fire ran
   set_mac_twice=0. New staged fire **P2** = arm set_mac_twice=1 + role_temp_write=1 with the P1
   read pack. Possible finish with NO firmware patch; needs the owner's go-ahead (start composition
   change).
3. **P1 = one read-only fire, zero writes, highest information:** read the CORRECTED filter bytes
   (0x407C40F0 and 0x407C4120 - the earlier "filter off" used the wrong one; 0x407C40F0 = 0x01 =
   enabled), poll the log-store head/tail/chunk DURING the auth burst and parse it (A14 section
   12.6), read the PKTRAM admission pack (0x4023F260 / 0x4023EE84 / 0x40865A40), poststate/
   rx_attrib pre/during/post, and if a phone client + host monitor can be validated, capture the
   client's auth on air (the lane's standing precondition).
4. **The cave (old Option C) is NOT implementation-ready:** the S9/E5 hook destroys the route
   register before its comparison; needs a BL-based trampoline fix + lint/qualification boot; budget
   >=2 attended boots. Do not schedule it as "one boot".
5. **The bench artifact is stale:** the Phase-6 probe module (b1f4790d) has never been fired; the
   last fired module is 0a8fc835 (round274). P1 needs a deploy + first hardware use of the new rows.
6. **On-air precondition:** the decisive no-entry/entry runs never captured the client's auth on air
   (single-radio host); client-side supplicant logs show the SME requested auth. Record which
   evidence class is available on every future fire.
7. **"Host side exhausted" / "~95% done" / "two-layer causal map" are withdrawn** as proven claims;
   see WHERE-WE-ARE.md sections 4-5 and 11.

## The standing precondition (every fire from now on)

1. **On-air precondition [V]:** a fire that interprets box-side silence must first capture the
   client's auth on air - a frame `DA=02:00:68:69:35:01`, subtype `0x0b`. Without it the run is
   **INVALID**, not negative (lane `wifi-class-route` round-87 revision; B1 §9).
2. Recovery door READY (`tools/recovery-card.sh`), `tools/bench-link.sh` PASS,
   `tools/check-init-shadow.sh` PASS, one cold boot (uptime < 300 s, module unloaded), one module
   load, no rmmod.
3. Never write CA `0x400392f0`; never read the RC misc window `0x10161000`; no vendor blobs in
   tracked text; the ledger is append-only.
4. `KEEPALIVE_MS=0` for every association-reading fire: the wrapper's default keepalive posts a
   canned 30-B auth frame every 5 s that contaminates grep-based auth readouts (A3).

## Q1 - the stock identity rung (Track A) - the one capture-proven stock path never validly tested

Why: the stock posts key-`0x0000` set_mac exactly once per VAP with the create-time mode byte 0,
taking the chain-A branch (pair A **and** pair B). The accepted line posts it twice and
RMW-writes firmware RAM `u8[mctx+0x3E9]=2` to take the admission-record branch. Round 247 ran
`SET_MAC_TWICE=0` but was a class-A variance (no client frames), so the stock path is untested,
not refuted. Coded as `stock_setmac_once` (interlock + probe only; no new frame, default
byte-identical).

```
W=build/linux-kbuild/waves/round258-stock-setmac-once \
STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=1 \
CLIENT=1 CLIENT_EARLY=1 KEEPALIVE_MS=0 D2H_KICK_S=2 \
bash build/assoc-final-fire-lineA.sh
```

* module: **BENCH-SESSION artifact** - tree sha `66a46cb7...` (1,868,564 B, 93 params), deploy strip-debug `8002c046...` (537,284 B), patches `0002-rx-attrib-instrument.patch` `74eae4e8...` + `0003-authuser-probe.patch` `3792f1e3...` (3,983 B, 84 lines, 1 file), KAT 116/116 + 75/75 + 85/85, two identical clean builds. The tree also carries the A5 rung; the changes are additive read-only instrumentation only. It supersedes the plain A5 pin `138553e8...`/`65137ebd...` and the interim phase pins (`ec178fd8...`/`2f1fc652...`/`b467afed...`, and the phase-2 `c7ca788a...`/`74eae4e8...` as the deploy pair).
* **Q1 STATUS: CLOSED 2026-12-02 (VALID NEGATIVE) - the stock identity path is NOT the gate.** With `SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=0` the AP started and BOTH chain pairs read `0x00000200/0x68693501`, yet the client's 3 auths timed out and `auth30=0`; the last-auth snapshot (block entry witness) = the client's MAC. Do NOT re-run Q1; the frontier is the CPU0 auth block (lane REPORT §277, `next/trackA/A8-bench-session.md`).
* **fire line:** `AP_MLME=1` (the accepted default in-driver MLME) - do not override it in Q1; the census is wired to work on that path.
* **PASS:** `mgmt RX delivered` subtype `0x0b` and/or `ap-mlme wire: auth_rsp_tx>0 / rx queued>0`,
  hostapd `authenticated`, post-read `gate3e9==0`, band0 chain pairs
  `0x403FA0EC/F0/F4/F8 = 0x200/0x68693501`, admission bitmap `0x40865A40` = 0.
* **FAIL:** probes only, zero subtype `0x0b` - the stock identity path is not the gate; the
  frontier is Q3/Q4.
* **INVALID:** class-A boot at the AP start (the round-247 failure mode) or no client auth on air.
* **Rollback:** omit `STOCK_SETMAC_ONCE` (default 0 = historic line).
* Full detail: `next/trackA/A5-stock-setmac-once.md` §6.

## Q2 - the two zero-cost discriminators in the same boot (Track A / Track C)

**T2 - the g1-id13 size census (now in the driver counters, no UART needed):** after the
pinned-client auth burst read `cfg80211_status` (the `mgmt:` line) and look at
`id13_events auth30 probe191 b24_39 b40_79 b80_159 b160_511 b_other min_wire max_wire`.
Verified facts (V-ADDR/V-I1): `wire_len = 60 + 802.11 frame_len`, the archive holds **24 distinct
id13 wire totals**, and a 30-B frame (wire_len 90, `auth30`) is **auth-SHAPED only** - it can also
be a 30-B auth response or the canned keepalive class, so a counter is a **localiser, not proof**
(keep `KEEPALIVE_MS=0` and the on-air observer precondition). Interpretation: a non-zero `auth30`
in the client's auth window means the firmware delivered an auth-shaped frame to the host - then the
break is host dispatch/parse, not the MAC; ZERO `auth30` keeps the frontier at the MAC/SPLIT.
`probe191` is a **sample** class, not "the probe class" (probe frame sizes vary). UART cross-check
(optional): `grep -aE 'hdr g=1 id=13' <uart log> | grep -oE 'total=0x[0-9a-f]+' | sort | uniq -c`.
(T3 - a raw per-event id13 FC/SA audit behind a default-off `rx_audit` param - is queued only if
`auth30` shows events but no subtype `0x0b`.)

**T1 - the AP_MLME=0 A/B control:** `AP_MLME=0 KEEPALIVE_MS=0 CLIENT=1 CLIENT_EARLY=1` on the same
module (default params). PASS = an auth response is generated (hostapd `authenticated` or
`auth_rsp_tx>0`); FAIL = unchanged (the delivery failure is independent of the SME mode).
Full detail: `next/trackA/A3-regression.md` §3.

## Q3 - the read-only attribution pass (Track B + Track C) - one boot, no writes

Why: localise Mode B in one attended boot without guessing. **Phase 2 made this one read**
(the instrument is in the module, everything is read-only, no `bar0read` helper needed):

1. **The single attribution read (Q3.1-Q3.3, Q3.5):**
   `cat /sys/bus/pci/devices/0000:00:00.0/rx_attrib` after the pinned-client auth burst, plus the
   existing `cfg80211_status`. It prints the B2 last-auth snapshot + gate, the B1 filter/mode/RX-mode
   pack, the C1 counter ladder and the C2 registration words with all expected values inline.
   Interpretation: **snapshot SA == client MAC + a recent ts + gate `0x02`** -> the auth passed the
   SPLIT/class gate and reached the host-route mgmt processor (`0x8F77C`), i.e. the loss is
   post-SPLIT (then the A7 Q3 counters say where); **zero/stale snapshot** -> the MAC stamp/route
   kept it off the host path (Track A/observer owns it). Any ZERO/OUT-OF-RANGE band object/rxctx/
   chain/table means the window/boot state is wrong - do NOT read those as data. V-ADDR/V-I1 read
   rules: the band-object **head word has NO expected value** (only `rxctx@+0x1A00` expects
   `0x174BF0`); the **control REGISTER** `0x40080800` has no expectation (the pointer word
   `u32[rxctx+0x2CC]` is the one expected to be `0x40080800`); band1 rows are `[informational]/[U]`
   (the VAP is band0-bound; zero = "not bound"); honour the `SNAPSHOT CHANGED - NOT trustworthy`
   flag; SKIPPED/UNEXPECTED base rows mean no reads were taken.
2. **Firmware log ring** during the auth burst: the builder gate codes `0xA6A` (class {0,3}
   drop-all), `0x984` (mgmt class != 1), `0x49F` (dest NULL), `0x6FC` (route-8 D2 gate). Which code
   appears names the exact drop. (UART read-only; Q3.4 remains UART-only.)
* Full detail: `next/trackA/A7-rx-attrib-instrument.md` (the instrument + expected values),
  `next/trackB/B1-mac-filter.md` §9/§13.3, `next/trackB/B2-rx-classify.md` §probe,
  `next/trackC/C1-writer.md` §7, `next/trackC/C2-intc.md` §7.

## Q4 - the H2D regwrite experiment (Track A-6) - only if grounded

The H2D key-`0x014D` carrier is a generic firmware register/debug-write (`hmac_config_reg_write`
-> firmware worker `CA 0x42284` -> `*(u32*)addr = value`). If `next/trackA/A6-h2d-regwrite.md`
shows a safe, allowlisted MAC-block write (the only plausible target: the class/fwd source
`0x400002CC` before the SMAC RX init template packer consumes it, or an RX-mode word), the
fail-closed rung is: one-shot post behind a param (default off), hard address allowlist, never CA
`0x400392f0`, never the forbidden windows, read-only verification only. This is the one host-side
lever the register census leaves open (A4). Otherwise drop it.

## Q5 - the corrected auth-gate guard (Track B-2) - WITHDRAWN as designed

**Do not stage the `b2_auth_gate_11k` rung** (verifier V-B2): the H2D table pairs keys as
`{u16 key; u16 pad; u32 handler}`; key `0x02C2` is the 802.11k switch (worker `0x427D0`, VAP
`+0x59` bit0), while the `chip+0x501` bit1 auth-gate is set by **key `0x0FDC`**
(`hmac_config_set_auth_attack_en` -> worker `0x84A44`). The `0x8F77C` auth block is a
pass-through additive filter (only SA+seq duplicate within 5000 ms and a per-user rate drop; a
short auth bypasses it entirely), so clearing the bit cannot restore a first auth dropped
upstream. Only if Q3's corrected snapshot (`0x408164CC`) shows the auth reached `0x8F77C` is a
default-off one-shot key-`0x0FDC` body `{0}` experiment even meaningful (predicted low value).

## Q6 - the class-register pre-release write (Track B-1/A-4) - low priority

Read `0x403B82A8/0x403B82C4/0x403B82CC` after the reset pulse and before firmware release; write
class = 1 only if the getter path is unambiguous and the read does not already show 1; read back
and stop if the write does not take. Host RMW attempts after boot were write-ignored (2026-11-28
14:20); this is the only timing not tried. Low priority until Q1-Q4 return.

## The decision table for what a negative looks like

* Q1 FAIL + Q3 route-8/firmware-silent -> the MAC classification is the wall: Q4/Q6 are the only
  host levers; if they fail, the frontier is firmware/MAC-owned (documented ceiling).
* Q1 FAIL + Q3 last-auth snapshot advances -> the CPU0 forwarding block is the wall: Q5.
* Q2 shows a 90-B id13 event -> the firmware delivers auth; the wall is host dispatch/parse
  (T3 logging-only audit, then a driver fix).
* Q1 PASS -> the stock identity path was the missing host-side state; the association follows.

## CLOSED AT THE BENCH (2026-12-02; valid negatives - do not repeat)

| lever | run | result |
| --- | --- | --- |
| Q1 stock identity composition (`SET_MAC_TWICE=0`, interlock off) | round259 | AP OK, BOTH pairs `0x00000200/0x68693501`, client 3 auths timed out, `auth30=0`, last-auth snapshot = client MAC -> the auth ENTERS the CPU0 block and is consumed |
| clear the `0x8F800` auth-block gate (`chip+0x501` bit1; AUTHGATE=1 instrument) | round261 | RMW verified `0x01000201 -> 0x01000001`; `id13_events=4 auth30=0` (4x action 353 B), last-auth snapshot ZERO -> bypass does not deliver |
| drop the host `0x02EA` mgmt-filter post (`MGMT_FILTER=0`) | round263 | `filter_posts=0 filter_bitmap=0 id13_events=0`, block entry witness gone -> the posted host filter is load-bearing |
| the `stock_setmac_once` interlock | round258 | INVALID pre-post refusal (`per-link[+1]=0x4B`) - the interlock's role-byte check false-positives on a real boot; relax it to log-only before reusing it |

## THE CURRENT NEXT WORK (host-only, no bench): the CPU0 auth-block post-snapshot tail

The block writes its last-auth snapshot on entry (`0x8F90E-0x8F954`) and the client's auth then
leaves through the general tail (`0x8F82E -> 0x8FAC8 -> 0x8FEBC`), the same path probes traverse,
without producing a host event. The user record is untouched (probe 0003), so the block's
attack/rate/duplicate exits did not run. Decode the tail forward from `0x8FEBC`: the `0x502E4`
call, the forward-flag clears, the append condition - then name the exact condition the clean-room
host state does not satisfy. Only after that decode is a new bench lever worth building.

Tools available for it: `next/trackA/A8-bench-session.md` (this session's evidence and pins),
`next/trackA/A7-rx-attrib-instrument.md` (`rx_attrib`), and the probe build pins in the table
above. The fw-admit L-ring addresses did NOT decode on this image (no `0x17E` magic; L-cnt read
`0x02`) - do not rely on that ring without re-validating it.

## PHASE 3 STAGING - THE NEXT ATTENDED FIRE (2026-12-02 21:25)

Artifact for any next fire: module `1b347abf...` (1,872,628 B, 93 params), deploy strip-debug
`19936416...` (539,380 B), patches 0002 `74eae4e8...` / 0003 `3792f1e3...` / 0004 `d15adc9a...` /
0005 `673096c6...`, KAT 116/87/85, rung `ce7fc871...` (dumps `authuser` + `authclass` right after
the AP start). The decoded answer and its evidence are `next/trackA/A9-post-snapshot-decode.md`.

* **L1 - confirm the mechanism (read-only, zero risk; CAN RIDE ANY FUTURE FIRE).** In the same
  boot as an auth burst read `cat /sys/bus/pci/devices/0000:00:00.0/authclass` (and `rx_attrib` +
  `cfg80211_status`). **RESULT 2026-12-02 22:15 (round268, after a longer power-off): with the entry witness PRESENT (lastauth = client MAC) the class-00 object read `type=2 state=1` - the tail-gate predicate was FALSE, so R1 is FALSIFIED: the A9 final tail gate is NOT the drop. Earlier attempts (rounds 264/265/266/267) were class-C boots where the auth was not routed into the block at all (the boot-class hypothesis is dead: round268 is class C and DID route it). Next work is HOST-ONLY: find where the forward flag is cleared / the append skipped (0x908E4 continuation, caller sl/r6 gating, post-enqueue D2H stall) with a new read-only enqueue/flag instrument; L2/L3 moot until then, L3 staged/unauthorized.** The attribute itself works and the full class
  table was captured, but all three runs were CLASS C and the last-auth snapshot stayed ZERO (the
  auth never reached the block on class-C boots; probes were delivered) - so R1 is PENDING a
  class-A boot.** Refinements from the live table: the class-0 object IS the module ctx
  (`type=2 state=1 bmp=0x3c15` on those boots; `0x3c15` is the ap_mlme post while the census
  `0x2810` is the driver's own last post) and NO object had `type==2 && state==0`. On a class-A
  boot: PASS/confirm = the dispatched class reads `type==2 && state==0` (the exact tail-gate drop
  predicate at CA 0x9148C-0x9149C); Falsify = `state in {1,2}` -> the next instrument is a
  flag-store trace, not L2/L3.
* **L2 - the host config message (only if L1 confirms).** The CPU0 image has the class-object
  transitions 1->2 (FUN_961E0) and 2->1 (0x4B9xx) but NO 0->1 writer: the clean-room start_ap is
  missing a host message that starts the management class. Find it by diffing the vendor H2D
  surface (A1 census) against the clean-room posts, add it behind a fail-closed param, target
  observable `id13 auth30=1`.
* **L3 - decisive causal test (firmware-patch decision required; STAGED, NOT AUTHORIZED).** Patch
  the firmware blob at file offset `0x51497: 0x00 -> 0xFF` (`cmp r7,#0` -> `cmp r7,#0xFF` at CA
  0x91496) so the tail-gate drop is unreachable; deploy as a new fw blob and run the standard
  attended fire (recovery door armed). Expected: `id13 auth30=1` with the client still timing out
  at the SKB-ACK ceiling; if it does not deliver, R1 is dead and the flag-store instrument is next.
  Alternative same-effect patch: file `0x5149C` retarget `b.w 0x8FA16` -> `0x8F9B6` (encoding
  round-trip verified in A9). Requires the owner's explicit go-ahead.
* **L4 - sibling patch (only if L1 shows `type==2` but `state!=0`).** File offset `0x5148F: 0x02
  -> 0xFF` (`cmp r3,#2` at 0x9148E).

## PHASE 4 STAGING - THE ONE-BOOT ENQUEUE DECISION (2026-12-02 23:35)

Artifact: module `b4505cc6...` (1,879,068 B, 93 params), deploy strip-debug `0a8fc835...` (543,224 B),
patch 0006 `c1906708...`; the rung does NOT yet dump `poststate` (add the `cat` in the fire, or read it
live after the client window as with the earlier probes).

WHY: Phase 4 decoded that the CPU0 forwarder passes the auth and the caller appends it (A12); the round268
bench datum was confounded because that boot's g1 channel was already dead at AP start. The remaining
candidates are all downstream: R1 enqueued-but-not-delivered, R2 undrained hcc queue0, R3 the g1 id13
post rejected at 0xBA17A.

WHAT TO RUN: one attended fire with the existing stock-identity configuration
(`SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=0 STOCK_PARITY=1 VAP_TWO_CYCLE=0 CLIENT=1 CLIENT_EARLY=1
KEEPALIVE_MS=0 D2H_KICK_S=2`), then ONE read of `cat /sys/bus/pci/devices/0000:00:00.0/poststate`
(plus `rx_attrib` and `cfg80211_status`) DURING the auth window (the readout is idle-safe; reading twice,
before the client starts and after the client window, gives the I1 delta).

DECISION MATRIX (normalize with the g1 id3 liveness counter in the same boot):
* g1 id13 accepted-post counter I1 **delta 0** while the band0 last-auth snapshot updates -> **R3**: the
  post was rejected at 0xBA17A; read the class00 dest nibble (+2) and the dest/group pointers.
* I1 **+1**, queue0 count returns to 0, D2H latch/shadow and `out1` stuck -> **R1**: enqueued but not
  delivered (transport/deposit/host-read); next work is on that stage (host drain obligations first).
* I1 **+1**, queue0 count stays > 0 (or notifier 0) -> **R2**: enqueued but never drained (TX-thread
  credit/notifier); next work is the hcc drain/credit side.
* If the snapshot does not update at all, that boot did not receive the auth (the known timing variance:
  check the g1 id3/id1 liveness and retry on another boot).

No writes, no firmware patch. L2/L3 from Phase 3 remain moot until this read lands; L3 (the one-byte
firmware patch `0x51497`) is still staged and UNAUTHORIZED.

### PHASE 4 BENCH STATUS (2026-12-02 23:55): four attempts, decision still pending

Rounds 269-272 all ran VALID with the Phase-4 artifact and gave clean `poststate` reads (instrument
live-validated: hcc/queue0/notifier/class00/D2H/out1 all as decoded; g1 id3 liveness moving), but
none produced the auth-entry witness (lastauth ZERO, `auth30=0`; classes C/A/A/C). `g1id13_stats`
read a boot-fixed baseline of 17, so its delta is untested. **The entry-witness variance is the
blocker to the decision:** the auth entered the `0x8F77C` block on only ~3 of ~10 boots this
session (259/262/268), independent of the boot class. The fire recipe below is unchanged; the only
requirement is a boot where the last-auth snapshot updates (read it live before/after; if it stays
zero, record the boot as non-interpretable and retry).

### FIFTH ATTEMPT (round273, 2026-12-03 00:41) - five no-entry boots, longer power-off hypothesis

Round273 was VALID class A with a clean `poststate` read but lastauth ZERO (`auth30=0`; one 116-B
probe request delivered). Rounds 269-273 are five consecutive no-entry boots, all QUICK power
cycles, after round268's entry witness (which followed a minutes-long power-off). Working
hypothesis: the entry witness correlates with a LONGER POWER-OFF interval, not the boot class or
cycle type. Next session: leave the box unplugged ~10 minutes, then cycle once and run the same
fire; check the live `rx_attrib` lastauth first, and only then read `poststate` for the decision.

### SIXTH ATTEMPT (round274, 2026-12-03 08:57) - overnight off, no entry witness: hypothesis REFUTED

An ~8-hour power-off did NOT produce the entry witness (VALID class C; lastauth ZERO, `auth30=0`;
`poststate` clean). Rounds 269-274 are six consecutive no-entry boots. The entry-witness variance
is unexplained by off-time, boot class or cycle type, and it is now the limiting bench problem.
On no-entry boots the MAC intake counters move and probes are delivered, so the gap is between
the MAC intake and the `0x8F77C` dispatch (the frame's class/route/forward-flag on the way IN),
not in the D2H side. Next-session options: (a) keep sampling the existing fire on fresh boots
until an entry witness lands (the decision is then one `cat poststate`); (b) host-only: decode
the intake-to-dispatch gap (the class/route decision for the received auth) and design an
instrument for it. The Phase-4 one-boot decision recipe itself is unchanged.

## PHASE 5 STAGING - THE INTAKE-TO-DISPATCH WITNESS (2026-12-03 14:20)

Artifact: the Phase-5 build (**built and verified**: module `80f871a0...` 1,880,968 B, deploy
`96c8eb2b...` 544,604 B, patch 0007 `09640764...`; KAT 116/87/85). The rung already dumps `authuser`,
`authclass`, the classgate3 class words and `poststate` right after the AP start (`ab68d79a...`). Live
no-entry baseline: item13=17, item20=item21=0, band0 VAP count=1, authgate=0x02.

WHY: A14 decoded the intake-to-dispatch chain. On no-entry boots the delivered g1 id13 frames prove
the class/Gmgmt/SPLIT!=8/fan-out gates pass, so the auth-specific candidates are (R1) the MAC-stamped
SPLIT route nibble == 8 sending the unicast auth to the firmware-local g1 id 0x14/0x15 report path,
and (W3) a pre-class drop. R2 (the auth-block gate chip+0x501 bit1 == 0) is REFUTED by direct read
(0x02 on a no-entry boot). R1's counters (g1 item[20]/[21]) read 0 after a fire with four auths.

WHAT TO RUN (one attended fire): the stock-identity config as before, then `cat` `rx_attrib` and the
extended `poststate` BEFORE and AFTER the client window (the rung gives the before rows; read after
the client window live).

DECISION LINES:
* lastauth snapshot updates + item20/21 delta > 0 -> **R1** (local-report path); the lever is
  host-side: consume the firmware-local g1 id 0x14/0x15 report (if it carries the frame) and feed
  the AP MLME - a driver fix, no firmware patch.
* lastauth snapshot 0 + item20/21 delta 0 + authgate 0x02 -> **W3/W1** (the auth is dropped at a
  pre-class gate or never decoded): the decisive technique is the A14 per-gate counter cave
  (firmware patch, attended decision), or a new read-only pre-class witness.
* if authgate reads 0x00 on some boot -> R2 would apply (force bit1 = the old AUTHGATE instrument
  sets 0; a set-1 mode would be needed) - but this was not observed on the no-entry boot read.

No writes, no firmware patch. The Phase-4 one-boot decision (post-append R1/R2/R3) remains staged
for the next entry-witness boot.

### PHASE 5 SECOND READ-ONLY ROUND (2026-12-03 15:10): W1/W3 separator = the log store

Witness map settled (A14 section 11): W4 = band0 lastauth + gate chip+0x501 (excluded on the no-entry
boot: gate 0x02, lastauth ZERO); W2 = positive-only via g1 item20 delta and/or the 0xBD738 formatter
stamp CA 0x171FFC (read 0 on the no-entry boot -> W2 unlikely; u8[user0+0x3D]=0x04 so the item20
report was not disabled); W3 = log-only gates; W1 = only narrow cc0/cc1 pre/post deltas. The
identity hypothesis is REFUTED (band0 chain pair A and pair B both programmed on the no-entry boot).
No per-frame-family RX counter exists, so the read-only W1/W3 separator is the **log store**: 25-byte
gate records at the chunk queue object base 0x117C00 (+0x5BC/+0x5B8; not the 0x1181CE ring). The
decoder is delivering the layout+parse recipe; the next action is a read-only read on the still-up
no-entry boot (if the queue still holds the fire's records, it names the gate without a fire).
Fallback: the FC-keyed counter cave (firmware patch, attended decision).

### PHASE 5 LOG-STORE ATTEMPT (2026-12-03 15:30): store EMPTY, RX log filter OFF - read-only gate witness unavailable

The A14 section-12 log-store read (object CA 0x117C00; triage phys 0x407D01B4) was executed read-only
on the still-up no-entry boot with a /dev/mem O_RDONLY hex-dump tool. Result: list head and tail are
the sentinel `0x001181B4` and the **current chunk is 0** (nothing to parse); the RX log filter enable
byte `u8[0x407C4120] = 0x00` (the other enable words are set), so the pre-SPLIT gate records were
never stored and no driver message turns the filter on. **The read-only log-store gate witness is
unavailable on this image.** Remaining read-only witnesses (folded into probe 0008, in flight): g1
item 13/20/21, `fmt_stamp` 0x171FFC, `user0+0x3D`, the cc block pre/post. The deterministic W1/W3
separator is the **FC-keyed per-gate counter cave** - a firmware-patch experiment that needs an
explicit attended-fire decision (staged, not authorized).

### PHASE 5 FINAL ARTIFACT (2026-12-03 15:50)

Module `241d3c95...` (1,884,088 B, 93 params), deploy strip-debug `01f1cc6a...` (546,660 B), patches
0002-0008 (latest 0008 `e3acf1b1...`); KAT 116/87/85; two identical clean builds. `poststate` now
carries: g1 item 13/20/21, gate, both VAP counts, band1 lastauth, **fmt_stamp (0x171FFC)**, **user0
obj/alloc/u8[user+0x3D]**, and the full **cc block** per band - the complete read-only W1/W2/W3
surface. Fire decision lines: entry witness -> Phase-4 post-append decision; no entry + fmt_stamp
change -> W2; no entry + fmt_stamp 0 + item20/21 0 + user0 b3d!=3 + cc delta 0 -> pre-SPLIT/MAC-level
loss (log store unavailable; FC-keyed counter cave staged, NOT authorized); cc delta >0 excludes a
total MAC-level intake but is not attributable. The next attended fire (any boot) uses this artifact.

## PHASE 6 STAGING (2026-12-03 16:05)

**The per-boot lead:** the SMAC band0 mode word `+0x50` (phys 0x403FA050) differs per boot -
normal `0xf3bf037b` (entry boots) vs alternate `0xf3bd027b` (no-entry boots; band1 stays normal).
The two constants are written by different firmware paths (normal CA 0xAE9C4/0xD26D0, alternate
CA 0xAEEBC; differ in bits 0x00020000/0x00000200). The RX-complete mask +0xE8 = 0xc6000002
(bit2=0, unmasked) on the no-entry boot. A17's route/class/D2 decode says the SPLIT stamp is
MAC-owned (no host lever for D2).

**Next actions (host-only first):** (1) the A17-addendum decode of the normal-vs-alternate SMAC path
selection and a host-leverage verdict, including whether a readback-verified post-start RMW of
band0+0x50 to the normal value is safe and a valid bench experiment (STAGED, NOT AUTHORIZED);
(2) the SMAC/mask read-only probe extension (patch 0009/A18) so the next fire records the mode
words, mask/+0xE4/+0xE0, saved state and template class directly; (3) the FC-keyed counter cave
(A17 design: cave CA 0x108280, counters CA 0x1083C0..0x1083FF / phys 0x407C03C0, CORE+EXT hooks,
fw_patch_builder, attended fire) - STAGED, NOT AUTHORIZED, the deterministic W1/W3 separator.

### PHASE 6 PROBE (2026-12-03 16:20): the SMAC/mask witnesses are now in `poststate`

Artifact: module `3b466401...` (1,888,356 B, 93 params), deploy `a6cfcafa...` (549,496 B), patch 0009
`a203be44...`; KAT 116/87/85. The new rows: smac pointer + mode words per band (normal
`0xf3bf037b` / alternate `0xf3bd027b`), mask `+0xE8` with decoded bit2 (+0xE4/+0xE0), `+0x8FC` bit2,
the saved mask/mode copies, the CB8/CB9 ISR candidates and the template class byte. The next attended
fire (any boot) reads the SMAC path state directly: mode==alternate + mask bit2 clear -> the
alternate SMAC start path is the per-boot state to attack; mask bit2 set -> masked RX window; both
normal -> not-SMAC. Still in flight: the A17-addendum decode of what selects the normal vs alternate
path and whether a staged post-start band0+0x50 RMW is safe/valid.

### PHASE 6 STATE-MACHINE FINDING (2026-12-03 16:45) + STAGED MODE-WORD RMW

The SMAC band mode word `+0x50` is a per-band TASK-STATE SIGNATURE: IDLE `0xF3BF037B`, WORK-normal
`0xF3BF027B`, WORK-type2 `0xF3BD027B`, SCAN `0xF3B5037B`; selected by `u8[rxctx+0x1C8]` (phys
0x4082CDB8) + the work list inside WORK. Live on the no-entry boot: state byte 0x01 (WORK) and band0
mode = WORK-type2; band1 = IDLE. The alternate is a normal WORK branch, not an error path.

**STAGED EXPERIMENT (STAGED / NOT AUTHORIZED - needs the owner's explicit go-ahead):** after
AP-ENABLED + a confirmed beacon, read phys 0x403FA050 and write `0xF3BF037B` (or `W | 0x00020100`)
via the same /root/bw4m writer, readback-verify, ONE write per boot, then the client auth attempt;
PASS = band0 lastauth snapshot updates (entry witness); re-read +0x50 after the stimulus (a state
handler may overwrite - record, do not retry); abort on page/mask/AP anomaly; RAM/register-only,
reboot-reverted; same writer class as the accepted PD18 pair-B write.

Probe correction (patch 0010/A19) in flight: corrected saved-state (0x407FF12C/138/13C) + smacother
(0x4082D8A8) rows and the new state-byte/work-list rows.

### PHASE 6 FINAL PROBE (2026-12-03 17:00): the state-machine rows are in

Final artifact: module `6dfda93d...` (1,890,620 B, 93 params), deploy `b1f4790d...` (550,692 B),
patch 0010 `5c06fe53...`; KAT 116/87/85. `poststate` now records: smac ptr + mode words (signature-
named), mask/+0xE4/+0xE0, +0x8FC, the corrected saved-state rows, the corrected smacother, the
state byte per band (0=IDLE/1=WORK/2=SCAN [I]) and the 12-byte work list per band. The next fire
reads the SMAC state directly on any boot.

**STAGED EXPERIMENTS (both NOT AUTHORIZED - each needs the owner's explicit go-ahead):**
1. **Mode-word RMW:** after AP-ENABLED + a confirmed beacon, read phys 0x403FA050 and write
   `0xF3BF037B` (or `W | 0x00020100`) with the same /root/bw4m writer, readback-verify, ONE write
   per boot, then the client auth; PASS = band0 lastauth updates; re-read +0x50 after the stimulus;
   abort on page/mask/AP anomaly; RAM/register-only, reboot-reverted.
2. **FC-keyed per-gate counter cave** (A17 design): cave CA 0x108280, counters CA
   0x1083C0..0x1083FF (phys 0x407C03C0), CORE+EXT hooks, fw_patch_builder from PD4+PD11, deployed
   only as a new fw blob in an attended fire; the deterministic W1/W3 separator.
