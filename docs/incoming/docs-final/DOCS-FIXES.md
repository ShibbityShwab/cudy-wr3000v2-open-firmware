# DOCS-FIXES - the P1 docs edits, copy-pasteable (docs-final lane, host-only)

**Lane:** `docs-final` (HOST-ONLY docs lane; no router contact, no git, no secrets, no vendor
bytes). **Written:** 2026-11-28 (host clock; the repo's ledger tail is clock-skewed - see the
reading rule in edit 1 and edit 2). **Line numbers** are against the working tree as read at
2026-11-28 13:45 +07; every edit also quotes its anchor text, so a later line shift cannot
mis-apply it.

**Scope.** This file is the only thing this lane wrote. It is the report **plus the exact
replacement TEXT** for the Lead to apply - **none of the proposed edits below are applied**.
The write scope is `opensource/docs/incoming/docs-final/` only.

**Sources.** `opensource/docs/incoming/cleanup/CLEANUP-PLAN.md` (the P1 items; read in full),
`opensource/docs/incoming/audit/AUDIT.md` (claim audit), `mem-entries.md` (read only; the
append-latest block and the 2026-11-29 tail), `STATUS.md` sec. 3n/4, the newest lane docs
(`wifi-two-cycle/`, `wifi-rx-chan-fix/`, `wifi-macadmit-final/`, `wifi-fw-record-apply/`,
`wifi-vendor-order/`), and a fresh stdlib-only relative-link walk over
`opensource/docs/incoming/**/*.md`.

**Edits the tree already carries - verified, do NOT re-apply:**

- `CURRENT-TRUTHS.md` L11: the bench-link adapter is already `enp103s0u1u3` (the plan's P0-5
  adapter edit is done).
- `EVIDENCE-INDEX.md` L164-167: the campaign rows **EV-286..EV-289 already exist** (the P0-4
  append is done). One residue remains: the stale EV-285 pin (Appendix B).
- `campaign-summary/README.md`: the correction block, the PD17 passage and the tail-order note in
  the authority block are present. The sources table rows are still stale (Appendix B, P1-3).
- The **PD18 aliases** (PD18-PAIRB / PD18-STAGE) are present in `wifi-macrx-admit/` and
  `wifi-beacon-stage/` (P0-1 mostly applied). The `wifi-macrx-admit` "not fired" row remains
  (Appendix B, P1-6).
- `README.md` has been refreshed (ledger-reading note, F1/RX/two-cycle rows); the stale
  "19-patch"/"001-017" rows are still there (Appendix B note).
- `opensource/docs/incoming/LANE-INDEX.md` exists (auto-generated navigation; it has no
  state/superseded columns - that part of P1-1 is not done; see Appendix B).

**How to apply.** Edits are in the mission's order (1-5), each a self-contained block with
`file` + `anchor` + `OLD` -> `NEW`. Apply with an edit/patch tool, not a blind `sed` (some
targets occur several times per file). Section 6 has the post-apply checks. Nothing here needs
git; no git command was run.

**The edit list (apply in this order):**

1. `CURRENT-TRUTHS.md` - replace the 4-line header block with the banner (Section 1).
2. `SESSION-HANDOVER.md` - replace the whole file with the refreshed snapshot (Section 2).
3. The link targets - 28 occurrences across the plan's 20 rows + 1 new miss (Section 3;
   Appendix A has the corrected line numbers).
4. `PD17` - the alias note (4.1 insert), the vendor-order NEVER row + CANDIDATE row (4.2), the
   second suppressor sentence (4.3); 4.4 is optional.
5. `REVERSAL-REPORT.md` (addendum + 6 row scopes) and `PLAN-FULL-REVERSAL.md` (addendum + 4 row
   scopes) - report-only corrections (Section 5).
6. Appendix B: the other P1 residues, if the Lead wants the full hygiene set in one pass.

---

## 1. CURRENT-TRUTHS.md - the stale banner (brief item 1; cleanup plan P1-7)

**File:** `CURRENT-TRUTHS.md` (repo root). **Edit:** replace the entire header block (current
lines 1-4, quoted below) with the new block.

OLD (lines 1-4, verbatim):

```markdown
# Current truths (2026-11-17)

Curated summary. `STATUS.md` is the only live status page and wins over this file; the
ledger is the long form and the newest dated entry wins. Physical invariants: `BENCH-FACTS.md`.
```

NEW (replacement block):

```markdown
# Current truths (2026-11-17) - snapshot, NOT the live state

> **Snapshot 2026-11-17; do not act on this file's state claims.** The live page is
> [`STATUS.md`](STATUS.md) section 4. The authoritative newest evidence is the
> **append-latest ledger block (2026-11-28 11:45-16:40)**: the ledger's tail dates are
> clock-skewed, so read the tail by **append order**, not by date (the newest-dated entry is
> 2026-11-29 20:00 and appears earlier in the file - this is the one exception to "the newest
> dated entry wins", made because the tail dates are corrupted). Verification of the campaign's
> claims, artifact hashes and KATs is
> [`opensource/docs/incoming/audit/AUDIT.md`](opensource/docs/incoming/audit/AUDIT.md) - 44
> campaign artifacts re-hashed with 0 mismatches and 9 lane KATs reproduced at their claimed
> counts; the
> campaign record is
> [`opensource/docs/incoming/campaign-summary/README.md`](opensource/docs/incoming/campaign-summary/README.md).
> `BENCH-FACTS.md` remains the physical-invariant source of truth.

Curated 2026-11-17 summary, kept as history. `STATUS.md` section 4 is the only live status page
and wins over this file; the ledger tail is read by append order (see the banner). Physical
invariants: [`BENCH-FACTS.md`](BENCH-FACTS.md).
```

**Why this shape.** The brief asks for the explicit banner pointing at the newest ledger **and**
the audit. The one-line rule the plan asked for ("STATUS wins") is kept, but the ledger rule is
corrected: the tail's append order (not its clock-corrupted dates) is what makes a block newest
(cleanup plan 1.1/1.5; audit sec. 5). The banner also names the audit's verdict so a reader
cannot take the file's 2026-11-17 state bullets for current (its "G5 vendor-only", "no upstream
target/DTS/series", "box state 2026-11-16" bullets all predate the campaign/later work; they
are covered by "do not act on state claims").

