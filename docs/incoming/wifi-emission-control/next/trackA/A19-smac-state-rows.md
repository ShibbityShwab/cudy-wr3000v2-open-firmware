# A19 - poststate SMAC state-machine rows + the corrected saved-state/smacother addresses

STATUS: host-only Phase-6 correction deliverable of lane wifi-emission-control, TrackA.
A18-mode-word-state-machine.md (sec. 2/5) corrected the A17 saved-state and smacother
addresses and decoded the SMAC band-task state machine; this patch applies those corrections
to the read-only `poststate` attribute and adds the state-machine rows. New tracked patch 0010;
patch 0009 and 0004-0008 are unchanged. No device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

## 1. Why: the A18-mode decode corrected two address families and named the states

A18-mode establishes:

* the mode word +0x50 is a **per-state signature** written on entry to one of three band-task
  states: **IDLE 0xF3BF037B** (handler 0xAE970), **WORK** (handler 0xAEE18: no type-2 pending ->
  **0xF3BF027B**, a work entry with `u8[entry+3]==2` -> **0xF3BD027B**), **SCAN 0xF3B5037B**
  (handler 0xAE8FC). The selector is the band task-state byte `u8[rxctx+0x1C8]`
  (0=IDLE / 1=WORK / 2=SCAN), and inside WORK the 12-byte work-list block at `[rxctx+0x1EC]`;
* the **saved-state table base is CA 0x1470A8** (base literal read at CA 0x4E170) - A17's
  0x16F0A8/0x4081F1xx family was off by **+0x20000**, so the Lead's live 0-reads hit the wrong
  addresses; the corrected phys are 0x407FF12C etc.;
* `smacother` is at CA **0x1758A8** (rxctx+0xCB8; phys 0x4082D8A8) - A17's 0x1757A8 was off by
  +0x100 (the live read at the old address is 0; the corrected one reads 0x0000C800);
* the live no-entry boot has band0 mode 0xF3BD027B = **WORK-type2** and band1 mode 0xF3BF037B =
  **IDLE**, so the boot difference is a band-task state difference, not two modifier bits.

This patch fixes the poststate rows accordingly and adds the state + worklist rows, so one
capture carries the named state and the work-list content that selects WORK-type2.

## 2. What changed (hi5622_cfg80211.c only; every other row kept)

1. **smacother** now reads the corrected CA 0x1758A8 (band0; rxctx+0xCB8, phys 0x4082D8A8) and
   the corrected band1 mirror 0x1766D0 (rxctx1+0xCB8, phys 0x4082E6D0). The 0x1757A8/0x1765D0
   A17 candidates are dropped (they were [I] candidates in 0009 and are now known wrong).
2. **saved-state rows** now use the corrected CA 0x1470A8 table base only:
   band0 mask **0x14712C** (phys 0x407FF12C), mode50/54 **0x147138 / 0x14713C**
   (phys 0x407FF138 / 0x407FF13C); band1 mask **0x1471A8** (phys 0x407FF1A8),
   mode50/54 **0x1471B4 / 0x1471B8** (phys 0x407FF1B4 / 0x407FF1B8). The A[I] 0x16F0A8
   family is removed. The rows stay **[I]**-graded and carry the expected-value note:
   if the driver's `mode_words` attr ran pre-start the saved words are
   0xFFFFFFFF/0xFFFFFFFF; **live 0x00000000 on the no-entry boot means the attr did not
   run pre-start - 0 is NOT an error.**
3. **state rows (new)**: band task-state byte = byte0 of the word at band0 CA **0x174DB8**
   (rxctx0+0x1C8; phys 0x4082CDB8) and band1 CA **0x175BE0** (rxctx1+0x1C8;
   phys 0x4082DBE0), labelled 0=IDLE / 1=WORK / 2=SCAN ([I]-graded). Live no-entry: band0
   byte0 = 0x01 (WORK), band1 expected 0 (IDLE).
4. **work-list row (new)**: the 12-byte WORK-list block `[rxctx+0x1EC]` that 0xAEE18 scans,
   band0 CA **0x174DDC / 0x174DE0 / 0x174DE4** (phys 0x4082CDDC / DE0 / DE4), band1 CA
   **0x175C04 / 0x175C08 / 0x175C0C** (phys 0x4082DC04 / 08 / 0C), recorded verbatim (the
   type-2 test is on fetched entries, not on these words).
