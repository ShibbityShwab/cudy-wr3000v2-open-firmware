# A15 - poststate item/stat extension: the A14 R1 discriminator (g1 item20/21) + authgate + band rows

STATUS: host-only Phase-5 deliverable of lane wifi-emission-control, TrackA. The read-only
`poststate` attribute (A13 patch 0006) is extended, per A14 sec. 5.2, with the g1 item
13/20/21 accepted-post counters (the R1 SPLIT local-report discriminator), the chip+0x501
auth-block gate byte, the band0/band1 VAP-list counts and the band1 lastauth row. New tracked
patch 0007; patches 0004/0005/0006 are unchanged. No device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

## 1. Why: A14's R1 needs two counters that were already readable

A14 (`A14-intake-to-dispatch-gap.md`) decoded the intake-to-dispatch gap and ranked the
SPLIT route nibble (R1) first: if the MAC-stamped descriptor route word has bits 2-3 == 8, the
CRX builder posts a firmware-local g1 id0x14 (20) / id0x15 (21) report at 0xBD738, frees the
node, and never calls FUN_914CC / FUN_8F77C - so the auth snapshot stays zero, g1 id13 does not
move, and the auth is never dispatched. The discriminator is the pair of per-id accepted-post
counters in the SAME group1 item-stats array the existing poststate probe already dereferences:
item20 is the split-8 local-report count (g1 id0x14) and item21 its sibling (g1 id0x15); item13
stays the host-route delivery count. A14 sec. 5.2 also asks for chip+0x501 (the auth-block
witness gate, R2), the band-VAP list count (the R4 fan-out content) and the band1 lastauth row
(the R4 wrong-band check).

**Live no-entry baseline today** (manual reads reported by the Lead; not a fire): item_array =
0x001191B8; item13 stats = 0x00000011 (17, matching g1id13_stats=17); item20 stats = 0;
item21 stats = 0; band0 VAP word 0x40814A18 = 0x00010000 (count 1); authgate word 0x40829328 =
0x01000201 (u8 = 0x02, auth block armed). These are the steady values the extended probe should
reproduce; the item20/21 zeros are one boot of baseline, not yet a conclusion.

## 2. What was added (hi5622_cfg80211.c only; existing rows kept verbatim)

* **`g1items` row (new):** prints `item_array=0x%08x` (the CA the counters are derived from, so
  the `+id*16+8` stride is verifiable) and `item13_stats` / `item20_stats` / `item21_stats`.
  All three are read from the SAME live group1 item array (`[group1+4]`) the probe already
  dereferences - no new pointer. Formula: **CA = item_array + id*16 + 8**; with the live
  item_array 0x001191B8: item13 = CA 0x119290 (phys 0x407D1290), item20 = CA 0x119300 (phys
  0x407D1300), item21 = CA 0x119310 (phys 0x407D1310). Expected: item13 grows with delivered
  host-route frames; item20/21 grow only when a frame took the firmware-local split-8 report
  route.
* **`gate` row (new):** chip+0x501 byte1 - word read at the driver's
  `HI5622_RX_ATTRIB_AUTHGATE_CPU` 0x171328, `(w>>8)&0xff` = u8 CA 0x171329 (phys 0x40829329).
  Expected **0x02 = auth-witness armed**; **0x00 = witness suppressed** (the A8 round261
  signature). This is the R2 check that was never captured on a no-entry boot.
* **`vaps` row (new):** band0 VAP-list count = byte2 of the word at CA 0x15CA18 = u8 0x15CA1A
  (phys 0x40814A1A), expected **1**; band1 count = byte2 of the word at CA 0x15E580 (band1
  object 0x15E570 + 0x10) = u8 0x15E582, informational. A 0 count would explain the empty
  fan-out (log 0x84E) path.
* **`band1` row (new):** band1 auth snapshot (band1 object CA 0x15E570 + the same rx_attrib
  lastauth offsets as the band1 row: ts CA 0x160034, seq word 0x160038, SA word 0x16003C, dur
  word 0x160040; phys 0x40818034/38/3C/40) - the A14 R4 wrong-band check, informational,
  printed as ts / seq / sa (6 hex bytes) / dur.
