# A8 - the attended bench session (2026-12-02 18:35-21:05): the auth enters the CPU0 auth block and is consumed there

STATUS: the record of five attended runs and the two new bench instruments. The stock identity
path and the MAC admission are exonerated; the unicast auth is consumed inside/after the CPU0
management-forwarding chain. No fire happened outside the session; the recovery door was READY
throughout; UART read-only. Lane REPORT section 277.

## 1. The instruments (this session, all host-side built, tracked)

| item | what | pins |
| --- | --- | --- |
| authuser probe | 0003-authuser-probe.patch extends rx_attrib with the CPU0 auth block's user table (count/stride/base + allocator bitmap + per-user b29/b204/w240/w244/b25f; read-only, bounded, aligned) | patch sha 3792f1e3... (3,983 B, 84 lines, 1 file), module 66a46cb7... (1,868,564 B, 93 params), deploy strip-debug 8002c046... (537,284 B) |
| AUTHGATE | rung env AUTHGATE=1 clears chip+0x501 bit1 (the 0x8F800 auth-block gate) right after the AP start via one u32 RMW at host phys 0x40829328; readback-verified; default 0 = no write; boot init restores 0x02 | tools/ramwrite4.c + tools/build-ramwrite4.sh (musl static; the glibc bar0write4 SIGILLs on this kernel); rung sha 9cbccad..., wrapper sha 9a820cc... |
| authuser post-start dump | the rung prints the authuser rows right after the AP start (pre-client baseline); the live read after the client window gives the after state | same rung sha |

KAT: 116/116 + 75/75 + 85/85 (unchanged); two identical clean builds (CC=63, 0 warnings, ALL GATES PASS).

## 2. The runs

| wave | config | result | key evidence |
| --- | --- | --- | --- |
| round258-phase2-stockonce | stock_setmac_once=1 | INVALID: interlock pre-post refused (per-link[+1]=75 != 0); no AP | first live rx_attrib read: all identities/gate/C2/chain bases confirmed; slots held the boot test pattern |
| round259-phase2-setmac-nogate | set_mac_twice=0, interlock off | VALID: AP_START=OK, client 3 auths timed out | pair A AND pair B = 0x00000200/0x68693501; T2 id13_events=1 auth30=0; lastauth snapshot SA = client [client-mac-redacted] seq=1 -> the auth ENTERED the block 0x8F77C |
| round261-authgate | AUTHGATE=1 (gate bit1 cleared) | VALID: AP_START=OK, client 3 auths timed out | RMW verified 0x01000201 -> 0x01000001; T2 id13_events=4 auth30=0 (4x subtype 0x0d action 353 B); lastauth snapshot ZERO (block bypassed) -> bypass does not deliver |
| round262-authuser | probe module, gate ON | VALID: AP_START=OK, client 3 auths timed out | user table: only id 0 allocated (b29=0x00 b204=0x32 w240=0 w244=0 b25f=0x00), identical before/after -> the block's attack/rate/dup exits (which write these) did NOT run; lastauth snapshot still updated |
| round263-mgmtfilter0 | MGMT_FILTER=0 (no 0x02EA post) | VALID class C: AP_START=OK, client 2 auths timed out | filter_posts=0, filter_bitmap=0, id13_events=0, lastauth snapshot ZERO -> the host filter post is load-bearing (the firmware default delivers nothing) |

## 3. What is closed and what remains

CLOSED on the bench (valid negatives, not to be repeated):
* the stock identity path / set_mac composition / pair A+B programming;
* the MAC admission and the SPLIT/class routing (the auth reaches the block);
* clearing the 0x8F800 auth-block gate (bypass yields no host event);
* removing the host 0x02EA mgmt-filter post (everything stops, including the block entry).

OPEN: the post-snapshot path inside the CPU0 management-forwarder. The snapshot (written at
0x8F90E-0x8F954) proves entry; the user record is untouched, so the flow leaves through
0x8F82E -> 0x8FAC8 -> 0x8FEBC, the same tail probes traverse, yet no host event is produced for
auth. Next work is host-only: finish the 0x8FEBC-forward decode (the 0x502E4 call, the
forward-flag clears at 0x8FEF4/0x8FB1C, the append condition), and only then a new candidate
lever (likely a driver-side config message that changes the frame's rxinfo/route state).

## 4. Evidence

* waves/round258-phase2-stockonce/ (INVALID) - instrument-smoke.txt, box-out.log, fire.log
* waves/round259-phase2-setmac-nogate/ - box-out.log, supplicant.log, grid of T2 + lastauth in box-out
* waves/round261-authgate/ - box-out.log (AUTHGATE lines), uwave UART 20261202T133346Z; fwlog-ring-dump.txt (the fw-admit L-ring did NOT decode on this image)
* waves/round262-authuser/ - box-out.log (authuser post-start rows), live post-fire read in the session transcript
* waves/round263-mgmtfilter0/ - box-out.log, supplicant.log

NOTE: the fw-admit L-ring addresses (0x407D01CE, L-off 0x407D081E, L-cnt 0x407D0820) returned no
0x17E-magic records on this image (L-cnt read 0x02; the region holds strings/records) - the L-ring
doc is for another firmware build or logging is not enabled in this boot; recorded, not evidence.
