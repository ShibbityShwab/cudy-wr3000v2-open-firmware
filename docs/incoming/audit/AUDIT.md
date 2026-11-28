# AUDIT - host-only verification of the campaign claims (artifacts, naming, scan class, 0xb0, ledger, KATs)

**Lane:** `audit` (audit lane 2 of the campaign close-out). **HOST-ONLY**: no router
contact, no register/flash/fire, no network, no `git add/commit`; write scope is this
directory plus `/home/shibbityshwab/audit/` (scratch). **Audited against:** the local
files on disk only (no session transcripts). **Host clock:** 2026-11-28 (local), which
is what the repo's mtimes show; the ledger's tail is labelled 2026-11-28..11-29 and, as
`cleanup/CLEANUP-PLAN.md` already records, **the ledger dates are not its append order
at the tail** (see section 5).

**Method.** `sha256sum` over every `*.bin`/`*.ko` found under the stated roots
(`firmware-rescue/`, `fwpatch*/`, `admitpatch/`, `beaconchain/`, `macrxadmit/`,
`stagegates/`, `recordapply/`, `rxchanfix/`; list in
`/home/shibbityshwab/audit/files.txt`, hashes in `/home/shibbityshwab/audit/shas.txt`);
every lane `manifest*.json` `out_sha256` re-checked against bytes; all 64-hex and
8..16-hex claims in `STATUS.md`, `mem-entries.md` and `opensource/docs/incoming/**/*.md`
extracted and matched (`/home/shibbityshwab/audit/claimmatch.py`); the campaign lane KATs
run with `.provision-venv/bin/python` (output `/home/shibbityshwab/audit/kat-runs.txt`).
Nothing was taken from chat/session history.

Verdict vocabulary: **VERIFIED** (on-disk byte sha equals the claim), **MISMATCH**
(claimed sha/size differs), **MISSING** (claimed artifact not on disk), **CONTRADICTED**
(newer local text or a re-derivation refutes the claim), **SUPERSEDED** (a later entry
corrects it), **AMBIGUOUS** (text does not carry enough provenance), **UNCHECKED**
(not checkable without device/history).

---

## 1. Artifact re-hash - 45 files, 0 mismatches, 2 missing

All 45 `*.bin`/`*.ko` found under the campaign roots were re-hashed: **36 carry a
full-sha claim in the pre-audit local docs and all 36 match byte-exactly**, 1 more (the
macrxadmit pair-B PD18) is cited only by a truncated 16-hex prefix in the lane docs and
matches (the full sha was only in its manifest), and the remaining 8 are build
inputs/fixtures with no sha claim (listed as such; the one fixture is the KAT's tamper
blob). **0 mismatches.** Every
lane manifest's `out_sha256` equals the bytes on disk (21/21 builds checked, including
the provenance and scratch manifests). Sizes agree with the claims throughout (firmware
928,920 B; `wifi_block.bin` 2,472 B; the module sizes below).

