# A18 - poststate SMAC/mask witness rows (A17 sec. 4a/1.4/Q5: the mode-word boot lead and the RX-complete gate)

STATUS: host-only Phase-6 deliverable of lane wifi-emission-control, TrackA. The read-only
`poststate` attribute (A13 patch 0006, extended by A15 0007 and A16 0008) gets the A17 SMAC
start-state / RX-complete mask witnesses: the one confirmed boot-varying mode word, the
whole-band mask bit, the saved mask/mode copies, the cb8/cb9 ISR witness and the template class
byte. New tracked patch 0009; patches 0004-0008 unchanged. No device contact, no fire, no
commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

## 1. Why: the mode word is the one confirmed per-boot lead, and the mask gates the whole band

A17 decoded the SMAC start state (sec. 1.4/4a) and established two facts:

1. **The band0 SMAC mode word at device CA 0x40042050 (phys 0x403FA050) is the one confirmed
   boot-varying word.** Both observed values are firmware constants written by SMAC completion
   handlers - `0xF3BF037B` = the normal completion path (handler 0xAE970/0xAE996), `0xF3BD027B`
   = the alternate path (handler 0xAEE18/0xAEE7C, taken when the per-band record yields
   `byte+3 == 2`). The entry boot read the normal value; the no-entry boot read the alternate
   value. The host `mode_words` write is overwritten, so this is a **read-only witness of which
   start/completion path the boot took** (the live no-entry boot reads `0xf3bd027b` on band0,
   `0xf3bf037b` on band1).
2. **The RX-complete mask +0xE8 gates the whole band before the P8 producer.** The producer's
   first gate is `if (u32[SMAC+0xE8] bit2) return;` before `band+0xCC0++` - so bit2 set means
   every SMAC RX-complete event is masked in that interval (boot-init `0xC6000002`, bit2 clear;
   a completed start writes `0x3B`, bit2 clear; only a save/restore of a masked value can
   re-introduce bit2). That is read-only testable by comparing the live mask with the saved
   pre-start copy.

This patch surfaces both, plus their supporting words, in the existing read-only attribute.

## 2. What was added (hi5622_cfg80211.c only; every existing row kept)

Device-IO reads use `hi5622_reg_read_ca()` (the same primitive the rx_attrib `mode+0x50/+0x54`
rows use); firmware-RAM reads use `hi5622_fw_ram_read()`. The device rows are read only when the
`[rxctx+0x2A0]` SMAC-block pointer exact-matches 0x40042000 (band0) / 0x40062000 (band1), the
same exact-match discipline as rx_attrib; otherwise they print SKIPPED and no device read occurs.

