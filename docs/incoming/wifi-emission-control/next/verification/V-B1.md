# V-B1 - adversarial verification of TrackB-1 (the MAC address filter / probe-bug report)

**Verifier:** v-b1 (independent; adversarial). **Date:** 2026-12-02 (repo clock).
**Target:** [B1-mac-filter.md](../trackB/B1-mac-filter.md) + [claims.json](../trackB/claims.json)
(28 claims) + next/trackB/b1_mac_filter_kat.py (prints **127/127 PASS**).
**Mode:** HOST-ONLY - no device contact, no build, no git, no fire.
**Pins (re-checked in place):** FIRMWARE.bin 928,920 B sha256
7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b
(CA = file offset + 0x40000); driver tree /home/shibbityshwab/stockparity/tree.
**Independent tool:** [tools/v_b1_re.py](tools/v_b1_re.py) - my own capstone decode, table
walkers, call census and file greps (it never imports the B1 KAT) - **240 PASS / 0 FAIL**.
The B1 KAT was run once for the record (127/127); it is not the source of truth here.

> **Bottom line.** Claims 1, 2 and 3 re-derive **PASS**; claim 4's instruction facts are
> right but its "class-byte source" attribution and one host-phys address are wrong
> (**CORRECTED**); claim 5's writer/decode facts are right but the F4EF4 call-site census
> misses a third caller (**CORRECTED**); claim 6's pair-B retraction re-derives (with
> data-label corrections) but its **0x02EA "no handler" sub-claim FAILS** - the firmware DOES
> implement key 0x02EA; claim 7's intent is right but the proposed helper-word translation and
> the named on-air tool are wrong (**CORRECTED**). The surviving Track-B answer is in the
> decisive paragraph: the address pairs are written, the only CPU0-side decision is the
> MAC-stamped class/route split, and the one decisive read is the band-object last-auth
> snapshot plus chip+0x501.

---

## 1. Verdict summary - the seven demanded claims