| artifact | bytes | sha256 | claimed at (representative) | verdict |
| --- | ---: | --- | --- | --- |
| `firmware-rescue/FIRMWARE.bin` | 928,920 | `7fc87e2051e80b5e…c3ef311b` | `wifi-fw-admit/REPORT.md:225` pin `7fc87e20…`; `wifi-beacon-chain/REPORT.md:234` provenance | **VERIFIED** |
| `firmware-rescue/FIRMWARE.PD4.bin` | 928,920 | `cfe24bfb194899f3…8d3037b1` | `wifi-irq-unmask/REPORT-PD4.md:45`; every PD manifest's `source` | **VERIFIED** |
| `firmware-rescue/wifi_block.bin` | 2,472 | `0b4ef9188fc1c916…6145b32` | `wifi-bench-tooling/PHASES.md:285`; `wifi-image-3-final/GO-NO-GO.md:113` | **VERIFIED** |
| `fwpatch/FIRMWARE.PD5-CLASS.bin` (+`PD5_CLASS` alias) | 928,920 | `36aded216a3b7c56…d2491125` | `wifi-fw-class-patch/REPORT.md:254` | **VERIFIED** (one sha, two filenames) |
| `fwpatch/FIRMWARE.PD5B-MGMT.bin` (+`PD5B_MGMT` alias) | 928,920 | `8cbcb8fd42baecc4…c0a6f34` | `wifi-fw-class-patch/TABLES.md:152` | **VERIFIED** |
| `fwpatch5g/FIRMWARE.PD6-5G.bin` (+`PD6_5G`) | 928,920 | `6414c5c430616c31…b0feacc1` | `wifi-fw-emission-patch/TABLES.md:137` | **VERIFIED** |
| `fwpatch7/FIRMWARE.PD7.bin` | 928,920 | `9c8865ea1e9f6189…c9f6f2e9` | `wifi-fw-class-patch/FIRE-RECIPE-PD7.md:11` | **VERIFIED** |
| `fwpatch8/FIRMWARE.PD8.bin` | 928,920 | `bcfc8a270d82af27…a9e12bdd` | `wifi-rx-post-class/REPORT.md:397` | **VERIFIED** |
| `fwpatch8/FIRMWARE.PD8B.bin` | 928,920 | `55de6153bde8f568…0b5f48e2` | `wifi-rx-post-class/PD8-BOOT-SAFETY.md:202` | **VERIFIED** |
| `fwpatch9/FIRMWARE.PD9.bin` | 928,920 | `4bdc73b4107f6ae1…05cdb771` | `wifi-rx-post-class/README.md:28` | **VERIFIED** |
| `fwpatch10/FIRMWARE.PD10.bin` | 928,920 | `b964272250d84c62…c5f4ee07` | `wifi-fw-wheel/REPORT.md:327` | **VERIFIED** |
| `fwpatch11/FIRMWARE.PD11.bin` | 928,920 | `7d04e789238be474…c75b694e` | `wifi-rx-frame-filter/README.md:50` | **VERIFIED** |
| `fwpatch11/cave.bin`, `site.bin` | 184 / 4 | `5921fb05…`, `35d8fc23…` | not pinned (build inputs) | **UNCHECKED-CLAIM** (no claim) |
| `fwpatch13/FIRMWARE.PD5C.bin` | 928,920 | `470dfd536bebc4c6…31351c11` | `wifi-rx-post-class/TABLES.md:191` | **VERIFIED** |
| `admitpatch/FIRMWARE.PD13-ADMIT.bin` (+`PD13ADMIT` alias) | 928,920 | `d08d8c5e0db45c48…4ca80a4408` | `wifi-fw-admit/README.md:114` ("REJECTED, DO NOT FIRE") | **VERIFIED** |
| `admitpatch/FIRMWARE.PD13R.bin` | 928,920 | `cfe24bfb…8d3037b1` **= PD4** | `admitpatch/manifest-PD13R.json`; lane text "PD13R = PD4, no fault" | **VERIFIED** (a "PD" label on an unpatched image) |
| `admitpatch/FIRMWARE.PD14.bin` | 928,920 | `47809ab7565ae424…da69d264` | `wifi-mgmt-carrier/TABLES.md:298` | **VERIFIED** |
| `admitpatch/FIRMWARE.PD15.bin` | 928,920 | `eb4692b819259db7…170166de` | `wifi-fw-admit/README.md:84`; `campaign-summary/README.md:320` | **VERIFIED** |
| `beaconchain/artifacts/FIRMWARE.PD16.bin` | 928,920 | `41c754845375cf19…c9368ec2` | `wifi-beacon-chain/README.md:40` | **VERIFIED** |
| `beaconchain/artifacts/provenance/FIRMWARE.PD4.bin` | 928,920 | `cfe24bfb…8d3037b1` | `beaconchain/artifacts/provenance/manifest.json` | **VERIFIED** |
| `beaconstage/FIRMWARE.PD18.bin` | 928,920 | `ef42c9ed08961522…e585441a1d` | `wifi-beacon-stage/REPORT.md:307`; `manifest.json:out_sha256` | **VERIFIED** (the unfired G2 cave) |
| `macrxadmit/artifacts/FIRMWARE.PD18.bin` | 928,920 | `80561b6fa933c941…969b4198` | `wifi-macrx-admit/TABLES.md:19` (16-hex `80561b6fa933c941…`); full sha only in its manifest | **VERIFIED** (the fired pair-B) |
| `recordapply/artifacts/FIRMWARE.PD17.bin` | 928,920 | `4fa45dab7005a8ad…de4baccb9` | `wifi-fw-record-apply/README.md:58` | **VERIFIED** |
| `recordapply/scratch/derive/FIRMWARE.PD17.bin` | 928,920 | `4fa45dab…` (same) | builder re-derivation (`scratch/derive/manifest.json`) | **VERIFIED** |
| `recordapply/scratch/tamper/FIRMWARE.PD17.bin` | 928,920 | `5a79a55cfe7fdd0a…4bd42944` | not sha-pinned; the KAT's negative fixture ("tampered artifact refused", `kat_pd17.py` PASS 103) | **VERIFIED-as-fixture** (not a claim) |
| `stagegates/FIRMWARE.PD19.bin` | 928,920 | `bde65c3fe748fac3…e5d4e77157` | `wifi-stage-gates/REPORT.md:287`; `manifest.json` | **VERIFIED** |
| `stagegates/c1.bin`, `c2.bin`, `cave.bin` | 68 / 68 / 136 | `2d4633ed…`, `3fbd6732…`, `441aa227…` | not pinned (cave build inputs) | **UNCHECKED-CLAIM** (no claim) |
| `admitpatch/artifacts/hi5622_wifi.combined.baseline.ko` | 415,996 | `2d7287df256c1d2b…894a2fd3` | `wifi-mgmt-carrier/TABLES.md:308` (415,996 B) | **VERIFIED** |
| `admitpatch/artifacts/hi5622_wifi.combined.baseline.unstripped.ko` | 1,599,036 | `ebb4b448…cabbf989` | no sha claim in the docs | **UNCHECKED-CLAIM** (no claim) |
| `admitpatch/artifacts/hi5622_wifi.vapwait.ko` (+ `build/tree-vapwait/…ko`) | 418,488 | `0cbc9e5702fc2c70…fead52d3` | `wifi-mgmt-carrier/TABLES.md:292`; `wifi-fw-admit/D1-VAPWAIT.md:97` | **VERIFIED** |
| `admitpatch/artifacts/hi5622_wifi.vapwait.unstripped.ko` | 1,608,448 | `23e3e2c3a8fc0a4e…cd88aed1` | `wifi-fw-admit/TABLES.md:308` | **VERIFIED** |
| `rxchanfix/artifacts/base.repro.ko` | 427,528 | `d27174c761974568…e639f35c` | `wifi-h2-role/README.md:33` (reproduced base) | **VERIFIED** |
| `rxchanfix/artifacts/base.repro.unstripped.ko` | 1,622,700 | `908bbb5a…320ac24` | no sha claim | **UNCHECKED-CLAIM** (no claim) |
| `rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko` | 427,868 | `641518c5bece5b2a…faa3707` | `wifi-rx-chan-fix/REPORT.md:36` (427,868 B, 82 params) | **VERIFIED** |
| `rxchanfix/artifacts/hi5622_wifi.rxchanfix.unstripped.ko` (+ `build/tree-rxchanfix/…ko`) | 1,623,816 | `d6877574f9958063…906f4c1` | `wifi-rx-chan-fix/REPORT.md:112` | **VERIFIED** |