* all existing rows (hcc, queue0, group1, class00, d2h, band0, out1) are kept unchanged; the
  header line now also names the A14 R1 discriminator. Output is one header + 11 fixed rows,
  ~2 KB, well inside PAGE_SIZE.

## 3. New output contract (the four added rows shown in context)

```
poststate: READ-ONLY CPU0 host-forward/queue probe (no writes, no posts). steady: qcount 0, notifier!=0, latch/shadow 0, out1 0; liveness: g1id3_stats; A14 R1: item20/21_stats delta
hcc: ...
queue0: ...
group1: max_id=%u(expect 40) item_array=0x%08x qidx=%u(expect 0) | g1id13_stats=%u g1id3_stats=%u(liveness)
g1items: item_array=0x%08x(CA; item = +id*16+8) item13_stats=%u(host-route g1/id13) item20_stats=%u(split-8 local g1/id0x14) item21_stats=%u(split-8 local g1/id0x15)
class00: ...
d2h: ...
band0: cc0=%u cc1=%u cc5=%u cce=%u | lastauth ts=0x%08x seq=%u (snapshot update = auth-entry witness)
gate: chip+0x501=0x%02x(expect 0x02 = auth-witness armed; 0x00 = witness suppressed, A8 round261 signature)
vaps: band0 count=%u(u8[0x15ca1a], expect 1) band1 count=%u(u8[0x15e582], expect 1; informational)
band1: lastauth ts=0x%08x seq=%u sa=%02x:%02x:%02x:%02x:%02x:%02x dur=0x%04x (informational; wrong-band check R4)
out1: 0x40039014=0x%08x (D2H bitmap: 0 idle; bit6 0x40 stuck = host not draining the mailbox)
```

If the group1/item base is not the expected value the rows print `SKIPPED (… no deref)`; a
non-sane max_id or out-of-window item_array also prints SKIPPED and no item is read. When the
windows are not programmed the attribute prints only
`poststate: windows not programmed; no reads`.

## 4. One-boot decision lines (A14 sec. 5.3; read poststate pre-burst and post-burst, same boot)

| band0 lastauth snapshot | g1id13 delta | g1id20/21 delta | authgate | verdict / next |
| --- | --- | --- | --- | --- |
| 0 | 0 | **> 0** | any | **R1 CONFIRMED** - the auth took the SPLIT==8 firmware-local report route (g1 id0x14/0x15); the dispatcher was never entered. Next: the MAC route stamp's boot-state (rxmode table/chain pairs from the same capture); the firmware side is closed |
| 0 | 0 | **0** | **0x00** | **R2 CONFIRMED** - the auth-block witness gate was off (A8 round261 signature). Next: force bit1 (AUTHGATE RMW or the driver H2D 0x0FDC body=1) and re-run |
| 0 | 0 | 0 | 0x02 | **no read-only witness**: R1-D2-rejected (D2 bits 4-6 != 0x40, log 0x6FC) or R3 pre-class gate (S4/S5/G4/Gsel). No counter left - go to the log store (A14 6.1) then the per-gate counter cave (A14 6.2) |
| 0 | **>0** | 0 | any | anomaly: a host-route report was posted but the auth block did not run - check the g1 id13 frame's subtype on air and the gate bit |
| >0 | 0 | 0 | 0x02 | entry + no delivery: the A12 post-append decision (R1/R2/R3 of A12); read the queue0 / latch/shadow / out1 rows above |
| band1 lastauth > 0 | any | any | any | **R4** - the witness landed in band1; record and re-open the class/VAP band binding |

The probe also prints the band0/band1 VAP counts so an empty-fan-out boot is visible in the same
capture (band0 count should read 1).

Note on mixed windows: if the band0 snapshot also **updates** while item20/21 move, more than one
frame class occurred in the window; attribute the local-report delta to the auth only when the
band0 lastauth ts/seq (and the host T2 auth30 census) stayed unchanged for that frame, and record
the mixed case explicitly. The "auth never reached the post/CRX" reading is item20/21 delta 0
together with the band0 snapshot delta 0 in the same window.

