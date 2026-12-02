# V-B2 - adversarial verification of the TrackB-2 firmware RX-mgmt classification

**Verifier:** v-b2 (independent). **Date:** 2026-12-02 (repo clock). **Target:**
[next/trackB/B2-rx-classify.md](../trackB/B2-rx-classify.md) + its claims.json and KAT
`next/trackB/tools/b2_rx_classify.py`. **Mode:** HOST-ONLY, no device contact, no git.
**Pins (re-checked in place):** FIRMWARE.bin = 928,920 B sha256 `7fc87e20...c3ef311b`
(CA = file offset + 0x40000); `hi5622v100_wifi.ko` = 3,564,728 B sha256
`de78ec07...5dcfd9521` (ET_REL; the module's **ELF symbol** addresses are quoted below;
Ghidra/dump addresses are ELF + 0x10000).

**Independent method.** I did not re-run B2's decoder as the source of truth. I ran its
KAT once for the record (`111/111 PASS`), then re-derived the claims with my own capstone
resync sweeps (the naive whole-image linear sweep silently desynchronises - that bit me
first), my own Ghidra-dump reads of `FUN_0008f77c`/`FUN_000914cc`, my own table walker
(entry alignment computed from the walker's own stride), and `objdump` on the pinned
`.ko`. My regen checker: `next/verification/tools/v_b2_check.py` - **126/126 PASS**.

---

## THE ANSWER (decisive)

**The 0x8F77C "auth block" is NOT a delivery gate: it is a pass-through addition to the
normal management handler that can only REMOVE frames, never append them.** Entry is
gated by bit1 of `u8[chip_instance+0x501]` (0x8F800/0x8F804/0x8F806, chip = 0x170E28 via
0x581C8(0) -> 0x943AC -> literal 0x943C8; host phys 0x40829329). When bit1 is clear the
function branches straight to the general mgmt path 0x8F82E. When bit1 is set, an
802.11 authentication frame (FC&0xF0==0xB0 at 0x8F874/0x8F87A, len>0x1D at
0x8F87E-0x8F884) is snapshot-tested and has exactly **two** drop exits: a duplicate
drop (same SA+seq+duration as the previous auth within 5000 ms -> clears the caller's
delivery flag at 0x8F994-0x8F996, frees, logs 0x746) and a per-user rate drop
(0x8FA16/0x8FA18, logs 0x6E7/0x6F5/0x70C). **If neither fires, control falls to the same
0x8F82E general handler that delivers non-auth management frames (e.g. the probes that
we know the host receives); the delivery flag is left untouched and the caller appends
the frame at 0x9196A only if `return==0 && flag==1`.** Clearing bit1 therefore merely
skips the duplicate/rate filter; it cannot make an auth frame appear that was dropped
upstream (SPLIT route-8 / MAC admission) or that the general handler drops. For a
**first** auth of a boot it also cannot be the cause: the snapshot is zero, so the
duplicate test needs an earlier identical auth in the same 5 s, and the rate path is
skipped when the MAC user id does not resolve to a live user object - neither holds
for a station that has not yet authenticated.

**Second decisive correction: B2's key identity is wrong.** The H2D config-event handler
table at 0x10C23C is an 8-byte array of **`{u16 key; u16 pad; u32 handler}`** (walker
0x43D58: key `u16[msg+0x14]` compared to `u16[entry]` at 0x43D90-0x43DA2, handler
`u32[entry+4]` at 0x43DCE). B2 checked raw adjacent u32s, which mis-pairs the handler of
one entry with the key of the next. Correct entries: **key 0x0FDC -> worker 0x84A44**
(0x0FDC sets chip+0x501 bit1 = body[0]&1; this is the auth-attack-enable mirror, vendor
sender `hmac_config_set_auth_attack_en`, ELF 0x68140, posts key 0x0FDC);
**key 0x02C2 -> worker 0x427D0** (writes bit0 of `[[ctx+0x190]+0x59]`, the VAP 11k
switch mirror, vendor senders `hmac_config_set_11k_switch` 0xBF5CC /
`wal_hipriv_set_11k_switch` 0x136294, both post 0x02C2). So the auth-block gate bit is
host-settable, but **not by 0x02C2** - posting 0x02C2 body{0} would toggle an 11k VAP bit
and leave 0x40829329 at its boot value 0x02.

**Staging consequence: do NOT stage `b2_auth_gate_11k` as designed.** It is triply
ungrounded: (i) wrong key (0x02C2 vs the real 0x0FDC), so its own readback
(0x40829329 == 0) would fail by construction; (ii) even with the right key the block is a
suppression filter, not a delivery gate - disabling it cannot restore a first auth
delivered nowhere else; (iii) it cannot explain the bench symptom (the first auth never
reaches the host at all). The single best next step is the **read-only probe**: after an
attended auth burst read 0x40829329 (expect 0x02 on any boot that ran the chip init) and
the band0 last-auth snapshot - **corrected addresses** band0 object 0x15CA08 (not
0x174BF0) + 0x1AC4..0x1AD0 = CA 0x15E4CC/0x15E4D0/0x15E4D2/0x15E4D8 -> host phys
**0x408164CC (u32 ts), 0x408164D0 (u16 seq), 0x408164D2 (SA[6]), 0x408164D8 (u16 dur)**
(band1: phys 0x40818034/38/3A/40). Snapshot SA == client MAC with a recent ts proves the
auth reached the host-route management processor; zero/unchanged proves it never did
(SPLIT route-8 or MAC admission), which is the bench's actual frontier. The snapshot is
written before the dup/rate drops, so it works even if those fire.

---

## Verdicts for the six demanded checks

| # | demanded check | verdict | one-line basis |
| ---: | --- | --- | --- |
| 1 | SPLIT 0xB9D16-0xB9D20: route bits; 0->host->g1 id13; 8->local D2 gate/reports; no id13 on local | **PASS** | full instruction walk; local branch has no `movs r3,#0xd`/0x102662; local posts only g1 id14/15 via 0xBD738 |
| 2 | Full-image census: only descriptor store is 0xB2DCC; nothing writes node+0x2A/+0x2C | **CORRECTED** | census reproduces 127 0x40CCE calls and 0xB2DCC as the only *received* descriptor-byte store, but the normalize memcpy at 0xB9A56 overwrites node+0xC..0x3B (incl. +0x2A/+0x2C) and a second r0 store (0xBFE0C) initialises a fresh TX frame; the MAC-stamped conclusion survives |
| 3 | Host dispatcher 0x914CC decode (user id, DA memcmp, SA lookup, filter marker, flag-gated append) | **PASS** | all cited sites re-derived; append condition is `return==0 && [sp+0x19]==1` at 0x91946-0x9196A |
| 4 | KEY CLAIM: auth block FC/len/gate/dup/rate + host-settable via 0x02C2 | **FAIL (key identity) / PASS (block structure)** | block structure and boot default PASS; key 0x02C2 is NOT the gate - the gate bit is set by key 0x0FDC (see above). Critical question answered: pass-through additive filter |
| 5 | Mechanism table + PD9 boot-dependent route datum | **PASS (with qualification)** | probes delivered => class==1 & route!=8 is forced by 0xB9D04/0xB9D16-0xB9D20; (a)/(b)/(c) correct, but (c) is only dup/rate/general-path, not a dedicated first-auth drop; PD9 datum confirmed from committed verdict file |
| 6 | Read-only probe pack addresses/derivations | **CORRECTED** | field layout + chip+0x501 mapping right; snapshot base is the band object 0x15CA08 (phi 0x408164CC), not the per-link/bank object 0x174BF0 (0x174BF0's stride is 0xE28, so +0x1AC4 is out of struct); B2's 0x4082E6B4 is wrong |

---

## Claim-by-claim verdicts (B2-01..B2-24)

Format: **claim id - verdict** - independent evidence and regeneration.

**B2-01 - PASS.** `info[+6]` is the module/destination index, not a forward flag:
0xB9BDA `strb r3,[r5,#6]`, 0xB9F8C `strb r3,[r2,#6]`; drain G7 reads `rxinfo[6]` at
0xBA0FC and resolves it via 0xBC524 (module <0x13, per-module u32[+0x650] + u16[+0x6FC]).
Regen: `v_b2_check.py` (127-call census, G7 rows).

**B2-02 - PASS.** Real forward flag = raw node+0x1D bit6 (0xB9820 `ldrb r7,[r0,#-0x1f]`,
0xB982E `ubfx #6,#1`, normalized to rxinfo[9] bit0 at 0xB9974/0xB9978/0xB9980); if set the
builder calls 0xB2CF4, which re-stamps the class nibble from `u8[SMAC container+7]>>4`
(0xB2D14, 0xB2DC8, store 0xB2DCC `strb r3,[r0,#-0x1d]` = node+0x1F). It never selects
host vs local routing.

**B2-03 - PASS.** SPLIT: 0xB9CFE class==1 gate, 0xB9D16 `ldrh.w r3,[r5,#0x15]`,
0xB9D1A `and r3,#0xc`, 0xB9D1E `cmp r3,#8`, 0xB9D20 `bne.w 0xB9EAA`; the 0x15 word is
the verbatim normalization of raw node+0x2A (0xB9A04 load `[r0,#-0x12]`, 0xB9A26 store
`[sp,#0x45]`, 48-byte copy at 0xB9A56). **Geometry re-derived independently:**
0x409EA = node, 0x40CBA = node+0xC (rxinfo), 0x40CCE = node+0x3C (MPDU) - so rxinfo[0x15] is
at node+0x21 (a normalized copy), and raw node+0x2A itself is later overwritten by the
normalize memcpy (see B2-07).

**B2-04 - PASS.** Route != 8 enters 0xB9EAA -> (rxinfo[6]!=0x12) -> 0xBA07E R1
(0xFE578) -> 0xBA092 `bl 0x914CC` -> drain 0xBA0A0, which builds the host g1 id 13:
0xBA144 group nibble (`bfi r3,sb,#0,#4`), 0xBA150 `movs r3,#0xd`, 0xBA156 len, 0xBA174
MPDU copy via 0x4BDCE, 0xBA17A `bl 0x102760`.

**B2-05 - PASS.** Route 8 -> 0xB9D24; class recheck 0xB9D3C; D2 gate
0xB9D32/0xB9D4E-0xB9D54 (mask 0x70, need 0x40; else log 0x6FC at 0xB9EA2 and free); SA
selection 0xBD6B8 -> 0x8CFF8 (MPDU+0xA/+0x10/+0x18 by ToDS/FromDS); SA lookup
0x1028F4; reports via 0xBD738 at 0xB9E5A (arg 7 -> id 0x14) and 0xB9E7E (arg 6 -> id
0x15). **g1 id13 is never built on the local branch** - my scan of [0xB9D24,0xB9EA0) finds
no `movs r3,#0xd` and no 0x102662/0xBA144 path; the only host messages are the g1
id14/15 reports (payload {reason,0,id,0,SA[6]} built in 0xBD738, posted at 0xBD8A6).

**B2-06 - PASS [V* corroborated].** Vendor d2h group1 table entries [14]/[15] ->
`hmac_mgmt_send_disasoc_deauth_event` (committed
`wifi-vendor-mlme/evidence/d2h-tables.txt`; re-read by me). Reason 7->id0x14
(disassoc) / reason 6->id0x15 (deauth) matches the 802.11 class-2/3 violation codes.

**B2-07 - CORRECTED.** Independent resync census: exactly **127** `bl 0x40CCE` call
sites (B2's count is right). Store-through-returned-MPDU scan: the only store to a
**received**-frame descriptor byte is 0xB2DCC (-0x1D = node+0x1F class byte), as claimed.
Two corrections: (a) a second r0-relative store exists at 0xBFE0C (`str sb,[fp,#-0x28]`)
but it initialises a freshly claimed frame node in a frame-build path (the block at
0xBFDF6 does 0x40CCE(sb) then 0x409EA(sb) + a 0x3C-byte zero and writes the owner pointer
at node+0x14) - not a received-descriptor classification byte; (b) the normalize memcpy
at 0xB9A56 (`bl 0xC1E44`, dst = 0x40CBA(frame), len = 0x30) **does write node+0x2A and
node+0x2C** as part of overwriting node+0xC..node+0x3B with the normalized block. The
correct wording is: *no CPU0 store authors the route/D2 or user-id values - both are
copied from the MAC-stamped raw bytes (0xB9A04 / 0xB99F8) during normalization; the raw
classification bytes are not re-authored by CPU0.* Net conclusion (MAC-stamped) stands.

**B2-08 - PASS.** No CPU0 RX-path site compares a frame address to decide host vs local:
the only address comparisons are the route-8 SA station lookup, the 0x914CC control/data
DA-vs-[module+0x190] memcmp (0x91600/0x91604 -> ARM byte-compare 0x1035A8) and SA lookup
(0x1028F4), and the 0x8F77C auth duplicate SA memcmp (0x8F982). 0x101D56 is called at
0xB9A80 (builder) and 0x91766 (dispatcher); its host visibility remains [U].

**B2-09 - PASS.** 0x914CC is a per-frame dispatcher: flag byte sp+0x19 initialised to 1
(0x914EE/0x914F0); mgmt frames (0x918E6 `tst r3,#0xc`) go through the VAP subtype
bitmap [module+0x188] (0x918EC) which only sets an rxinfo[5] bit5 marker
(0x918FE-0x91904, no gate) and then `bl 0x8F77C` (0x91942); the frame is appended only
when 0x8F77C returns 0 and sp+0x19==1 (0x91946/0x91948/0x9195E-0x9196A). Control/data
frames take the 0x9152E branch: user id `u16[rxinfo+0x13]` -> 0xD6A1E, then the
DA compare and SA lookup above.

**B2-10 - PASS (structure) / see B2-12 for the key.** All cited auth-block sites
re-derived (gate 0x8F800/0x8F804/0x8F806; FC 0x8F874/0x8F87A; len 0x8F87E-0x8F884;
snapshot 0x8F888-0x8F954; dup memcmp 0x8F982; dup drop flag-clear 0x8F996; rate drop
flag-clear 0x8FA18; rate limbs 0x8F9CC-0x8FAB6). Note the duplicate test runs **before**
the user-object check (so it needs no user object); the rate test needs
`D6A1E(rxinfo[0x13]) != 0` and module-id match. Probe requests (FC 0x40) never enter it.
**Extra fact B2 omits: a short auth (len<=0x1D) returns 0 with the delivery flag
untouched (0x8F884 `bls.w 0x8F9B6`), i.e. the block is bypassed entirely** - only a
full 0x1E-byte auth can be duplicate/rate-filtered.

**B2-11 - PASS.** 0x581C8 -> 0x943AC -> literal 0x943C8 = 0x170E28; chip+0x501 =
0x171329 = host phys 0x40829329 (region-10 map CA+0x406B8000, prior-lane formula).

**B2-12 - FAIL (this is the load-bearing error).** The H2D g0-id1 table at 0x10C23C is
`{u16 key; u16 pad; u32 handler}` with 8-byte stride and 217 entries (walker 0x43D58:
0x43D90 key read, 0x43D96 stride, 0x43DA2 bound 0x6C8, 0x43DCE handler `[r1,#4]`).
**The pair {0x84A45, 0x02C2} at 0x10C8D8/DC is not an entry**: 0x10C8D8 is the *handler*
word of entry 211 (key 0x0FDC at 0x10C8D4) and 0x10C8DC is the *key* word of entry 212
(handler 0x427D0 at 0x10C8E0). True mapping: **0x0FDC -> worker 0x84A44** which does
`ldrb.w r3,[r0,#0x501]; bfi r3,r2,#1,#1; strb.w r3,[r0,#0x501]` with body[0]&1
(0x84A78/0x84A80/0x84A84); **0x02C2 -> worker 0x427D0** which writes bit0 of
`[[r0+0x190]+0x59]`. Cross-confirmed by the pinned vendor module:
`hmac_config_set_auth_attack_en` (0x68140) posts key 0x0FDC (movw r1,#0xfdc) and
mirrors its own host bit at [chip+0x541] bit1; `hmac_config_set_11k_switch` (0xBF5CC)
posts key 0x02C2 (movw r1,#0x2c2) and mirrors [ctx+0x18c]+0x59 bit0. Prior committed
lanes agree (`wifi-datapath/tables/firmware-config-keys.md` rows 211/212;
`wifi-rx-init-msg/TABLES-config-senders.md` 0x0fdc -> auth_attack_en). The KAT row
asserting this claim only checks `u32(0x10C8D8)==0x84A45 and u32(0x10C8DC)==0x2C2`,
which is byte-true but semantically false as an entry pair - **the 111/111 KAT cannot
validate table-entry claims**.

**B2-13 - PASS as a vendor-sender fact / CORRECTED as a linkage.** Both vendor senders
exist and post key 0x02C2 with body[0]&1: `hmac_config_set_11k_switch` ELF 0xBF5CC
(B2's 0xCF5CC is the Ghidra convention +0x10000) and `wal_hipriv_set_11k_switch` ELF
0x136294 (B2's 0x146294 likewise); re-disassembled under objdump. They are the 802.11k
switch and write a VAP-level bit, **not** chip+0x501 bit1, so they do not arm/disarm the
auth block.

**B2-14 - PASS.** Boot init: r5 = FUN_000FDDD8(0) = FUN_000943AC(0) = 0x170E28
(0x48566/0x48568/0x4856C; 0xFDDDC `bl 0x943AC`); 0x48628 `ldrb.w r3,[r5,#0x501]`,
0x48630 `bfi r3,r4,#0,#1` (r4=0), 0x48636 `orr r3,r3,#2`, 0x48646 `strb.w r3,[r5,#0x501]`
-> chip+0x501 = 0x02 at boot. Prior boot-gate lane independently documents the two chip
arena memsets at 0x49204 (0x700 B) and 0x485BA (0x620 B) into CA 0x170E28. The hex block
is the per-record body, not a "chip init sweep", but the effect claimed is right.

**B2-15 - CORRECTED (second table mis-pairing).** `{0x43321, 0x11F}` at 0x10C338/0x10C33C
is again handler-of-entry-31 (key 0x07D8 at 0x10C334 -> worker 0x43320) plus key of
entry 32 (0x011F -> handler 0x848CC). Worker 0x43320 does set chip+0x501 bit0 =
body[0]&1 and [vap+0x4B8]+0xEC3 = body[1], but it is reached by key **0x07D8**, not
0x011F. The claim's "no RX-path reader of bit0" part survives (the auth gate reads
bit1); the key/worker identity does not.

**B2-16 - PASS (spot-checked).** SMAC 2g RX ISR at CA 0x11A65C: `push`; slot cursor
0x11A680 (`ldrb [r5,#0x8f0]`), per-slot flag `ldrb r7,[r3,#0x525]` at 0x11A696,
callback table index at 0x11A68A-0x11A692, ack word 0x11A73A-area; CPU0 producer 0xB53A4
and post 0xB5492 verified at the cited addresses by the KAT rows I re-ran. Semantics of
the whole SMAC handoff were not re-proved from scratch; the claimed instruction sites are
real.

**B2-17 - PASS [V*].** Cited committed `wifi-smac-rev/REPORT.md` §0.1/§3.3; not
re-derived here. Explains missing ACK, not missing host delivery.

**B2-18 - PASS [V*].** Committed REPORT rounds (228/231/245/246/250-252): probes
delivered as subtype 0x04, rssi -28..-38; round 246 filter on/off identical. Firmware
side: the 0x02EA filter bit only sets the rxinfo[5] marker (0x918EC-0x91904) - re-derived.

**B2-19 - PASS [V*].** `build/evidence-bench-gates/2026-11-28-pd9-verdict.txt`: P24
0x0b0b (= band+0xCC0/0xCC1 = 11/11), all delivery-route counters 0, g1 id13 = 0; the
verdict states the split-8 path was taken. The route stamp is boot/config-dependent, as
claimed.

**B2-20 - PASS as inference [I].** With the delivered probes forced through
class==1 (0xB9D04) and route!=8 (0xB9D16-0xB9D20), and g1 id13 requiring G7 destination
validity (0xBA134), a missing auth is either (a) route==8, (b) never reached the builder,
or (c) dropped after the SPLIT. Qualification: (c) has no dedicated "auth delivery gate";
it can only be the duplicate/rate filter or a general-handler drop, and the 0x914CC mgmt
filter is marker-only. Not decidable from CPU0 code alone [U].

**B2-21 - CORRECTED (wrong base object).** Field layout is right, but the auth block's
base is `param_1 = [module+0x4B8]` (0x91500 `ldr.w sb,[fp,#0x4b8]`; 0x8F780
`mov fp,r0`), which the committed bind lane shows is the **band object returned by
A4FC8** (0x44BBC/0x44BC2: +0x4B0 = per-link/bank pointer, +0x4B8 = band object), i.e.
band0 = 0x15CA08 (literal 0xA4FF4; stride 0x1B68 at 0xA4FE2). **0x174BF0 is the
per-link/bank object** (literal 0xF4F60; accessor stride 0xE28 at 0xF4F4E), so
0x174BF0+0x1AC4 lies outside its struct and cannot be the snapshot. Correct read-only
addresses in section "Corrected probe pack" below. Write census: the snapshot bytes are
written only by 0x8F77C (0x8F90E ts, 0x8F91A-0x8F93C SA, 0x8F948 seq, 0x8F954 dur); the
only other 0x1AC8 immediates in the image (0x8BBCA, 0x8BE66) are `movw` log arguments,
not memory offsets. What the fields are: u32 timestamp = `FUN_0010338C(FUN_00041844(),
0x28, 0)` (40 kHz timer /40 -> ms), u16 seg = MPDU+0x1A (sequence control), 6-byte SA =
MPDU+0xA..0xF (addr2), u16 = MPDU+0x18 (duration). The snapshot is updated before the
dup/rate tests, so it is a valid "did this auth reach 0x8F77C" witness even when a drop
follows.

**B2-22 - FAIL (proposal is not grounded; do not stage).** See THE ANSWER. Wrong key
(0x02C2 vs 0x0FDC) means the proposed readback `0x40829329 == 0` is impossible after
posting 0x02C2 body{0}; and the block cannot restore a first auth even when correctly
disabled. A corrected, default-off experiment would post **g0 id1 key 0x0FDC body
{0x00}** once after AP start and read back 0x40829329; it only tests the duplicate/rate
filter and is predicted to change nothing for the Mode-B symptom. If ever staged,
fail-closed: default 0, refuse start_ap if the pre-post value is not 0x02, and require the
probe first.

**B2-23 - PASS as [U] statement.** 0x101D56 exists and is called at 0xB9A80 (builder) and
0x91766 (dispatcher); its frame-relay/host-visibility semantics remain undecoded, as
claimed.

**B2-24 - PASS as [U] flag.** Direct read at 0x11A696 is indeed
`ldrb.w r7,[r3,#0x525]`; the committed `wifi-smac-rev/REPORT.md` §3.2 says `u8[slot+0x8F5]`.
The discrepancy is real and flagged; not load-bearing for the delivery answer.

---

## Corrected probe pack (read-only; host phys = 0x40000000 + 0x6B8000 + CA)

| read | CA | host phys | width | expect / meaning |
| --- | ---: | ---: | --- | --- |
| chip+0x501 (auth-attack mirror) | 0x171329 | **0x40829329** | u8 | 0x02 = block armed (boot default); 0x00 = disarmed/not initialised |
| band0 last-auth ts | 0x15E4CC | **0x408164CC** | u32 | ms tick of the last auth that reached 0x8F77C (0 if none) |
| band0 last-auth seq | 0x15E4D0 | **0x408164D0** | u16 | 802.11 seq control of that auth (MPDU+0x1A) |
| band0 last-auth SA | 0x15E4D2 | **0x408164D2** | 6 B | == client MAC -> auth reached the host-route mgmt processor |
| band0 last-auth dur | 0x15E4D8 | **0x408164D8** | u16 | MPDU+0x18 |
| band1 equivalents | 0x160034/38/3A/40 | **0x40818034/38/3A/40** | - | only needed if the VAP binds band 1 |

Interpretation: **SA == client MAC + ts recent** => the auths passed the SPLIT, class and
G7 gates and reached 0x8F77C; the loss is after that point (dup/rate or general handler)
and only then is a (correctly-keyed) 0x0FDC{0} experiment even meaningful. **SA zero or
stale** => the auth never reached the host route: route-8 / MAC admission / G7 - Track A
and the MAC RX-classification state own the answer, and no auth-gate fire is justified.
Read chip+0x501 in the same pass to record whether the filter was armed at all.

---

## Notes on the KAT (`b2_rx_classify.py --selftest`)

I ran it: **111/111 PASS**. But it only asserts per-address mnemonic encodings plus a few
raw literals; it never asserts table-entry *alignment*, the pass/drop control flow, or
the census result. In particular its two rows
`u32(0x10C8D8)==0x84A45 and u32(0x10C8DC)==0x2C2` and
`u32(0x10C338)==0x43321 and u32(0x10C33C)==0x11F` pass on the image while the claims
they are used to support (B2-12, B2-15) are false - the values are a handler word of one
entry and the key word of the next. This is the single most important defect to fix in
the lane: a KAT that can be 111/111 green while the central key mapping is wrong provides
no protection.

## Limits

* [U] The live route/D2/class bytes of the client's auth were never read (no device).
* [U] The MAC-side rule that stamps unicast-AP-DA auth route=8 vs broadcast probe route=0
  - hardware/classification state, Track A.
* [U] 0x101D56 semantics and the rest of the ~8 KB 0x8F77C beyond the auth block.
* [U] Live 0x40829329 / snapshot values - the corrected probe pack is the resolver.
* No device contact, no build, no fire, no git in this verification.

## Regeneration

    cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
    # 1) record the target lane's self-result (still green, still blind to the table format)
    .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/trackB/tools/b2_rx_classify.py --selftest
    # 2) independent re-derivation of every fact in this file (126/126):
    .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_b2_check.py
    # 3) the key-table format from the walker itself (0x43D58):
    #    key = u16[0x10C23C+8k], handler = u32[0x10C23C+8k+4], bound 0x6C8
    # 4) the vendor senders:
    OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    KO=rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
    $OBJ -d $KO | sed -n '/<hmac_config_set_auth_attack_en>:/,/^$/p'   # movw r1,#0xfdc
    $OBJ -d $KO | sed -n '/<hmac_config_set_11k_switch>:/,/^$/p'       # movw r1,#0x2c2
