# CLEANUP PLAN - the notebook after the PD campaign

**Lane:** `cleanup2` (docs-cleanup, bounded re-verification). **Written:** 2026-11-28, host
clock (the repo's ledger dates at the tail are skewed - see 1.1 and 1.5).
**HOST-ONLY:** no router contact, no register write, no fire, no flash, no network.
**No git:** this lane ran no git command; line numbers are against the working tree as read
(this file is the only thing written; every edit below is for the Lead).
**No vendor bytes / no secrets** are reproduced - only CAs, sizes and hashes that already
appear in tracked docs.

**Do-not-touch (by design):** `mem-entries.md` is append-only - this plan proposes **no edit**
to it; the negative results stay (they are the notebook's value); no lane directory is deleted,
moved or renamed - superseded lanes get an index row and a banner instead.

This file supersedes the earlier `cleanup`-lane draft at the same path (a wider audit); this
bounded version is what the seven checks below verified.

---

## 0. The five biggest issues

1. **The live page and the campaign record disagree about whether the Wi-Fi RE is "closed"**
   (STATUS.md 4 vs the newest-dated ledger entries: the delivery gate, the admission/beacon
   circularity, the PD5C negative and the 5G staging probe). Worse, the ledger's tail cannot be
   ordered by date (clock skew): the last-appended block is dated 2026-11-28 11:45-12:45 while
   the newest-dated entry is 2026-11-29 20:00. Two lane docs cite two different "final"
   entries. No page states which rule wins at the tail.
2. **"PD18" is two different firmware images** (`wifi-macrx-admit/PD18-PAIRB.recipe.json`,
   sha `80561b6f...`, and `wifi-beacon-stage/PD18.recipe.json`, sha `ef42c9ed...`), both
   `"name": "PD18"` and both deployed as `/lib/firmware/hi_wifi/FIRMWARE.PD18.bin` - an
   invalid-fire hazard on the next 5G/2.4 attempt.
3. **README.md (the front page) still claims the pre-campaign state**: RX "open / F1 in flight",
   5 GHz beacon "pending / WAL 0x0242", three "in flight" features, the old image line, and a
   "19-patch kernel series" (now 26 v1 / 30 v2) - in a file that says of itself "a pointer, not
   a status page".
4. **Lane sprawl with no live map:** 227 directories under `opensource/docs/incoming/`, but the
   only index (`wifi-closeout/LANE-INDEX.md`, 2026-11-27) covers **73** of them (154 uncovered)
   and has no "superseded by" column - the next session can open the wrong lane/module.
5. **EVIDENCE-INDEX.md stops at EV-285:** the campaign's four key claims (the F1, the delivery
   gate, the 2.4 beacon + circularity, the SMAC boundaries) have **no claim -> artifact ->
   regenerate** row. Its newest row (EV-285) also carries a superseded module pin.

Plus a 6th, verified live and safety-relevant: **the bench-link interface is wrong in five docs
and in the `bench-link.sh` fallback** (the box link is `enp103s0u1u3`; `enp195s0f3u1` is the
phone tether) - see P0-5.

---

## 1. Findings (the seven checks, in order)

### 1.1 STATUS.md 4 (refresh 2026-11-28 13:00) vs the newest mem-entries entries

**What matches.** STATUS.md 4 (L1159-1188) restates the last-appended ledger block faithfully:
the record `0x02000009`, both SMAC address pairs (`0x00000200/0x68693501`, PD18), the
mode/status word `+0x50 = 0xF3BD027B` with the masked accept-all write (`0xFFFFFFFF` ->
`0xF3FF03FF`), the 5G staging `entry+0x48 = 0`, and PD19's armed cave 0/0 - all match
`mem-entries.md` L28878-28884 (2026-11-28 11:45/12:00/12:30/12:45).

**What still contradicts.** One remaining, three-part contradiction with the newest-dated
entries and the newest lane docs:

- (a) STATUS says *"the Wi-Fi RE frontier is CLOSED at the instruction level on both bands; the
  remaining work is the publication/upstream track ... and the docs"* (L1161-1162) and item 4
  calls any further decode *"optional completeness ... it does not change the hardware
  boundary"* (L1187-1188). The newest-dated entries name **open decodes**:
  `2026-11-29 18:30` - *"THE ONLY REMAINING GATE = the circularity (the role-0 record drops the
  unicast auth; the role-1 record kills the beacon; the vendor's ordering = the vendororder
  lane's decode)"*; `19:30` - *"THE LAST LEAD = the MAC's unicast RX admission (the chain-A
  fields/per-user table/RX mode) - the macrxadmit lane decodes it"*; `20:00` - *"THE 5G's final
  gate = the SMAC staging (host-reachable!) - the next decode = the 0x46714's preconditions"*. The newest lane docs agree: they ship the
  2.4 probe pack P1-P15 (`wifi-macadmit-final/PROBES.md`) and the 5G arm-gated cave
  (`wifi-beacon-stage/`). "Closed" is only true as "the host-side links are decoded and
  proven", not as "no bench rung is left".
- (b) STATUS 4's boundary (a) says the 2.4 drop is *"the mode/status word +0x50 ... HARDWARE-
  MASKED ... so the client's auth is never admitted"* (L1171-1173). The newest-dated entries
  put two other findings ahead of that: the delivery failure was **our own parser** -
  `17:00` - *"THE DELIVERY GATE = OUR OWN rx_parse's channel check"*, opened by the
  `rx_chan_check` fix at `18:30`; and the decisive 2.4 wall is the **admission/beacon
  circularity** - `18:00` - *"the role-1 record kills the beacon; the role-0 keeps the beacon
  but the unicast auth is dropped ... THIS IS THE CAMPAIGN'S FINAL FIRMWARE BOUNDARY"* (also
  `campaign-summary/README.md` 0.2), with the PD5C class-gate fire `19:30` **negative**.
- (c) STATUS says *"the campaign summary is the authoritative record"* (L1185-1186), but that
  page's own authority note says the final ledger entry is **2026-11-29 18:00** and cites
  STATUS 4 as "2026-11-29 14:55" (`campaign-summary/README.md` L3-5, L18-20, L465-466) - it
  predates the PD18/PD19 block and the 19:00-20:00 entries, and it names a different final
  boundary (the circularity) than STATUS 4 (the SMAC comparator).