## 5. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh` (EXPECT_CC=63, EXPECT_PARAMS=94),
pinned OpenWrt 6.18.60 luofu kernel + pinned cross gcc.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, params=94, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE; module sha256 identical both times; saved build-1/build-2 modules byte-identical (`cmp`). The shared artifact was later rebuilt by A16 (W1/W2 witness rows), A18 (SMAC/mask witness rows), A19 (SMAC state-machine rows/corrections) and N1 (D2H witness pack): current pins are in the artifact rows below, while the A15-round record is 1,880,968 B / `80f871a0...` (evidence/A15-pins.txt) |
| tree module `tree/hi5622_wifi.ko` | **1,917,024 B, sha256 `17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25`** (shared post-A25 build; A15-round was 1,880,968 B / `80f871a0...`) |
| unstripped deploy artifact | same 1,915,556 B / sha256 as the tree module (build.sh copy, shared post-A25 build) |
| **strip-debug deploy artifact** (the fire wrapper's file) | **564,392 B, sha256 `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`** (shared post-A25 build; A15-round 544,604 B / `96c8eb2b...`, A16-round 546,660 B / `01f1cc6a...`, A18-round 549,496 B / `a6cfcafa...`, A19-round 550,692 B / `b1f4790d...`), 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| new patch `patches/0007-poststate-items.patch` | sha256 `09640764ba808f149f81e2f15b32deb831506c1794a5d82e5e6c414faa83cabe`, 9,218 B, 171 lines, 10 hunks, 1 file |
| patch base (fresh pre-edit `hi5622_cfg80211.c`, the A13 state) | sha256 `2618664af392f314c7f304b93741caaeff9fe21d9116f96b6c3831af3b48fb66` (100,965 B) |
| edited `hi5622_cfg80211.c` | sha256 `7fc92dc000f85253bba04644197d53abc1428df0799f8f762843aed0fa862a7b` |
| patches 0004/0005/0006 | UNCHANGED (`d15adc9a...`, `673096c6...`, `c1906708...`) |
| KAT sources (unchanged) | sso `95499e6a...` (87/87), rx-attrib `cc0733a4...` (85/85), stock-parity `d7c3ff04...` (116/116) |

Host-side artifact check: `strings` on the strip-debug deploy artifact shows the new
`g1items`/`gate`/`vaps`/`band1` rows; `nm` shows `poststate_show`/`dev_attr_poststate`; 93
params.

## 6. Regeneration commands

```sh
# 0. pre-edit copy of the only changed file
mkdir -p /tmp/a15/snapshot
cp -p /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c /tmp/a15/snapshot/
sha256sum /tmp/a15/snapshot/hi5622_cfg80211.c   # 2618664a...

# 1. clean build TWICE (both overwrite tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a15/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a15/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: 80f871a0... and 96c8eb2b...

# 2. host KAT (all three blocks; unchanged)
OUT=/tmp/a15 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87, 85/85

# 3. regenerate the tracked patch from the pre-edit copy + the edited tree
cd /tmp/a15
diff -u --label a/hi5622_cfg80211.c --label b/hi5622_cfg80211.c \
     snapshot/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
     > 0007-poststate-items.patch
sha256sum 0007-poststate-items.patch   # 09640764...
cp 0007-poststate-items.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 4. verify the patch applies cleanly to the pre-edit copy and reproduces the tree
rm -rf /tmp/a15/verify && cp -a /tmp/a15/snapshot /tmp/a15/verify
cd /tmp/a15/verify && patch -p1 < ../0007-poststate-items.patch
cmp /tmp/a15/verify/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
    && echo "IDENTICAL hi5622_cfg80211.c"
```

## 7. Evidence map / constraints

* `evidence/A15-build-gates.txt`, `A15-build-determinism.txt`, `A15-build1/2.log`,
  `A15-build1/2-gates.out` - the two clean builds and their identical shas
* `evidence/A15-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A15-patch-verify.txt` - patch dry-run/apply + byte-for-byte source comparison
* `evidence/A15-pins.txt` - every sha/size above + the live-baseline CA arithmetic
* local (gitignored) build evidence: `build/linux-kbuild/a15/`
* A14 was NOT edited: it names no artifact pins that this build would supersede. The
  A10/A11/A13 reports' shared-artifact pin rows were updated to the post-A15 module/deploy
  values (their round records stay in evidence/A10-*.txt, A11-*.txt, A13-*.txt).
* host-only: no router/SSH/fire/bench contact; `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md`
  and the ledger were not touched; nothing committed or pushed.