5. **mode row** now names which state signature the +0x50 word matches, via a pure static
   helper: **IDLE 0xF3BF037B / WORK-normal 0xF3BF027B / WORK-type2 0xF3BD027B /
   SCAN 0xF3B5037B**; a non-matching value prints "unknown". The state row also carries the
   four-signature dictionary for reference.
6. everything else (smac ptr/mode54, mask/e4/e0, smac8fc, queue0, g1 items, class00, d2h,
   band0/1 lastauth, vaps, gate, fmt_stamp, user0, cc block, out1, ...) is unchanged.

Output is one header + 24 fixed rows. A host-side worst-case simulation over all
`poststate_show()` format strings (numeric fields at max width, including the mutually
exclusive SKIPPED branches) bounds it at **3988 bytes < PAGE_SIZE (4096)**; the bound is
conservative because exclusive branches cannot co-occur. Read-only/bounded discipline is
unchanged: fail-closed on `!windows_programmed`, SMAC device rows only after the
`[rxctx+0x2A0]` pointer exact-match, fixed fw-RAM CAs for saved/state/worklist/smacother/tmpl,
aligned u32 reads only, no writes/posts/locks/dev_mem, no new module parameter (93 kept).

## 3. New / corrected output rows

```
smac: b0 ptr=0x%08x(exp 0x40042000) m50=0x%08x(%s) m54=0x%08x | b1 ptr=0x%08x(exp 0x40062000) m50=0x%08x(%s) m54=0x%08x
saved b0: mask=0x%08x m50=0x%08x m54=0x%08x (CA 0x14712c/38/3c [I]; 0 = mode_words not run pre-start, not an error)
saved b1: mask=0x%08x m50=0x%08x m54=0x%08x (CA 0x1471a8/b4/b8 [I]; 0 = mode_words not run pre-start, not an error)
smacother: b0 0x1758a8=0x%08x b1 0x1766d0=0x%08x (CB9 timer-ISR counter)
state: b0=%u(%s) b1=%u(%s) (0=IDLE/1=WORK/2=SCAN [I]; sigs f3bf037b IDLE / f3bf027b WORKn / f3bd027b WORKt2 / f3b5037b SCAN)
worklist: b0=%08x/%08x/%08x b1=%08x/%08x/%08x (CA 174ddc/dde0/dde4, 175c04/08/0c)
```

(The mode row's `(%s)` is the signature label from the helper: IDLE / WORK-normal /
WORK-type2 / SCAN / unknown.)

## 4. Interpretation (one capture, pre-client and post-stimulus)

| observation | reading / next |
| --- | --- |
| band0 mode = 0xF3BD027B (WORK-type2) + state byte = 1 (WORK) | the band was last started/entered in **WORK with a type-2 item queued** - the no-entry signature; read the worklist block and the A18 mask rows, and correlate with the A14 R1 item20/21 counters. This is the state to attack (the staged post-start +0x50 RMW / state-machine axis, not a frame-content gate) |
| band0 mode = 0xF3BF037B (IDLE) + state byte = 0 | the state machine last entered IDLE (the entry signature); if the auth is still not delivered, the per-boot difference is not the mode/state word - fall back to mask/W1 and the stamp/route axis |
| band0 mode = 0xF3BF027B (WORK-normal) + state byte = 1 | WORK was entered with no type-2 item pending; if the auth is lost, correlate the worklist content with the A17 cave axes |
| band0 mode = 0xF3B5037B (SCAN) | SCAN state entry - a new discovery in a fire capture; record verbatim (the entry/no-entry boot classes decoded so far do not show it) |
| state byte != mode signature (e.g. state=WORK but mode=0xF3BF037B IDLE) | the handler ordering/save-restore was different or a later write intervened; record both and the saved mask/mode rows (live != saved is expected because the state handlers write +0x50 after the save) |
| saved mask/mode = 0 | the driver's `mode_words` attr did not run pre-start on this boot (NOT an error); 0xFFFFFFFF means it did |
| smacother CB9 moves while the cc0/cc1 block does not | other SMAC sources (timer ISR) are still serviced: an RX-complete-source-only fault |
| mask bit2 = 1 (A18 row) | whole-band RX-complete window masked; the state rows are then only informative for the state at the read instant |

