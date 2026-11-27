# TABLES - wifi-0127-interval-store: instruction pins and field maps

Firmware: 928,920 B sha256 `7fc87e20...311b`, runtime **CA = file offset + 0x40000**.
Vendor host driver: `hi5622v100_wifi.ko` (unstripped, ARM relocatable ELF; v-addresses
as symbol values). Grades: **[V]** re-derived by
`tools/wifi_0127_interval_store_re.py --selftest` (55/55 PASS) from both artifacts in
place; **[V\*]** bench/lane record; **[I]** inference; **[U]** needs a device read.
Host probe paths: firmware RAM phys = `0x40000000 + CA + 0x6B8000`; device IO phys =
`CA + 0x3B8000`. Never write CA 0x400392F0; never read the RC misc window
0x10161000..0x1016FFFF.

## T1. The g0-id1 dispatch chains (8-byte rows {u16 key, u16 0, u32 worker, u32 next}; A 0x10C23C x217, B 0x103BF8 x88) [V]

| key | worker CA | next | meaning / ladder status |
| ---: | --- | ---: | --- |
| 0x0064 | 0x449E5 | 0x0065 | vap_add (the ladder's pre-plan post) |
| 0x0065 | 0x46395 | 0x0066 | vap_start (posted once, the G12 latch) |
| 0x0124 | 0x841B9 | 0x01CF | ap_chan; **0x01CF (0x84D15) is OMITTED by the ladder** |
| 0x01CF | 0x84D15 | 0x0127 | the vendor's channel->ap_cfg glue step; OMITTED |
| 0x0127 | 0x84DA5 | **0x0152** | ap_cfg; the interval store at 0x84F4A |
| 0x0152 | 0x400E1 | 0x0129 | the 0x0127's chained follow-up (ctx+0x3DD, VAP+0x58 bit3); OMITTED |
| 0x0129 | 0xA103D | 0x13ED | sub-dispatcher tail of the chain; OMITTED |
| 0x0005 | 0x82879 | 0x006A | SSID -> VAP+0x24 |
| **0x0006** | **0x8558D** | **0x0068** | **the vendor's beacon-interval broadcast; OMITTED (the fix posts it)** |
| 0x0007 | 0x85511 | 0x000B | the DTIM broadcast twin; OMITTED (optional in the fix) |
| 0x0242 | 0x4C525 | 0x0243 | band_start (green_ap); pre-start reads VAP+0x10 |
| 0x023A | 0x400DD | 0x0241 | vendor pre-band-start family (0x0241 0x43405, then 0x0006/0x0007 sit between it and 0x0242) |

## T2. The g0-id1 dispatcher CA 0x43D58 (class-1 consumer row 0x10CD08 = {1, 0, 0x43D59}) [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0x43D72/0x43D74/0x43D76 | ldrb/movs/bl | **ctx = 0xFE578(0, u8(msg+3))** - msg+3 = the HCC fb/module byte |
| 0x43D8E-0x43DCE | table walk | key = u16(msg+0x14) matched against A then B; row worker = u32(row+4) |
| 0x43DEC | add.w r2, r4, #0x18 | body = msg+0x18 (the 24-byte HCC+g0-id1 overhead) |
| 0x43DF0 | ldrb r1, [r4,#0x16] | the second worker arg = u8(msg+0x16) |
| 0x43DF2 | blx r3 | worker(ctx, u8(msg+0x16), body) - runs INLINE in the dispatch |
| 0x43DF4-0x43E12 | cmp/beq/log | return handling only - **no D2H completion event emitted here** |

## T3. The ctx resolver CA 0xFE578 and the host's mirror [V + V\*]

| site | instruction | meaning |
| ---: | --- | --- |
| 0xFE59C/0xFE59E | cmp #0x12 / bls | ctx index <= 18 (the module byte range) |
| 0xFE5A8 | add.w r4, r4, #0x18c | slot offset = 2*(idx + 0x18C) |
| 0xFE5AC | ldrh.w r3, [r0,#0x6dc] | base16 = u16(pool + 0x6DC) |
| 0xFE5B0 | ldr.w r0, [r0,r4,lsl #1] | slot = u32(pool + 2*(idx+0x18C)) |
| 0xFE5B4 | add r0, r3 | **ctx(idx) = slot + base16** |
| 0x943C8 | literal 0x170e28 | the pool default (0x943AC(0)'s literal; runtime word) |
| host | slot0 @0x171458 / base @0x172504 | hi5622_scan.c; mctx = slot0 + u16(base) - bench: 0x119758 + 0 = 0x119758, cross-proven by the G12 latch [V\*]. The host's index*4 stride vs the firmware's lsl #1 is harmless at idx 0 (all bench frames use module 0) and stays [U] for idx != 0 |

## T4. The 0x0127 worker CA 0x84DA5 - the conditional stores [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0x84DA6 | ldr r3,[r5,#4] | DTIM = u32(body+4) |
| 0x84DAE/0x84DB0 | cmp/bne 0x84F38 | DTIM != 0 -> the store block |
| 0x84DB4/0x84DB6/0x84DB8 | ldr/cmp/bne 0x84F3E | interval = u32(body+0); != 0 -> check+store |
| 0x84F38 | ldr.w r2,[r0,#0x190] | **VAP = u32(ctx+0x190)** (r0 = ctx, unchanged since entry) |
| 0x84F3C | str r3,[r2,#0x14] | VAP+0x14 = DTIM |
| 0x84F3E/0x84F40/0x84F42 | ldr/cmp/beq 0x84DBC | interval re-check before the store |
| 0x84F46 | ldr.w r2,[r4,#0x190] | VAP again (same resolution) |
| 0x84F4A | str r3,[r2,#0x10] | **VAP+0x10 = interval - the ONLY gate is != 0** |

No VAP-state load, no lock, no NULL check between 0x84DA4 and 0x84F4A; the
worker's own callees (0xD3FE2 VAP+0xDC..0x134 defaults, 0xD4048(ctx,6) FSM,
0xD41AC, 0x94518, 0x94728 IE resolver, 0xF5A18 tail) never touch VAP+0x10 [V].

## T5. The readers - the same resolution [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0x4640E/0x46414 | ldr.w/bl | 0x0065: 0xBD114(ctx, u32(ctx+0x190)) - VAP publish |
| 0x5F556/0x5F55C | ldrh/bl | 0x5F450 tail: 0xF5A18(u32(ctx+0x4AC), u16(VAP+0x10)) |
| 0x4C498 | ldr.w [.,#0x190] | 0x4C3FC pre-start: u32(ctx+0x190) |
| 0x4C49C | ldr [.,#0x10] | u32(VAP+0x10) -> the 0x0242 TBTT divisor source |

## T6. The image-wide VAP+0x10 writer inventory (encoding-verified scan) [V]

| writer | owner | stored value | can it write 0xFFFFFFFF? |
| ---: | --- | --- | --- |
| 0x84F4A | key 0x0127 (0x84DA5) | u32(body[0]), gated != 0 | no (fire value 100) |
| 0x85624 | **key 0x0006 (0x8558D)** | u32(body[0]) on EVERY AP ctx (u8(ctx+4)==2) of the band, gated != 0 | only if body[0]=0xFFFFFFFF (never on the wire) |
| 0x62F7E | frame-class worker (0x62Exx) | u16(body+0x12), gated != 0 | no (u16) |
| 0x8FD0E | D2H event handler (0x8FCxx) | u16(event bytes 8-9), != 0 and != current | no (u16) |
| 0xFE8FE | VAP-record creator 0xFE6BC | **100 (the fresh-VAP default)** | no |

No writer is fed by an mvn constant, and no memset(0xFF) of a VAP-loaded
pointer exists in the image [V]. A fresh record reads 100; a record reading
0xFFFFFFFF was never initialized by the creator and never written by any of
these - i.e. it is a superseded, allocator-poisoned record.

## T7. The VAP-record creator CA 0xFE6BC - the type gate [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0xFE6EC/0xFE6EE | ldrb/strb [.,#0x4] | ctx+4 (type) = u8(*param3) |
| 0xFE77C | cmp r2, #6 | type > 6 -> 0xFE892 error (return 0x3E8) |
| 0xFE7B2/0xFE7B4/0xFE7B8 | lsls/tst.w #0x58/bne | 1<<type & 0x58 (types 3/4/6) -> 0xFE7CA |
| 0xFE7BA/0xFE7BE | tst.w #0x6/bne | 1<<type & 0x6 (types 1/2) -> **0xFE804 (no VAP create)** |
| 0xFE7CA-0xFE7D0 | ldrb/subs/cmp/bhi | 0xFE7CA: u8(ctx+4) in {1,2,3} else 0xFF940 |
| 0xFE7D4 | mov.w #0x3a8 / bl 0xBF128 | alloc the 0x3A8 VAP record |
| 0xFE7E4 | str.w r0,[r4,#0x190] | **ctx+0x190 = fresh VAP (type 3 only)** |
| 0xFE8C4 | bl 0xC1E0C | zero-fill 0x3A8 |
| 0xFE8CE/0xFE8FE | movs #0x64 / str [.,#0x10] | **VAP+0x10 = 100 default**; VAP+0x14 = 3 at 0xFE8DA |

An AP ctx (type 2) takes 0xFE804: the 0x0064's 0xFE6BC call never re-creates
the VAP; its failure path (0x44ACA-0x44ADE: 0xBF24C free + ctx+0x190 = 0) and
success tail 0x44AF2 are the only other +0x190 touches in that worker [V].

## T8. The key-0x0006 interval worker CA 0x8558D (the fix's message) [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0x85596 | ldr.w r8,[r2] | interval = u32(body[0]) |
| 0x8559A/0x8559E | bl 0x961AE | ctx re-resolved from u8(ctx) |
| 0x855A2/0x855AE | ldr.w/cbnz | gates: u32(ctx+0x4B8) (band) and u32(band+0x1A00) (published per-link) nonzero |
| 0x855CA | str.w [.,#0xdb8] | **band+0xDB8 = interval** |
| 0x855D8-0x855E0 | ldr.w/uxth/bl | 0xF5A18(u32(ctx+0x4AC), u16(interval)) - the device word |
| 0x855EA-0x855F4 | loop over band's ctx list | ctx id = u8(band[fp]); ctx = 0xFE578(0, id) |
| 0x85614/0x85616/0x85618 | ldrb/cmp/bne | only u8(ctx+4)==2 (AP) ctxs |
| 0x8561A-0x8561E | ldr/cmp/beq | body[0] != 0 gate |
| 0x85620 | ldr.w [.,#0x190] | VAP = u32(ctx+0x190) |
| 0x85624 | str [.,#0x10] | **VAP+0x10 = interval - on EVERY AP ctx, landing on the live record** |

## T9. The vendor host driver pins (hi5622v100_wifi.ko, v-addrs) [V]

| site | symbol / instruction | meaning |
| ---: | --- | --- |
| v0x10342C | wal_cfg80211_start_ap | chan_dfs_check_resume -> send_ssid (0x1034E4) -> set_auth_mode (0x10350C) -> fill_beacon_param (0x103588) |
| 0x1035A8-0x1035B4 | movw #0x127 / strh [sp,#0xac] / mov #0x9c / strh [sp,#0xae] | the 0x0127 msg, 156-byte body |
| 0x1035B8 | bl wal_cfg80211_start_ap_write_msg | the send |
| v0x103340 | wal_cfg80211_start_ap_write_msg | memcpy_s -> wal_send_cfg_event (0x10338C) -> **wal_start_vap (0x10339C, the 0x0065)** |
| v0x109370 | wal_check_and_release_msg_resp | the per-message D2H response waiter; **41 call sites** |
| v0x2A3BC | mac_mib_set_beacon_period | 0x2A3D0-0x2A3D4: **[vap+0x18C]+0x10 = *period - the host-side mirror of VAP+0x10** (stock hostapd sets it before start_ap) |

## T10. The host gates (committed beaconfix patch + the new fix) [V\* + spec]

| gate | where | behavior |
| --- | --- | --- |
| G15 (existing) | hi5622_scan.c | post-ap_cfg poll of u32[VAP+0x10] == beacon_interval, 300 ms bound, -EIO before the 0x0065 - caught the wipe live (2026-11-28) |
| G18 (new) | after the ap_cfg post | poll the D2H readback for the 0x0127's response (chain id 0x0152 [I]), 300 ms bound, mailbox state printed - evidence + ordering |
| G19 (new) | after G18/G15, before the 0x0065 | post key-0x0006 {interval LE}; verify band+0xDB8 and VAP+0x10 |
| G15 repair (new) | G15 verdict | mismatch -> one G19 re-stage -> re-poll -> still mismatched -> -EIO (bounded self-heal) |

## T11. CORRECTIONS (the beacon fire 2 post-mortem, 2026-11-28) [V + V\*]

Added after the beacon fire 2; the extended tool asserts every row
(90/90 `--selftest`). These rows supersede the conflicting pre-fire rows.

### T11a. The 0x0006 worker's FULL dereference chain (completes T8)

| site | instruction | meaning |
| ---: | --- | --- |
| 0x855A2 | ldr.w r4, [r5,#0x4b8] | band = u32(**dispatch_ctx**+0x4B8) (r5 = the dispatcher ctx, NOT the re-resolved r7) |
| 0x855CA | str.w r3, [r4,#0xdb8] | band+0xDB8 = interval - UNCONDITIONAL after the band gates (the fire-proven store) |
| 0x855CE | ldrb r3, [r4,#0x12] | count = u8(band+0x12) (the VAP-list length) |
| 0x855EA | ldrb.w r1, [r4,fp,lsl #1] | entry = u8(band+2*i) - the ctx MODULE INDEX |
| 0x855F0 | bl 0xFE578 | ctx_i = resolver(0, u8(band+2*i)) |
| 0x85614/0x85616/0x85618 | ldrb [r0,#4]/cmp #2/bne | ONLY u8(ctx_i+4)==2 (AP-type) ctxs |
| 0x8561A/0x8561C/0x8561E | ldr [r6]/cmp #0/beq | body[0] != 0 |
| 0x85620/0x85624 | ldr.w [r0,#0x190]/str [r2,#0x10] | u32(u32(ctx_i+0x190)+0x10) = interval |

### T11b. The 0x0064's band-list add (the list the 0x0006 walks)

| site | instruction | meaning |
| ---: | --- | --- |
| 0x44BBC | str.w [r4,#0x4b0] | ctx+0x4B0 = the published per-link word |
| 0x44BC2 | str.w [r4,#0x4b8] | ctx+0x4B8 = band (the word the host reads as bandobj) |
| 0x44BF8 | ldrb r3, [r0,#0x12] | count = u8(band+0x12) |
| 0x44C1A | ldrb.w ip, [r7,#0x4] | the entry = u8(body+4) = the created module index |
| 0x44C1E/0x44C24 | add #1/strb [r0,#0x12] | band+0x12 = count+1 |
| 0x44C28 | strb.w ip, [r0,r3,lsl #1] | band+2*count = u8(body+4) |

Bench [V\*]: `vap_add post: ... vap=0x01010f18 bandlist_count=1
published=0x00175a18` - the list holds exactly one entry, index 0.

### T11c. The creator 0xFE6BC - the shared tail (corrects T7's "type 3 only")

| site | instruction | meaning |
| ---: | --- | --- |
| 0xFE6EC/0xFE6EE | ldrb [r6]/strb [r0,#4] | ctx+4 (type) = u8(body+0) - the wire's create-type byte |
| 0xFE7BA/0xFE7BE | tst.w #0x6/bne 0xFE804 | types 1/2 -> the flags prep branch (NOT a no-create branch) |
| 0xFE890 | b 0xFE7CA | **the type-1/2 branch falls through to the shared create tail** |
| 0xFE7CA/0xFE7CC/0xFE7CE | ldrb [r4,#4]/subs #1/cmp #2 | u8(ctx+4)-1 <= 2 -> 0xFE7D4: types 1, 2 AND 3 all create |
| 0xFE7D4/0xFE7E4 | mov #0x3a8/bl 0xBF128/str [r4,#0x190] | alloc 0x3A8 -> ctx+0x190 (every type-1/2/3 create) |
| 0xFE8FE | str [r3,#0x10] | VAP+0x10 = 100 default |
| 0xFE816-0xFE820, 0xFE846, 0xFE852, 0xFE860 | strb.w [r4,#0x18c/0x18d/0x18e] | the firmware-side ctx+0x18C..0x18E are BYTE FLAGS, not a pointer - the .ko's [vap+0x18C]+0x10 operates on a HOST-side record |

### T11d. The vendor .ko's host twin hmac_config_set_bintval v0x749B8 (corrects T9's mirror note)

| site | instruction / reloc | meaning |
| ---: | --- | --- |
| 0x749E4 | bl hmac_band_get_by_id | the HOST's band object (own list layout) |
| 0x749F0 | ldrb r3, [r8,#0x12] | u8(band+0x12) count - the SAME layout as the firmware list |
| 0x74A40 | ldrb r4, [r8,r6,lsl #1] | u8(band+2*i) entries |
| 0x74A74/0x74A78/0x74A80 | add #0x158/#2/ldr [r7,r3,lsl #1] | ctx = u32(table + 2*(idx+0x15A)) + u16(base) |
| 0x74A08/0x74A0C | movw/movt r7 -> g_st_mac_res | the HOST's own ctx table (NOT the firmware pool) |
| 0x74A8C/0x74A90/0x74A94 | ldrb [r0,#4]/cmp #2/bne | the SAME u8(ctx+4)==2 gate as the 0x0006 worker |
| 0x74A9C | bl mac_mib_set_beacon_period | u32(host_ctx+0x18C)+0x10 = period - a HOST-side mac_vap/mib record, a DIFFERENT record than the firmware VAP+0x10 |

### T11e. The address classes and the dead-zone arithmetic (corrects T10's G15 row)

| object | firmware-CPU address | host read (hi5622_fw_ram_read) | result |
| ---: | ---: | --- | --- |
| ctx(0) record | 0x119758 | cpu 0x119758, in-window | real (G12 latch, type=2, count/entry) |
| band object | 0x15E570 | cpu 0x15E570, in-window | real |
| **band+0xDB8 (the corrected gate)** | **0x15F328** | **cpu 0x15F328, in-window** | **0x00000064 - LANDED, fire-proven** |
| ctx+0x190 (the VAP ptr) | 0x1198E8 | cpu 0x1198E8, in-window | real = 0x01010F18 (stable) |
| **VAP record** | **0x01010F18** | - | **NO host window for 0x0101xxxx** |
| VAP+0x10 | 0x01010F28 (device 0x02210F28, just above the ACP window 0x21DFFFF) | cpu 0x1010F28 <= 0x107FFFF (helper's stale bound) -> BAR0 0x6B8000+0x1010F28 = **0x16C8F28** > region-5 PCI end 0x8CFFFF | **PCIe all-ones 0xFFFFFFFF (artifact)** |
| VAP+0x10 (corrected, optional) | device 0x02210F28 | a NEW inbound viewport (e.g. device base 0x2200000); no current window reaches it | the real value (expect 0x64) [U] |

The helper's range check (CPU_HI 0x217FFFF - CPU_LO 0x100000 = 0x107FFFF)
is stale: the real firmware-RAM window is 0x218000 (region 5: PCI BAR0
0x6B8000..0x8CFFFF -> device CA 0x1200000). cpu offsets in (0x218000,
0x107FFFF] silently read beyond the window and return the PCIe all-ones
pattern. The VAP dereference falls exactly in that dead zone.

## T12. The T6 byte-store caveat [V]

The wide-window scan (800 insns after each `ldr[.,#0x190]`) additionally
finds byte/halfword stores to VAP+0x10 that the T6 u32-scale inventory did
not list (e.g. 0x8420E/0x84296 in the 0x0124 ap_chan worker - 4 config
bytes; 0xE1E52 `strb #0xff`; 0x95248 strh; 0x5E064; 0xD5EF6;
0x100FDE-0x101166). "No writer can emit 0xFFFFFFFF" therefore holds at
the u32-store scale only. Irrelevant to the beacon fires: the gate never
read the record (T11e).

## T13. The corrected gate rows (supersedes T10's G15/G19 behavior)

| gate | where | corrected behavior |
| --- | --- | --- |
| G15c | after the ap_cfg post | poll u32[band+0xDB8] @ CPU 0x15F328 == beacon_interval (300 ms bound, fail-closed); print the VAP ptr (u32[0x1198E8]) and VAP+0x10 as EVIDENCE ONLY (expect the 0xFFFFFFFF artifact) |
| G19c | after G15c, before the 0x0065 | the vendor 0x0006 re-stage stays; post-read gates on band+0xDB8 only |
| G12/G16/P14b/P13 | unchanged | the single 0x0065, P14b 16/1, the 5200 MHz beacon decide the fire |