**Why "newest" is ambiguous (the root cause).** The file order and the dates disagree at the
tail: `mem-entries.md` L28876 is dated 2026-11-29 20:00, but the **last-appended** block is
L28878-28884 (2026-11-28 11:45-12:45). Lane docs pick different winners:
`wifi-macrx-admit/README.md` L3-4 cites "the newest dated entry ... 2026-11-29 19:30";
`campaign-summary` cites 18:00; `STATUS.md` 4 matches the last-appended block. A one-line
authority rule is the fix (P0-2 + P0-3), **not** a ledger edit.

### 1.2 README.md - does the front page claim an early/obsolete state? Yes.

Stale lines (quoted verbatim):

- L22: `curated port repo: OpenWrt target skeleton, board DTS, 19-patch kernel series, image recipe and`
  - stale: the review form is **26 patches (v1) / 30 (v2 composed)**
  (`opensource/upstream/series-6.18/README.md`; same stale "19-patch" in `PUBLISH.md` L25).
- L52: `| 2.4 GHz AP, clean-room stack | **live on air** | AP-ENABLED and beaconing, clients hear it; persists across the session |`
  - half-stale: the beacon is a **boot-class lottery**, and the role-1 admission record
  suppresses it (`campaign-summary` 0.2; ledger 15:40/16:30).
- L55: `| 5 GHz beacon | **pending** | all per-band state present; the last gap is the band-1 MAC start arming (WAL key 0x0242) |`
  - obsolete: the 0x0242 band-start line was closed; the measured gate is the SMAC staging
  (`entry1+0x48 = 0`; `wifi-beacon-stage/`, `wifi-stage-gates/`; ledger 2026-11-29 20:00).
- L56: `| RX / live-client association | **open** | MAC receives but host frames=0; the vendor H2D trace is captured (586 messages / 18 families) and the F1-from-capture decode is in flight |`
  - obsolete: the F1 is **closed** (four `g1 id13` deliveries, module `e63ebb62`; ledger
  2026-11-29 02:20) and the delivery gate opened (`wifi-rx-chan-fix/`); the live-client block
  is the MAC unicast admission, not the F1.
- L57: `| BA A-MPDU / rate control / AX advanced | **decoded, fail-closed** | BA skeleton ba_enable=0 (bench-safe); rate_mode auto (corrected-C2 retry in flight); TWT/AX sends in flight; 5 GHz 160 MHz/DFS decode in flight |`
  - obsolete: those lanes delivered (`firepack/FIRE-ORDER.md` R6/R7; `wifi-ax-twt-impl/`,
  `dfs160b/`); "in flight" is no longer true.
- L58: `| images | **#1 flashed; #2/#3 host-verified** | #1 = self-contained ae5e28bf (flashed + validated); #2 = 8ba1ad22 (84/84); #3 = 4cd85b5d 7,843,840 B (129/129, 3x reproducible, not flashed) |`
  - stale: a later line exists - final image `0efcd1f1` (6,922,559 B, rootfs UBI `6196232d`,
  all-patch module `5b587949`) and Image B (SAE hostapd + wpa3 module `c7124bb9`) reported
  **flashed and verified** (ledger 2026-11-29 04:00/07:00). The pair-B identity is unreconciled.
- L92: `| Review-form kernel submission series (001-017) | ... |`
  - stale: the series is 001-026 (v1) / the 30-patch v2 composed form.
- L43: `## Current capability matrix (2026-11-28)` - the rows above predate the campaign close;
  the date should carry the refresh.

(Also structural: the "two tracks" numbered list is split by the matrix - item 1 at L34-41,
item 2 at L60-77 - so "2." renders as a stray paragraph; see P2-7.)

### 1.3 Lane-dir sprawl - superseded lanes and the missing index

- `opensource/docs/incoming/` holds **227 lane directories** (963 `.md` files; 201 dirs have a
  `README.md`, 26 do not).
- The only existing map, `wifi-closeout/LANE-INDEX.md` (239 lines, "final state 2026-11-27"),
  covers **73** of the 227 (it predates the 11-27/11-28/11-29 waves) and has **no
  "superseded by" column**.
- The superseded register is in **3** below (22 rows, each with the successor and why). It does
  **not** propose deletions: superseded lanes keep their negative results, a banner and an
  index row.
- Proposal: create `opensource/docs/incoming/LANE-INDEX.md` (P1-1) as the live map with a
  `state` column (`CURRENT / CONSOLIDATED / SUPERSEDED / HISTORICAL`) and a `superseded by`
  column; point the old index at it. Content seeded from the check-3 table is in 3.

### 1.4 "PD18" and PD17 name collisions

**PD18 - two images, one name, one deploy path:**

| | `wifi-macrx-admit/PD18-PAIRB.recipe.json` | `wifi-beacon-stage/PD18.recipe.json` |
| --- | --- | --- |
| recipe `"name"` | `PD18` | `PD18` |
| what it is | PD4 + one 2-byte window, CA `0x84168` `b #0x8416A` (the pair-B fall-through; PD16 window 3 alone) | PD4 + hook CA `0x46450` (`bl 0x108280`) + a 44-B arm-gated cave (the 5G staging bind) |
| artifact | 928,920 B, sha256 `80561b6fa933c941...` | 928,920 B, sha256 `ef42c9ed08961522abf65941b09bec3d69aa5ca65646598bf7a961e585441a1d` |
| fired? | the ledger 2026-11-28 11:45 records "THE PAIR-B (PD18) FIRE" (both pairs + record + beacon; the auth still timed out) - but this lane's README L86 says "not fired" (see P1-6) | **unfired** (arm-gated; `wifi-stage-gates/` prefers PD19) |
| deploy name | `--deploy-name FIRMWARE.PD18.bin` (`FIRE-RECIPE.md` L102/103/108) | `DEPLOY_NAME = "FIRMWARE.PD18.bin"` (`tools/wifi_beacon_stage_re.py` L51/669/672) |

Loading "PD18" expecting the staging cave and getting the pair-B image (or the reverse) is an
invalid-fire hazard: same name, same target path, same size. The fix is **doc-level aliases**
(no recipe rename, so pin history and the bytes stay valid): **PD18-PAIRB** = the
`wifi-macrx-admit` image; **PD18-STAGE** = the `wifi-beacon-stage` image. The deploy path is
disambiguated at invocation with `--deploy-name FIRMWARE.PD18-PAIRB.bin` /
`FIRMWARE.PD18-STAGE.bin` (P0-1).

