# V-A1 — adversarial verification of TrackA-1 (vendor H2D census / AP-lifecycle sequence / central negative)

**Agent:** v-a1 (verification, shared task task-8). **Date:** 2026-12-02.
**Mode:** HOST-ONLY static RE, no device contact, no git, writes only under `next/verification/`.
**Subject:** `next/trackA/A1-vendor-h2d.md` + `next/trackA/claims.json` (agent a1-vendor-h2d, task-1).
**Independence:** every numeric claim below was re-derived with tools written for this
verification (`next/verification/tools/v_census.py`, `v_fw.py`, `v_calls.py`); a1's scripts and
evidence files were read but not executed as evidence. At least two methods are used per claim
where the artifact allows (ELF relocation scan vs capstone linear disassembly vs Ghidra-dump text
vs raw-firmware decode).

**Pins (re-hashed this verification):**

| artifact | size | sha256 |
| --- | ---: | --- |
| `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` | 3,564,728 | `de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521` |
| `/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko` (the 2.4.15 build) | 3,581,748 | `22fa789a3d431f49f9c52c76c402e5740d1d14118b5e47a347f2cc247532c7d2` |
| `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (CA = file + 0x40000) | 928,920 | `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_plat.ko` | 364,660 | `6f2eac415dbf4d3e8e71c1abd941ea4f9d97b159674d28d5e99d4ecb0e6cd491` |

---

## 0. THE VERDICT (one paragraph)

A1's **structural** result survives: the pinned module is de78ec07, the AP-start key set and its
order are what A1 says, the `0x0065`/`0x0069`/`0x0073`/`0x0124` body layouts are right, the
`0x0127` 156-B map and the "+0x93 has no reader in the g0/table-A worker" claim are exactly
right, and the prior-lane address values `0x15be44`/`0x735ac` do belong to the 22fa789a build
(verified directly: that build's `nm` has those symbols at exactly those addresses). However
**three material things are wrong**: (1) the census numbers are inflated by a Ghidra-dump
artifact — tail-call thunk bodies are duplicated into the dump, so the real call-site count is
**285, not 458** (literal 279 not 449; distinct literal keys **263 not 249**; `wal_send_cfg_event`
is **223 not 222**); (2) the claim that the vendor has **no 0x02EA sender** is **false** —
`hmac_config_set_mgmt_frame_filters` @`0x57c48` posts g0 id1 key `0x02EA`, the pinned firmware has
table-B entry 60 (worker CA `0x49E54`) that ORs the body into VAP `+0x188`, and a prior lane
(`wifi-mgmt-carrier`) already decoded and bench-tested this mechanism; (3) the "central negative"
omits the vendor's **generic H2D register/debug-write primitive**: g0 id1 key `0x014D`
(`hmac_config_reg_write` @`0x15fa88` -> firmware worker CA `0x42284`) parses `soc`/`mac`/`phy`
register-group commands and performs `*(u32*)parsed_addr = parsed_value`. So the report's
conclusion "the H2D surface cannot plausibly gate RX forwarding / Track A is closed negative" is
**not established**: the AP-lifecycle keys checked are clean, but two H2D mechanisms that can
plausibly touch RX state were missed or contradicted. Rough score: 21 PASS, 2 FAIL, 7 CORRECTED.

---

## 1. Claim-by-claim verdicts

Legend: **PASS** = independently re-derived and true as stated; **CORRECTED** = substance
verified but a stated number/address/framing is wrong (correction given); **FAIL** = the claim is
false against the pinned artifacts. Regen commands assume
`cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2`, `T=opensource/docs/incoming/wifi-emission-control/next/verification/tools`
and `KO=rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`.

| id | verdict | independent evidence (this verification) | comment |
| --- | --- | --- | --- |
| A1-01 | PASS | `sha256sum`/`stat` re-hashed: 3,564,728 B / `de78ec07...`; `readelf -h` = ELF32 ARM REL with `.symtab`; Ghidra dump mapping checked on 3 functions: dump `hmac_config_send_event @00067238` = sym `0x57238`+0x10000, `hmac_chan_tx_cali_sync @00056dac` = `0x46dac`, `hmac_config_add_vap_sync_all @0016c6b8` = `0x15c6b8`. Regen: `sha256sum $KO`; `readelf -h $KO` | `.text.unlikely`/`.init.text` dump bases (0x1730cc/0x175328) were not re-derived (not used by any verdict). |
| A1-02 | PASS | Own disasm `hmac_config_send_event` @0x57238: alloc via 0x5714c with r1=1, then `strh key,[msg+8]`, `strh len,[msg+10]`, `memcpy_s(msg+12, body, len)`, `hcc_msg_tx(msg)`. Wire geometry matches committed stock capture (`wifi-stock-h2d-census` T2: 12-B hdr + 8-B preamble + key@+20 + dlen@+22). Regen: `$PY $T/v_calls.py hmac_config_send_event` | — |
| A1-03 | **FAIL** | Own relocation scan + own capstone scan agree: **285** call sites to `hmac_config_send_event` (263 `R_ARM_CALL` + 22 `R_ARM_JUMP24`); **279** literal-key, **6** indirect, **263** distinct literal keys. `wal_send_cfg_event` = **223**, not 222. `hcc_msg_tx` = 74 total relocs, of which 1 in `hmac_config_send_event` and 1 in `wal_send_cfg_event_msg_tx` => **72 "direct"** (A1's 72 is right *by that definition*). `hmac_send_msg` = 1. Regen: `$PY $T/v_census.py $KO`; `objdump -r $KO | grep -cE 'R_ARM_(CALL|JUMP24).*hmac_config_send_event'` (=285) | The 458/449/249 figures are a **Ghidra-dump duplication artifact**, not ELF calls: a 4-byte tail-call thunk such as `wal_11v_ap_tx_request` (a `b hmac_11v_ap_tx_request`) is dumped with the *target's body inlined*, so its `hmac_config_send_event(...)` line is counted twice. Own dump parse: 461 text occurrences, 177 thunk-duplicated function bodies, 1 definition => 285 real. A1's two "independent" derivations share that artifact. |
| A1-04 | PASS | Own disasm: `wal_send_cfg_event` @0x1270d8 zeroes a 40-B stack struct, reads 6th/5th args from `[sp,#140]/[sp,#136]`; `strh r5,[r2,#6]` = u16 body_len at msg+6, then `memcpy_s` at 0x1271c4; `wal_send_cfg_event_msg_tx` @0x12705c -> `hcc_msg_tx` (1 reloc site). Concrete bodies checked: SSID 0x28, auth 0x6d/8, VAP start 0x10, AP cfg 0xa0. | msg+8 seq and msg+0xc body start were not separately disassembled; call/site/body-length facts are verified. |
| A1-05 | PASS | nm + reloc refs verify: `wal_config_reg_write`/`wal_config_remove_key`/`wal_config_set_mac_addr` are `b` thunk wrappers to their `hmac_*` bodies (e.g. `0x12b6b8: b 0x15fa88`), and each wrapper also appears as an `R_ARM_ABS32` function pointer in `.rodata` (ops table); `wal_config_process_entry`/`wal_config_process_pkt`/`wal_recv_config_cmd` exist at the claimed symbols. | Dispatch-on-u16-WID internals not re-derived line-by-line; symbol/table topology confirmed. |
| A1-06 | **CORRECTED** | Own disasm `wal_cfg80211_add_virtual_intf` @0x103a80: log + `mvn r0,#10` => returns **0xFFFFFFF5 = -11 (-EAGAIN)**, not -EOPNOTSUPP (-95). A1's own evidence text already says 0xfffffff5; only the prose label is wrong. Substantive claim (vendor does not create VAPs through cfg80211) stands. | Correct "-EOPNOTSUPP" -> "-EAGAIN/-11". |
| A1-07 | PASS | Own call-order extraction: `hmac_config_start_vap` @0x15db40 -> `hmac_config_start_vap_ap` @0x15d8c0, then `hmac_config_do_start_vap` @0x15d01c. `start_vap_ap` calls `hmac_fsm_change_state(vap,3)` @0x15d964 then `hmac_fsm_change_state(vap,1)` @0x15da10 (own r1 immediates 3 and 1). `hmac_fsm_change_state` @0x966d8 calls `hmac_chan_follow_reset_channel` @0x96848 on the state-1 AP branch; that function sends key `0x0124` @0x77064 then calls `hmac_40M_intol_sync_data` @0x7707c (->`hmac_40M_intol_sync_event` key 0x015D @0xd7d14); `hmac_config_do_start_vap` calls `hmac_config_start_vap_event` (key 0x0065 @0x15b850). Regen: `$PY $T/v_calls.py hmac_config_start_vap hmac_config_start_vap_ap hmac_config_do_start_vap hmac_fsm_change_state hmac_chan_follow_reset_channel hmac_config_start_vap_event` | **Address-space defect:** claims.json A1-07 cites `0x16d8c0/0x16db40/0x16d01c`, and report cites `hmac_fsm_change_state 0xa66d8`, `hmac_40M_intol_sync_data 0x58e58` — Ghidra dump addresses (+0x10000); symbol space is `0x15d8c0/0x15db40/0x15d01c/0x966d8/0x48e58`. Names/order themselves correct. |
| A1-08 | PASS | Own disasm of the g0 builder in `hmac_chan_follow_reset_channel`: `ldrb r3,[r5,#0xfb9]` (band) -> sp+0x20, `ldrb r2,[sp,#0x1e]` -> sp+0x21, `ldrb r1,[sp,#0x1c]` -> sp+0x22, then `send_event(vap,0x124,len=4,sp+0x20)`. WAL builder (`wal_cfg80211_set_channel_info` @0x102e84): body `{u16 cmd=0x124,u16 len=4,payload}` with payload[0]=band (`[r7]`), payload[1]=bw (`r8`), payload[2]=channel (`[r7,#0xa]`). | body[1]-vs-body[2] semantics rely on the `hmac_check_ap_channel_follow_sta` output layout (prior-lane decode); band-first/channel-third order directly verified. |
| A1-09 | PASS | Own disasm `hmac_config_start_vap_event` @0x15b7fc: `r2=0xc`, body at sp+8: `strb r1(start)`, `[r0+0xf]->[sp+9]`, `[r0+0x11]->[sp+10]`, `[r0+0x12]->[sp+11]`, `[r0+0x414]->[sp+12]` (cookie at [4..7]), `0->[sp+16]` ([8..11]), key r1=0x65. Exactly A1-09. | — |
| A1-10 | PASS | Own disasm `hmac_config_add_vap_mac_addr` @0x15bf84: `get_random_bytes(6)` into sp+0x14, `bic #3` on byte0, `0x11->[sp+0x15]`, `0x52->[sp+0x16]`; if `g_st_dfr_info+0x1a0` bit3 and `[vap+0x14]` non-null copies the configured MAC from `[..+0x1f8]`; then `hmac_config_set_mac_addr(vap, len=8, body)`. Only 2 `R_ARM_CALL` sites to `hmac_config_set_mac_addr`: 0x12c1b8 (`wal_config_set_mac_addr`) and 0x15c0a8 (this fn) => two 0x0000 posts per VAP. `hmac_config_set_mac_addr` @0x73668: `mac_mib_set_station_id` then `send_event(vap,key=0,len=r1,body=r2)`. | Matches A1-10. The "reset-in-progress flag" is `g_st_dfr_info+0x1a0` bit 3 (A1 did not name it). |
| A1-11 | PASS | Own disasm `hmac_set_mode_event` @0x15b8b4: `r2=4`, key r1=0x69, body at sp+0x18: `[r0+0xf]->[sp+0x18]`, `[r0+0x11]->[sp+0x19]`, `[r0+0x12]->[sp+0x1a]`; send_event. Firmware table-A key 0x0069 worker `0x839B4` reads body[0],[1],[2] only (writes VAP +0xf/+0x11/+0x12) and never body[3]. | Minor: body[3] (called "pad") is **not zeroed** by the vendor — stack byte uninitialized; firmware worker ignores it. Harmless. |
| A1-12 | PASS | Own disasm `hmac_fsm_change_state` @0x96720: `hmac_config_vap_state_syn(r5, len=1, &state)`; `hmac_config_vap_state_syn` @0x631f8: key r1=0x73, len=r2, body=r3. State args on the AP path are 3 and 1 (see A1-07). | Claimed address 0xa66d8 is dump-space (symbol 0x966d8); claim text itself correct. |
| A1-13 | **CORRECTED** | Own call order in `wal_cfg80211_start_ap` @0x103634: 0x102e84 (WAL 0x0124) -> `wal_send_set_ssid_event` (0x1284ec) -> `wal_cfg80211_set_auth_mode` (0x101584) -> `wal_cfg80211_fill_beacon_param` (0x101774) -> `wal_cfg80211_start_ap_write_msg` (0x103548, which sends **0x0127** then calls `wal_start_vap` 0x12519c -> **0x0065**). Order/set PASS. | **Addresses wrong:** `wal_send_set_ssid_event 0x1384ec->0x1284ec`, `wal_cfg80211_set_auth_mode 0x111584->0x101584`, `wal_cfg80211_fill_beacon_param 0x111774->0x101774`, `wal_cfg80211_set_channel_info 0x112e84->0x102e84` (last has no symbol; it is Ghidra's `FUN_00112e84`). All +0x10000 dump-space. |
| A1-14 | PASS | Own raw-firmware decode: table A (CA 0x10C23C, 217x{u16 key;u16 pad;u32 worker}, sentinel 0x1451 confirmed) entry 110 key 0x0127 -> worker CA `0x84DA4`; worker reads body +0x89 (@CA 0x84dbc), +0x8a (0x84e52), +0x8b (0x84e64), +0x8c (0x84e70), +0x8d (0x84e86), +0x8e (0x84ede), +0x94 (0x84e96), +0x96 (0x84ece), +0x97 (0x84ea6), +0x98 (0x84eba) — every CA matches A1's list. Also reads +0x00/+0x04 (u32 -> VAP +0x10/+0x14), +0x08, +0x09, +0x49. Regen: `$PY $T/v_fw.py 0x0127` | Map correct but not exhaustive: worker also reads +0x4a, +0x51, +0x55, +0x56 (inside WPA-IE slot), not listed by A1. |
| A1-15 | PASS | Same decode: the `0x84DA4` worker contains **no** access with immediate 0x93 (full-function immediate scan in `v_fw.py`), and no computed `add ...,#0x90 +3` pattern. Re-derived independently. | Correct **for the g0/table-A carrier**. The vendor's real `start_ap` sends 0x0127 on the **WAL group-2** carrier, whose firmware handler is not statically identified — "no reader in this build" proven only for the table-A worker. See §3. |
| A1-16 | PASS | Own disasm `wal_cfg80211_start_ap`: payload buffer at sp+0x10, memset 156 B; `mov r3,#1; strb r3,[sp,#0xa3]` at 0x1037ac = body **+0x93 = 1**, then `strh cmd 0x127 @sp+0xac`, `strh len 0x9c`, call write_msg. | The `change_beacon` side (+0x93=0) was not re-derived; start side matches A1-16. |
| A1-17 | PASS | Our tree source verified: `hi5622_ap_frames.c:181 body[0x93] = p->start ? 1u : 0u;`; `haf_build_body_ap_cfg` copies RSN at +0x09 / vendor IE at +0x49; `haf_find_vendor_ie` matches OUI 00:50:f2 only (no type byte). The claimed vendor-parity byte bodies were independently re-derived in A1-07/A1-09/A1-11/A1-14 above. | — |
| A1-18 | PASS | `grep -rn 'p->start' /home/shibbityshwab/stockparity/tree/` -> only `hi5622_ap_frames.c:130,181`; `hi5622_scan_fill_ap_start()` assigns center_freq/width/beacon_interval/dtim/privacy/auth_type/band/channel/hidden_ssid/auth_algs/module/vap_id/crypto — never `start`. So +0x93=0 on our start_ap path. | — |
| A1-19 | **CORRECTED** | Stock-capture TABLES re-read: g0 id29 = **181** of **332** length-valid records, builder `hmac_edca_opt_timeout_fn` — matches. Senders exist and verified as `hcc_msg_tx` direct callers (`shuangta_irq_host_all`, `hmac_config_receive_all_sta_rssi`, `hmac_edca_opt_timeout_fn`). | **Addresses +0x10000:** `shuangta_irq_host_all 0x4a3a4->0x3a3a4`, `hmac_edca_opt_timeout_fn 0xff644->0xef644`, `hmac_config_receive_all_sta_rssi 0x774e8->0x674e8`, `hmac_send_mgmt_to_host 0x52464->0x42464`, `hmac_user_add 0x9eb34->0x8eb34`, `hmac_user_add_notify_alg 0x9e624->0x8e624`, `hmac_handle_connect_rsp_ap 0x5b1a0->0x4b1a0`, `hmac_mgmt_tx_event_status 0x527f4->0x427f4`. |
| A1-20 | **FAIL** | The pinned module **has** a literal 0x02EA sender: `hmac_config_set_mgmt_frame_filters` @**0x57c48** does `movw r1,#0x2ea; ... OR mask into [vap+0x180]; bl hmac_config_send_event` (call site 0x57c8c, key 0x2ea verified by two methods). Reachable from `wal_cfg80211_set_mgmt_frame_filter` @0x128480 (->`wal_cfg80211_start_req`, cmd 0x2EA/4 B) which `wal_ioctl_set_mgmt_frame_filters` @0x10882c calls, and via WID ops-table pointer `wal_config_set_mgmt_frame_filters` @0x12d388. Firmware: key 0x02EA is table **B** (CA 0x103BF8) entry 60 -> worker CA **0x49E54**: `ldr r3,[body]; ldrh r2,[r0+0x188]; orrs; strh r3,[r0+0x188]`. Prior lane `wifi-mgmt-carrier` decoded and bench-fired it (bitmap 0x1c15->0x3c15) without restoring unicast auth. Regen: `$PY $T/v_census.py $KO` (histogram contains 746=0x2EA); `$PY $T/v_fw.py 0x02ea` | Claim "none of the 249 literal keys equals 0x02EA / vendor never emits it / ours-only" is false in all three forms. The *conclusion* "0x02EA is not the unicast gate" survives because of the prior bench test, not because the vendor lacks the message. The stock 104 s capture key list shows no 0x02ea, i.e. the AP-start window did not use it. |
| A1-21 | **CORRECTED** | Sample check of decoded gates: own disasm of CRX builder CA 0xB9780 finds the `[chip+0x1A00]` RX-context references (`add.w r3,r6,#0x1a00` at 0x0B97EE/0x0B9BA2); the other gates are per-frame descriptor bits/dest-table/length-cap, not H2D-writable by the AP-lifecycle config keys — consistent with the claim. **But** the census misses two H2D mechanisms: (i) key 0x02EA (A1-20) writes per-VAP mgmt-filter word VAP+0x188 (prior lane identified a firmware consumer in the host-delivery enqueue); (ii) key **0x014D** (`hmac_config_reg_write` @0x15fa88 / `wal_config_reg_write` @0x12b6b8) is a **generic register/debug-write message**: firmware worker CA 0x42284 parses register-group names (own literal-string extraction: `soc`, `mac`, `phy`, `16`, `phy2g0..phy5g3`, `mac2g0..mac5g4`) and performs `str parsed_value,[parsed_addr]` (0x4237a) after a group/alignment check. An H2D message *can* plausibly write arbitrary firmware/RAM/device-register state, including the MAC RX-filter block Track B is chasing. Regen: `$PY $T/v_fw.py 0x014d --raw`; `objdump -dr --start-address=0x42360 --stop-address=0x42380 $KO` | Sentence "no H2D config key/message plausibly writes the decoded CRX gates" is **not established** (generic write primitive exists); the weaker "the AP-start key set does not write them" is verified. A1 should have decoded 0x014D/0x014C. |
| A1-22 | PASS | Direct `nm` on **both** builds: pinned has `hmac_config_add_vap_sync_all 0x15c6b8`, `hmac_config_set_mac_addr 0x73668`; the 22fa789a 3,581,748-B build has **exactly** `0x15be44` and `0x735ac` for those symbols. On pinned, 0x15be44 is inside `hmac_vap_add_multi_user` (0x15bdb0..0x15bf84) and 0x735ac inside `hmac_config_get_auth_mode` (0x735a8..0x735c8). Regen: `nm -n --defined-only $KO | grep -E 'add_vap_sync_all|set_mac_addr'`; same on the old ko. | `wifi-vendor-cmds`'s 22fa789a pin is thereby confirmed as the source of the old addresses; builds differ by 17,020 B. |
| A1-23 | PASS | Own disasm `hmac_config_add_vap_sync_all` @0x15c6b8: `r2=len(param_2)`, `r3=body(param_3)`, `r1=0x64`, `r0=vap+0xfa8+8`; firmware table A entry 1 key 0x0064 -> worker CA 0x449E4 (verified); worker data reads at data[0], data[1], data[4], data[8] in the first instructions (deeper field map cited from `wifi-ctx-create`). | [U] parts (full mac_vap layout, WID payload length) remain [U]. |
| A1-24 | PASS | Two 0x0000 posts per VAP derived in A1-10; stock capture TABLES T3: key 0x0000 n=4 with 2 VAPs. | — |
| A1-25 | PASS | Byte-equality for the open-AP bench config follows from A1-14 (firmware read offsets) + own builder checks in A1-07/09/11/14/16; only body +0x93 differs and it has no reader in the g0 worker. | WAL-carrier reader caveat as A1-15. |
| A1-26 | PASS | Our source verified: `haf_find_vendor_ie` matches `00:50:f2` at any type byte, copies to body+0x49, RSN to +0x09 only under the privacy gate. Vendor side `FUN_0010fc80` type-1 selection cited from the Ghidra dump only (not re-derived from instructions). | No bench impact (open AP -> both slots zero), as stated. |
| A1-27 | **CORRECTED** | As an inference it is internally consistent, but its premise ("no H2D config key/message gates g1 0x0d delivery", A1-21) is overstated: keys 0x02EA (mgmt-filter word) and 0x014D (generic debug write) are H2D levers A1 did not evaluate. The *specific* form "cannot be a missing vendor AP-start H2D message the current line dropped" is defensible for the AP-start set only. | Grade downgraded because the [I] rests on a corrected [V]. |
| A1-28 | **CORRECTED** | Key/len verified independently: `hmac_chan_tx_cali_sync` @0x46dac sends key r1=0x7e8, len r2=1 (0x46e18/0x46e1c). | **24 call sites** (23 `R_ARM_CALL` + 1 `R_ARM_JUMP24`), not "22 call sites"; rest of the claim (TX-calibration sync, param-gated off by default, worker bandobj+0x1D prior-lane) is fine. |
| A1-29 | **CORRECTED** | Own derivation finds **6** indirect-key sites: `hmac_config_sync_cmd_common` (0x573c8), `hmac_config_edca_param` (0x6c124, r1<-r3), `hmac_config_txop_limit` (0x6c184), `hmac_config_set_wmm_params` (0x73fbc, `uxth r1,r7`), `hmac_config_set_wmm_mu_edca_params` (0x764d0), `hmac_config_11i_remove_key` (0xa3410, r1<-r8). | A1's six include `wal_config_remove_key`/`wal_config_set_wmm_params`, which are only thunk duplicates of the hmac functions (same dump artifact as A1-03), and miss `hmac_config_set_wmm_mu_edca_params`. Conclusion "no computed key is an RX/mgmt filter" stands (all six parameterize key/WMM/EDCA/remove-key). |
| A1-30 | PASS | The five `start_ap` WAL cmds independently re-derived in A1-13; `change_beacon`/key/PMKSA/stop-ap senders exist at the named symbols. | Runtime-surface list not exhaustive (e.g. `wal_cfg80211_set_mgmt_frame_filter` cmd 0x2EA via `wal_cfg80211_start_req` is missing), which matters because of A1-20. |

---

## 2. Census re-derivation (detail) — why 458 became 285

Two of my own methods agree on 285:

* **ELF relocation scan** (`v_census.py`, pyelftools): over `.rel.text`/`.rel.text.unlikely`/
  `.rel.init.text`, every `R_ARM_CALL`/`R_ARM_JUMP24`/`R_ARM_PC24` relocation whose symbol is
  `hmac_config_send_event` -> **263 + 22 = 285**; keys resolved by a backwards walk for r1
  (mov/movw/movt/ldr-literal) -> 279 literal (263 distinct), 6 indirect.
  `objdump -r $KO | grep -cE 'R_ARM_(CALL|JUMP24).*hmac_config_send_event'` = **285**.
* **Ghidra-dump text parse** (own regex over `/home/shibbityshwab/vendorassoc/ko25-dump.c`):
  **461** occurrences = 1 definition + 460 call expressions. The surplus over 285 is exactly
  the tail-call thunk duplication: e.g. dump function `wal_11v_ap_tx_request @0013cb78`
  contains the body of its target `hmac_11v_ap_tx_request` (including
  `hmac_config_send_event(param_1,0x2bf,...)`), and the target's own dump block contains the
  same call. Parsing the dump block-by-block gives **177** functions that exist only in the dump
  (thunk duplicates); 460 − 176 = 284 ≈ 285 (±1 boundary). A1's `vendor_census.py` reproduced
  the 460-ish number, and their `callgraph.py` was supposed to be the independent relocation
  check but the report's 458 matches the dump artifact — so the "two independent derivations
  agree" statement is not supported.

Also re-derived: `wal_send_cfg_event` **223**; `hcc_msg_tx` 74 relocations total, minus the two
carrier-internal posts (`hmac_config_send_event`, `wal_send_cfg_event_msg_tx`) = **72 direct**;
`hmac_send_msg` **1**.

---

## 3. The omitted/contradicted H2D mechanisms (the real findings)

1. **Key 0x02EA exists in the vendor module** (contradicts A1-20 and report §0/§6/§7.6). Sender
   `hmac_config_set_mgmt_frame_filters` @0x57c48 (call site 0x57c8c with literal key 0x2EA), WAL
   path `wal_cfg80211_set_mgmt_frame_filter` @0x128480 -> `wal_cfg80211_start_req` cmd 0x2EA/4 B,
   WID path `wal_ioctl_set_mgmt_frame_filters` @0x10882c, firmware table-B entry 60 -> worker
   CA 0x49E54 OR-ing the 16-bit body into VAP `+0x188`. Prior lane `wifi-mgmt-carrier` had already
   decoded this (`TABLES.T8`) and bench-fired it; the filter is **not** the unicast gate (bitmap
   with the auth bit did not restore delivery), so A1's bottom line on 0x02EA is accidentally
   right, but the artifact statement is false.
2. **Key 0x014D = generic register/debug write** (the true "survivor" A1 missed). Host:
   `hmac_config_reg_write` @0x15fa88 sends `hmac_config_send_event(vap, 0x14D, len, body)`; WAL
   wrapper `wal_config_reg_write` @0x12b6b8 (tail call); both appear as WID/ops-table function
   pointers. Firmware: table A entry 105 -> worker CA **0x42284**, which parses a text command
   (literal pool: `" "`, `"soc"`, `"mac"`, `"phy"`, `"16"`, `"phy2g0".."phy5g3"`,
   `"mac2g0".."mac5g4"`), converts two values with a parse helper, and executes
   `str value,[addr]` at 0x4237a behind a small mask check. A host H2D message can therefore
   write 32-bit words into firmware/RAM/device-register space — including the MAC RX address
   filter/route-mode words (device 0x40042000/0x40062000) and anything else. This is exactly the
   class of mechanism A1's negative was supposed to exclude. Prior lane `emission-control`
   REPORT §70.3 had already noted the reg_write helpers are H2D messages; prior lane
   `wifi-rx-init-msg/TABLES-config-senders.md` lists `0x014d -> hmac_config_reg_write`.
3. **The vendor's cfg80211 mgmt_frame_register being a logging stub is true but not the whole
   story** — the vendor programs the same filter from its private ioctl path. A1 used the stub as
   evidence that "the vendor never translates a register-frame request into an H2D message",
   which is misleading.

**What this does to the "central negative":** the AP-lifecycle key set (the actual task) does
program VAP/band/beacon/TXQ state and does not write the decoded CRX builder gates directly —
verified. But "Track A is a decisive negative / no H2D message can plausibly gate RX forwarding"
does **not** follow: two H2D families touch exactly that class of state (one bench-exonerated for
the subtype filter, one generic-write mechanism never evaluated). Track A should be closed as
"AP-start message parity is complete", **not** as "H2D cannot be the lever".

---

## 4. The single most valuable follow-up

**Decode the `0x014D` debug register-write message end-to-end and use it as a controlled
register-write probe.** Concretely: (a) finish the CA 0x42284 worker decode to recover the exact
body grammar (group selector, address, value encoding, alignment/mask rule), cross-checking it
against the vendor userspace debug-tool path (`wifi-vendor-userspace` TABLES: `regwrite`); (b)
write the matching host-side builder for our driver (g0 id1 key 0x014D, body = the parsed text
record); (c) use it read-only first to re-read the Track B state (MAC address-filter pairs
+0xEC/+0xF0/+0xF4/+0xF8 and mode words +0x50/+0x54 at device 0x40042000/0x40062000) through the
firmware, then as a **fail-closed** experiment to write only address-filter pair B (the
half-programmed pair from `wifi-macrx-admit`) and observe whether unicast auth delivery changes.
This is the only surviving host->firmware path that can program RX-filter state on the bench, and
it was already listed in prior-lane tables but never decoded. (Second, cheaper: re-check whether
the key-0x0127 WAL-carrier firmware handler reads body+0x93 — the +0x93 "no reader" result covers
only the g0/table-A worker, and the vendor's real `start_ap` uses the WAL carrier.)

## 5. What I could not verify, and why

* **WAL-carrier (group-2) firmware handlers.** The pinned firmware has no static group-2 receive
  slot (prior lane), so the firmware consumer of the WAL form of 0x0127/0x0124/0x2EA could not be
  identified from FIRMWARE.bin alone. This limits A1-15/A1-21/A1-25 to the g0-carrier worker
  (0x84DA4) and is the main residual risk in the "+0x93 harmless" claim.
* **Host-side builders of the 0x0127 body** (`wal_cfg80211_fill_beacon_param` per-offset stores
  +0x89/+0x8a.../+0x94/+0x96...+0x98): only the firmware-reader side was re-derived end-to-end; the
  builder side is spot-checked (+0x93=1 store verified, memset-156 verified).
* **`FUN_0010fc80` type-1 WPA-IE selection (A1-26)** — dump-level only, not re-disassembled.
* **`.text.unlikely` / `.init.text` dump-address bases** (A1-01) — not needed by any verdict.
* **Stock-capture statistics** (n=4 for 0x0000, n=17 for 0x07E8, 181/332 for id29) are [V*] re-read
  from the committed `wifi-stock-h2d-census/TABLES.md`, not re-computed from the capture.
* **A1-05 (WID dispatcher internals), A1-23 (full mac_vap layout), A1-30 (exhaustive runtime WAL
  list)** — topology/symbols verified, full line-by-line decode not repeated.
* The `wifi-vendor-mlme` MESSAGE-CATALOG "0x0124 body order wrong" (A1-08) was not re-read
  from that lane; only the correct order was re-derived.

---

## 6. Artifacts written (all under `next/verification/`)

| path | content |
| --- | --- |
| `V-A1.md` | this report |
| `verdicts-A1.json` | machine-readable verdicts (id/verdict/evidence/regen/comment) |
| `tools/v_census.py` | independent relocation+disasm census and r1-literal resolver |
| `tools/v_fw.py` | independent FIRMWARE.bin table A/B reader + Thumb worker disassembler |
| `tools/v_calls.py` | one-off call-order/r1-literal extractor for a .ko symbol/range |

## 7. Regeneration (verification commands)

~~~bash
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-emission-control/next/verification/tools
KO=rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
OLD=/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
NM=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-nm
OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump

# pins
sha256sum $KO $OLD /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin

# census (285 call sites / 279 literal / 263 distinct / 6 indirect; wal 223; hcc 74)
$PY $T/v_census.py "$KO" > /tmp/v_census.json
$OBJ -r "$KO" | grep -cE 'R_ARM_(CALL|JUMP24).*hmac_config_send_event'   # 285
$OBJ -r "$KO" | grep -cE 'R_ARM_CALL.*wal_send_cfg_event$'               # 223
$OBJ -r "$KO" | grep -cE 'R_ARM_(CALL|JUMP24).*hcc_msg_tx'               # 74

# key 0x02EA is in the pinned module (falsifies A1-20)
$OBJ -dr --start-address=0x57c48 --stop-address=0x57d00 "$KO"            # sender hmac_config_set_mgmt_frame_filters
$PY $T/v_fw.py 0x02ea                                                    # table B entry 60 -> worker 0x49E54

# 0x014D generic register/debug-write message
$OBJ -dr --start-address=0x15fa88 --stop-address=0x15fae4 "$KO"          # key 0x14d sender
$OBJ -dr --start-address=0x42284 --stop-address=0x42390 "$KO"            # worker: str value,[addr]
$PY $T/v_fw.py 0x014d --raw | head -60

# 0x0127 worker field reads / no +0x93 reader
$PY $T/v_fw.py 0x0127                                                    # tableA[110] -> 0x84DA4

# AP-start call order and bodies
$PY $T/v_calls.py hmac_config_start_vap hmac_config_start_vap_ap hmac_config_do_start_vap \
    hmac_fsm_change_state hmac_chan_follow_reset_channel hmac_config_start_vap_event \
    hmac_set_mode_event hmac_config_add_vap_sync_all hmac_config_add_vap_mac_addr \
    hmac_config_set_mac_addr wal_cfg80211_start_ap wal_cfg80211_start_ap_write_msg wal_start_vap

# pinned-vs-old address correction
$NM -n --defined-only $KO  | grep -E 'hmac_config_add_vap_sync_all|hmac_config_set_mac_addr'
$NM -n --defined-only $OLD | grep -E 'hmac_config_add_vap_sync_all|hmac_config_set_mac_addr'
~~~