| # | demanded claim | verdict | one-line basis |
| ---: | --- | :---: | --- |
| 1 | pair writers: slot = u32[bandctx+0x2A0] + idx*0x80; base 0x40042000; pair A +0xEC/+0xF0 via CA 0xBD038 (stores 0xBD0AC/0xBD0B0); pair B +0xF4/+0xF8 via CA 0xBC830 (stores 0xBC8A2/0xBC8A6) | **PASS** | full instruction walk of both encoders; ldr.w r2,[r0,0x2a0] at 0xBD08C/0xBC882, add.w r2,r2,rN,lsl #7, the four stores at exactly the named CAs; bandctx getter 0xF4F48 = 0x174BF0+0xE28*band (literal 0xF4F60); 6/5/2-call census reproduced |
| 2 | set_mac worker 0x840B4 branch structure (0x840E2/0x840E4 mode gate, 0x8416A chain branch, 0x8416E pair A, 0x8417C AP pair B, 0x84192 STA pair B, 0x84168 record skip); with vap_add_body6=0 the FIRST key-0x0000 post takes the chain branch and writes BOTH pairs for an AP VAP | **PASS** | instruction-by-instruction; the create continuation CA 0x44C68 ldrb r3,[r7,#6] / 0x44C6C strb.w r3,[r4,0x3e9] (body[6]=0 -> gate3e9=0) plus the driver's set_mac_twice refusal gate and vap_add_body6=0 default; AP type byte == 2 verified live in the round-245 classifier (mctx+0x04 = 2) |
| 3 | the prior probe computed CA 0x400420EC + 0xF4 = 0x400421E0 instead of pair-B word0 0x400420F4; CA->BAR0 translation is correct (region3 0x3B8000/0x40000000; region2 0x1D8000/0x01000000) | **PASS** (scope corrected) | source: HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 = 0x400420ec, IDX0_HI_OFF = 0xf4, probe adds them; struct comment names 0x400420F4; hi5622_regions[] and hi5622_ca_to_bar0() re-read; direct bar0read3 P1-P4 show both pairs present while the same boot's dmesg printed pair B = 0. **The pair-B field is explained; the same dmesg line's fw_mac=06:05:04:03:02:01 / ctx494=0 anomalies are NOT explained by this bug and remain [U]** (a different probe derivation issue, not "missing +0x3B8000") |
| 4 | class-byte source: packer 0x46F84 loads RC base 0x40000280 + template 0x16FBB8; getter FUN_00040D60 reads u8[0x400002A8]; type-1 path 0x4710A-0x47110 writes template+0x1F = ubfx(u32[0x400002C4],12,4); other path 0x4752C writes +0x1F = ubfx(u32[0x400002CC],9,4) and +0x1D = bits1-4 | **CORRECTED** | instruction facts all re-derived (literals at 0x4719C/0x471A0, getter literal 0x40D84=0x40000280, +0x28, uxtb, class map; 0x4710A/0x4710C/0x47110; 0x47586/0x47588/0x4758C; 0x475C4/0x475C6/0x475CA). **But:** (a) CA 0x46F84 is **not a function head** - it is a mid-block of the init function whose wide prologue is CA 0x46970; (b) the template record host phys in B1 is **0x4082BBB8 but is 0x40827BB8** (class byte at +0x1F = 0x40827BD7); (c) "class-byte source" for the *received* frame class is not established - B1 itself concedes the config class is 7 while delivered probes were class 1; B2's decode says the live RX class is MAC-stamped node+0x1F (re-stamped at 0xB2DCC from the SMAC completion container), so the template is an init/TX-side template, not the proven live RX class source |
| 5 | block mode words +0x50/+0x54 writers (0x017D/0x0104/user-family/0x13D1 sites) and no stock AP-start key writes them; RX-mode CA 0xF4EF4 decode (0x83A66/0x5FB5E): u32[rxctx+0x2CC] bit0 + 16 words u32[rxctx+0x2A4]+i*0x40+0x54 bits25:26; rxctx = u32[bandobj+0x1A00] | **CORRECTED** | writers and keys re-derived: table-A keys 0x017D->0x43A48 (0x43ABC +0xC0 bit0, 0x43ACA +0x54 bit0), 0x0104->0xAE8A4 (fixed literals 0xF3B5037B @0xAE968/0xAE942 and 0xF3BF037B @0xAE9C4/0xAE99E), user-family handlers 0x62EC0/0x5E28C (OR 0x20000/0x10000 at 0x62FD4/0x62FE0, 0x631A4), 0x13D1 handler 0x81A88/0x81AC8 (per-slot bit27 at 0x81B0C/0x81B10); stock T3 census 26 keys contains none of them; F4EF4 decode exact (band0 bit26, band1 bit25, other bands no write), F4DEC stores exact. **Correction:** the two call sites B1 names are correct (0x83A66, 0x5FB5E, both with r0 = u32[bandobj+0x1A00]) but an **independent call census finds a THIRD call site at 0xA57DA** inside CA 0xA5788 (a channel program: r7 = bandobj+0x1A00, r0 = u32[r7]); B1-17's call-site list is incomplete. Also B1-19's "bandobj+0x2A0" wording conflates bandobj (u32[mctx+0x4B8], live 0x15CA08) with rxctx/per-link (u32[bandobj+0x1A00] = 0x174BF0); the words are at **rxctx+0x2A0/+0x2A4** (phys 0x4082CE90/94), which is what the probe pack actually reads |
| 6 | retraction: pair B was present on the decisive boots and is NOT the cause; the g0-id1 key 0x02EA has no handler in the firmware key dispatch tables | **CORRECTED / FAIL (split)** | (a) pair B present + not sufficient: re-derived as [V*] (PD18 2026-11-28, the 19:45 pair-B test, round-233 EV-417 live read, round-235 EV-419, plus the round-86 direct read) and [V] from the static line (first key-0x0000 post -> chain branch -> both pairs). Caveats: the Dec-2 bar0read3 pair-B output is in the ledger/EV text, not in a wave file; **EV-417 is ROUND 233 (2026-12-02), not the 2026-11-28 19:45 test** (B1 mislabels it); PD18 is not a clean falsifier (the 19:20 ackpath entry says that client never transmitted). (b) **THE 0x02EA CLAIM FAILS.** The g0-id1 handler CA 0x43D58 searches TWO 8-byte key tables: **A @0x10C23C, 217 entries** (literal 0x43E18) and **B @0x103BF8, 88 entries** (literal 0x43E1C); key 0x02EA -> table B -> worker 0x49E54, which ORs body[0..3] into u16[ctx+0x188]. B1's census (198-entry A at 0x10C244 + the group-0 dispatch table misread as a "user-family" table) missed table B entirely. The round-246 on/off null is still mechanically explained, but **not by "no handler"**: the target u16[ctx+0x188] is the VAP mgmt-subtype bitmap that the host-route dispatcher reads at 0x918EC, and a set bit only sets rxinfo[5] bit5 (0x918FE-0x91904) - an implemented, non-gating marker. The driver's own source already documents worker CA 0x49E54 (hi5622_mgmt_logic.c sec 2c) |
| 7 | proposed read-only driver probe (mac_filter_probe=1 + rxmode_probe + mode_words_probe, fail-closed, no writes) and the on-air observer precondition (captured DA=02:00:68:69:35:01 subtype 0x0b before interpreting box-side silence) | **CORRECTED** | corrected pair-B constants (0x400420F4 / 0x400620F4) are right; read-only/no-write/fail-closed design direction is sound; the observer precondition is [V] (round-87 ledger entry, and no round-242..247 box log contains the client MAC - only the supplicant logs do). **But:** (a) the proposed helper read is wrong - u32[mctx+0x4AC] is a **PKTRAM CA** (live 0x010067A8), so it must be read through region 2 (0x401D8000+(helper-0x01000000) = **0x401DE7A8**) or hi5622_reg_read_ca(); B1's "firmware-RAM CA / phys = 0x406B8000+helper" gives 0x416BE7A8, outside the BAR0 region-5 window, and the fail-closed gate would then refuse every AP start on a garbage helper[0]. (b) tools/auth-sniff.py does not exist in the tree (only build/iw-client-test.sh, build/nm-client-test.sh and older build/wifi-onair-observer/ artifacts); the observer must be restaged. The mode_words_probe no-write advice is right (the D2 all-ones write used a non-vendor value and was confounded) |

---

## 2. THE DECISIVE PARAGRAPH - surviving Track-B answer, B1/B2 consistency, the ONE probe

**The surviving Track-B answer.** The unicast-auth drop is not a missing address-pair write.
The firmware's set_mac worker writes pair A (+0xEC/+0xF0) and, for an AP-type VAP and
gate3e9=0, pair B (+0xF4/+0xF8) on the first key-0x0000 post; both pairs were read present on
the decisive 2026-11-28 and 2026-12-02 boots and the auth still failed, so pair B is not
sufficient (its necessity is moot once the next layer is decoded). What remains is the
**MAC-stamped RX classification and the CPU0 host-route path**: the firmware compares no
frame address for the host-vs-local decision; the CRX builder admits a frame only if
class == 1 (Gmgmt 0xB9CFE) and class not-in {0,3} (Gclass 0xB9864), and the only per-frame
routing decision is the SPLIT at 0xB9D16-0xB9D20 reading the MAC descriptor route bits
(raw node+0x2A -> rxinfo[0x15]) - route 8 sends the frame to the firmware-local
station-state report path, never to the host g1 id13. On the host route, the mgmt fingerprint
bitmap (the 0x02EA message target, [ctx+0x188]) is a non-gating marker, while the
chip+0x501-bit1 auth-specific duplicate/rate filter can only *remove* an auth that made it
there. So the frontier is one of: (i) the auth never reached the antenna/box
(observer precondition unmet - no lane has ever captured it on air), (ii) the MAC stamped it
route 8 / class != 1, or (iii) it reached the host-route processor and hit the chip+0x501
dup/rate filter or a later drop. The pair state, the mode words and the class template do not
discriminate among these; the last-auth snapshot does.

**Are B1's and B2's class/SPLIT/route findings consistent?** Yes on the load-bearing chain:
0xB9CFE (class==1), 0xB9864 (drop class 0/3), 0xB9D16-0xB9D20 (route bits 8 -> local branch,
else host 0xB9EAA), and the raw descriptor route word (0xB9A04 load / 0xB9A26 store) are
byte-identical in both reports and were independently re-derived here. They diverge only in
scope: B1's "class-byte source" (the 0x46F84 template packer, u32[0x400002C4] bits12-15 /
u32[0x400002CC] bits9-12) is an init-side template, and both reports admit it cannot explain a
class-1 probe vs class-7 config contradiction; B2's live-frame class comes from the MAC
descriptor node+0x1F (re-stamped at 0xB2DCC from the SMAC completion container), which does not
read the template. Two B2 corrections matter for the Lead: (1) B2's host lever key is wrong -
the chip+0x501 bit1 gate is written by **g0-id1 key 0x0FDC** (worker 0x84A44, bfi bit1 =
body[0]&1), NOT key 0x02C2 (worker 0x427D0 writes VAP+0x59 bit0, the 11k mirror); (2) B2's
probe phys 0x4082E6B4 is the rxctx-based error - FUN_0008F77C's first argument is the **band
object**, passed from 0x914CC as sb = u32[module_ctx+0x4B8] (0x91500/0x91940), so the
snapshot is at **bandobj 0x15CA08 + 0x1AC4 -> host phys 0x408164CC**. (My independent table +
worker decode reached both corrections; the peer verifier V-B2 independently did too.)