**Verification:** `grep -n "append order" CURRENT-TRUTHS.md` shows the banner; the three relative
links resolve from the repo root.

---

## 2. SESSION-HANDOVER.md - the refreshed snapshot (brief item 2; cleanup plan P2-2)

**File:** `SESSION-HANDOVER.md` (repo root). **Edit:** replace the **entire file** with the text
below. The file itself says "Refresh this file instead of appending to it" (L8-9), so a full
replacement is the intended form; this snapshot folds in the append-latest ledger block
(2026-11-28 11:45-16:40), the 2026-11-29 campaign entries (F1 02:20, image 04:00, Image B 08:00,
delivery 17:00/18:30, PD5C 19:30, 5G TBTT 20:00) and the audit's corrections. It replaces the
2026-11-28 04:30 snapshot, whose state section is pre-campaign (RX "open", 5G "NOT on air",
"band-1 MAC start 0x0242" gap).

NEW (the complete replacement file):

````markdown
# SESSION-HANDOVER - Cudy WR3000 v2.0 (snapshot refreshed 2026-11-28, after the PD campaign close)

**What this is.** A one-page, dated snapshot for the next session or agent: the verified state,
the open items, the exact next commands and the lane pointer. It is **not** the live page:
[`STATUS.md`](STATUS.md) wins (section 4 is the current state and the next action), the physical
invariants are in [`BENCH-FACTS.md`](BENCH-FACTS.md), the procedure is
[`RUNBOOK.md`](RUNBOOK.md), the rules that cost fires are [`LESSONS.md`](LESSONS.md), and the
newest ledger evidence wins over any older claim. Refresh this file instead of appending to it.

> **Reading the ledger first (the tail rule).** `mem-entries.md` is append-only but its tail
> dates are clock-skewed: the **last-appended** block is dated **2026-11-28 11:45-16:40** (the
> pair-B SMAC fire, the 2.4 RX-mode/table probes, the 5G staging via the two-cycle fix and the
> full-arm fire) while the **newest-dated** entry is **2026-11-29 20:00** and appears earlier in
> the file. Read the tail by **append order for state** (the last block wins - the one exception
> to "newest dated entry wins", made because the tail dates are clock-corrupted); read by date
> only for the campaign narrative. Never reorder or edit the ledger. The campaign record is
> [`opensource/docs/incoming/campaign-summary/README.md`](opensource/docs/incoming/campaign-summary/README.md);
> the independent claim audit is
> [`opensource/docs/incoming/audit/AUDIT.md`](opensource/docs/incoming/audit/AUDIT.md).

## 1. State (verified; latest appended ledger block 2026-11-28 16:40; newest date 2026-11-29 20:00)