**Claimed but not on disk:**

| claimed artifact | claim | verdict |
| --- | --- | --- |
| `/home/shibbityshwab/beaconstage/FIRMWARE.PD20.bin` (sha `ef42c9ed…`, 928,920 B) | `cleanup/CLEANUP-PLAN.md:269` P0-1 (the PD18→PD20 rename, so the two PD18s stop colliding) | **MISSING** - the rename has not been applied; the bytes still exist only as `beaconstage/FIRMWARE.PD18.bin` |
| `fwpatch5g/FIRMWARE.PD6B.bin` (sha `0aab53ae9b970c87…1da41b4`) | `wifi-fw-emission-patch/TABLES.md:210` + `REPORT.md:436` ("built locally, held outside the repo") | **MISSING** - no file with that name/sha anywhere in the local roots; not re-buildable from the on-disk recipe without a builder run |

**Mismatches: 0** across all 45 on-disk artifacts and all 21 manifest `out_sha256`
checks. The artifact layer of the campaign is intact.

---

## 2. The naming collision - confirmed, and it is live in `STATUS.md`

**Two different firmware images are both called "PD18" and both deploy as
`/lib/firmware/hi_wifi/FIRMWARE.PD18.bin`:**

| | `wifi-macrx-admit` PD18-PAIRB | `wifi-beacon-stage` PD18 |
| --- | --- | --- |
| change | one 2-byte window CA `0x84168` `f5 e7` -> `ff e7` (`b #0x8416A`) | 4-byte hook CA `0x46450` + 44-byte cave CA `0x108280` (the 5G per-link bind complete) |
| artifact | `/home/shibbityshwab/macrxadmit/artifacts/FIRMWARE.PD18.bin` **928,920 B `80561b6fa933c9411ac504273ddeb622879204fbc611f204cc7348b0969b4198`** | `/home/shibbityshwab/beaconstage/FIRMWARE.PD18.bin` **928,920 B `ef42c9ed08961522abf65941b09bec3d69aa5ca65646598bf7a961e585441a1d`** |
| state | FIRED 2026-11-28 11:45 (pair-B) | unfired (5G staging) |
| arm cell | none (gated by `u8[mctx+0x3E9]==2`) | `0x407C02A8 = 0x5A` |