**PD17 - one artifact, two descriptions (not two images).** The only PD17 artifact is
`wifi-fw-record-apply/PD17-ROLERESTORE.recipe.json` (928,920 B, sha256
`4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9`) = "PD4 + an ARM-GATED
RESTORE cave ... restores `u8[perlink+1]` to the boot value (0)" (`wifi-fw-record-apply/README.md`
L58/L66; KAT `tools/kat_pd17.py`). The wording conflict: `wifi-vendor-order/TABLES.md` L100
lists *"PD17 `role=1`"* among the **beacon suppressors / do not re-run**, while
`campaign-summary/README.md` L384 proposes **firing PD17** as the circularity fix. One is a
suppressor, the other a restore - the alias **PD17-ROLERESTORE** plus a corrected row resolves
it (P1-4).

### 1.5 The two parallel 2026-11-29 ledger lines - the README paragraph (for P0-3)

Draft text to insert in `README.md` (after the "Curated public repos" section, before "The two
tracks"; verified against `mem-entries.md` and `campaign-summary/README.md` L16-21):

> **Reading the ledger: two parallel lines, and a skewed tail.** `mem-entries.md` is
> append-only and carries two 2026-11-29 series that are not one story. The **static-RE wave**
> (entries 00:00-09:00: rx-static / wpa-static / scan-full / sta-static, the all-patch module
> `5b587949` and the final image `0efcd1f1`) is a separate host-only module line - it is not
> the bench campaign (`campaign-summary/README.md` "Scope note"). The **bench series** (entries
> 00:30-20:00: the F1, the mgmt path, the admission record, the H1/H2/H3 role tests, PD5C) is
> the F1 -> association campaign. The file's **dates at the tail are clock-skewed**: the
> last-appended block is dated 2026-11-28 11:45-12:45 (PD18 pair-B / 5G host-bind / the 2.4
> SMAC comparator / PD19) while the newest-dated entry is 2026-11-29 20:00, which appears
> earlier. Read the tail by **append order** for state (the last block wins; this is the one
> exception to `AGENTS.md`'s "newest dated entry wins", made because the tail dates are
> clock-corrupted) and by **date** only for the campaign's narrative; never reorder or edit the
> ledger - if in doubt, cite both entries and say which one the page is using.

### 1.6 Broken relative links - quick script, top 20

Script: a stdlib-only Python walk over `opensource/docs/incoming/**/*.md` (fenced code blocks
skipped), resolving every relative `[text](target)` against the file's directory. Result:
**2,963 relative links in 963 files; 28 missing (99.1% resolve) across 13 files**; the
lane-README subset alone is **1,339 links in 230 files, 8 missing** (the 4 READMEs in rows
2-4/12/15/18/19 below). Nothing here is a mass rot - each miss is a moved file or a
wrong-depth path. The 20 fixes:

| # | file:line | current target | replace with |
| ---: | --- | --- | --- |
| 1 | `wifi-r2r3/R2-ASSOC.md:26` | `../evidence/01-verify.txt` | `evidence/01-verify.txt` |
| 2 | `wifi-r2r3/R2-ASSOC.md:27` | `../evidence/build-run.log` | `evidence/build-run.log` |
| 3 | `wifi-r2r3/R2-ASSOC.md:27` (2x) | `../REPORT.md` | `REPORT.md` |
| 4 | `wifi-r2r3/TABLES.md:18` (2x) | `../evidence/00-source-pins.txt` | `evidence/00-source-pins.txt` |
| 5 | `wifi-r2r3/TABLES.md:52` | `../evidence/03-artifact-identity.txt` | `evidence/03-artifact-identity.txt` |
| 6 | `wifi-r2r3/TABLES.md:98` | `../fixtures/hostapd-wpa2.conf` | `fixtures/hostapd-wpa2.conf` |
| 7 | `wifi-r2r3/R3-DATA.md:184` | `../fixtures/dnsmasq-r3.sh` | `fixtures/dnsmasq-r3.sh` |
| 8 | `wifi-r2r3/R3-DATA.md:185` | `../fixtures/r3-data-ladder.sh` | `fixtures/r3-data-ladder.sh` |
| 9 | `wifi-r2r3/WPA2.md:33` | `../fixtures/hostapd-wpa2.conf` | `fixtures/hostapd-wpa2.conf` |
| 10 | `wifi-rx-chan-fix/LAYOUT.md:22` (3x) | `../tools/decode_live.py` | `tools/decode_live.py` |
| 11 | `wifi-rx-chan-fix/LAYOUT.md:23` | `../tools/rx_chan_fix_selftest.c` | `tools/rx_chan_fix_selftest.c` |
| 12 | `dfs160/README.md:56` (2x) | `FIRE-RECIPE.md` | `../dfs160b/FIRE-RECIPE.md` |
| 13 | `dfs160/README.md:57` | `hostapd/` | `../dfs160b/hostapd/` |
| 14 | `dfs160/REPORT.md:6` | `FIRE-RECIPE.md` | `../dfs160b/FIRE-RECIPE.md` |
| 15 | `monitor-mode/README.md:25` | `BUILD-NOTES.md` | `../monitor2/BUILD-NOTES.md` |
| 16 | `monitor-mode/FIRE-RECIPE.md:7` | `BUILD-NOTES.md` | `../monitor2/BUILD-NOTES.md` |
| 17 | `monitor-mode/REPORT.md:7` | `BUILD-NOTES.md` | `../monitor2/BUILD-NOTES.md` |
| 18 | `upstream-dts/README.md:26` (3x) | `REPORT.md`, `SUMMARY.md` | `../upstream2/REPORT.md`, `../upstream2/SUMMARY.md` |
| 19 | `upstream-v4/README.md:63` | `../../upstream/series-6.18/` | `../../../upstream/series-6.18/` |
| 20 | `upstream-v4/VERIFY-COMPILE.md:179` (2x) | `../upstream/compose/`, `../upstream/series-6.18/validation/sha256sums.txt` | `../../../upstream/compose/`, `../../../upstream/series-6.18/validation/sha256sums.txt` |

Rows 1-11 are same-lane paths (the files exist one level up/down); rows 12-18 point at the
successor lane that holds the material; rows 19-20 are the `docs/` vs `opensource/upstream/`
depth error. Note the most important miss is not a README: `wifi-r2r3/R2-ASSOC.md` is the
active association-prep lane's doc.

### 1.7 EVIDENCE-INDEX.md - are the campaign's key claims indexed? No.

The file ends at **EV-285** (L163; the last `| EV-` row). Checked terms: `EV-286`/`EV-29x` = 0
rows; `F1`, `delivery gate`, `SMAC`, `campaign`, `pair-B`, `macadmit`, `rx_chan` = no campaign
row. Missing entries (exact rows for P0-4):

- **the F1** (client frames delivered to the host; module `e63ebb62`; ledger 2026-11-29 02:20);
- **the delivery gate** (our `rx_parse` channel check; the fix; ledger 17:00/18:30;
  `wifi-rx-chan-fix/`);
- **the 2.4 beacon on air + the admission/beacon circularity** (external observer; H1/H2/H3;
  role-0 vs role-1 record; `campaign-summary` 0.2);
- **the SMAC boundaries** (mode/status `+0x50` masked; 5G staging `entry+0x48 = 0`; the PD18
  pair-B fire; PD19 0/0; `wifi-macadmit-final/`, `wifi-beacon-stage/`, `wifi-stage-gates/`).

Also stale in the same index: **EV-285** pins `beaconvar2g` as "387,472 B `88efb005...5060`, 68
params", while the lane's final pin is **387,980 B `1bcf0758...`, 69 params**
(`wifi-beacon-variance/README.md` L34/L92); and the upstream row (L29) still says "**no
target/DTS/image recipe/driver series** / absence of `target/linux/`" although the target
skeleton/DTS/image recipe and the review-form series now exist. Both go in P1-5.

---

## 2. Ordered fix list

### P0 - the Lead applies first (correctness/safety; exact edits)

#### P0-1. PD18: adopt the doc-level aliases PD18-PAIRB / PD18-STAGE; disambiguate the deploy path

No recipe file is renamed and no binary byte changes (the pins stay valid). Label edits:

1. `wifi-macrx-admit/README.md` - after the header block (after L9), insert:
   ```
   > **Naming (2026-11-28 alias):** this lane's image is **PD18-PAIRB** (the pair-B
   > fall-through, CA `0x84168`, sha256 `80561b6f...`). The *other* `PD18` in this tree is
   > `../wifi-beacon-stage/PD18.recipe.json` (the 5G staging cave, sha256 `ef42c9ed...`),
   > aliased **PD18-STAGE** here. Both build to `FIRMWARE.PD18.bin`: deploy this one as
   > `--deploy-name FIRMWARE.PD18-PAIRB.bin`, and never load a `FIRMWARE.PD18.bin` whose
   > sha256 is not printed in the fire record.
   ```
2. `wifi-macrx-admit/README.md` L86 - append to the row:
   ` - **PD18-PAIRB**; the ledger 2026-11-28 11:45 records the pair-B fire (both address pairs + the record + the beacon), so reconcile this row's "not fired" with that entry before the next fire.`
3. `wifi-macrx-admit/FIRE-RECIPE.md` L102/103/108 - `FIRMWARE.PD18.bin` ->
   `FIRMWARE.PD18-PAIRB.bin` in the build command, the verify command and the deploy/`fw_path`
   line (the recipe name `PD18` in `--build PD18` stays).
4. `wifi-beacon-stage/README.md` - L37/L54/L58/L70 and the prose: `PD18` -> `PD18-STAGE`
   (label only; keep "[PD18.recipe.json](PD18.recipe.json)" as the file link) and add after
   L54's table row: ` (the file/recipe name stays PD18 for pin history; the notebook alias is PD18-STAGE).`
5. `wifi-beacon-stage/FIRE-RECIPE.md` - L1/L17/L20/L27/L56/L58/L68/L70: `PD18` -> `PD18-STAGE`
   (label only) and add to the build/deploy step:
   `--deploy-name FIRMWARE.PD18-STAGE.bin (the notebook alias; the recipe name stays PD18).`
6. `wifi-stage-gates/REPORT.md` L15/L41/L188/L202/L248-249 and `TABLES.md` L124: `PD18` ->
   `PD18-STAGE`.
7. `wifi-beacon-stage/tools/wifi_beacon_stage_re.py`: add one comment above `DEPLOY_NAME`
   (L51): `# notebook alias: PD18-STAGE (the recipe "name" stays PD18 for pin history)`; leave
   the constant and the recipe as-is.

Verify: `grep -rn 'PD18' opensource/docs/incoming/wifi-beacon-stage opensource/docs/incoming/wifi-stage-gates | grep -v 'PD18-STAGE'`
returns only the recipe file name / the history note; `grep -rn 'PD18-PAIRB' wifi-macrx-admit`
shows the alias; the artifact shas are unchanged (`80561b6f...`, `ef42c9ed...`).

#### P0-2. STATUS.md 4: carry the newest-dated results, qualify "closed", fix the authority pointer

1. Replace L1161-1162 (the "Current phase" paragraph) with:
   ```
   **Current phase (2026-11-28 13:00; updated with the 2026-11-29 tail): the Wi-Fi RE is
   decoded and proven live on every host-side link of the AP + client path; it is NOT "nothing
   left to try": two named decodes/rungs remain (the 2.4 MAC admission probe pack and the 5G
   0x0065 staging preconditions), and the campaign's measured wall is the admission/beacon
   circularity below.**
   ```
2. Insert after L1162:
   ```
   **Ledger-tail note (read this before trusting a date).** The ledger's last-appended block is
   the 2026-11-28 11:45-12:45 PD18/PD19 block; its dates are clock-skewed behind the
   2026-11-29 entries that appear earlier in the file. The newest-dated entries add two facts
   this page must not lose: (i) the delivery gate was OUR OWN `rx_parse` channel check - fixed
   2026-11-29 18:30 (`wifi-rx-chan-fix/`), after which the parsed client frames reach
   `cfg80211_rx_mgmt`; (ii) the definitive 2.4 wall is the **admission/beacon circularity** -
   the role-1 record (`0x0200000B`) admits but suppresses the beacon, the role-0 record
   (`0x02000009`) keeps the beacon but the MAC drops the unicast auth, and the vendor's
   boot/create ordering is not yet replicated (`campaign-summary/README.md` 0.2; ledger
   15:40-18:00). The PD5C class-stamp fire (19:30) was negative: the class is not the gate.
   ```
3. Replace item 4 (L1187-1188) with:
   ```
   4. **The two prepared rungs**: (a) the 2.4 MAC read-only probe pack P1-P15 + the conditional
      host write (`wifi-macadmit-final/PROBES.md`, decision rules D1-D5); (b) the 5G staging
      preconditions of the `0x46714` VAP-start worker (`wifi-beacon-stage/`, `wifi-stage-gates/`,
      ledger 2026-11-29 20:00). Neither changes a recorded boundary until fired.
   ```
4. Add a banner to 3n (after L1105 heading): `> **Snapshot 2026-11-28; superseded by section 4
   for the current state** (the 5G "band-1 MAC start / WAL 0x0242" line below was closed by the
   staging-gate decode).`

#### P0-3. README.md: refresh the front page (matrix + two-series note + counts)

1. Insert the 1.5 paragraph as a new `## Reading the ledger: two parallel lines, and a skewed tail`
   section after L30 (after the "Curated public repos" section).
2. L22: `19-patch kernel series` -> `26-patch review-form series (v1; 30 patches in the composed v2 form)`.
3. L43: `## Current capability matrix (2026-11-28)` -> `## Current capability matrix (2026-11-28; refreshed after the PD campaign close)`.
4. L52 (2.4 AP row): replace the receipt with
   `AP-ENABLED and beaconing on the beaconing class of boots; an external observer sees BSS 02:00:68:69:35:01. The beacon is absent on role-1 admission boots (the circularity; campaign-summary 0.2).`
5. L55 (5 GHz beacon row): replace state/receipt with
   `**staging gate measured** | the beacon is never staged for band 1: entry1+0x48 = 0, the 0x0065 VAP-start staging (CA 0x46714) does not write it (+0x116 = 0x01, not the 0x64 stamp). Next decode = the 0x46714 preconditions (wifi-beacon-stage/, wifi-stage-gates/; ledger 2026-11-29 20:00).`
6. L56 (RX row): replace with
   `| RX / live-client association | **F1 closed; MAC admission wall** | client frames reach the host as D2H g1 id13 and reach cfg80211 after the rx_chan_check fix (wifi-vapmac-fire/, wifi-rx-chan-fix/). The block is the MAC's unicast admission (the circularity; campaign-summary 0.2). |`
7. L57 (BA/rate/TWT row): replace "in flight" phrases with
   `BA skeleton ba_enable=0 (bench-safe); rate mode re-confirm per firepack/FIRE-ORDER.md R6; TWT/AX sends and 5 GHz 160 MHz/DFS decoded (task-199/205), no hardware PASS recorded.`
8. L58 (images row): append
   ` A later 2026-11-29 line exists: final image 0efcd1f1 (6,922,559 B, rootfs UBI 6196232d, all-patch module 5b587949) and Image B (SAE hostapd + wpa3 module c7124bb9) reported flashed+verified (wifi-final-image/, wifi-hostapd-sae/) - reconcile pair B's identity before the next fire.`
9. L92: `Review-form kernel submission series (001-017)` -> `Review-form kernel submission series (v1 26 patches / v2 30 patches)`.

#### P0-4. EVIDENCE-INDEX.md: append EV-286..EV-289 (the campaign's key claims)

Append after L163 (the existing row format: `| EV | sec | claim | marker | reference | regenerate | note |`):

```
| EV-286 | 6.14 | **the F1 is CLOSED (2026-11-29 02:20)**: client frames received by the MAC reach the host as four D2H `g1 id13` full-frame messages in one boot (`len=375 hdr g=1 id=13 total=0x177 tag=0x5a5a`), zero exceptions, page `0x86807FEF` golden, mask 0; driver-side fix chain = the `set_mac_addr` VAP identity + `ctx_create_band=1` + `chan_tx_cali` + the W-PD12C panic-slot zero + the mode/state phase (module `e63ebb62`) | [V*] | `opensource/docs/incoming/wifi-vapmac-fire/` (README turn 3), `wifi-vendor-cmds/`, `wifi-beacon-variance/`; ledger 2026-11-29 01:10/01:35/02:20 | the lanes' `--selftest`/`--decode`; fire steps in `wifi-vapmac-fire/FIRE-RECIPE.md` |
| EV-287 | 6.14 | **the delivery gate was our own parser, not the firmware (2026-11-29 17:00/18:30)**: a delivered `g1 id13` AUTH died in `rx_parse` at `reason=bad-channel` (RX-info +7 = the unset channel byte); with the channel check fixed the parse decodes a real client frame (`rx_parse g1 id13 frame ... total=114 ch=6 subtype=0x04`) and delivers it (`mgmt delivered (cfg80211_rx_mgmt)`) | [V*] | `opensource/docs/incoming/wifi-rx-chan-fix/` (`LAYOUT.md`, `tools/decode_live.py`, `tools/rx_chan_fix_selftest.c` 89/89); ledger 2026-11-29 17:00/18:30 | build+run `rx_chan_fix_selftest.c`; `decode_live.py` |
| EV-288 | 6.14 | **the 2.4 beacon is real (external observer) and the campaign's final boundary is the admission/beacon circularity (2026-11-29 15:40-18:00)**: the host's own Wi-Fi NIC sees BSS `02:00:68:69:35:01` and the client connects to it; the role-0 record (`0x02000009`) coexists with the beacon, the role-1 record (`0x0200000B`) suppresses it (H2), and the role-0 record leaves the unicast auth dropped (H1/H9 case C); the vendor does both - its boot/create ordering is not replicated | [V*] | `opensource/docs/incoming/campaign-summary/README.md` 0.2, `wifi-fw-record-apply/`, `wifi-h2-role/`, `wifi-double-setmac/`, `wifi-rx-post-class/`; ledger 2026-11-29 15:40/16:30/18:00 | the lanes' KATs (`wifi-fw-record-apply/tools/kat_pd17.py`, `wifi-h2-role/tools/*`); no new measurement in this row |
| EV-289 | 6.14 | **the SMAC boundaries (2026-11-28 11:45-12:45)**: the 2.4 unicast admission is the SMAC hard-MAC comparator - the mode/status pair `+0x50 = 0xF3BD027B`, the accept-all write `0xFFFFFFFF` reads back `0xF3FF03FF` (hardware-masked); the 5G beacon staging `entry+0x48 = 0` is never written by the 0x0065 VAP-start path (CA `0x46714`); the PD18 pair-B fire wrote both address pairs `0x00000200/0x68693501` + the record + the beacon but the auth still timed out; PD19's armed cave = 0/0 | [V*] | `wifi-macadmit-final/` (`PROBES.md` P1-P15, `REPORT.md`), `wifi-macrx-admit/` (`PD18-PAIRB.recipe.json`, sha `80561b6f...`, alias PD18-PAIRB), `wifi-beacon-stage/` (`PD18.recipe.json`, sha `ef42c9ed...`, alias PD18-STAGE), `wifi-stage-gates/`; ledger 2026-11-28 11:45/12:00/12:30/12:45 + 2026-11-29 20:00 | `macadmit_final_re.py --selftest`, `kat_macrx_admit.py --selftest` (88/88), `wifi_beacon_stage_re.py --selftest` (90/90); the PD18 shas are listed for the audit lane, not re-hashed here |
```

#### P0-5. Bench-link interface: the corrected map is `enp103s0u1u3` (box) / `enp195s0f3u1` (tether)

Verified live, host-only: `ip -br addr` shows `enp103s0u1u3 UP 192.168.1.88/24 192.168.10.44/24`
and `enp195s0f3u1` with no addresses. `BENCH-FACTS.md` already carries the corrected 2026-11-26
map (L128-129, L144-145, L219-220: `enp103s0u1u3` = THE BOX LINK; `enp195s0f3u1` = the phone
tether). Still wrong:

- `AGENTS.md` L55: `**Bench link:** router LAN port \`eth2\` <-> host USB-Ethernet \`enp195s0f3u1\`; keep it`
  -> replace only the adapter: `\`enp195s0f3u1\`` -> `\`enp103s0u1u3\``.
- `README.md` L115: `- **Bench link:** router \`eth2\` <-> host USB-Ethernet \`enp195s0f3u1\`; keep it unmanaged with`
  -> same single-adapter replacement, then append ` (the phone tether is \`enp195s0f3u1\` - keep addresses off it)`.
- `STATUS.md` L32: `- **Host bench link:** enp195s0f3u1 UP at 1 Gbps, NetworkManager-unmanaged, carrying`
  -> `- **Host bench link:** enp103s0u1u3 UP at 1 Gbps (the phone tether is enp195s0f3u1), NetworkManager-unmanaged, carrying`.
- `BENCH-FACTS.md` L22-23: `host's **USB-to-Ethernet adapter \`enp195s0f3u1\`**. That cable is the only host<->router link.`
  -> `host's **USB-to-Ethernet adapter \`enp103s0u1u3\`** (the phone tether is \`enp195s0f3u1\` - see the interface table below). That cable is the only host<->router link.`
- `CURRENT-TRUTHS.md` L10-12 (2026-11-17): `router LAN port \`eth2\` is cabled to host USB-Ethernet \`enp195s0f3u1\``
  -> `enp103s0u1u3`; also add `> **Snapshot 2026-11-17; STATUS.md 4 wins**` under the title (P1-7).
- `tools/bench-link.sh` L30 (the fallback in `detect_bench_iface`): `	echo enp195s0f3u1` ->
  `	echo enp103s0u1u3` (the MAC-first detection at L22-27 already finds the box adapter; the
  fallback must not name the tether).

This is P0 because a fire whose "bench link" is on the tether has no recovery door.

### P1 - should land this session

- **P1-1. Create `opensource/docs/incoming/LANE-INDEX.md`** (the live map; content in 3).
  Header: one paragraph on what the file is, the authority order (STATUS 4 > newest-dated
  ledger entry > lane docs), and this line: *"No lane is deleted; `SUPERSEDED` rows keep their
  negative results and point at the successor."* Add a banner to `wifi-closeout/LANE-INDEX.md`
  L1: `> **Historical index (final state 2026-11-27; covers 73 of the now-227 lane dirs). The
  live lane map is [`../LANE-INDEX.md`](../LANE-INDEX.md).**`
- **P1-2. Apply the 20 link fixes** in 1.6 (all are inside `opensource/docs/incoming/`; no
  file moves needed).
- **P1-3. `campaign-summary/README.md` authority + sources.** After the "Scope note" (L21)
  append: `> **Tail-order note (2026-11-28):** the last-appended ledger block is the 2026-11-28
  > 11:45-12:45 PD18/PD19 block (SMAC comparator; pair-B fire); the 19:00-20:00 entries (PD5C
  > negative; the 5G TBTT staging probe) were appended before it. This page's "18:00 is the
  > final state" statement predates both - read it together with the PD18/PD19 block.` Replace
  the sources-table rows (L465-466): `2026-11-29 tail series (00:30-18:00) ... the 18:00 entry
  is the final state` -> `2026-11-29 tail series (00:30-20:00) + the last-appended 2026-11-28
  11:45-12:45 block ... the 12:45 entry is the final state`; and `STATUS.md sec. 4 (2026-11-29
  14:55)` -> `STATUS.md sec. 4 (2026-11-28 13:00 refresh + the 2026-11-29 update block)`.
- **P1-4. PD17 alias.** Add under `wifi-fw-record-apply/README.md` L1: `> **Alias:** this
  artifact is **PD17-ROLERESTORE** (one artifact, sha `4fa45dab...`, unfired). It is the
  arm-gated role *restore*, not the "PD17 role=1" suppressor.` Change
  `wifi-vendor-order/TABLES.md` L100 `NEVER` row: `H14 role write / PD14 movs r3,#1 / PD16 /
  PD17 'role=1'` -> `H14 role write / PD14 movs r3,#1 / PD16 (the role patches)` and add a row:
  `| CANDIDATE | PD17-ROLERESTORE (4fa45dab..., unfired) | - | restores the per-link role byte
  after the record apply; the circularity candidate in campaign-summary O2 - not a suppressor |`.
- **P1-5. `EVIDENCE-INDEX.md`:** fix EV-285 (L163) `387,472 B 88efb005...5060, 68 params` ->
  `387,980 B 1bcf075889d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59, 69 params`
  and append `(the earlier determinism-only build 88efb005/387,472 B/68 params is superseded by
  the ctx_create_band addition; firepack/NEXT-BLOCK.md still pins the old one)`. Replace the
  stale upstream row (L29) with: `Upstream submission has a target skeleton, DTS, image recipe
  and a review-form kernel series (v1 26 / v2 composed 30); **no submission and no attended
  boot** - do not claim upstream progress without them.`
- **P1-6. `wifi-macrx-admit/README.md` L86** "not fired" - see P0-1 step 2 (do them together).
- **P1-7. `CURRENT-TRUTHS.md`** - banner (P0-5) plus two correction bullets: the bench-link line
  (P0-5) and a pointer `Older than the PD campaign; the live page is STATUS.md 4 - do not act on
  this file.` (It is 2026-11-17 and its four bullets predate the campaign.)

### P2 - polish / next-session hygiene

- **P2-1.** Prepend the one-line banner to each lane in 3 marked SUPERSEDED, e.g.
  `> **SUPERSEDED by [`../<successor>/`](../<successor>/) (<date/entry>).** Kept for its
  negative results and the record.` (No deletion; no move.)
- **P2-2.** Demote the session snapshots: `SESSION-HANDOVER.md` (2026-11-28 04:30),
  `BENCH-NEXT-SESSION/`, `handover/`, `LANE-VERIFICATION/` (2026-11-27) - add to each head
  `> **Historical snapshot; the live state is STATUS.md 4.**`
- **P2-3.** The loose file `opensource/docs/incoming/wifi-assoc-ladder.md` (2026-11-27 18:57) is
  an orphan at the incoming root: move it to `wifi-r2r3/ASSOC-LADDER.md` (or index it in
  LANE-INDEX) - it is the only loose doc there.
- **P2-4.** Extend `tools/check-repo.sh` so the link check also runs over
  `opensource/docs/incoming/**/*.md` (it currently checks only the root repo's tracked md;
  `opensource/` is a separate repository). This would have caught 1.6 in CI.
- **P2-5.** Image identity reconciliation in one place: `#1 ae5e28bf` vs the 11-29 final image
  `0efcd1f1` (same container size 6,922,559 B, different rootfs/module) vs Image A/B
  (`c7124bb9`) - one table in README/STATUS stating which image is on pair B today.
- **P2-6.** 26 lane dirs have no README (e.g. `audit/`, `handover/`, `loader-re/`,
  `multi-port-probe/`, `opaque-binaries/`, `wifi-abort-rca/`, ...). Add a one-line README stub
  for the real lanes; mark the non-lane dirs (`audit`, `cleanup`, `handover`) as non-lanes in
  LANE-INDEX.
- **P2-7.** README structural: the "two tracks" numbered list is split by the matrix (item 1 at
  L34-41, item 2 at L60-77). Close the list before the matrix (or move the matrix after item 2)
  so "2." does not render as a stray paragraph.
- **P2-8.** `PUBLISH.md` L25 repeats the "19-patch kernel series" claim - fix with P0-3 step 2.

---

## 3. Superseded lane register (seed content for `opensource/docs/incoming/LANE-INDEX.md`)

"Superseded by" = the newer lane/doc carries the current answer to the same question; the older
lane's negative results stay valuable and stay in place. Every row was checked against the lane
dirs/docs and the ledger; mtimes are the working tree's.

| lane (dir) | state | superseded by | one-line why |
| --- | --- | --- | --- |
| `wifi-macrx-admit` | SUPERSEDED (diagnosis stands) | `wifi-macadmit-final` | the pair-B hypothesis closed; the final probe pack P1-P15 + the SMAC comparator live in the successor (2026-11-28 11:45) |
| `wifi-h2-role` | SUPERSEDED (H2 fire failed) | `campaign-summary` + ledger 2026-11-29 16:30 | the discriminator is the record's role bits, not the live byte |
| `wifi-fw-admit` (PD13/14/15) | CONSOLIDATED | `campaign-summary`; host-role route (`wifi-double-setmac`) | PD14 was the best admission build; the host-role write replaced the firmware-patch route (12:50) |
| `wifi-double-setmac` | CONSOLIDATED | `campaign-summary` | the host record route was proven, then the SMAC comparator closed the 2.4 answer |
| `wifi-fw-record-apply` (PD17-ROLERESTORE) | CONSOLIDATED, unfired | `campaign-summary` O2 | the one PD17 artifact is a candidate, not a suppressor (P1-4) |
| `wifi-beacon-chain` (PD16) | SUPERSEDED (rejected) | `wifi-fw-admit/ORDERING-ANALYSIS.md` + ledger 2026-11-29 13:45 | PD16 broke the boot (2/2); the firmware-patch route is exhausted |
| `wifi-rx-frame-filter` (PD11) | SUPERSEDED | ledger 2026-11-29 19:30 + `campaign-summary` | the class is not the delivery gate; the drop is upstream of it |
| `wifi-rx-post-class` (PD8/8B/9/5C) | CONSOLIDATED | `campaign-summary` | PD8/8B retired (AP phase degrades); PD9 verdict stands; PD5C negative (19:30) |
| `wifi-fw-class-patch`, `wifi-fw-emission-patch`, `wifi-fw-wheel`, `wifi-fw-macair` | CONSOLIDATED | `campaign-summary` 3 (the PD verdict table) | all PD verdicts are recorded there; the negatives stand |
| `wifi-beacon-state-0065`, `wifi-beacon-fix-0065` | SUPERSEDED | `wifi-beacon-variance` (deterministic fix) + `wifi-beacon-stage` | the G0-G5 decode chain is carried by the successors |
| `wifi-band1-start`, `wifi-band1-start-send`, `-2`, `-3`, `-4`, `-5`, `wifi-band-start-prestart` | SUPERSEDED | `wifi-beacon-stage` + `wifi-stage-gates` + ledger 2026-11-29 20:00 | the 0x0242 band-1 MAC-start line is closed; the measured gate is the SMAC staging (`entry1+0x48 = 0`) |
| `wifi-5g-tbtt`, `wifi-fw-tbtt-arm` | CONSOLIDATED | `wifi-beacon-stage`/`wifi-stage-gates` + ledger 20:00 | the TBTT/staging probe supersedes the earlier arm decode |
| `wifi-5g-tx-scheduler`, `wifi-fw-beacon-tx`, `wifi-fw-rf-programme` | HISTORICAL (5G chain) | `STATUS.md` 3n/4 + `wifi-beacon-stage` | link-by-link 5G decode; kept as the record, not the current state |
| `wifi-beacon-variance` | PARTIALLY SUPERSEDED (pins: final = `1bcf0758`/387,980/69) | ledger 2026-11-29 13:10/16:30 | the "lottery" correlates with body6=2 / the record's role bits; keep the variance table |
| `wifi-image-integration`, `wifi-image-polish`, `wifi-image-deploy`, `wifi-image-update`, `wifi-abi-image` | HISTORICAL image line | `wifi-final-image` (EV-279) + `wifi-final-image-2` | earlier image builds; the final bench image chain supersedes them |
| `wifi-image-3`, `wifi-image-3-final`, `wifi-image-3-flash` | HISTORICAL image line | `wifi-final-image-2` + the 2026-11-29 bake (`0efcd1f1`, module `5b587949`) | same reason; keep the ABI/flash receipts |
| `wifi-hostapd-deploy` | CONSOLIDATED | `wifi-image-polish`/`wifi-final-image` + `wifi-hostapd-sae` | hostapd fixtures now live in the image lanes and the SAE lane |
| `dfs160` | SUPERSEDED | `dfs160b` (verified: `dfs160` has no `FIRE-RECIPE.md`/`hostapd/`; `dfs160b` does) | the 6.18-correct 160/DFS feature replaced the earlier one |
| `monitor-mode` | SUPERSEDED | `monitor2` (verified: only `monitor2` has `BUILD-NOTES.md`; firepack pin `monitor2 8e79741`) | the monitor bring-up was materialised in `monitor2` |
| `upstream-dts`, `upstream2`, `upstream-v2-finish`, `upstream-v3`, `wifi-upstream-target`, `wifi-upstream-final` | SUPERSEDED chain | `upstream-v4` (its README: "Supersedes the open-item statements of upstream-v3") | the platform submission's current state is `upstream-v4`; the earlier target/series lanes are history |
| `app-ie` chain: `wifi-app-ie`, `appie2`, `appie-wext2`, `app-ie-image3` | CONSOLIDATED | `wifi-app-ie` (current report) + the image line | the app-IE mirror-before-post work is folded into the app-IE lane and the final image |
| `BENCH-NEXT-SESSION`, `handover`, `LANE-VERIFICATION` | HISTORICAL status pages | `STATUS.md` 4 + `SESSION-HANDOVER.md` (itself a snapshot) | next-session plans from 2026-11-25/27; the live page is STATUS 4 |

**Current - do not mark superseded:** `wifi-rx-chan-fix` (the delivery-gate fix),
`wifi-macadmit-final`, `wifi-beacon-stage`, `wifi-stage-gates`, `wifi-rx-payload2`,
`wifi-mgmt-carrier`, `wifi-vendor-cmds`, `wifi-vendor-order`, `firepack`, `campaign-summary`,
`publication-status`, `upstream-v4`, `wifi-closeout` (index/history).

**Not duplicates (leave alone):** `PD5/PD5B/PD5C`, `PD6/PD6B`, `PD12A/PD12C`,
`PD13/PD13R` (intentional sub-variants); the two 2026-11-29 ledger series (parallel module
lines, 1.5); `wifi-macadmit-final` vs `wifi-macrx-admit` (successor/superseded, different
questions).

---

## 4. Healthy - keep doing these (do not "fix")

- **The append-only ledger and the negative results are intact.** PD8/8B retired, PD9 verdict,
  PD11 negative, PD13/15/16 rejected, PD19 0/0, the scan ceiling (13 structurally impossible;
  the 6/7-8 channel ceiling), the W3 unwritable register - all recorded and preserved. Do not
  prune, reorder or "correct" them.
- **The newest lane docs are unusually rigorous** and self-verifying: `wifi-rx-chan-fix` (89/89
  selftest + a written layout), `wifi-macadmit-final` (the 15-word read-only probe pack + D1-D5
  decision rules), `wifi-beacon-stage` (90/90 KAT), `wifi-stage-gates`, `campaign-summary`
  (whose "scope note" already separates the two 2026-11-29 series - that paragraph is the
  model for 1.5).
- **Link health is good:** 2,963 relative links in 963 files with 28 misses (99.1% resolve);
  the misses are 20 mechanical path-depth fixes (1.6), not rot.
- **EVIDENCE-INDEX's format is the right one** (claim -> artifact -> status -> regenerate, with
  `[V*]`/`[V]`/`[U]` markers). It needs one append block (EV-286..289), not a rewrite; EV-282..285
  already give the 11-26..28 wave a real claim chain.