| row | reads | expected / discriminating meaning |
| --- | --- | --- |
| `smac` | band0/1 SMAC ptr = u32[rxctx+0x2A0] (CA 0x174E90/0x175CB8, phys 0x4082CE90/0x4082DCB8); mode +0x50 +0x54 at device CA 0x40042050/54 and 0x40062050/54 (phys 0x403FA050/54, 0x4041A050/54) | ptr expect **0x40042000 / 0x40062000**; +0x50 **0xF3BF037B normal completion path vs 0xF3BD027B alternate path** (firmware-written; host write overwritten) |
| `mask` | +0xE8 (device CA 0x400420E8/0x400620E8; phys 0x403FA0E8/0x4041A0E8), +0xE4 (phys 0x403FA0E4/0x4041A0E4), +0xE0 (phys 0x403FA0E0/0x4041A0E0) | **+0xE8 bit2 = the RX-complete mask; 1 = whole-band masked**; steady `0x3B` after a completed start (bits 0,1,3,4,5 masked, bit2 clear), boot-init `0xC6000002`; +0xE4 = activity ack (value unchanged across a stimulus = no SMAC activity; reading has no side effect), +0xE0 informational |
| `smac8fc` | +0x8FC (device CA 0x400428FC/0x400628FC; phys 0x403FA8FC/0x4041A8FC) | bit2 expected **0** (cleared by the start-completion 0x4B6FE-0x4B70A) |
| `saved b0 / b1` | pre-start saved mask/mode copies at band0 CA mask 0x16F12C / mode50 0x16F138 / mode54 0x16F13C and band1 0x16F1A8/B4/B8 (A17's phys column), **plus the A17 literal CA-base 0x1470A8 family side by side [I]** (0x14712C/138/13C and 0x1471A8/B4/B8) | live mask == saved mask == bit2-clear => no persistent mask; a bit2-set saved copy explains a later masked interval; the saved mode pair is the pre-start value (live +0x50 is later overwritten by the completion handlers, so live != saved is expected) |
| `smacother` | rxctx CB8/CB9 witness: A17 names CA 0x1757A8 but its label says rxctx+0xCB8 = CA 0x1758A8, so both are printed [I]; band1 mirrors +0xE28: 0x1765D0 / 0x1766D0 | CB9 = common-timer ISR fire counter (beacon lane: bench 9 vs 0 = a top discriminator); movement while +0xCC0 does not = other SMAC sources serviced -> RX-source-only fault |
| `tmplclass` | aligned word CA 0x16FBD4 (phys 0x40827BD4), byte3 = u8 CA 0x16FBD7 | **0x07** = boot template packer ran with the recorded RC word; 0x00/0xFF = packer did not run; 0x01 = the PD5 lane's datum reproduced (record only) |

Output is one header + 22 fixed rows; a host-side worst-case simulation over all poststate_show()
format strings (numeric fields at max width, including the mutually exclusive SKIPPED branches)
bounds it at **3770 bytes < PAGE_SIZE (4096)**. The header names the A18 witnesses. Existing rows (authgate, g1items, item13/20/21, lastauth, vaps, fmt_stamp, user0 b3d,
cc block, queue0, D2H latch, out1, ...) are unchanged.

## 3. New output rows

```
smac: b0 ptr=0x%08x(exp 0x40042000) m50=0x%08x m54=0x%08x | b1 ptr=0x%08x(exp 0x40062000) m50=0x%08x m54=0x%08x (m50 normal f3bf037b / alt f3bd027b)
mask: b0 e8=0x%08x bit2=%u e4=0x%08x e0=0x%08x | b1 e8=0x%08x bit2=%u e4=0x%08x e0=0x%08x (bit2=1: RX-complete masked)
smac8fc: b0=0x%08x bit2=%u | b1=0x%08x bit2=%u (bit2 expect 0)
saved b0: A[I] mask=0x%08x m50=0x%08x m54=0x%08x | B[I] mask=0x%08x m50=0x%08x m54=0x%08x
saved b1: A[I] mask=0x%08x m50=0x%08x m54=0x%08x | B[I] mask=0x%08x m50=0x%08x m54=0x%08x
smacother: b0 0x1757a8=0x%08x 0x1758a8[I]=0x%08x | b1 0x1765d0=0x%08x 0x1766d0[I]=0x%08x
tmplclass: 0x16fbd4=0x%08x byte3=0x%02x (expect 0x07 packer ran; 0x00/0xff = not run; 0x01 = PD5 datum)
```

`[I]` marks a candidate address set: A17's saved mask/mode CA base (0x1470A8) and its phys
column (which corresponds to CA base 0x16F0A8) disagree, and the smacother CA/label disagree
(0x1757A8 vs rxctx+0xCB8 = 0x1758A8), so both are printed rather than guessing. If the row is
zero/out-of-window it prints SKIPPED and is never dereferenced; when the windows are not
programmed the attribute prints only `poststate: windows not programmed; no reads`.

## 4. Decision lines (one capture, pre-client and post-stimulus; A17 sec. 4b)

| observation | verdict / next |
| --- | --- |
| **mode+0x50 == 0xF3BD027B (alternate) and mask bit2 == 0** | the boot took the **alternate SMAC completion path** (the no-entry pattern) while the RX-complete mask is *not* masking - the per-boot state to attack is the SMAC start/completion path, not the mask; correlate with saved mode (live vs saved), band-state words and the A14 R1 item20/21 counters |
| **mask bit2 == 1 (live) or saved mask bit2 == 1** | a **masked RX window**: the whole-band RX-complete gate was shut, the producer could not move band+0xCC0 in that interval - the loss is upstream of every gate and the A17 cave E6 counter would show it; a saved bit2-set copy explains a later masked interval even if a post-hoc live read is clear |
| **both mode words normal (0xF3BF037B) and mask bit2 == 0 live+saved** | **not-SMAC**: the SMAC start/completion path and the RX-complete mask are not the per-boot difference; the loss is at the stamp/route/gate level (W2/W3 - the A14 R1/S7 rows and the cave decide which gate) |
| live mask != saved mask (bit2 clear both) | a start/stop/completion write happened between the save and the read: treat the boot as having taken a different SMAC start/completion path; correlate with the mode word (alternate) and band-state words |
| mode normal, mask bit2 clear, saved bit2 clear, but **cc0/cc1 delta == 0** across a quiet auth window | no PPDU completion at all: W1 at the MAC/INTC level (the SMAC mask does not explain it; class-route M2 / admission axis); the cave/log store is needed for the per-frame verdict |
| mode normal, mask bit2 clear, **cc0/cc1 delta > 0** | the producer and decoder ran; the loss is downstream (stamp/route/gate) - W2/W3; the cave decides |
| smacother CB9 moves while cc0 does not | other SMAC sources are still serviced: an RX-complete-source-only fault (the SMAC block is alive) |
| tmplclass byte3 == 0x07 | the boot template packer ran with the recorded RC word (the class source is the expected one); 0x00/0xFF = it did not run (a boot-phase anomaly); 0x01 = PD5 datum, record only |

The mask row must be read with the whole-band caveat: bit2 gates every SMAC RX-complete event, so
a persistent masked state cannot produce "probes delivered, auth not" within one interval. Its
value is proving/disproving a window blackout and explaining a no-entry boot where nothing was
delivered; a transient is the only per-frame form, and only the A17 cave E6 counter proves it
in-boot (staged, not authorized).

## 5. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh` (EXPECT_CC=63, EXPECT_PARAMS=94),
pinned OpenWrt 6.18.60 luofu kernel + pinned cross gcc.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, params=94, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE; module sha256 identical both times; saved build-1/build-2 modules byte-identical (`cmp`). The shared artifact was later rebuilt by A19 (SMAC state-machine rows/corrections) and N1 (D2H witness pack): current artifact pins are in the rows below, while the A18-round record is 1,888,356 B / `3b466401...` (evidence/A18-pins.txt) |
| tree module `tree/hi5622_wifi.ko` | **1,917,024 B, sha256 `17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25`** (shared post-A25 build; the A18-round build was 1,888,356 B / `3b466401...`) |
| unstripped deploy artifact | same 1,915,556 B / sha256 as the tree module (build.sh copy, shared post-A25 build) |
| **strip-debug deploy artifact** (the fire wrapper's file) | **564,392 B, sha256 `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`** (shared post-A25 build; A18-round 549,496 B / `a6cfcafa...`, A19-round 550,692 B / `b1f4790d...`), 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| new patch `patches/0009-smac-mask-witnesses.patch` | sha256 `a203be44fe6da713cce033eb1756456751345c102d7357163795b1f902223625`, 12,961 B, 248 lines, 6 hunks, 1 file |
| patch base (fresh pre-edit `hi5622_cfg80211.c`, the A16 state) | sha256 `bb1f745943bb0da6a9d0b1a153ba75f567c968cea0e9d049054f5b6e6fdc44cb` (112,304 B) |
| edited `hi5622_cfg80211.c` | sha256 `1f791ca5277c22e7b77eb7dc82e20b309d6037e6c431b311e7c3b8a2064ee32e` |
| patches 0004-0008 | UNCHANGED (`d15adc9a...`, `673096c6...`, `c1906708...`, `09640764...`, `e3acf1b1...`) |
| KAT sources (unchanged) | sso `95499e6a...` (87/87), rx-attrib `cc0733a4...` (85/85), stock-parity `d7c3ff04...` (116/116) |

Host-side artifact check: `strings` on the strip-debug deploy artifact shows the new
smac/mask/smac8fc/saved/smacother/tmplclass rows; `nm` shows
`poststate_show`/`dev_attr_poststate`; 95 params (A28 tree: +mgmt_ctl_parity).

## 6. Regeneration commands

```sh
# 0. pre-edit copy of the only changed file
mkdir -p /tmp/a18/snapshot
cp -p /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c /tmp/a18/snapshot/
sha256sum /tmp/a18/snapshot/hi5622_cfg80211.c   # bb1f7459...

# 1. clean build TWICE (both overwrite tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a18/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a18/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: 3b466401... and a6cfcafa...

# 2. host KAT (all three blocks; unchanged)
OUT=/tmp/a18 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87, 85/85

# 3. regenerate the tracked patch from the pre-edit copy + the edited tree
cd /tmp/a18
diff -u --label a/hi5622_cfg80211.c --label b/hi5622_cfg80211.c \
     snapshot/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
     > 0009-smac-mask-witnesses.patch
sha256sum 0009-smac-mask-witnesses.patch   # a203be44...
cp 0009-smac-mask-witnesses.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 4. verify the patch applies cleanly to the pre-edit copy and reproduces the tree
rm -rf /tmp/a18/verify && cp -a /tmp/a18/snapshot /tmp/a18/verify
cd /tmp/a18/verify && patch -p1 < ../0009-smac-mask-witnesses.patch
cmp /tmp/a18/verify/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
    && echo "IDENTICAL hi5622_cfg80211.c"
```

## 7. Evidence map / constraints

* `evidence/A18-build-gates.txt`, `A18-build-determinism.txt`, `A18-build1/2.log`,
  `A18-build1/2-gates.out` - the two clean builds and their identical shas
* `evidence/A18-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A18-patch-verify.txt` - patch dry-run/apply + byte-for-byte source comparison
* `evidence/A18-pins.txt` - every sha/size above + the read addresses, the live no-entry values
  and the [I] candidate-set rationale
* local (gitignored) build evidence: `build/linux-kbuild/a18/`
* A17 was not edited (it names no artifact pins this build would supersede). The A10/A11/A13/
  A15/A16 reports' shared-artifact pin rows were updated to the post-A18 module/deploy values
  (their round records stay in their own `A*-pins.txt`).
* host-only: no router/SSH/fire/bench contact; `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md`
  and the ledger were not touched; nothing committed or pushed.