Both are byte-verified above; the collision is real and **is already relied on in the
live page**: `STATUS.md:1170` cites "both SMAC address pairs … programmed by the firmware
(PD18)" (that is `80561b6f…`, pair-B), while `wifi-stage-gates/REPORT.md` and
`wifi-beacon-stage/*` call the same "PD18" the cave at `0x108280` (`ef42c9ed…`) - a
false-negative/false-positive hazard when loading from the deploy name. `CLEANUP-PLAN.md`
sec. 0.3 + P0-1 already prescribe the fix (rename the unfired cave to **PD20**); as of
this audit the rename is **not applied** (see the MISSING row above; the `PD18` mentions
still count 68 across the lanes per `CLEANUP-PLAN.md:208`).

**The "two PD17s" are not two images - they are two characterisations of one image:**

* the artifact is one blob, `4fa45dab…` (recordapply `artifacts/` and its byte-identical
  `scratch/derive/` rebuild); `scratch/tamper/FIRMWARE.PD17.bin` (`5a79a55c…`) is the
  intentionally corrupted negative-test fixture, **not** a build variant.
* the conflict is wording: `wifi-vendor-order/TABLES.md:100` and
  `wifi-vendor-order/FIRE-RECIPE.md:47` list "PD17 `role=1`" under **NEVER / beacon
  suppressors**, while `wifi-fw-record-apply/README.md:49-58` documents PD17 as the
  boot-safe arm-gated restore whose **unarmed** behaviour is byte-identical to PD4 (the
  suppressor is only the *armed* role-1 cell). `CLEANUP-PLAN.md:116-121` already records
  this as a wording conflict (P1-7), not a rename. **CONTRADICTED (wording)** - both
  sides are locally checkable: the manifest says the unarmed path calls the vendor
  `0xF4744` with the vendor's own registers (`recordapply/artifacts/manifest-PD17.json`),
  so "never re-run" is right only for the armed cell.

**Other duplicate-name classes (benign, content-identical):** `PD5-CLASS`/`PD5_CLASS`,
`PD5B-MGMT`/`PD5B_MGMT`, `PD6-5G`/`PD6_5G`, `PD13-ADMIT`/`PD13ADMIT` (builder name vs
deploy alias, one sha each); PD4 appears at 4 paths with one sha; `PD13R` is a label on
the unpatched PD4 bytes (`cfe24bfb…`), which the lane states explicitly.

---

## 3. The self-scan class - the rule is codified; the ambiguous claims are listed

**The rule (quoted locally):** "The self-scan is not the real observer. The box cannot
prove its own emission: the 2.4 beacon evidence is the **host observer scan** (an
independent radio) … Never record a beacon PASS from the box's own scan of its own AP,
and record the observer's raw scan output, not only a `grep -c` count - a failed/blocked
scan and an absent BSS both print the same zero."
(`campaign-summary/README.md:422-428`; same rule in
`wifi-beacon-variance/PROBE-PACK.md:40` "E - the host scan (the only on-air proof; the
box cannot prove its own emission)" and `wifi-beacon-variance/FIRE-RECIPE.md:174-177`,
which runs `iw dev <OBS> scan freq 2437` from the **host**).

**Beacon claims that name the host observer (safe):**

