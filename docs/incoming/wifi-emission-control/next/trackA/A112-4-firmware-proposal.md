# A112-4 FIRMWARE INSTRUMENTATION PROPOSAL (owner approval required)

Status: **PROPOSED - not approved, not applied.** No firmware is modified by this document. The bench
continues to use the vendor F1b image as-is. This exists because the host-side chain is now fully
exercised and the remaining repeatability blocker is inside the firmware DP class-ring path.

## 1. The problem being instrumented

The TX data plane has been achieved end-to-end (A111 fire attempt 7: client 4-way, `prot_to_client=39`
protected CCMP ExtIV frames, ICMP ping 2/2 both ways; class-ring deciders active). On most subsequent
boots the firmware DP class-ring consumer never processes the first DP-data-class node(s): the 2-deep
per-AC DF counter (`dfd`, `u8[band+0xDFD+0x14*AC] < 2` gate, CA 0xEF2A8) sticks at 2, the host TXQ pump is
back-pressured (D3 rptr frozen), and the A112 witness probe correctly fails the boot (`state=3 fail=1
nofetch=1`, dfd 2->2, status frozen, pool intact). No host notify/register kick recovers it (A112 decode);
the only dfd reset is the band teardown (FUN_00092d28), which does not reset the class-ring ctrl/MAC
consumer and is unproven as a cure (A115 decode). The difference between a healthy and a wedged boot is
not visible from the host beyond dfd/status/rptr/node nibble.

## 2. Proposed instrumentation (read-only, host-visible fw RAM counters)

Write into a reserved, host-readable fw RAM area (same window the driver already reads: `hi5622_fw_ram_read`
/ PKTRAM region used by the A111/A112 deciders). Proposed counters, 32-bit each, monotonic:

| slot | firmware site (CA) | counter |
|---|---|---|
| +0x00 | push entry (0xA710A region, FUN_000a7044 caller) | `push_count` |
| +0x04 | push refusal: dfd>=2 gate (0xEF2A8) | `refuse_dfd_count` |
| +0x08 | push refusal: other pre-push gates (0x2D4/0x2DE/0x2E5) | `refuse_gate_count` |
| +0x0C | ring write / doorbell (0xD19C4 / 0xD1B40) | `ring_write_count`, `doorbell_count` |
| +0x14 | TX-done entry (0x9198C) | `txdone_entry_count` |
| +0x18 | TX-done reaper (0x91BB4) | `reap_count` |
| +0x1C | TX-done status-path | `txdone_ok_count`, `txdone_err_count` |
| +0x24..+0x63 | last 8 pushed class nodes (CA + +0x33 status nibble packed) | `last_nodes[8]` (u64 each: CA32 | nib8 << 32) |
| +0x64 | optional: current per-AC dfd snapshot (u32: AC0..7 nibbles) | `dfd_snapshot` |
| +0x68 | optional: MAC consumer tail (0x4004C024 value at push/done) | `consumer_tail` |

Acceptance for the instrumentation: a fire on a healthy boot shows push/ring-write/doorbell/txdone/reap
counters rising with a re-probed PASS, and a wedge boot shows `push_count` rising while `txdone_entry_count`
and `reap_count` stay 0 (or the ring-write/doorbell counts diverge from txdone) - i.e. the exact stop point
becomes pin-pointable: ring push vs MAC consume vs TX-done/reap.

## 3. Optional minimal recovery (separate approval, NOT included above)

If instrumentation confirms the stop is a stale dfd==2 with an unprocessed head node (node +0x33 nibble 0
for >100 ms), a bounded watchdog could rewrite the class-ring doorbell via FUN_000d1b40 and reschedule,
else call the flush FUN_000b937c (only if band[0x799]==1). This changes firmware behavior and is a
**separate owner decision**; it is not part of the instrumentation request.

## 4. Why this is the right next step

* Host side is exhausted for this blocker: A112 gate classifies wedge boots cleanly, A114 kicks the probe
  without hostapd, A113-1 keeps the ingress clean; the remaining failure is inside the MAC/DP class-ring.
* The instrumentation is read-only (counters + last-node ring), tiny, and does not change the success path
  (attempt-7 class) - the lowest-risk way to see the real stop.
* Any firmware build/apply step needs a separate, explicit owner approval and a flash/recovery plan; this
  proposal only requests approval to build+bench-test the instrumented image under the existing recovery door.

## 5. Owner decision needed

[ ] Approve building + bench-testing the read-only instrumented F1b image (counters above) on this unit.
[ ] Approve only the firmware instrumentation decode/proposal for now (no image build).
[ ] Defer the firmware path; continue host-side repeatability attempts only.
[ ] Consider the optional dfd-watchdog recovery later (separate decision).

Evidence: build/audit/a112-dp-fetch-stall-decode.md (sha 6fb9181e), build/audit/a115-band-teardown-decode.md
(sha 33d47ebd), build/audit/a111-mac-ring-decode.md (sha 4ab6544d), REPORT 509/514, DECISIONS D177/D182.