**The ONE read-only probe to carry forward (one attended boot, no driver change, no writes).**
After the on-air observer has captured DA=02:00:68:69:35:01, subtype 0x0b, SA=<client> and
the D2H producer moved, read the band-object last-auth snapshot and the auth-block gate:

| what | host phys | width | interpretation |
| --- | ---: | :---: | --- |
| band object sanity (u32 = rxctx 0x174BF0) | 0x40814A08 | 4 | confirms the object (band0 0x15CA08) |
| last-auth timestamp +0x1AC4 | **0x408164CC** | 4 | written on entry to 0x8F77C, before any dup/rate drop |
| last-auth seq/dur +0x1AC8 | **0x408164D0** | 2 | second half of the snapshot |
| last-auth SA +0x1ACA..+0x1ACF | **0x408164D2** | 6 | **== client MAC => the auth passed the SPLIT + class gate and reached the host-route mgmt processor; zero/unchanged => it never did (route 8 / class != 1 / never received)** |
| last-auth duration +0x1AD0 | **0x408164D8** | 2 | snapshot |
| chip auth gate u8[chip+0x501] | **0x40829329** | 1 | expect 0x02 (bit1 = 1 = the auth dup/rate block active on a stock boot) |

This single pass splits the frontier without a write. If the SA == the client MAC, the only
host lever to test next is H2D g0-id1 **key 0x0FDC** body {0} (clear chip+0x501 bit1; not
0x02C2), fail-closed and default-off. If the snapshot is zero/unchanged, stop box-side
tuning: the frame is MAC-classified away or never on air, and Track A / the on-air observer
owns the next step. B1's pair/RX-mode field pack is secondary hygiene; if it is implemented,
its helper read must use the PKTRAM window (item 7 above) and its corrected pair-B constants
are worth keeping (the current dmesg pair-B line is a false negative by construction).