- **Bench box.** pair B = our 6.18 image (bench image, not a release); pair A = stock 2.5.24.
  Page golden `0x86807FEF` / state 1 / mask 0 when healthy; a firmware exception needs a
  power-cycle (the SoC reboot does not reset a stuck Wi-Fi chip). The exact pair-B image identity
  is **unreconciled** - candidates are `ae5e28bf` (#1, flashed+validated 2026-11-27),
  `0efcd1f1` (the 2026-11-29 final bake, 6,922,559 B) and "Image B" (SAE hostapd + wpa3 module
  `c7124bb9`, flashed+verified 2026-11-29) - read the flash receipt before the next fire.
  Recovery is physical (RESET-hold + TFTP); the TFTP door is armed only while a man is at the
  bench.
- **The soft cycle (proven 2026-11-28).** `tools/rsh.sh 'sync; sync; reboot -f'` takes the box
  down and it returns to a fresh boot in ~30 s (the forced syscall is needed; the double `sync`
  protects the overlay). It replaces the physical power-cycle for **routine firmware-variant
  test cycles** - not for a failed boot (that recovery is still physical) and not for a stuck
  Wi-Fi chip exception. If the box does not ping back in ~3 minutes, treat it as needing the
  physical recovery. References: `BENCH-FACTS.md` "The soft cycle"; `RUNBOOK.md` "The soft cycle".
- **The F1 is CLOSED (2026-11-29 02:20).** Client frames received by the MAC reach the host as
  D2H `g1 id13` full-frame messages (four in one boot: `len=375`, `total=0x177`, tag `0x5a5a`,
  page `0x86807FEF` golden, mask 0; module `e63ebb62`). Fix chain: the `set_mac_addr` VAP
  identity + the `ctx_create_band` C2 fix + `chan_tx_cali` + the W-PD12C panic-slot zero + the
  mode/state phase.
- **The delivery gate (2026-11-29 17:00/18:30).** The arriving frames died in **our own**
  `rx_parse` channel check (RX-info `+7` = `0x00` on the host-driven AP; the firmware's unset
  per-chip cache). The `rx_chan_check` fix delivers: the parse decodes a real client frame
  (`total=114 ch=6 subtype=0x04`) and hands it to `cfg80211_rx_mgmt` on a boot with the beacon on
  air. **Correction:** the 17:00 reading "`hdr[4]=0xb0` = an AUTH arrived" is **withdrawn** -
  `0xb0` is the transport total-length low byte (176 = 116+60) and the frame control lives at
  payload+`0x30`; the delivered frames are probes (subtype `0x04`) and the unicast auth **never
  arrives** (audit sec. 4).
- **2.4 GHz.** The beacon is real on the beaconing class of boots (the independent host observer
  sees BSS `02:00:68:69:35:01`); the role-0 admission record (`0x02000009`) coexists with it and
  the role-1 record (`0x0200000B`) suppresses it. The client's unicast auth is dropped before the
  host path (Case C; counters `0x00330B11`, producer 17 vs descriptor 11). The pair-B SMAC fire
  (2026-11-28 11:45) wrote both address pairs `0x00000200/0x68693501` + the record + the beacon
  and the auth still timed out. **Correction (2026-11-28 14:00):** the "SMAC hard-MAC comparator"
  reading of the `+0x50` masked write (`0xF3BD027B`; accept-all `0xFFFFFFFF` -> `0xF3FF03FF`) is
  withdrawn - that write is the band-start transient, not an RX gate. The host sets the MAC RX
  mode via the vendor messages g0 id1 key `0x0069` ({mode,band,bw}) and key `0x0073` (state 4;
  our line sent state 1); those post (14:30), the corrected-address RX-mode field reads
  `0x14000809` with bit 26 set (15:45), and the admission hash table is linked+valid (16:20, M1
  exonerated). The remaining 2.4 gate = **M2**: the SMAC-side comparator or the
  create -> band-start -> set_mac ordering.
- **5G - the staging is SOLVED (2026-11-28 16:00, the two-cycle fix).** The original create-first
  order + the key-0x0064 second (bind) cycle, `vap_two_cycle=1` and `ctx_create_band=0`, brings
  `wlan5` AP-ENABLED with G1 = `0x0015E570` (band object bound), G2 = `0x00175A18` (publish word),
  the beacon descriptor staged at `entry1+0x48 = 0x0201D1A8`, the per-link dword `0x00010010`,
  page golden/mask 0. The full-arm fire (16:40) reproduces the staging deterministically and the
  arm registers take the exact armed values by host write (`0x4010C220 = 0x1039`,
  `0x40114548 = 0x6101`, `0x4010E150 = 0x33`, `0x4011480C = 0x5`) - but the 5200 MHz beacon is
  **not observed** on air (the observer NIC reported 0 for both SSIDs, so this is "not observed",
  not a hard negative). The host-reachable 5G emission surface is exhausted: both bands terminate
  at the SMAC (the 2.4 at the unicast admission, the 5G at the descriptor fetch/TBTT).
- **Images.** #1 `ae5e28bf` flashed+validated 2026-11-27; #3 `4cd85b5d` (7,843,840 B)
  host-verified 129/129, **not flashed**; final image `0efcd1f1` (6,922,559 B; rootfs UBI
  `6196232d`, all-patch module `5b587949`) baked 2026-11-29 04:00; Image B (SAE hostapd + wpa3
  module `c7124bb9`) flashed+verified 2026-11-29 08:00. Reconcile pair B before any flash.
- **Upstream (separate track).** Target skeleton/DTS/image recipe and the review-form kernel
  series exist (v1 26 patches / v2 composed 30). **No submission**; the v2 compile gate is
  currently FAIL (the tvsensor insert mis-anchor - `upstream-v4/VERIFY-COMPILE.md`), and the v4
  active-DTS change still owes **one attended boot**. Bench gates are not upstream progress.
- **Docs.** The live page is `STATUS.md` sec. 4, but its "frontier CLOSED" paragraph and its
  SMAC-comparator boundary predate the 2026-11-28 13:30-16:40 block (the cleanup plan P0-2
  replaces them). The lane map is
  [`opensource/docs/incoming/LANE-INDEX.md`](opensource/docs/incoming/LANE-INDEX.md) (navigation
  only). The cleanup register is
  [`opensource/docs/incoming/cleanup/CLEANUP-PLAN.md`](opensource/docs/incoming/cleanup/CLEANUP-PLAN.md);
  the proposed docs patches are in
  [`opensource/docs/incoming/docs-final/DOCS-FIXES.md`](opensource/docs/incoming/docs-final/DOCS-FIXES.md).

## 2. Open items (ranked)

1. **5G last gate.** The staging + arm are proven; the remaining lever is the SMAC's own
   descriptor fetch/TBTT (no host-reachable write left). Re-check with a reliable observer before
   calling the 5200 beacon absent; the staged `entry1+0x48` value is the PASS datum already
   achieved.
2. **2.4 last gate.** M2 - the SMAC-side comparator or the create -> band-start -> set_mac
   ordering. The read-only instrument is `wifi-macadmit-final/PROBES.md` P1-P15 with decision
   rules D1-D5.
3. **The admission/beacon circularity** (role bits) stays the open question if the 2.4 route is
   retried: role `0x0B` admits but suppresses the beacon, role `0x09` keeps the beacon but the
   unicast auth is dropped, and the vendor does both (its ordering is not replicated). Never fire
   the role-1 suppressor variants (H14 / PD14 / PD16). `PD17-ROLERESTORE` is a separate
   arm-gated restore candidate (`wifi-fw-record-apply/`), not a suppressor.
4. **Images.** Reconcile pair B's identity; then the next flash decision (Lead, attended,
   rootfs-only - the kernel slot is unchanged).
5. **Upstream.** Regenerate the v2 0012 fix + re-run the compile gate; the one attended boot of
   the v4 active-DTS change; then the owner decisions (MAINTAINERS/DCO, the curated sync, the
   history purge, the posting).
6. **Docs.** Apply the cleanup plan P0s (STATUS 4, README remnants, EVIDENCE-INDEX EV-285,
   P1-3/P1-6) and this handover; do not edit the append-only ledger.

## 3. Exact next commands

**Every fire is the Lead's, with a human at the bench, the recovery card READY and a read-only
UART capture running. Host-only work needs none of that.**

### A. Session start (every time)

```sh
tools/session-brief.sh
tools/bench-link.sh
tools/recovery-card.sh
tools/uart-capture.sh start --label <label> --timeout 900
tools/check-repo.sh
```

### B. The soft cycle (before a fresh rung; routine cycles only)

```sh
tools/rsh.sh 'sync; sync; reboot -f'   # fresh boot in ~30 s; the double sync protects the overlay
# wait for ping; no ping in ~3 min => physical recovery (power-off + RESET + TFTP; human)
tools/bench-link.sh                    # re-check the box link after the boot
```

The soft cycle does **not** reset a stuck Wi-Fi chip exception and is not the recovery door;
`tools/recovery-card.sh` must still be READY before any fire.

### C. The 5G rung (the staging is solved; the two-cycle line is current)