| claim | evidence | verdict |
| --- | --- | --- |
| first external-observer proof of `cudy-ap-test` (BSSID 06:05:04:03:02:01, ch6, RSSI 64) | ledger 2026-11-29 03:00 (`mem-entries.md:28110`, "host nmcli wifi list … direct iw scan") | **VERIFIED-as-claim** (observer named) |
| monitor captured real beacon frames (RSN IE, -62 dBm) | ledger 2026-11-29 05:00 (`:28118`, "external observer, host Wi-Fi") | **VERIFIED-as-claim** |
| "the host scan on a beaconing boot REALLY sees our AP" + "the host's real scan = 1" | ledger 2026-11-29 18:00/18:30 (`:28868`, `:28870`) | **VERIFIED-as-claim** |
| `STATUS.md` sec. 4 "the beacon on air (an independent host scan)" | `STATUS.md:1168` | **VERIFIED-as-claim** |
| beacon-variance per-boot table (13 boots, scan column) | `wifi-beacon-variance/REPORT.md:61-70` defines the column as "the host observer scan" | **VERIFIED-as-claim** |

**Beacon claims that cite only "the scan"/"scan=1"/"scan confirmed" with no observer
named - the possible self-scan/false-positive class:**

| entry | wording | issue |
| --- | --- | --- |
| 2026-11-27 03:30 (`mem-entries.md:28491`) | "the 2.4GHz (the WORKING, the AP beacons - **the scan found it!**)" | side unstated; no observer iface, no raw output |
| 2026-11-27 09:00 (`:28338`) | "the laptop's scan: cu…" | host laptop named (safe) |
| 2026-11-28 15:00 / 15:45 (`:28743`, `:28750`) | "AP-ENABLED **+ beaconing**" | side unstated |
| 2026-11-28 19:40 (`:28779`) | "the AP **beaconing**" boot | side unstated |
| 2026-11-29 05:15 (`:28818`) | "the AP was UP (**the beacon, scan=1**)" | side unstated, count-only |
| 2026-11-29 15:40 (`:28862`) | "the record … AND THE BEACON COEXIST (**the scan = 1!**)" | side unstated, count-only |

None of these is *proven* to be the box's own scan from the text (the commands are not
quoted), so the correct audit verdict is **AMBIGUOUS**, not "false positive": the risk
class exists and the docs know it, but **no ledger entry explicitly states that the scan
was run on the box**, and the tools (`apstart-guard.sh`, the probe packs) do not carry an
on-box scanner. What *was* corrected later, in the 2026-11-28-dated lane material, is the
AP-ENABLED-implies-beaconing shortcut itself: the beacon-variance lane re-based every
per-boot beacon verdict on the host observer scan
(`wifi-beacon-variance/REPORT.md:61-70`) and a 3-consecutive-boot PASS
(`wifi-beacon-variance/FIRE-RECIPE.md:186`), and the campaign summary made the rule
explicit. Those earlier "scan=1"/"beaconing" one-liners are therefore
**SUPERSEDED for on-air proof purposes** (fine as control-plane facts, not as emission
proof). The related, concrete false-negative caveat is in the same lesson: a failed scan
and an absent BSS both print zero, and the ledger has a real instance of a BSS-count
mismatch between the parse and the `iw` dump (`mem-entries.md:28022`: results=8/bss=8
parsed, `iw scan` showed 0 BSS lines).

**UNCHECKED:** whether any specific historical fire actually ran its scan on the box -
the evidence logs that would settle it (`build/wifi-onair-observer/…`, fire scripts) are
local build-tree files outside this audit's scope; the ledger does not quote the command
for the ambiguous entries.

---

## 4. The `0xb0` class - a real misreading, corrected in a lane doc, still live in the summary

**The claim that treated `hdr[4] = 0xb0` as an AUTH frame control:**

1. `mem-entries.md:28866` (2026-11-29 17:00): *"a g1 id13 frame ARRIVED (the hdr byte 4
   = 0xb0 = an AUTH!) and the driver's parse REFUSED it reason=bad-channel"* - from this
   the entry concluded *"the arrived frames have been dying in OUR PARSER. THE FIX: (a)
   the rxpayload2 lane's channel offset/check, or (b) the legacy mgmt_rx=1 path."*
2. `campaign-summary/README.md:80-83` repeats it and draws the conclusion *"So even a
   delivered auth can die in our parser today."*

