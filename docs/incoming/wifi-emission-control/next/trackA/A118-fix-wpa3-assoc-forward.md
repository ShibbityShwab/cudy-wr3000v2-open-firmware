# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (amended for round467/fix70b; module 389a0315, params 121)

STATUS: host-only tree at fix70b (module **389a0315** 2,356,144 B, params 121; deploy **ca5cdedb**
737,988 B; patch 0088 sha **16067de8**).  fix70b = audit-B1 address correction: split_confirm's cc
block now reads the A16-verified band0 RXCTX block CA 0x001758B0 (rxctx+0xCC0), NOT bandobj+0xCC5.  fix66 = READ-ONLY decode (R4 no-op, host filter lane
closed); fix67 = READ-ONLY firmware decode + FIRMWARE-PATCH PROPOSAL (CA 0x906C8 FC 0xB0 forward-flag
store; owner approval required, NOT applied); fix67b/fix68 = audit corrections + bounded READ-ONLY
class-object confirm instrumentation (`data-tx mgmt_cls:`, params 121).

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

module      389a031579db6c13744e86bbe77858eed81f901007d7ae78f931e0d978d29220 2356144 B 121 params
deploy      ca5cdedbac578ef13d646d1092b9ca4aca5313ea0d07bc3671cd412579a962b7  737988 B
patch 0088  16067de84931ec532afd75968cb17f995138facbdf421fd2e40bdab8825a23dd 245088 B
split_confirm memo  build/audit/a118fix69-proposal2.md sha 6ab3b5964610fdb770aa727b51ca9af2dbde8a8172bb65d0770a9469c644091f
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
boot, read the class type u32[mctx+0x04] and the class state u32[mctx+0x0E] (existing fix33 g12)
SEPARATELY (fix67b B1: u32[mctx+0x0C] covers only bytes 0x0C-0x0F and does NOT contain the type at
+4). Expect a state difference. If equal, the alternate site is the forwarder return path (0x91948
log 0x7F8) and NO patch should be attempted until further decode.

IMAGE PINS (fix67b B3, byte-verified this session): decode image = vendor stock FIRMWARE.bin sha
7fc87e20 (928,920 B; CA=offset+0x40000); accepted bench base PD4 = cfe24bfb (= stock + 59-byte PD4
patch); fired F1b = bac39a19 (= PD4 + F1b edits). The byte blocks at file 0x506C0-0x506DF (CA
0x906C0-0x906DF, the 0x906C8 store), CA 0x918E0 region and CA 0x40000 are IDENTICAL across all three
images => the decoded gate addresses and the proposed patch target are valid for the fired F1b image;
authored bytes must still be applied to F1b and re-verified/hash-pinned before any flash.

No firmware patch applied; no flash writes; module unchanged at the fix67 round (7ed2c3ee, params
121, patch 0088 0dee3795) at that time.

## A118-fix70 - bounded READ-ONLY SPLIT-route confirm instrumentation (round467)

* Follow-through of fix69 memo (sha 6ab3b596): NO firmware patch; bounded read-only confirm first.
  New compact READ-ONLY line emitted once per status read at the same instrumentation point as
  mgmt_cls:

      data-tx split_confirm: chip501=0x%02x la=0x%08x/0x%08x/0x%08x vlist=%u cc=0x%02x/0x%02x/0x%02x/0x%02x g1=NA/NA n=%u

  Address provenance (all from verified decode/read sets; g1 item array NOT read - base [U]):
  chip501 = CA 0x00171329 (authgate mirror; A14 audit section 11.1; expect 0x02);
  la = band+0x1AC4/+0x1AC8/+0x1ACC (band0 lastauth ts/seq/SA; band = u32[mctx+0x4B8], A12/A14;
  expect 0 on a no-auth boot); vlist = u8[0x0015CA1A] (band-VAP list count, A14 EV-456);
  cc = band0 RXCTX block CA 0x001758B0 (band0 dev object CA 0x00174BF0 + 0xCC0; A12 O6 / A13 B0 /
  A16 pins - fix70b audit B1 correction): fields +0xCC5/+0xCCC/+0xCCD/+0xCCE = CAs 0x001758B5 /
  0x001758BC / 0x001758BD / 0x001758BE (crx-builder G8 drop / post-failure family). NOT bandobj+0xCC5.
  g1 item[20]/[21] (item_array+0x148/+0x158 in the fix69 spec): **FLAGGED [U]** - the item-array base
  is not in a verified read set, so it is NOT read; the line shows `g1=NA/NA` so a fire cannot
  mistake zeros for real counters.  Strictly read-only, one bounded sample per status read, no
  writes/loops/new addresses beyond the verified ones; params 121 unchanged; defaults byte-identical.