- **The firepack pins (18/18 verified) and the lane selftests** are a working artifact-identity
  discipline - keep using `firepack/verify.sh` before every fire.
- **`BENCH-FACTS.md`'s 2026-11-26 interface map** is the corrected one - the drift is only in
  the five files P0-5 lists.
- **The publication/upstream separation is honest:** `publication-status/SYNC-STAGING.md`, the
  `upstream-v4` host-only flags and "nothing sent/flashed" statements are consistent; do not
  upgrade any host-only claim to hardware-proven.
- **This plan reproduces no vendor bytes and no secrets** (CAs, sizes, hashes already in tracked
  docs); the PUBLISH.md rule stands.

---

## 5. Method and limits

- **Checks run, host-only:** `grep`/`sed` over STATUS.md, README.md, mem-entries.md (read only),
  EVIDENCE-INDEX.md, campaign-summary, the lane docs; a stdlib-only Python relative-link walk
  over `opensource/docs/incoming/**/*.md` (code fences skipped); `ls -ld` mtimes for lane
  chronology; `ip -br addr` for the live bench interface (P0-5). **No git command** was run
  (the lane rule), so there is no commit pin - line numbers are against the working tree as
  read. No router contact, no UART, no fire, no flash.
- **Not done here (out of scope):** no re-hash or re-derivation of artifacts (the `audit` lane's
  job - the shas above are quoted from tracked docs); no LANE-INDEX file creation (P1-1);
  no edit outside this directory; no ledger edit.
