# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (amended for round464/fix66; module 7ed2c3ee, params 121)

STATUS: host-only tree UNCHANGED since fix65 (module **7ed2c3ee** 2,353,760 B, params 121; deploy
**38bf888a** 736,960 B; patch 0088 sha **0dee3795**).  fix66 is a READ-ONLY decode round: NO behavior
change, NO rebuild, NO writes/new register reads, NO R4 implementation (see below).  Deliverable:
decode memo build/audit/a118fix66-decode.md sha 7da436b0.

## A118-fix66 - mgmt RX filter bitmap decode: 0x0B is ALREADY covered; R4 lane CLOSED

**Mapping of filt=0x3c15** (plain 802.11-subtype bitmask; driver builds bitmap = cfg80211
global_stypes | interface_stypes and posts it via himg_build_mgmt_filter as g0 id1 key 0x02EA; the
firmware host-list enqueue tests (filter >> subtype) & 1 at CA 0x918EC per A27 [V]):

| bit | mask | subtype | meaning | in 0x3c15 |
| --- | --- | --- | --- | --- |
| 0 | 0x0001 | 0x00 | Association Request | YES |
| 2 | 0x0004 | 0x02 | Reassociation Request | YES |
| 4 | 0x0010 | 0x04 | Probe Request | YES |
| 10 | 0x0400 | 0x0A | Disassociation | YES |
| **11** | **0x0800** | **0x0B** | **Authentication** | **YES** |
| 12 | 0x1000 | 0x0C | Deauthentication | YES |
| 13 | 0x2000 | 0x0D | Action | YES |

**Verdict: 0x3c15 & (1<<11) = 0x800 != 0 => subtype 0x0B (auth) is explicitly covered by the
programmed filter, and the coverage is NOT boot-state-dependent** (healthy and no-auth boots both
print filt=0x3c15 fv=1).  The driver's own dmesg decode already asserts bit 11 = auth.

**R4 (MGMT_FWD_AUTH) NOT implemented - it would be a NO-OP:** OR-ing the auth bit into 0x3c15 changes
nothing (bit already set) and cannot affect the observed failure.  The no-auth evidence is
downstream of the filter: 17 mgmt frames delivered (seen=17 ok=17 drop=0), filter valid, yet
auth=0, id13 census a30=0 (no auth-shaped frame ever reaches the host path).  Precisely which
host-side levers were exercised on the no-auth boot class: **R1 - NOT APPLICABLE** (filter valid,
healthy early-out; rearm=0/0/0/0 - the round462 evidence dir is noauth-valid-filter-r1-not-applicable;
R1 did NOT execute), **R2 - NOT IMPLEMENTED** (no code/counter/evidence), **R3 - executed exactly once**
(r3=1/1/0/1) and was insufficient (auth stayed 0) => the no-auth evidence is downstream of the filter:
firmware-side 0x0B frame-class routing/host-list handling in that boot state.

**Consequence:** the host-side filter/bitmap lane is CLOSED (proof above: R4 would be a no-op OR of
an already-set bit).  Remaining routes: (a) firmware-side 0x0B routing patch (**owner approval only**),
or (b) further read-only decode of the firmware enqueue path's state word IF the artifacts identify
its address (currently [U]).  **No further host driver lane is justified by this decode.**  params
stay 121; defaults 0 remain fix65 behavior; no driver change in this round.

## Tests / pins (unchanged module; memo-only round)

* Module 7ed2c3ee (params 121), deploy 38bf888a, patch 0088 0dee3795 - NO rebuild; last full KAT
  remains 28/28 exit 0 (A68 120/120; A60 PASS; A56 24/24; TrackA-5 87/87; harness 55/55,
  build/audit/a118fix65/fullkat.log).
* Decode memo: build/audit/a118fix66-decode.md sha
  ff925cdb200cad068d6fc0fb34fea9c062aa69dee742de5a17f70bbf7746aae4 (79 lines; fix66b correction).

## Pins

module      7ed2c3ee4a151ec885135181f896cb9cde0449f1e85ab4a6d4912a98820e767a 2353760 B 121 params
deploy      38bf888a539407b24dfaf1de872910f972116607963d0c9439285b583687087e  736960 B
patch 0088  0dee3795bb486320aace7acf3bca9c323002857548874c555295cb178b0a9ae2 239594 B
memo        build/audit/a118fix66-decode.md sha 7da436b0f3dce0dea626c552d591bd611589b82ccaeef06f807f2a2ac3410d87
KAT         last full run 28/28 exit 0 (A68 120/120; TrackA-5 87/87; harness 55/55) - unchanged by fix66.
References: A27-auth-rsp-tx-decode [V]; hi5622_mgmt_op_update_regs + himg_build_mgmt_filter;
hi5622_mgmt_logic.h section 2c; fix42 classifier; D282/D284 fire evidence; D256/D258/D259/D261/D264/
D267/D270/D283 approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b.

## A118-fix67 - READ-ONLY firmware decode + FIRMWARE-PATCH PROPOSAL (round465; NO patch applied)

Deliverable memo: build/audit/a118fix67-proposal.md sha
70db96af46cf1ec231d5f05434d9d3f1d607990f00659feab23c68d29a870859 (129 lines).

Decoded gate (A12/A9/A14/A27 artifacts; pinned FIRMWARE.bin): the host-list append of a mgmt frame
(FUN_914CC) runs only when the management forwarder FUN_8F77C returns 0 AND the stack forward flag
is 1 (0x9195E-0x9196A). The mgmt bitmap at 0x918EC (fp+0x188) only sets the info[+5]|=0x20 marker
(0x918FA-0x91904) - it is NOT a delivery filter (confirming the R4 no-op verdict). For FC 0xB0
(unicast auth) the flag is loaded from the per-class state byte at CA 0x906C8 (flag = class_obj[0xE]);
round268 healthy pin: class00 type=2 state=1 -> forward; the no-auth boot class state differs ->
flag=0 -> append skipped -> no g1 id13 (matches id13 census a30=0).

Minimal proposal (OWNER APPROVAL REQUIRED; not applied): force the FC 0xB0 forward flag to 1 at
CA 0x906C8 (replace the load with movs r3,#1 / strb; 2-4 bytes, code cave only if in-place does not
fit; no data/calibration changes; other subtypes/the bitmap marker path untouched). Risks: possible
firmware+host auth duplication on that path (bench must show exactly one auth response per request);
PMF/robust mgmt, other subtypes and the data plane unchanged. Rollback: re-flash original image or
revert the 2-4 bytes. Test plan: no-auth boot with patch -> mgmt_del auth>=1 + a30>=1 -> A69
auth_to_client>=1 -> boot becomes msg1 -> WPA3 lane carriers apply; healthy-boot regression (auth 2-5,
no doubled auth, PMF/action/data unchanged).

Bounded read-only confirm BEFORE any patch (later audited fire; no writes): one no-auth + one healthy
boot, read the already-verified class-object words u32[mctx+0x0C] (type at +4 / state at +0xE) and
u32[mctx+0x0E] (existing fix33 g12). Expect a state difference. If equal, the alternate site is the
forwarder return path (0x91948 log 0x7F8) and NO patch should be attempted until further decode.

No firmware patch applied; no flash writes; module unchanged (7ed2c3ee, params 121, patch 0088
0dee3795); no rebuild this round.