Follow `opensource/docs/incoming/wifi-two-cycle/FIRE-RECIPE.md`: the R5 5G line with
`vap_two_cycle=1` (create-first kept; the bind cycle inserted before `vap_start_g0`;
`vap_order_fix=0` forced; `ctx_create_band=0`). Deploy the fire module (437,432 B, sha256
`320cba6c...`, 84 params). PASS datum already achieved = `entry1+0x48 != 0` (staged descriptor
`0x0201D1A8`); the follow-up is the full-arm host writes (the 2026-11-28 16:40 values) and a
reliable 5200 MHz observer check. Do not load a `FIRMWARE.PD18.bin` whose identity is not
certain (the PD18 collision: PD18-PAIRB `80561b6f` vs PD18-STAGE `ef42c9ed`; deploy only under
the alias name).

### D. The 2.4 probe pack (read-only first)

Follow `opensource/docs/incoming/wifi-macadmit-final/PROBES.md` P1-P15 and decision rules D1-D5
(no firmware patch; the `wifi-rx-chan-fix` module carries the delivery fix). The PD18-PAIRB
image (`80561b6f...`, fired 2026-11-28 11:45) is the replay reference, not a new fire.

### E. Image install (Lead, attended; rootfs-only)

Read the flash receipt for the pair-B identity first, then the rootfs-only sequence in
`opensource/docs/incoming/wifi-image-3/FLASH-FEASIBILITY.md` (kernelb unchanged; rollback =
stock pair A + the previous rootfs UBI). Re-push the PD4 firmware + `wifi_block.bin` by hand
after any image write (policy artifacts are never packaged).

### F. Close-out rules (carried from AGENTS/BENCH-FACTS)

UART is READ-ONLY (never transmit). Recovery is physical; an agent cannot power-cycle or hold
RESET. No fire without preflight PASS + armed recovery + human + read-only capture. Never write
CA `0x400392F0`, never read `0x10161000`, never `rmmod` the vendor modules, never replace
`/etc/rc.d/luofu` wholesale. No vendor binaries/firmware bytes/secrets in tracked text. Bench
gates are not upstream progress.

## 4. Lanes - where the current answer lives

(The live map is `opensource/docs/incoming/LANE-INDEX.md`; this table names the lanes that carry
the current answer, so the next session does not open a superseded one.)

| area | current lane/dev | state |
| --- | --- | --- |
| F1 closure | `wifi-vapmac-fire/` + `campaign-summary/` | CLOSED (2026-11-29 02:20) |
| delivery gate | `wifi-rx-chan-fix/` | FIXED (KAT 89/89); probes deliver to cfg80211 |
| 2.4 admission | `wifi-macadmit-final/` (probe pack), `wifi-class-route/`, `wifi-rxmode/`, `wifi-vendor-assoc/` | M2 residual |
| 5G staging | `wifi-two-cycle/` (CURRENT), `wifi-5g-gates/`, `wifi-vap-order/` (the reorder, superseded by the two-cycle) | SOLVED 2026-11-28 16:00; full-arm fire 16:40 |
| 5G staging-cave builds | `wifi-beacon-stage/`, `wifi-stage-gates/` (PD18-STAGE, PD19) | decode record; superseded by the two-cycle staging rung |
| admission record / PD17 | `wifi-fw-record-apply/` (PD17-ROLERESTORE, unfired), `wifi-double-setmac/`, `wifi-h2-role/` | record route proven; role/beacon circularity decode |
| fire hygiene | `firepack/` (pins + FIRE-ORDER), `tools/fire-preflight.sh` | 18/18 pins verified; use before every fire |
| campaign record | `campaign-summary/README.md` + `audit/AUDIT.md` | definitive record + independent claim audit |
| docs cleanup | `cleanup/CLEANUP-PLAN.md`, `docs-final/DOCS-FIXES.md` | P0/P1 list; the Lead applies |
| upstream | `opensource/upstream/series-6.18/`, `upstream-v4/` | v1 26 / v2 30; no submission; one attended boot owed |

Earlier lanes (transport, HCC, driver, HE caps, BA, rate control, scan, image chain, app-IE,
PCIe/6.x experiments) are committed under the same directory tree; `mem-entries-INDEX.md`
indexes the ledger and `EVIDENCE-INDEX.md` maps claims to artifacts. The publication policy is
[`PUBLISH.md`](PUBLISH.md); the upstream target/series lives in
[`opensource/docs/`](opensource/docs/) and `opensource/upstream/`.
````

**Notes on the replacement.**

- Every relative link in it resolves from the repo root (checked with the same walker as
  Section 6).
- It keeps the old page's functions (state, open items, exact commands, lane pointer) and drops
  the 2026-11-27/28 task-status table (tasks 191-206 are long delivered/superseded; the lane
  dirs keep the record).
- It states the corrections the audit makes (the `0xb0`/AUTH and the SMAC-comparator readings);
  without those the page would repeat withdrawn claims.
- It records the soft cycle with its limit (routine cycles only; no stuck-chip reset; recovery
  still physical) - the ledger's 2026-11-28 14:45 entry and `BENCH-FACTS.md` "The soft cycle".

---

## 3. The 20 broken markdown links - exact fixes (brief item 3; cleanup plan P1-2)

**Current state of the check:** 32 missing relative links in 15 files under
`opensource/docs/incoming/`. Of those, **28 link occurrences in 25 lines across 13 files are
exactly the plan's 20-row table** (the plan's "(2x)/(3x)" notes, but see the line-number
corrections in Appendix A - several rows name only one of their occurrences); all 28 proposed
targets were verified to exist with the file's directory as base. The other 4 misses are:
**1 real new miss** (3.21) + **3 false positives inside CLEANUP-PLAN.md itself** (prose
link-shaped text, a quoted recipe-file example and a `../<successor>/` template - not links to
fix). After applying Sections 3.1-3.21 the walker should report exactly those 3 false positives.

Apply the substitutions per file (each line's link text stays as it is; only the target changes,
except 3.12/3.13 where the display path is corrected too so it matches the target).

