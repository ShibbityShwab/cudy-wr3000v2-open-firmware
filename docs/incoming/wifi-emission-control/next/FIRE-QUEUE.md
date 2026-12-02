# THE NEXT FIRE QUEUE (2026-12-02, HOST-ONLY PREP) - the Mode-B decode's staged experiments

**Status:** all preparation below is host-only and committed; **nothing here has been fired**.
Every item is attended (a human at the router), with the recovery door armed first. This file is
the one-page queue; each item's full recipe, failure classes and regeneration commands live in its
track report.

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

* module: tree sha `65137ebd...` (93 params), deploy strip-debug `138553e8...` (527,488 B).
* **PASS:** `mgmt RX delivered` subtype `0x0b` and/or `ap-mlme wire: auth_rsp_tx>0 / rx queued>0`,
  hostapd `authenticated`, post-read `gate3e9==0`, band0 chain pairs
  `0x403FA0EC/F0/F4/F8 = 0x200/0x68693501`, admission bitmap `0x40865A40` = 0.
* **FAIL:** probes only, zero subtype `0x0b` - the stock identity path is not the gate; the
  frontier is Q3/Q4.
* **INVALID:** class-A boot at the AP start (the round-247 failure mode) or no client auth on air.
* **Rollback:** omit `STOCK_SETMAC_ONCE` (default 0 = historic line).
* Full detail: `next/trackA/A5-stock-setmac-once.md` §6.

## Q2 - the two zero-cost discriminators in the same boot (Track A / Track C)

**T2 - the g1-id13 size census (free, no code change):** during the client window, on the UART
console:
```
grep -aE 'hdr g=1 id=13' <uart log> | grep -oE 'total=0x[0-9a-f]+' | sort | uniq -c
```
Today's fires show only `0xfb` (251-B node = 191-B mgmt frames, the probe requests). A `0x5a`
(90-B node = 30-B frame = an auth request) appearing **in the client's auth window** would be the
first-ever proof that the firmware delivered the unicast auth to the host; then the break is the
host dispatch/parse, not the MAC. (T3 - a logging-only raw id13 audit behind `rx_audit=0` - only
if T2 shows `0x5a` but no subtype `0x0b`.)

**T1 - the AP_MLME=0 A/B control:** `AP_MLME=0 KEEPALIVE_MS=0 CLIENT=1 CLIENT_EARLY=1` on the same
module (default params). PASS = an auth response is generated (hostapd `authenticated` or
`auth_rsp_tx>0`); FAIL = unchanged (the delivery failure is independent of the SME mode).
Full detail: `next/trackA/A3-regression.md` §3.

## Q3 - the read-only attribution pass (Track B + Track C) - one boot, no writes

Why: localise Mode B in one attended boot without guessing. All items are reads from the resident
`bar0read` helper (physical addresses, O_RDONLY), plus one UART log with the firmware log ring.

1. **B2 last-auth snapshot** (band0 object `0x15CA08`; corrected by V-B2): host phys
   `0x408164CC` (u32 ts), `0x408164D0` (u16 seq), `0x408164D2` (SA[6]), `0x408164D8` (u16 dur);
   plus the auth-gate byte `0x40829329` (expect `0x02`). **SA == client MAC + recent ts** -> the
   auth reached the host-route mgmt processor (`0x8F77C`) and was lost after the SPLIT;
   **zero/stale** -> the MAC stamp/route kept it off the host path.
2. **B1 mac-filter probe pack** (read-only; V-B1 corrections: `u32[mctx+0x4AC]` is a PKTRAM CA -> phys `0x401DE7A8` via `hi5622_reg_read_ca()`; and the driver's pair-B dmesg line is buggy - do not judge the boot by it, read the pairs directly): first a sanity read of the band0 band object `0x40814A08` (expect `0x174BF0`); all 16 slots x both bands at
   `0x403FA0EC/F0/F4/F8 + idx*0x80` and `0x4041A0EC/...`; the mode words `0x403FA050/54` and
   `0x4041A050/54`; the RX-mode table `0x403FC054 + 0x40*i` (16) / `0x4041C054 + ...` and the
   controls `0x40438800/0x40468800`; the rxctx words `0x4082CE90/94` and `0x4082DCB8/BC`.
3. **C1 counter ladder** (read before/after the auth burst): `0x4082D8B0/B1/BC/BD/B5/BE`
   (dev+`0xCC0/CC1/CCC/CCD/CC5/CCE`). Interpretation: +`0xCC0` without +`0xCC1` = the record/
   descriptor never reaches `0xBA1C8` (upstream MAC admit/intake); +`0xCC1` with
   +`0xCC5/CCC/CCD` zero = the builder/forwarding decision; +`0xCCE` = producer post failure.
4. **Firmware log ring** during the auth burst: the builder gate codes `0xA6A` (class {0,3}
   drop-all), `0x984` (mgmt class != 1), `0x49F` (dest NULL), `0x6FC` (route-8 D2 gate). Which code
   appears names the exact drop.
5. **C2 registration probes** (optional sanity): `0x40835398` count word expect `0x60`;
   `0x408354F4` expect `0x000B54C9`; `0x4083550C` expect `0x000B54BD`; `0x4082D8B0` ISR entry
   counter.
* Full detail: `next/trackB/B1-mac-filter.md` §9/§13.3, `next/trackB/B2-rx-classify.md` §probe,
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