**The correction (local, [V]):** `wifi-rx-chan-fix/LAYOUT.md:86-99` re-derives the live
refusal line: `0xb0` at `hdr+4` is the **low byte of the transport total** `0x00b0 = 176`
(= `frame_len + 60`); the frame control lives at **payload + 0x30** (wire +0x3C), which
the pre-fix refusal line did not print, so **the line proves the envelope and 116-byte
frame length but not the subtype**. The "auth" reading is an eye-catch: an AUTH FC
happens to share the byte value `0xb0`. The lane also corrects the second misreading
(`0x0d` is `hdr+6`, the message id, not a length). Its fixed build prints `frame=` and
`fc=`/`subtype=` so the next refusal is decisive
(`wifi-rx-chan-fix/REPORT.md:149-150`).

**Which conclusions rested on it, and do they change?**

| conclusion | still valid? |
| --- | --- |
| "the delivered/refused frame is an AUTH" | **CONTRADICTED** - not established by that line; the later delivered frame is `subtype=0x04` (a probe request), e.g. 18:00 (`:28868`) "THE BOX DELIVERS THE PROBE (subtype 0x04 …) BUT THE UNICAST AUTH NEVER ARRIVES", 18:30 (`:28870`) "subtype=0x04 … delivered", 19:30 (`:28874`) "the box sees ZERO auth frames (only 0x04)". |
| "the g1 id13 parse had a real bad-channel gate bug" | **VERIFIED** - independently re-derived from the same live block (`frame_len = 116 = 176-60` was live-confirmed because the length gate passed before `bad-channel`), and fixed by the `rx_chan_check` lane KAT 89/89 + build. |
| "the delivery gate = our parser" as the campaign's remaining gate | **PARTIALLY SUPERSEDED** - the parser bug was real and is fixed (mgmt frames now deliver), but it was not the unicast-auth gate: the auth never arrives (sections 3/5), so the final boundary is the MAC/SMAC admission, not the parser. |
| campaign-summary "a delivered auth can die in our parser today" | **CONTRADICTED** - no delivered auth is evidenced; the delivered subtype is the broadcast probe. |

So the `0xb0` correction changes **the attribution of the 17:00 refusal and the
campaign-summary's "auth can die in the parser" claim**, and it does not change the
parser-fix deliverable itself (it is a real fix, verified by KAT) nor the final SMAC
boundary.

---

## 5. Ledger contradictions - 15:40 vs 17:00, and the append-order trap

**The pair in question (as dated, `mem-entries.md`):**

* **2026-11-29 15:40 (`:28862`)**: *"…the record (role 0x09) + the MAC) AND THE BEACON
  COEXIST (the scan = 1) … BUT the client's auth (sent 3x) STILL timed out with the
  role-0 record"* -> the auth never got in; the proposal is the H2 role temp-write.
* **2026-11-29 16:30 (`:28864`)**: *"THE FRAMES ARRIVE (24 in the counters!) BUT THE
  DELIVERY TO cfg80211 (the subtype 0x0b) DOES NOT HAPPEN."*
* **2026-11-29 17:00 (`:28866`)**: *"a g1 id13 frame ARRIVED (the hdr byte 4 = 0xb0 =
  an AUTH!) … REFUSED reason=bad-channel … the arrived frames have been dying in OUR
  PARSER."*
* **2026-11-29 18:00 (`:28868`)**: *"THE BOX DELIVERS THE PROBE (subtype 0x04, g1 id13
  len=102) BUT THE UNICAST AUTH NEVER ARRIVES (the case-C drop; the counters
  0x00330B11 …)"*
* **2026-11-29 19:30 (`:28874`)**: *"the probes delivered (3 …) - BUT THE HOST'S 3 AUTHS
  = the box sees ZERO auth frames (only 0x04)"*