### 3.1 `opensource/docs/incoming/wifi-r2r3/R2-ASSOC.md` (4 links)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 26 | ``](../evidence/01-verify.txt)`` | ``](evidence/01-verify.txt)`` |
| 27 | ``](../evidence/build-run.log)`` | ``](evidence/build-run.log)`` |
| 27, 115 | ``](../REPORT.md)`` | ``](REPORT.md)`` (2 occurrences: L27 and L115 - replace both) |

### 3.2 `opensource/docs/incoming/wifi-r2r3/TABLES.md` (4 links)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 18, 69 | ``](../evidence/00-source-pins.txt)`` | ``](evidence/00-source-pins.txt)`` (2 occurrences) |
| 52 | ``](../evidence/03-artifact-identity.txt)`` | ``](evidence/03-artifact-identity.txt)`` |
| 98 | ``](../fixtures/hostapd-wpa2.conf)`` | ``](fixtures/hostapd-wpa2.conf)`` |

### 3.3 `opensource/docs/incoming/wifi-r2r3/R3-DATA.md` (2 links)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 184 | ``](../fixtures/dnsmasq-r3.sh)`` | ``](fixtures/dnsmasq-r3.sh)`` |
| 185 | ``](../fixtures/r3-data-ladder.sh)`` | ``](fixtures/r3-data-ladder.sh)`` |

### 3.4 `opensource/docs/incoming/wifi-r2r3/WPA2.md` (1 link)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 33 | ``](../fixtures/hostapd-wpa2.conf)`` | ``](fixtures/hostapd-wpa2.conf)`` |

### 3.5 `opensource/docs/incoming/wifi-rx-chan-fix/LAYOUT.md` (4 links)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 22, 109, 141 | ``](../tools/decode_live.py)`` | ``](tools/decode_live.py)`` (3 occurrences) |
| 23 | ``](../tools/rx_chan_fix_selftest.c)`` | ``](tools/rx_chan_fix_selftest.c)`` |

### 3.6 `opensource/docs/incoming/dfs160/README.md` (3 links)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 56, 83 | ``](FIRE-RECIPE.md)`` | ``](../dfs160b/FIRE-RECIPE.md)`` (2 occurrences) |
| 57 | ``](hostapd/)`` | ``](../dfs160b/hostapd/)`` |

### 3.7 `opensource/docs/incoming/dfs160/REPORT.md` (1 link)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 6 | ``](FIRE-RECIPE.md)`` | ``](../dfs160b/FIRE-RECIPE.md)`` |

### 3.8 `opensource/docs/incoming/monitor-mode/README.md` (1 link)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 25 | ``](BUILD-NOTES.md)`` | ``](../monitor2/BUILD-NOTES.md)`` |

### 3.9 `opensource/docs/incoming/monitor-mode/FIRE-RECIPE.md` (1 link)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 7 | ``](BUILD-NOTES.md)`` | ``](../monitor2/BUILD-NOTES.md)`` |

### 3.10 `opensource/docs/incoming/monitor-mode/REPORT.md` (1 link)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 7 | ``](BUILD-NOTES.md)`` | ``](../monitor2/BUILD-NOTES.md)`` |

### 3.11 `opensource/docs/incoming/upstream-dts/README.md` (3 links)

| line | replace this exact text | with this |
| ---: | --- | --- |
| 26, 50 | ``](REPORT.md)`` | ``](../upstream2/REPORT.md)`` (2 occurrences: L26 and L50) |
| 26 | ``](SUMMARY.md)`` | ``](../upstream2/SUMMARY.md)`` |

### 3.12 `opensource/docs/incoming/upstream-v4/README.md` (1 link)

The file is `opensource/docs/incoming/upstream-v4/README.md`; the link on L63 is a bracket-pair
display path followed by a parenthesised target. Replace the **target** `../../upstream/series-6.18/`
with `../../../upstream/series-6.18/`, and change the **display path** in the same bracket pair
from `../../upstream/series-6.18/` to `../../../upstream/series-6.18/` (one level deeper: the
correct path is `opensource/upstream/series-6.18/`).

### 3.13 `opensource/docs/incoming/upstream-v4/VERIFY-COMPILE.md` (2 links)

Both on L179; replace the targets (and the display paths in the same bracket pairs):
- target `../upstream/compose/` -> `../../../upstream/compose/`
- target `../upstream/series-6.18/validation/sha256sums.txt` ->
  `../../../upstream/series-6.18/validation/sha256sums.txt`

### 3.21 Extra - a new miss created after the plan (not in the 20)

`opensource/docs/incoming/LANE-INDEX.md` L139 copies the `wifi-h2d-inject` row's link text from
the lane README, so its link target `REPORT.md` resolves to the incoming root. Fix the target:

| line | replace this exact target text | with this |
| ---: | --- | --- |
| 139 | ``](REPORT.md)`` | ``](wifi-h2d-inject/REPORT.md)`` |

(The other 3 current misses are the false positives noted above; leave them.)

---

## 4. PD17 alias - the recordapply vs vendor-order wording conflict (brief item 4; cleanup plan P1-4)

**The conflict.** One PD17 artifact exists: `wifi-fw-record-apply/PD17-ROLERESTORE.recipe.json`
(928,920 B, sha256 `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9`, unfired,
KAT 106/106) = PD4 + an **arm-gated role restore**. `wifi-vendor-order/TABLES.md` L100's NEVER
row lists *"PD17 `role=1`"* among the beacon suppressors / do-not-rerun set, while
`campaign-summary/README.md` O2 proposes firing PD17 (the restore) as the circularity candidate.
One is a suppressor, the other a restore - fix the names, do not rename any artifact or change
any byte (the pins stay valid).

### 4.1 `opensource/docs/incoming/wifi-fw-record-apply/README.md` - add the alias note

**Anchor:** the file starts with the title line, a blank line, then `**Lane:** ...`. Insert the
new paragraph **between the title and `**Lane:**`** (a new block quote + a blank line).

INSERT:

```markdown
> **Alias - PD17-ROLERESTORE (one artifact, not a suppressor).** The lane's PD17 artifact
> (`PD17-ROLERESTORE.recipe.json`; 928,920 B, sha256 `4fa45dab...`; unfired; KAT 106/106) is the
> arm-gated role *restore* that follows the record apply. It is **not** the "PD17 `role=1`" beacon
> suppressor that `../wifi-vendor-order/TABLES.md` lists under NEVER - the suppressor is only the
> *armed* role-1 cell, and the unarmed path is vendor-identical. Use this alias in every fire
> plan that says "PD17".
```

### 4.2 `opensource/docs/incoming/wifi-vendor-order/TABLES.md` - fix the NEVER row, add the CANDIDATE row

**Anchor:** the T6 fire-decision matrix, the last row (line 100). Replace the row and add one
row after it.

OLD (L100, verbatim):

```markdown
| NEVER | H14 role write / PD14 `movs r3,#1` / PD16 / PD17 `role=1` | - | these are the beacon suppressors; do not re-run them |
```

NEW (replacement row + the new CANDIDATE row):

```markdown
| NEVER | H14 role write / PD14 `movs r3,#1` / PD16 (the role patches) | - | these are the beacon suppressors; do not re-run them |
| CANDIDATE | **PD17-ROLERESTORE** (`4fa45dab...`, unfired) | - | the arm-gated per-link role restore after the record apply (one artifact - not a second "PD17 `role=1`" image); the circularity candidate named in `../campaign-summary/` O2; never conflate it with the NEVER row above |
```

### 4.3 `opensource/docs/incoming/wifi-vendor-order/FIRE-RECIPE.md` - the second suppressor mention (audit sec. 2)

The audit flags L47 as the other place that folds PD17 into the never-fire set. Replace the
sentence.

OLD (L47, verbatim):

```markdown
delivery. **No H14 host role write, no PD14/PD16/PD17 firmware.**
```

NEW:

```markdown
delivery. **No H14 host role write, no PD14/PD16 firmware, and no PD17 `role=1` suppressor** -
the separate PD17-ROLERESTORE candidate (`../wifi-fw-record-apply/`) is an arm-gated restore and
is not this fire.
```

### 4.4 Optional - disambiguate the campaign-summary proposal

`campaign-summary/README.md` L404 proposes "*fire **PD17** (built 106/106)*". With the alias
note (4.1) this is unambiguous, but the cheapest hardening is to change the name there too:

| anchor | replace this exact text | with this |
| --- | --- | --- |
| L404, inside O2 | ``fire **PD17** (built 106/106)`` | ``fire **PD17-ROLERESTORE** (built 106/106; the arm-gated restore, not the "role=1" suppressor)`` |

**Verification (after 4.1-4.3):**

```sh
grep -n "PD17" opensource/docs/incoming/wifi-vendor-order/TABLES.md
# expect: no "PD17 `role=1`" in the NEVER row; one CANDIDATE row naming PD17-ROLERESTORE
grep -n "PD17-ROLERESTORE" opensource/docs/incoming/wifi-fw-record-apply/README.md
# expect: the title line, the alias block, the pins row
# and the artifact sha is unchanged (the edit is text-only):
grep -n "4fa45dab" opensource/docs/incoming/wifi-fw-record-apply/README.md
```

---

## 5. REVERSAL-REPORT.md / PLAN-FULL-REVERSAL.md - the claims contradicted by the campaign (brief item 5; REPORT ONLY)

**Finding first.** Neither file claims "the F1 is open": `REVERSAL-REPORT.md` has **0** matches
for "F1"; `PLAN-FULL-REVERSAL.md`'s four "F1" strings are hex values (`0x8F1E02AA`, ...), not
the F1. Both files are dated 2026-11-18 and are scoped to the **5.10 bench-reversal line** +
the host-only 001-017 upstream preparation, so the campaign (the 6.18 clean-room Wi-Fi line) is a
**different track** - the fixes below are therefore **scope corrections + pointers**, not
rewrites of the historical record, plus the two genuinely stale upstream/milestone numbers.
(The "F1 in flight"/"RX open" wording the brief refers to lives in the older `README.md`/
`STATUS.md` lines that P0-2/P0-3 already replace, not in these two files.)

### 5.1 REVERSAL-REPORT.md

**Edit A (the smallest fix that prevents a wrong reading).** Insert a new block quote
immediately **before** the `> **Publication boundary.**` block (current L24), i.e. after the
2026-11-18 addendum block. INSERT:

```markdown
> **Addendum (2026-11-28, after the pins): the Wi-Fi lines.** This report is scoped to the
> **5.10 bench-reversal line** (vendor userspace on our kernel) and the host-only 001-017
> upstream preparation. A **separate 6.18 clean-room line** ran the PD campaign on this unit:
> our own cfg80211 driver brings up the 2.4 GHz AP, the F1 is closed (client frames reach the
> host as D2H `g1 id13`), our `rx_parse` delivers probes to `cfg80211_rx_mgmt` after the
> `rx_chan_check` fix, and the 5G beacon staging is crossed by the two-cycle bind; the remaining
> walls are the MAC unicast admission (2.4) and the SMAC descriptor fetch (5G). The sentences
> below that say "Wi-Fi is vendor-only" / "no wiphy from our driver" describe the **reversal
> line only** and must not be read as the current Wi-Fi state. Record:
> `opensource/docs/incoming/campaign-summary/README.md`; audit:
> `opensource/docs/incoming/audit/AUDIT.md`; live page: `STATUS.md` sec. 4.
```

**Edit B (row-level corrections, in reading order; each is an anchor + the minimal change).**

- **B1 - §1.1 L95.** In `Out of scope here: Wi-Fi data-path bring-up (vendor-only today, [X]); ...`,
  replace `vendor-only today` with `vendor-only on the 5.10 reversal line; the separate 6.18
  clean-room line has its own driver + campaign record (see the addendum)`.
- **B2 - §6.2 G5 row L839.** The row's cells currently read "G5 Wi-Fi on our kernel" /
  "vendor-only" / "the vendor modules provide the radio; no wiphy from our driver". Make the
  scope explicit: change the first cell to `**G5** Wi-Fi on our kernel (**5.10 reversal line**)`
  and the last cell to `the vendor modules provide the radio on the 5.10 line; the 6.18
  clean-room line runs our own cfg80211 driver - see the addendum`.
- **B3 - §7.4 Wi-Fi row L1051.** The row starts "Wi-Fi | vendor-only; a cfg80211 wiphy+netdev was
  registered in an earlier phase, ..." and its last cell ends "... no mac80211 path; closed blob
  [X]". Change the first cell to `Wi-Fi (**5.10 reversal line**)` and append to the last cell:
  `; the 6.18 clean-room line has its own driver + campaign record (addendum)`. Keep the
  closed-blob statement - the vendor firmware blob is still closed.
- **B4 - §10.1 G5 row L1314.** Append to the row's last cell: ` (5.10 reversal line; the 6.18
  clean-room line is a separate image - see the addendum)`.
- **B5 - §6.2 M5/M6 sentence L842-844.** After "... **M6** = our own OpenWrt rootfs on the board
  (not reached)." append: ` **Correction (2026-11-28):** M6 - our own OpenWrt rootfs on the board
  - was **reached in substance** on pair B by the separate 6.18 clean-room image (a bench image,
  not a release); the M5/M6 framing belongs to the 5.10 reversal line.`
- **B6 - §0 item 5 L62-65.** Replace the phrase "17-patch kernel/binding series (001–017)" and the
  later "17 patches" with: "the 001-017 host-validated port (the older line) and the current
  review-form series **v1 26 / v2 composed 30** patches (`opensource/upstream/series-6.18/README.md`;
  host-only, nothing submitted)". This is later-record drift, not a campaign contradiction; the
  001-017 tables in §7/§8 remain the dated record.

### 5.2 PLAN-FULL-REVERSAL.md

**Edit A (addendum after the header block).** Insert after the `Supersedes nothing; extends ...`
line (L10). INSERT:

```markdown
> **Addendum (2026-11-28): the Wi-Fi state is not this plan's 2026-11-13 snapshot.** This plan
> is the 5.10 bench-reversal line. A separate 6.18 clean-room line now runs our own cfg80211
> driver on pair B: the 2.4 AP + beacon are live (host observer), the F1 is closed, probes
> deliver to cfg80211, and the 5G staging is crossed by the two-cycle bind; association is still
> blocked at the MAC unicast admission. That is a **bench image, not a release**, and it does not
> change this plan's definition of done on the reversal line. Record:
> `opensource/docs/incoming/campaign-summary/README.md`; audit:
> `opensource/docs/incoming/audit/AUDIT.md`; live page: `STATUS.md` sec. 4.
```

**Edit B (row-level corrections).**

- **B1 - snapshot table L45.** The row currently reads "Wi-Fi | superseded: G5 vendor-only, no
  wiphy from our driver". Replace it with: `| Wi-Fi | 2026-11-13 snapshot: G5 vendor-only **on the
  5.10 line**; the 6.18 clean-room line runs our own cfg80211 driver (addendum) | ... |`.
- **B2 - definition of done #4, L22-24.** The item wraps as "4. Wi-Fi works on OUR kernel: 2
  wiphys, 6 interfaces, calibration `[SUCC]` on both bands, and a" / "client can associate. This
  is the hardest gate and the one that decides whether the reversal is usable." Append a new
  sentence after the item's closing sentence: ` **Status 2026-11-28:** partially met on the
  separate 6.18 clean-room line (2.4 AP + beacon on air, F1 closed, probe delivery to cfg80211);
  client association is still blocked at the MAC unicast admission; none of it is a release.`
- **B3 - milestone sentence L29-30.** After "The vendor userspace on our kernel is milestone M5;
  our own OpenWrt rootfs is M6 (post-reversal, optional but the original ambition)." append:
  ` **Correction (2026-11-28):** the 6.18 clean-room line's bench image on pair B is an M6-class
  "our own OpenWrt rootfs on the board" delivery in substance (a bench image, not a release); M5
  is the 5.10 line's milestone.`
