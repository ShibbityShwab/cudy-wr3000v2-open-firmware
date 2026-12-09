# A113a - AP-MLME ingress robustness: RX queue depth 8->32 + split drop counters + ingress auth witness (host)

STATUS: host-only; params 110; no new module param; no firmware writes; hi5622_ap_mlme.c only.  Read:
build/audit/a113-auth-dud-decode.md sha a397fc09 (62 lines + extracts 01-02).  Base tree: A112-fix module
c8c4e074 2,215,128 B / 110 params, patch 0083 43820e73.  Change: patch 0084 over hi5622_ap_mlme.c
(depth + counters only; no delivery-semantics change).

## 1. Decode rationale this patch implements

- [V] The dud is PRE-POST: in attempt9 the client transmitted 12 Authentication frames (30 B, monitor
  pcap) but the box records no auth anywhere - band0 lastauth ts=0x00000000, mgmt id13 auth30=0,
  ap-mlme wire auth_rsp_tx=0/auth_refused=0/rx queued=9/parsed=9/dropped=0 - so hap_handle_auth never
  ran and hap_tx_mgmt was never called.  There is nothing on the response side to retry/reorder/re-carrier;
  the box's post path, H2D lane, D2H nodes, filter bitmap and firmware heartbeats were all healthy.
- [I] Rank 1 dud cause = host client MT7922/mt7921e adapter state: the only documented fix that converted
  a dud streak into valid runs is the host-adapter reset (RUNBOOK.md:311-331); attempts 10/11 are valid
  under the same procedure after the attempt9 dud.
- [U] Rank 2 = box MAC unicast-RX admission on that boot (same box answered a unicast Probe Response to
  the same client 2.7 s earlier, then got none of the 12 unicast auths).  No host code can patch this.
- [I] Rank 3 (real host-side dud enabler) = AP-MLME RX-queue starvation: HAP_QUEUE_DEPTH=8 with a single
  synchronous hap_work (frame_post waits) and a silent full-queue drop that reuses the parse-drop counter.
  Observed: attempt3 queued=17/parsed=9/dropped=8 with auth_rsp_tx=0 (client timeout), attempt2 dropped=3,
  attempt4 dropped=1, and even the valid attempt10 dropped=75/92.  A client auth landing in a full queue
  is lost silently; attempt9 itself had dropped=0, so this was not its cause.

A113-1 is therefore the only justified box-code change: remove the silent 8-deep drop window and split the
accounting so the next fire can say whether client auth frames reached the driver at all.  No auth-response
retry/alternate carrier (the direct-EAPOL path is a retired no-op; the only carrier is g0-id6 management TX).

## 2. A113-1 changes (patch 0084; hi5622_ap_mlme.c only; line anchors are the new tree)

1. HAP_QUEUE_DEPTH 8u -> 32u (:210) - the 32 entries (12-B HCC header + staged payload each) are a small
   fixed static footprint; the ring indices use the macro so storage scales with it (:329).
2. Drop accounting split:
   - new counters in struct hap (:267): rxq_full, rx_auth_drop, rx_auth_ing.
   - queue-full path (:2415): counts hap.rxq_full (no longer folded into the parse counter) and
     hap.rx_auth_drop when the dropped frame is an Authentication.
   - parse path (:2252): hap.rx_dropped stays the parse-drop counter (printed as rx_parse_drop) and also
     increments rx_auth_drop when the failed frame is auth-classified.
   - ingress classification (before enqueue, :2391-2401): FC byte at payload+48, type=(fc0>>2)&3,
     subtype=(fc0>>4)&0xf; type 0 & subtype 0x0B -> hap.rx_auth_ing++ so "auth reached the driver" is
     witnessable even if the frame is then dropped.
3. Wire row (:2682) keeps every existing field and adds, after the rx census:
   rxq_full=%u rx_parse_drop=%u rx_auth_drop=%u rx_auth=%u rx_auth_ing=%u
   (dropped=%u stays the parse-drop value; rx_auth is the existing hap_handle_auth counter, rx_auth_ing
   is the new ingress classification).  The row grows ~100 B and stays within the status buffer.