**Which is right per the newer evidence: the 15:40 reading.** The auth **timed out
because it never reached the host/MAC path** (case-C drop; counters show the producer/
descriptor gap), and the 17:00 "AUTH" reading is the `0xb0` misreading corrected by
`wifi-rx-chan-fix/LAYOUT.md:86-99` (section 4). What did arrive and get refused was a
probe/broadcast-class mgmt frame, not the auth; the parser fix delivers it
(`subtype 0x04`, 18:30). **Verdict: 17:00 CONTRADICTED / SUPERSEDED by 18:00+19:30 and
the lane re-derivation; 15:40 VERIFIED by the same later evidence** (with the caveat
that 15:40's proposed H2 role temp-write was itself not the fix - see below).

**Other direct contradictions found (all local, textual):**

| # | contradiction | resolution |
| ---: | --- | --- |
| 1 | **16:40 (`:28757`) vs 17:20 (`:28764`)**: "the auth frames never take the split branch" vs "the 16:40 deduction … is **NOT established**; the split hypothesis is OPEN". | self-corrected in the newer entry; the later 18:00 PD9 verdict re-confirms the split branch (frames arrive, the delivery route is not entered). 16:40 **SUPERSEDED**. |
| 2 | **18:00 (`:28868`) "the unicast admission needs the role-1 record" vs 11-28 12:30 (`:28882`) "the unicast admission = inside the SMAC hard-MAC; the accept-all write 0xFFFFFFFF -> readback 0xF3FF03FF (hardware-masked) and the auth still drops"**. | the newest *appended* block (11-28 11:45-12:45) is the SMAC-comparator reading; 11:45 (`:28878`) records the pair-B fire - **both SMAC address pairs + the record + the beacon on air - and the auth still timed out (no arrival, no 0x0b)**. So the role-1 mechanism alone cannot admit the auth; the 18:00 "circularity" framing is **at best incomplete / AMBIGUOUS** and the SMAC comparator is the stronger statement. |
| 3 | **`campaign-summary/README.md` authority block (`:6-19`) says the campaign spine's last entry is 18:00 and "the newest dated entry (18:00) is the authority"**, but the ledger's append order puts the **2026-11-28 11:45/12:00/12:30/12:45 block AFTER** the 11-29 tail (`:28878-28884`; `CLEANUP-PLAN.md:2,15-19,82-88` documents the clock skew and names that block as the authority). | the 11-29 tail's *dates* are ahead of its *order*; the **append-latest** evidence is the 11-28 block. **CONTRADICTED (authority claim)**; the campaign summary's point 5 (0xb0) also fails on this basis. |
| 4 | **18:30 (`:28870`) "THE DELIVERY GATE IS OPEN"** vs the final boundary "the unicast auth is never admitted" (`STATUS.md:1168-1175`, 11-28 12:30, 19:30). | not a contradiction if scoped to mgmt/probe delivery (the delivered subtype is 0x04); **overclaimed as an auth/mgmt delivery gate**. Mark **CONTRADICTED-in-part** (wording). |
| 5 | **PD17 wording conflict** (section 2): NEVER/suppressor vs boot-safe restore. | **CONTRADICTED (wording)**, resolvable by the armed-vs-unarmed distinction; `CLEANUP-PLAN.md:116-121` already tracks it. |
| 6 | **5G claim drift**: 11-28 12:00 (`:28880`) "the bind writes verified but the staging STILL SKIPPED => the skip is a DEEPER 0x0065 gate (the G4/G5 allocations or the record build)" vs 11-28 12:45 (`:28884`) "the gate cells = 0/0 (the G4/G5 hooks never ran) => the staging skip = BEFORE the allocations". | the newer PD19 entry narrows it correctly (before G4/G5); the 12:00 parenthetical "(the G4/G5 allocations or the record build)" is **SUPERSEDED**. |
| 7 | **`STATUS.md` sec. 4 "frontier CLOSED … the remaining work is publication"** vs the newest lane decodes (macadmit-final probe pack P1-P15, beacon-stage PD20 cave, stage-gates PD19) that ship concrete next fires. | **CONTRADICTED** (already item 0.1 of `cleanup/CLEANUP-PLAN.md`); `STATUS.md` is stale on this point. |

No contradiction was found in the **artifact layer** (section 1): the shas are
self-consistent across every lane and manifest.

---

## 6. KATs - 9 device-free suites run, all match their claimed counts

All run from this repo with `.provision-venv/bin/python` (or the lane's host `sh`
build), no device, no network. Raw log: `/home/shibbityshwab/audit/kat-runs.txt`.

| lane / KAT | claimed | run result | verdict |
| --- | --- | --- | --- |
| `wifi-fw-record-apply/tools/kat_pd17.py` | 106/106 (`README.md:71`) | `RESULT: 106 PASS / 0 FAIL` | **VERIFIED** |
| `wifi-beacon-stage/tools/wifi_beacon_stage_re.py --selftest` | 90/90 (`README.md:55`) | `90/90 PASS` | **VERIFIED** |
| `wifi-stage-gates/tools/wifi_stage_gates_re.py --selftest` | 63/63 (`README.md:68`) | `63/63 PASS` | **VERIFIED** |
| `wifi-macrx-admit/tools/kat_macrx_admit.py --selftest` | 88/88 (`README.md:87`) | `KAT 88/88 PASS` | **VERIFIED** |
| `wifi-beacon-chain/tools/kat_pd16_both.py` | 88/88 (`README.md:42`) | `KAT total: 88 PASS, 0 FAIL` | **VERIFIED** |
| `wifi-rx-chan-fix/tools/build-rx-chan-fix-host.sh` (C99 host KAT) | 89/89 (`README.md:36`) | `89 checks, 0 failures` | **VERIFIED** |
| `wifi-fw-emission-patch/tools/fw_emission_patch_re.py --selftest` | 116/116 at PD6_5G time, 186/186 after PART II (`README.md:39,96`) | `186/186 PASS` | **VERIFIED** (both numbers claimed; current tool = 186) |
| `wifi-fw-wheel/tools/wifi_fw_wheel_re.py --selftest` | 387/387 (`README.md:59`) | `387/387 PASS` | **VERIFIED** |
| `wifi-macadmit-final/tools/macadmit_final_re.py --selftest` | 8/8 groups (`README.md:21`) | `8/8 groups PASS` | **VERIFIED** |

**Scope note (bounded):** the mission asked for the `kat`/`selftest` scripts; the nine
above are the campaign's own artifact/gate KATs. The older, unrelated `selftest.py`
suites (scan/dp/cfg80211/etc., ~30 more files) were **not** re-run - they are not
campaign claims and several need the bench module - so they are **UNCHECKED** here by
scope, not by failure. The rx-chan-fix host build compiles its test binary under
`/home/shibbityshwab/rxchanfix/build/host/`; the generated binary was removed after the
run to keep this audit's write scope (the lane's own committed evidence is
`wifi-rx-chan-fix/evidence/kat.txt`, 89 checks).

