# A55f - default-off F1 rate-vector config-key 0x00E3 + F2 witness additions

STATUS: host-only. F1 (new default-off param rate_vector_cfg) + F2 witness-only additions; params 108 -> 109; default 0 = the accepted A55e line byte-identical (no new H2D frame, no register/firmware write beyond the guarded key post); probe/BA path untouched.

## 1. Decode context (round313-a55e)
The data-class request is built and submitted (filler sets req+0x22=(old&0xC07F)|0x80 at CA 0xEE5DA-0xEE5E2 before the rate calls; the scheduler gate CA 0x8F2CE-0x8F2D6 and HAL-op gate CA 0xEC96A-0xEC972 pass; a zero rate word is not an error) but the TX-descriptor rate vector req+0xA0 = FUN_000AE1A8 -> FUN_000D6326(...)&0x3fff (CA 0xEE78A-0xEE7AE) is forced to 0: FUN_000D6326 returns 0 at its first gate (CA 0xD634A-0xD635E) because u8[row+0xFE]==0 and (user+0x32A & 4)==0; the alternate branch also returns 0 because u8[user+0x21]=0x02 fails the 5..12 check (CA 0xD6388-0xD6390). The word is copied verbatim into TX descriptor desc+0xCC (CA 0xAE5CA/0xAE5D2), so a zero rate word is submitted rateless while the ring entry is consumed - the completion-without-PPDU mechanism. The mgmt class (g0 id6, radiates) instead has the handler write a host rate/TX vector into the row (CA 0x603BE-0x603EE) and submits a direct descriptor+DR node; it never calls FUN_000D6326.

## 2. F1: config key 0x00E3 (handler CA 0x84354), default-off
New param rate_vector_cfg (unsigned int, 0644, default 0): 0 = accepted line byte-identical; 1 = after the assoc user-cfg family (process context, before the cfg80211 notify/msg1) post config key 0x00E3 once per module load; >1 refused. One-shot and fail-closed: errors are logged and the association path continues.
Body (20 B; decoded CA 0x8439A-0x843FC):
  00*4 | client MAC (6) = 14 ac 60 46 83 9d | 00*5 | [0x0F]=01 | [0x10..0x11]=FF 0E | [0x12]=01 | 00
  => user+0x32A bit2 (body[0x0F]), u16 user+0x328 = 0x0EFF (body[0x10..0x11]), user+0x32A bit0 (body[0x12]). With bit0 set, FUN_000D6326 returns min(u16[user+0x328],0x2C86) = 0x0EFF (the class-1 branch value) instead of 0 -> req+0xA0 = 0x0EFF -> desc+0xCC nonzero.
Container (48 B): 12-B H2D header (group0, alloc1, id1, tag 0x5a5a) + 8-B cfg header (token byte 4 = 0x01) + u16 key 0x00E3 @+0x14 + u16 len 0x14 @+0x16 + body @+0x18 + 4-B 0xff pad trailer.
Helper/CRC finding: the container is the PROVEN g0-id1 config-event carrier the accepted 0x07D1/0x07D3/0x07D4/0x07D5/0x07D7 family already posts; bytes captured in build/stock-session/capture/h2d-trace2.log for keys 0x07D1/0x07D5 match this exact shape. There is NO CRC - the 4-B trailer is the fixed 0xFF pad (HSOP_CFG_PAD_VALUE). The builder already existed: hap_post_cfg_frame(). A55f extracted it into the pure host-KATed hap_build_cfg_event() (ap_mlme delegates to it; bytes unchanged for the accepted family) and the KAT asserts both the 48-B key-0x00E3 container and the 172-B 0x07D5-shape container byte-exactly. So F1 is implementable from proven helpers - no do-not-fire finding.

## 3. F2: witness-only additions
- W3B-ext: adds u16 user+0x328 (was read as w328) to the row (u328=0x0EFF target).
- W4 log-store filter extended from the 8 filler ids to 21 ids including the A55f scheduler/submit ids 0x375/0x342/0x34a/0x34f/0x3a0/0x1135/0x113d/0x1c6/0x567/0x317/0x321/0x32c/0x332; the existing row now prints hits and a new tx-witness logstore-ids row prints the same bounded id list. All read-only.

## 4. Default-off proof
rate_vector_cfg=0: hap_post_rate_vector_cfg returns before building anything (accepted line byte-identical; no H2D frame, no register/firmware write). The existing family carrier bytes are unchanged (pure builder reproduces them; KAT compares the 0x07D5-shape container). Params 109 with build.sh EXPECT_PARAMS=109; probe/BA path untouched; all other defaults unchanged.

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 62ec35dfa726170658f9729a21063db121036e34df8b5baf93d18fd45352f379 (2,042,996 B); strip-debug deploy 6afd47a4c1ed2b637099138487ac7b7e6573b244e6f4062a141d909e7bab0dd4 (617,996 B).
- KATs 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27 + new A55f 24/24 (container byte-exact incl. 0x00E3 and 0x07D5 shape; body mapping; one-shot gate 0/1/2; W3B-ext u328); host frame/gate harness 55/55; A55c runtime-gate guard PASS.
- Patch 0034: 11,694 B, 299 lines, 13 hunks, 6 files; base/edited shas in evidence/A55f-pins.txt; forward/reverse identical; git apply --check OK.

## 6. Expected fire witnesses (round314-a55f)
D-CFG (F1 consumed): user+0x32A bit0 set (0x03 with bit2), u16 user+0x328 = 0x0EFF, W3B-RAW row+0xFE/0xF0/0xFF values, req+0xA0 = 0x0EFF if the request object is readable (marked unavailable otherwise); dmesg "rate-vector config-key 0x00E3 posted (...)".
D-AIR (the decider): a 131-B FromDS frame to 14:ac:60:46:83:9d at 2437 in the msg1 window (135 B with FCS) + client EAPOL-Key RX -> the data class radiates and the zero-rate-word mechanism is confirmed.
Gates: A28 valid/windowed; params 109 and deploy sha pinned; client associated at poll1; monitor state 4 (own HT20 beacons at 2437 in the same pcap) else D-AIR UNDECIDED; UART same-pid non-empty; recovery door armed. Deciders D-PKG (pins/witness missing -> INVALID), D-CFG (F1 consumed? else INVALID), D-AIR (data on air -> confirmed), D-NOAIR (completions + proven monitor + still zero own-BSSID data -> next decode payload/peer + FUN_000A7044, no new host rate lever), D-FMT (data present but bad/wrong width -> F3 next). PASS-STEP unchanged: client EAPOL-Key RX>=1 AND msg1 completion>=1.

## 7. Fire plan (round314-a55f)
Line: frozen A55e package (urie=5, rate_probe=2, stock_bw20_zero=1) + this module (params 109) + rate_vector_cfg=1. One attended cold boot, one module load, no rmmod; recovery door armed; bench link PASS; verified UART capture. Two-value ramp if needed: after D-NOAIR, the decode says next is the payload/peer/FUN_000A7044 handoff rather than another host rate lever.