- **B4 - Phase E L400-402.** After "State on 2026-11-12: nothing in the kernel fragment and
  nothing in the initramfs gives our image a wifi driver, so this is untouched." append:
  ` **Superseded for the 6.18 clean-room line:** our own cfg80211 driver now runs on this unit
  (AP-ENABLED; F1 closed; probe delivery) - see the addendum and `STATUS.md` sec. 4. The
  vendor-module step below remains the 5.10 line's plan.`

**Why report-only.** Both files are dated consolidation records with explicit "STATUS wins"
caveats; the campaign contradicts their Wi-Fi **scope** and two **milestone/upstream** numbers,
but the historical record of the 5.10 line is still true for that line. A banner + row scoping
is the minimal correction; rewriting the sections would destroy the dated record. No change is
needed to their boot/UBI/Ethernet/GPL sections (the campaign did not touch the 5.10 line).

---

## 6. Post-apply verification

```sh
# (a) links: expect exactly 3 misses, all false positives inside CLEANUP-PLAN.md's prose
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

# (b) edit 1 applied
grep -n "append order" CURRENT-TRUTHS.md

# (c) edit 2 applied (spot checks)
grep -n "soft cycle\|F1 is CLOSED\|staging is SOLVED\|withdrawn" SESSION-HANDOVER.md

# (d) PD17 alias
grep -n "PD17" opensource/docs/incoming/wifi-vendor-order/TABLES.md
grep -n "PD17-ROLERESTORE" opensource/docs/incoming/wifi-fw-record-apply/README.md

# (e) reversal corrections
grep -n "Addendum (2026-11-28" REVERSAL-REPORT.md PLAN-FULL-REVERSAL.md

# (f) the lane wrote nothing else
find opensource/docs/incoming/docs-final -maxdepth 1 -type f
```

Expected: (a) exactly the 3 CLEANUP-PLAN false positives; (b)-(e) one or more hits each as
above; (f) `DOCS-FIXES.md` only.

---

## 7. Limits of this lane

- HOST-ONLY: no router contact, no bench link, no UART/TFTP/flash/fire, no network, no git. No
  secret and no vendor byte is reproduced (only CAs, sizes, hashes and lane paths that already
  appear in tracked docs).