---

## 7. Bottom line

**The artifact layer is intact and the KAT layer is honest: all 45 campaign
`*.bin`/`*.ko` on disk were re-hashed, every one that carries a lane sha claim matches
byte-exactly (36 full-sha claims + 1 prefix-cited; 8 uncited build inputs/fixtures;
0 mismatches; 21/21 manifest `out_sha256` checks pass), and all nine campaign KATs run
device-free in this checkout and reproduce their claimed pass counts (106/106, 90/90,
63/63, 88/88, 88/88, 89/89, 186/186 = the claimed 116 pre-PART II, 387/387, 8/8).** The
claim layer is not clean, however: (1) **"PD18" is two different images** (`80561b6f…` pair-B, fired, vs
`ef42c9ed…` 5G staging cave, unfired - 68 doc mentions) and the live `STATUS.md` relies
on the collision-prone number; the prescribed PD20 rename is **not applied**, and the
planned PD6B image (`0aab53ae…`) is **absent from disk**; (2) the **"auth arrived, the
parser refused"** reading (17:00, and repeated in the campaign summary as "a delivered
auth can die in our parser") is **CONTRADICTED** - the `0xb0` it rests on is the
transport total's low byte, the frame control is at payload+0x30, and the newer
18:00/19:30 and 11-28 11:45/12:30/12:45 evidence all say the **unicast auth never
arrives** (MAC/SMAC drop), so the **15:40 "auth timed out" reading stands** (and the
parser fix remains a real, separate fix, KAT-verified); (3) the self-scan hazard is
**codified but not fully provable** from the text - the beacon claims that name the host
observer are sound, while six one-liners that say only "scan"/"scan=1"/"beaconing" are
**AMBIGUOUS** and were superseded by the beacon-variance lane's host-observer per-boot
table; (4) the ledger's **dates are not its append order at the tail**, so the
campaign-summary's "18:00 is the authority" block is **CONTRADICTED** and the genuinely
newest appended evidence is the 2026-11-28 11:45-12:45 block (pair-B fire, SMAC
comparator, PD19), which already refutes both the role-1 circularity framing and
`STATUS.md`'s "frontier closed". No claim in scope required a device check to settle;
the items left **UNCHECKED** are exactly the ones whose evidence is not on disk (the
fire scripts/observer logs for the ambiguous scan entries, the missing PD6B image, and
the ~30 non-campaign selftests).