---

## 3. Independent evidence per claim (what I actually ran)

All checks are in tools/v_b1_re.py (240 PASS / 0 FAIL). Its header states the address
convention (CA = file+0x40000; device IO = CA+0x3B8000; PKTRAM = 0x401D8000+(CA-0x01000000);
CPU0 RAM = 0x406B8000+cpu). Rizin cross-check example:

    rizin -q -b 16 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true \
      -c 's 0xbd038; pd 40; echo ---; s 0xbc830; pd 40; echo ---; s 0x840b4; pd 40' \
      -m 0x40000 /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin

* **Claim 1** - 0xBD038/0xBC830 instruction walks; getter CA 0xF4F48 (movw r0,#0xe28;
  ldr r3,[pc,#0xc] literal 0xF4F60 = 0x174BF0; mla); stores 0xBD0AC/0xBD0B0 and
  0xBC8A2/0xBC8A6; census 6 pair-A callers {0x44988,0x4516A,0x5E1C6,0x5E244,0x6483C,
  0x8416E}, 5 pair-B {0x5E2CA,0x62F5A,0x8417C,0x84192,0x93A6E}, 2 record-add {0x84164,
  0x989F4}, no pair-B writer in 0x449E4..0x45300. Slot semantics: 0xBD086 bl 0xF4F48 ->
  0xBD08C ldr.w r2,[r0,0x2a0] -> 0xBD0A0 add.w r2,r2,r5,lsl #7. Encoding from the real
  instructions (rev16 at 0xBD080/0xBD096; orr.w at 0xBD09C/0xBD0A8) gives
  02:00:68:69:35:01 -> 0x00000200 / 0x68693501. Base 0x40042000 is corroborated by the
  bench's pair-A read at host phys 0x403FA0EC (device 0x400420EC) and the committed probe
  pack; the boot-init chain store is decode-alignment-ambiguous in the raw image, so I do not
  add anything to it.
* **Claim 2** - full walk 0x840B4..0x84198; create continuation at 0x44C68/0x44C6C
  (ldrb r3,[r7,#6] -> strb.w r3,[r4,0x3e9]); driver defaults (hi5622_vap_add_gate6 no
  initializer = 0; set_mac_twice refuses gate3e9 != 0; the regression line in
  build/lineA-box.sh carries vap_set_mac=1 vap_add_body6=0, and the wave fire.logs carry
  set_mac_twice=1 for rounds 242/245/246 and 0 for round 247).
* **Claim 3** - hi5622_vap_set_mac.h:124/127 and hi5622_scan.c:2229-2238;
  hi5622_regions[] + hi5622_ca_to_bar0(); dev phys pair A 0x403FA0EC, pair B 0x403FA0F4,
  the mis-addressed read 0x400421E0 -> 0x403FA1E0; round-86 probe-190523.txt P1-P4 =
  0x00000200/0x68693501 x2, P5/P6 = 0xf3bd027b/0x00000002, with the committed
  wifi-macadmit-final/evidence/probe-pack.txt mapping P1/P3/P4 to 0x403FA0EC/F4/F8;
  vapid-191133.txt prints the pair-B field as 0 while the same boot's direct read shows the
  VAP identity 02:00:68:69:35:01 at 0x401E8F18.
* **Claim 4** - literals 0x4719C=0x40000280, 0x471A0=0x16FBB8; getter 0x40D60 with literal
  0x40D84=0x40000280, ldr [r3,0x28], uxtb, class map 2/0x34->1, 5/0x85->2, else 3;
  type-1 path 0x4710A-0x47110; variant 0x47586-0x4758C and 0x475C4-0x475CA. Corrections:
  no push prologue at 0x46F84 and no direct caller (the enclosing init function's wide
  prologue is 0x46970; the prior class-gate lane's own KAT asserts 0x46970 < 0x46F84 <
  0x4758C); template record host phys = 0x40827BB8 (not 0x4082BBB8), class byte
  0x40827BD7.
* **Claim 5** - F4EF4/F4DEC full walks; getter-relative addresses; writer sites and literals
  as listed in the summary table; T3 stock census (26 keys) verified to contain
  0x00d8/0x0073/0x0069/0x0000/0x0065/0x0127/0x0124/0x02c2 and none of
  0x017d/0x0104/0x13d1; call census of F4EF4 = {0x83A66, 0x5FB5E, 0xA57DA} - the third is
  inside CA 0xA5788 (push {r0,r1,r2,r4,r5,r6,r7,lr}, add.w r7,r0,#0x1a00, ldr r0,[r7],
  bl 0xF4EF4 at 0xA57DA) - a second channel-program path B1 missed.
* **Claim 6** - g0-id1 handler 0x43D58: ldrh r2,[r4,0x14], table A literal 0x43E18 =
  0x10C23C bound 0x6C8 (=217*8), table B literal 0x43E1C = 0x103BF8 bound 0x2C0 (=88*8),
  handler dispatch ldr r3,[entry+4]; blx r3; **0x02EA in table B -> 0x49E54**; handler
  0x49E54: ldr r3,[body], ldrh r2,[ctx+0x188], orrs, strh (ORs the bitmap); 0x914CC reads
  u16[ctx+0x188] at 0x918EC and only sets rxinfo[5] bit5 at 0x918FE-0x91904 (non-gating).
  Bench: grep of all round24x logs finds the client MAC only in the six supplicant.log files;
  round245 supplicant has 5 Authentication timed out lines; round-87 ledger entry carries the
  observer precondition; EV-417 is round 233.
* **Claim 7** - round-245 classifier line "A10 mctx+0x4AC helper = 0x010067a8" in the wave
  box-out; helper is PKTRAM CA -> phys 0x401DE7A8 (region 2), while 0x406B8000+helper =
  0x416BE7A8 is outside the window; hi5622_reg_read_ca/hi5622_fw_ram_read exist in the
  driver; tools/auth-sniff.py absent; corrected constants 0x400420F4/0x400620F4.

---

## 4. B1 claims.json - claim-by-claim verdicts

| id | verdict | comment |
| --- | :---: | --- |
| B1-01 | PASS | encoders, base/stride, getter, encoding, census all re-derived |
| B1-02 | PASS | call census exactly reproduced; no pair-B writer in the create range |
| B1-03 | PASS | worker branch structure instruction-exact |
| B1-04 | PASS | static line is right; "on every recent fire" is [I, high] from the line config + fire.logs (no wave file carries a round-242..247 pair readback; the direct reads are the Nov-28 round-86 boot and the ledger/EV 233/235 text) |
| B1-05 | PASS | the probe arithmetic bug is real |
| B1-06 | PASS | translation correct; the ledger's "+0x3B8000 missing translation" diagnosis is wrong. Scope note: this does not explain the whole anomalous dmesg line (fw_mac/ctx494) |
| B1-07 | PASS | both pairs present [V*]; band1 0x0605 factory-MAC attribution [I] as graded |
| B1-08 | CORRECTED | core data stands, but EV-417 is round 233 (not the 2026-11-28 19:45 test), PD18 is not a clean falsifier (19:20 ackpath entry: client never transmitted), and round245's supplicant log has 5 timeouts not 4 |
| B1-09 | PASS | necessity remains [U] |
| B1-10 | PASS | client MAC only in supplicant logs; on-air precondition unmet |
| B1-11 | PASS | my independent 100-insn-window census reproduces 148 chain-base load sites, exactly one store at +0xEC/+0xF0/+0xF4/+0xF8, zero loads there, no +0x40/+0x44 writer |
| B1-12 | PASS ([V*]) | cross-feed; C1-writer.md exists; not re-derived here |
| B1-13 | PASS | writer sites/literals/bench mode words all re-derived |
| B1-14 | PASS ([V*]) | D2 all-ones fire values and confound from the ledger; literals are not vendor values |
| B1-15 | PASS | field-by-field RMW of +0x91C confirmed; the derived final value 0x3000012C is consistent (bits 0..27 cleared/known, top nibble 3, bits 8-11=1, 2-7=0xB) |
| **B1-16** | **FAIL** | **key 0x02EA HAS a handler** (0x49E54 in the g0-id1 handler's second table B @0x103BF8); the firmware implements the mgmt-subtype bitmap message; the round-246 null is explained by the non-gating marker, not by a no-op. B1's table census missed table B and misread the group-0 dispatch table as a "user family" table |
| B1-17 | CORRECTED | decode exact; call-site list incomplete (third site 0xA57DA / CA 0xA5788) |
| B1-18 | PASS | F4DEC stores exact (it is a timing/RF program) |
| B1-19 | CORRECTED | the addresses/phys are right but the prose says "bandobj+0x2A0" where it must be rxctx/per-link +0x2A0 (bandobj = u32[mctx+0x4B8] = 0x15CA08; rxctx = u32[bandobj+0x1A00] = 0x174BF0) |
| B1-20 | PASS | band bits decode exact; bit0 (user key 0x12 / internal loop) and bit27 (key 0x13D1 handler at 0x81B0C/0x81B10) re-derived |
| B1-21 | PASS | SPLIT and raw route copy instruction-exact; consistent with B2 |
| B1-22 | CORRECTED | instruction facts pass; the block is not a function head, and the template host phys is 0x40827BB8 (class byte 0x40827BD7), not 0x4082BBB8 |
| B1-23 | CORRECTED | gates/class reasoning consistent with B2, but the cited regen (grep class=1 in round245 box-out) yields nothing - the delivered-probe class=1 datum is the round-86 rx_parse ... class=1 ... subtype=0x04 line |
| B1-24 | CORRECTED | runtime RMW failure [V*] and the read-only-first design are fine, but the C6 step-4 template phys must be 0x40827BB8 (+0x1F = 0x40827BD7); writability remains [U] |
| B1-25 | PASS (with 0x02EA caveat) | no other pre-auth host-written MAC accept/filter register found; the "invented" 0x02EA framing is wrong (it is implemented and vendor-defined - see hi5622_mgmt_logic.c sec 2c) but its target is not a MAC accept register |
| B1-26 | PASS | release re-writes pair B from the identity MAC and clears +0x52E; it does not zero pair B |
| B1-27 | PASS (housekeeping) | B1 KAT prints 127/127; siblings 88/88 and 8/8. The report header/regen says "113/113"/"113 checks" - stale text |
| B1-28 | CORRECTED | the retraction is right, but "present on the decisive boots" rests on [V*] ledger/EV text (no committed wave pair readback on rounds 242-247), EV-417 is mislabelled, and the ranking is superseded by B2's class/route/AUTH-gate decode |

**KATs run for the record:** b1_mac_filter_kat.py -> 127 PASS / 0 FAIL;
b2_rx_classify.py --selftest -> 111/111; kat_macrx_admit.py --selftest -> 88/88.

---

## 5. What changes for the Lead (new facts only)

1. **The 0x02EA "no handler" story must be retired.** The message is implemented
   (0x49E54, ORs into u16[ctx+0x188]). The round-246 on/off equality survives, but for the
   correct reason (the bitmap marks rxinfo[5] bit5, it does not gate delivery). If the Lead
   cites round 246 as "exonerated", cite the non-gating marker, not a no-op.
2. **B2's host lever key is 0x0FDC, not 0x02C2.** The chip+0x501-bit1 auth dup/rate gate is
   written by worker 0x84A44 via g0-id1 key 0x0FDC (chip init sets bit1 = 1); key 0x02C2
   writes u8[VAP+0x59] bit0 (the 11k mirror). Do not stage a 0x02C2 "11k" auth-gate test.
3. **The one probe uses the band object, not rxctx:** band0 0x15CA08 -> host phys
   0x40814A08; last-auth snapshot 0x408164CC (ts), 0x408164D0, 0x408164D2 (SA[6]),
   0x408164D8; chip gate 0x40829329. B2's 0x4082E6B4 is wrong.
4. **The pair-B dmesg line is a false negative:** correct the constants before any future
   boot is judged by that line (0x400420F4/0x400620F4).
5. **The artifact pin is stale:** B1 pins the deployed module as
   /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko =
   521,360 B c6536119...; the current artifact is 527,488 B 138553e8... (the tree was
   rebuilt by the parallel TrackA agents after B1 wrote). The round-245/246/247 module hash
   is in the wave fire.log lines; the source tree has moved on.
6. **The observer tool reference is stale:** no tools/auth-sniff.py; only
   build/iw-client-test.sh / build/nm-client-test.sh and the old build/wifi-onair-observer/
   evidence exist. Restage the observer before the decisive boot (the round-87 precondition
   itself is correct and mandatory).

---

## 6. Limits

* Host-only static work; the MAC hardware comparator and the actual frame-time class/route
  stamps remain silicon/capture facts, not static ones.
* The boot-init code that builds the u32[ctx+0x2A0] device-base chain sits in a code region
  whose linear decode desynchronises (literal pools); the base value 0x40042000 is
  bench-corroborated [V*] (pair-A read at 0x403FA0EC + probe pack P15), not re-proved from
  the init instructions in this pass.
* The "pair B present on the Dec-2 boots" datum is [V*] (ledger + EVIDENCE-INDEX EV-417/419
  live bar0read3 text); the raw read output is not in the wave directories.
* No device contact of any kind was made.

## 7. Regeneration

    cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
    .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_b1_re.py
    # expected: "RESULT: 240 PASS / 0 FAIL" + the 8 NOTE lines

    # the target KATs (for the record; not the verification source)
    .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/trackB/b1_mac_filter_kat.py
    .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/trackB/tools/b2_rx_classify.py --selftest
    .provision-venv/bin/python opensource/docs/incoming/wifi-macrx-admit/tools/kat_macrx_admit.py --selftest

    # independent disassembly windows used above (Thumb)
    rizin -q -b 16 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true -m 0x40000 \
      -c 's 0xbd038; pd 40; echo ---; s 0xbc830; pd 40; echo ---; s 0x840b4; pd 40; echo ---; s 0x43d58; pd 40; echo ---; s 0x49e54; pd 24' \
      /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin

    # bench data cited
    sed -n '/== P1-P8/,/==/p' build/linux-kbuild/waves/round86-macadmit-probe/probe-190523.txt
    grep -n 'idx0=0x00000200/0x00000000' build/linux-kbuild/waves/round86-macadmit-probe/vapid-191133.txt
    grep -n 'set_mac_twice=' build/linux-kbuild/waves/round24*/fire.log
    grep -c 'Authentication timed out' build/linux-kbuild/waves/round245-pinned/supplicant.log
    grep -n 'A10 mctx+0x4AC helper' build/linux-kbuild/waves/round245-pinned/box-out.log
    grep -n 'EV-417' EVIDENCE-INDEX.md