- **Apparent but unverified (flag for the audit lane):** the pair-B image actually on the box
  today (three candidate identities: `ae5e28bf`, "Image B" `c7124bb9`, `0efcd1f1`); whether the
  2026-11-28 11:45 pair-B fire deployed `PD18-PAIRB` or the host-write route (the entry says
  "the firmware wrote both address pairs" but `wifi-macrx-admit/README` L86 says "not fired").
- **Reproduce the checks:**
  ```sh
  # relative links (1.6)
  python3 - <<'PY'
  import os,re,glob
  root='opensource/docs/incoming'; link_re=re.compile(r'\[([^\]]*)\]\(([^)]+)\)')
  for f in sorted(glob.glob(root+'/**/*.md',recursive=True)):
      txt=re.sub(r'```.*?```','',open(f,encoding='utf-8',errors='replace').read(),flags=re.S)
      for m in link_re.finditer(txt):
          t=m.group(2).strip()
          if t.startswith(('http://','https://','mailto:','#','tel:','data:')): continue
          p=t.split('#')[0].split('?')[0]
          if p and not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(f),p))):
              print(f,'->',t)
  PY
  # lane count vs index coverage (1.3)
  cd opensource/docs/incoming && ls -d */ | wc -l
  grep -c '^| wifi-\||^| `wifi-' wifi-closeout/LANE-INDEX.md
  # tail order (1.1)
  grep -n '^## 2026-11-2[89]' ../../../mem-entries.md | tail -12
  # bench link (P0-5)
  ip -br addr | grep -E '192\.168\.(1|10)\.'
  ```