No other behavior changes; no delivery/gate/wire change; no new module parameter (110); no firmware write.

## 3. Expected next-fire reads (decider table)

| box rows | reading | next move |
| --- | --- | --- |
| rx_auth_ing=0, auth30=0, lastauth ts=0 | client auth frames never reached the driver (client adapter TX or box MAC unicast-RX admission) | A113 procedural fix: host mt7921e reset before every fire + on-air ACK witness on a preserved dud; no box-code change can help |
| rx_auth_ing>0 and (rxq_full>0 or rx_auth_drop>0), auth_rsp_tx=0 | host ingress queue was the dud cause (A113-1 depth increase should improve the valid rate) | keep 32; if it recurs, revisit queue/drain |
| rx_auth_ing>0, rxq_full=0/rx_auth_drop=0, auth_rsp_tx>0, client SME timeout | response was posted; client RX impaired | reset host adapter (rank 1) |
| lastauth!=0 / auth30>0 but auth_rsp_tx=0 | firmware delivered auth to host but host dropped later | use the new split counters to localise |

Also run the extract-01 decider on-air (per client->AP Authentication: AP ACK within 2 ms + AP auth
response) on a preserved wave dir (copy attempts immediately - the 16:17/16:20 overwrite destroyed
attempt9's pcap).

## 4. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module 0a6943b5f77ef395ee2dd68a0551724b8354ee0f10f5a8a8a9a780fdf409c019 size 2215692
  deploy 72e18f2ea39a2f651c975ccf275b22120618cab86f1160667275ae0949a115c3 size 679512
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module checks: the new wire-row format fields (rxq_full/rx_parse_drop/rx_auth_drop/rx_auth/
  rx_auth_ing) are in the .ko; 110 params, no new param.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 37/37 incl. the
  new A113 guard (depth 32u, the three counters, bool is_auth ingress classification, queue-full
  rxq_full/auth_drop increments, parse-drop comment, and the new wire-row field string).  A106a/A106c/
  B1/A106c-ii/A107/A108/A109/A110/A111/A112+A112-fix guards intact.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0084 check: new file (base = A112-fix tree state), forward/reverse both reproduced
  byte-identically through git apply --check/apply/-R:
  patches/0084-a113-ingress-depth.patch sha
  3f7266a643350b0b75235dd4b2330ba72ec35dbe41ec0fb54329803b9729c44c, 4,545 B, 101 lines,
  8 hunks, 1 file (hi5622_ap_mlme.c), diffstat +39/-4.

## 5. Scope / untouched

No new module parameter (110), no firmware/device writes, no build/linux-kbuild/waves/ change, no git
commit, no other file touched.  Only hi5622_ap_mlme.c changed (patch 0084); KAT test source
tools/stockparity_kat_a68.c gained the A113 guard; evidence pin in evidence/A113-pins.txt.

## 6. Pins

module 0a6943b5f77ef395ee2dd68a0551724b8354ee0f10f5a8a8a9a780fdf409c019 size 2215692 params 110
deploy 72e18f2ea39a2f651c975ccf275b22120618cab86f1160667275ae0949a115c3 size 679512
base hi5622_ap_mlme.c 70574a994d7555fae018422cd964cd0ba2fba51d1c5bd4795db115f4bf276f1f
new  hi5622_ap_mlme.c 0340d0ab097c0ad5b2c3d2026e7a8e0d955735e0015ee7bcb3ec870b09758fe6
patch 0084 3f7266a643350b0b75235dd4b2330ba72ec35dbe41ec0fb54329803b9729c44c size 4545 lines 101 hunks 8 files 1
KAT_RC=0 (28/28 blocks; A68 37/37 incl. A113 guard; tools/stockparity_kat_a68.c sha 3d4ace4c5825f3949b03fca571ffd520e23d2f186ccc4d2b8c994e2c60239898)
harness 55/55 PASS
