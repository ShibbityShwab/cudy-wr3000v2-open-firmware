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
5. Tooling: `tools/fireA-poll.py` (tracked; read-only; tested live 2026-12-03) does the snapshot,
   the in-window poll (`--poll 30 2`) and the log-store parse (`--parse`, A14 section 12.6). The
   wrapper (build/assoc-final-fire-lineA.sh sha 0dfd15a2...) now prints "RUN COMPLETE - box-side
   evidence only" unless ON_AIR_CAPTURE=1, so no run can be mislabelled VALID.
6. PASS/FAIL: entry witness (lastauth snapshot) present -> R1/R2/R3 read from poststate; absent ->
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
### Live baseline (read-only, 2026-12-03 16:5x; compare against the fire)
filter master 0x407C40F0=0x01 (ENABLED), old 0x407C4120=0x00; gates 0x4082A000=0x02020101,
0x4082A03B=0x02; logstore head=tail=0x001181B4 chunk=0 (empty post-hoc, seq 0x09a8);
admission bitmap=0x00000001 bucket[0x109]=0x01067260 (AP admission row present+linked); band0
lastauth ts=0. Poller self-test: `tools/fireA-poll.py --selftest` PASS (synthetic 0x017E parse).

### P2 operation (exact)
`SET_MAC_TWICE=1 build/assoc-final-fire-lineA.sh` (the wrapper exports it to the box rung). Fail-closed:
set_mac_twice=1 requires vap_set_mac=1 and a pre-post gate3e9==0; >1 or a refused write/precondition
aborts the AP start (recorded in dmesg); never combine with vap_add_body6=2. Revert = reboot (load-time
parameter). role_temp_write/vap_wait_valid stay 0 (probe-audit NO-GO).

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

*History and superseded sections: `next/archive/FIRE-QUEUE-history-2026-12-03.md`.*