* Expected first-fire reads (NO-AUTH boot): `chip501=0x02`; `la=0x00000000/...` (no auth-block entry);
  `vlist`/`cc` showing the band decoded the burst; **the decisive field is the g1 item delta, which is
  NOT yet available** - until the item-array base is audited, the SPLIT hypothesis cannot be closed:
  delta>0 on item20/21 during the auth burst (once instrumented) => SPLIT confirmed; delta=0 (or no
  local-report activity) => pre-class/log-free drop => NOT addressable read-only => STOP.
  If `la` is non-zero on the no-auth boot, the auth block DID run (contradicts the fires' baseline) -
  re-open the forwarder analysis.
* Build pins: module fd46c6d3 (2,356,088 B, params 121), deploy fbade500 (737,984 B), patch 0088
  c9c92c27 (244,524 B / 5711 lines / 107 hunks / 20 files); two clean byte-identical builds (CC=64,
  warnings=0, ALL GATES PASS); FULL KAT 28/28 exit 0 (A68 122/122; TrackA-5 87/87; harness 55/55);
  fwd/rev identical (build/audit/a118fix70/).

## A118-fix68 - bounded READ-ONLY class-object confirm instrumentation (round465 fix67b/68)

* Audit B1/B2/B3 corrections applied to the fix67 proposal memo, this report and the pins (see the
  image-pins paragraph above and the fix67 memo: confirm read set = u32[mctx+0x04] TYPE and
  u32[mctx+0x0E] STATE read SEPARATELY - u32[mctx+0x0C] does not contain the type; R1 NOT APPLICABLE /
  R2 NOT IMPLEMENTED / R3 executed once-and-insufficient; image pins stock 7fc87e20 -> PD4 cfe24bfb ->
  F1b bac39a19 with byte-identical gate/patch sites).
* NEW small READ-ONLY instrumentation, params 121 UNCHANGED: `hdtx_mgmt_cls_sample()` reads the
  existing verified mctx words once per status read - class-object pointer mctx, the class TYPE word
  **u32[mctx+0x04]**, the class STATE word **u32[mctx+0x0E]** (the fix67 FC 0xB0 forward-flag
  source) - and emits a compact first line:

      data-tx mgmt_cls: p=0x%08x w04=0x%08x w0e=0x%08x n=%u

  Strictly read-only, one bounded read set, no writes/loops/new register addresses; no behavior
  change; defaults unchanged (params 121).
* Expected first-fire reads (bounded read-only confirm): on a NO-AUTH boot vs a HEALTHY msg1 boot the
  class type/state words should DIFFER (healthy pin: type=2, state=1); if the state word equals 1 on
  the no-auth boot too, the 0x906C8 flag-source hypothesis is refuted and the alternate site is the
  forwarder return path (CA 0x91948, log 0x7F8) - NO firmware patch should be attempted until further
  decode.
* Build pins: module ec102abd (2,354,524 B, params 121), deploy d02cb5a8 (737,288 B), patch 0088
  d0a8e17c (241,487 B / 5652 lines / 107 hunks / 20 files, +4628/-122); two clean byte-identical
  builds (CC=64, warnings=0, ALL GATES PASS); FULL KAT 28/28 exit 0, A68 121/121, TrackA-5 87/87,
  harness 55/55; fwd/rev identical (evidence build/audit/a118fix68/).