## 5. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh` (EXPECT_CC=63, EXPECT_PARAMS=94),
pinned OpenWrt 6.18.60 luofu kernel + pinned cross gcc.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, params=94, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE; module sha256 identical both times; saved build-1/build-2 modules byte-identical (`cmp`). The shared artifact was later rebuilt by N1 (D2H witness pack): current pins are in the rows below, while the A19-round record is 1,890,620 B / `6dfda93d...` (evidence/A19-pins.txt) |
| tree module `tree/hi5622_wifi.ko` | **1,917,024 B, sha256 `17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25`** (shared post-A25 build; the A19-round build was 1,890,620 B / `6dfda93d...`) |
| unstripped deploy artifact | same 1,915,556 B / sha256 as the tree module (build.sh copy, shared post-A25 build) |
| **strip-debug deploy artifact** (the fire wrapper's file) | **564,392 B, sha256 `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`** (shared post-A25 build; A19-round 550,692 B / `b1f4790d...`), 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| new patch `patches/0010-smac-state-rows.patch` | sha256 `5c06fe53904475739c2453338c27ad7cdfeb22beecb3a2af57af96e0b529e709`, 10,653 B, 209 lines, 10 hunks, 1 file |
| patch base (fresh pre-edit `hi5622_cfg80211.c`, the accepted A18 state) | sha256 `1f791ca5277c22e7b77eb7dc82e20b309d6037e6c431b311e7c3b8a2064ee32e` (121,226 B; the brief's "bb..." was A18's own patch base, the A16 state) |
| edited `hi5622_cfg80211.c` | sha256 `09e7cef2a1ad827b51a88dffc61c733f553a87f56f849b2e67cb626387434335` |
| patches 0004-0009 | UNCHANGED (`d15adc9a...`, `673096c6...`, `c1906708...`, `09640764...`, `e3acf1b1...`, `a203be44...`) |
| KAT sources (unchanged) | sso `95499e6a...` (87/87), rx-attrib `cc0733a4...` (85/85), stock-parity `d7c3ff04...` (116/116) |

Host-side artifact check: `strings` on the strip-debug deploy artifact shows the corrected
saved rows, smacother 0x1758a8/0x1766d0, the state and worklist rows and the mode signature
labels; `nm` shows `poststate_show`/`dev_attr_poststate`; 95 params (A28 tree: +mgmt_ctl_parity).

## 6. Regeneration commands

```sh
# 0. pre-edit copy of the only changed file (accepted A18 state)
mkdir -p /tmp/a19/snapshot
cp -p /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c /tmp/a19/snapshot/
sha256sum /tmp/a19/snapshot/hi5622_cfg80211.c   # 1f791ca5...

# 1. clean build TWICE (both overwrite tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a19/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a19/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: 6dfda93d... and b1f4790d...

# 2. host KAT (all three blocks; unchanged)
OUT=/tmp/a19 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87, 85/85

# 3. regenerate the tracked patch from the pre-edit copy + the edited tree
cd /tmp/a19
diff -u --label a/hi5622_cfg80211.c --label b/hi5622_cfg80211.c \
     snapshot/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
     > 0010-smac-state-rows.patch
sha256sum 0010-smac-state-rows.patch   # 5c06fe53...
cp 0010-smac-state-rows.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 4. verify the patch applies cleanly to the pre-edit copy and reproduces the tree
rm -rf /tmp/a19/verify && cp -a /tmp/a19/snapshot /tmp/a19/verify
cd /tmp/a19/verify && patch -p1 < ../0010-smac-state-rows.patch
cmp /tmp/a19/verify/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
    && echo "IDENTICAL hi5622_cfg80211.c"
```

## 7. Evidence map / constraints

* `evidence/A19-build-gates.txt`, `A19-build-determinism.txt`, `A19-build1/2.log`,
  `A19-build1/2-gates.out` - the two clean builds and their identical shas
* `evidence/A19-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A19-patch-verify.txt` - patch dry-run/apply + byte-for-byte source comparison
* `evidence/A19-pins.txt` - every sha/size above + the corrected read addresses and live values
* local (gitignored) build evidence: `build/linux-kbuild/a19/`
* A18-mode-word-state-machine.md and A17 were not edited (they name no artifact pins this build
  would supersede). The A10/A11/A13/A15/A16/A18 reports' shared-artifact pin rows were updated
  to the post-A19 module/deploy values (their round records stay in their own `A*-pins.txt`).
* host-only: no router/SSH/fire/bench contact; `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md`
  and the ledger were not touched; nothing committed or pushed.