- No artifact re-hash and no KAT re-run (the `audit` lane did that; its EV rows are cited as-is).
- The replacements were composed from the tracked record (ledger + lanes + audit), not from a
  live bench check; anything marked [U] in the sources stays [U].
- Several files are being touched by other lanes in this session (`README.md`, `EVIDENCE-INDEX.md`,
  `LANE-INDEX.md`, `campaign-summary/README.md` were updated at ~13:37). **Re-check the quoted
  anchors before applying**; if a quoted OLD block no longer matches, stop and re-read that file.
- This lane's only write is this file. It does not edit `mem-entries.md` (append-only by policy),
  does not delete/move/rename any lane, and makes no git command.

---

## Appendix A - line-number corrections to the cleanup plan's link table

The plan's 20 rows are correct in intent; several line refs name only one of the repeated
occurrences (the "(2x)/(3x)" counts are right, the line numbers are not all). Verified against
the tree:

| plan row | plan says | actual occurrence(s) |
| ---: | --- | --- |
| 3 | `wifi-r2r3/R2-ASSOC.md:27 (2x)` | L27 **and L115** |
| 4 | `wifi-r2r3/TABLES.md:18 (2x)` | L18 **and L69** |
| 10 | `wifi-rx-chan-fix/LAYOUT.md:22 (3x)` | L22, **L109, L141** |
| 12 | `dfs160/README.md:56 (2x)` | L56 **and L83** |
| 18 | `upstream-dts/README.md:26 (3x)` | L26 (2 links) **and L50** |
| 19/20 | targets `../../upstream/...` -> `../../../upstream/...` | correct; also correct the display paths (3.12/3.13) |

The plan's "28 missing in 13 files" now reads **32 missing in 15 files**: the same 28 fixes
plus 1 new real miss (LANE-INDEX L139, fixed in 3.21) and 3 link-shaped false positives that
live in `CLEANUP-PLAN.md` itself (not links; the +1 file is that plan page; not fixed).

---

## Appendix B - the other cleanup-plan P1s: status found, and the one-line edits that remain

Not part of the brief's five items, but the same P1 block; recorded so the Lead can finish the
hygiene set without a second survey.

**P1-1 (create LANE-INDEX).** `opensource/docs/incoming/LANE-INDEX.md` **exists** (auto-generated
2026-11-28; 232 lane dirs; navigation only). The planned `state` and `superseded by` columns are
**not** there, so the superseded register of the plan's section 3 is still not machine-readable.
Decision for the Lead: either add the two columns (the plan's section 3 is the seed) or leave it
as navigation and rely on the lane docs' own banners.

**P1-3 (campaign-summary authority + sources).** The authority block is updated, but the sources
table still has the stale rows. Exact edits (these are table rows - keep the pipes when applying):

L485 OLD:

```markdown
| `mem-entries.md`, 2026-11-29 tail series (00:30-18:00) | the campaign spine: every fire, result and correction; the 18:00 entry is the final state |
```

L485 NEW:

```markdown
| `mem-entries.md`, 2026-11-29 tail series (00:30-20:00) + the last-appended 2026-11-28 11:45-16:40 block | the campaign spine + the newest appended evidence; the 11-28 16:40 block is the final state (the tail dates are not append order) |
```

L486 OLD:

```markdown
| [`STATUS.md`](../../../../STATUS.md) sec. 4 (2026-11-29 14:55) | the four proven pieces and the one-firmware-conflict statement |
```

L486 NEW:

```markdown
| [`STATUS.md`](../../../../STATUS.md) sec. 4 (2026-11-28 13:00 refresh + the 2026-11-29 update block) | the four proven pieces and the one-firmware-conflict statement |
```

**P1-5 (EVIDENCE-INDEX residues).** The EV-286..289 append is done; two one-line fixes remain:

| where | current text (anchor) | replacement |
| --- | --- | --- |
| `EVIDENCE-INDEX.md` L163 (EV-285) | ``387,472 B `88efb005...5060`, 68 params`` | ``387,980 B `1bcf075889d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59`, 69 params`` (and append: `(the earlier determinism-only build 88efb005/387,472 B/68 params is superseded by the ctx_create_band addition; firepack/NEXT-BLOCK.md still pins the old one)`) |
| `EVIDENCE-INDEX.md` L29 (upstream row) | `Upstream submission has a concrete design doc but still **no target/DTS/image recipe/driver series**` | `Upstream submission has a target skeleton, DTS, image recipe and a review-form kernel series (v1 26 / v2 composed 30); **no submission and no attended boot** - do not claim upstream progress without them` |

**P1-6 (`wifi-macrx-admit` "not fired").** The PD18-PAIRB alias block is in the README (L122),
but the contents-table row L86 still says "not fired" while the ledger's 2026-11-28 11:45 entry
records the pair-B fire. Append to that row's last cell:

```markdown
 - **PD18-PAIRB**; the ledger 2026-11-28 11:45 records the pair-B fire (both address pairs + the record + the beacon), so reconcile this row's "not fired" with that entry before the next fire.
```

**P1-1/PD18 note (inconsistency observed).** `audit/AUDIT.md` sec. 2 refers to a planned
`PD18 -> PD20` rename (and lists `FIRMWARE.PD20.bin` as MISSING) because the plan version it
audited prescribed a rename; the **current** `CLEANUP-PLAN.md` prescribes doc-level aliases
(PD18-PAIRB / PD18-STAGE) and no rename, and the lanes carry the aliases. The audit's PD20
statements are therefore **superseded** - do not create `FIRMWARE.PD20.bin` from them.

**README remnants (P0-3, for completeness).** The front page was refreshed at ~13:37, but two
stale strings remain: `19-patch kernel series` (curated-repo bullet L25; now 26 v1 / 30 v2) and
the start-here row `Review-form kernel submission series (001-017)` (now v1 26 / v2 30). The
matrix date line still says `(2026-11-28)` - acceptable, but the plan's P0-3 asked for the
"refreshed after the PD campaign close" wording.
