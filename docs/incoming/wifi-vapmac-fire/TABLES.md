# TABLES - the key-0x0000 set_mac_addr frame, the driver step, the pins, the probes

Lane: wifi-vapmac-fire (2026-11-28, repo clock). Host-only: no device was
contacted. Grades: **[V]** re-derived / committed decode, **[V\*]** committed
lane/bench, **[I]** inference, **[U]** needs a device read.

The one-line story: the vendor's VAP-add path posts `g0 id1 key 0x0064` (create)
and then `g0 id1 key 0x0000` (set_mac_addr, 8-byte body = the VAP MAC); our
beacon_static ladder posts the create but not the MAC, so the firmware VAP
identity `[mctx+0x190]+0..5` - the field the beacon builder (CA `0xA3A9C`) and
the key-0x0065 VAP-start worker (CA `0xBD114` -> `mctx+0x494`) consume - is
never written. This lane adds the missing frame to the combined module (the
wifi-beacon-variance series + this step).

---

## T1 - the exact 36-byte frame geometry (the wire bytes the module posts)

`g0 id1` config event, the same carrier as every fired ladder frame:
`HCC header 12 B | inherited preamble 8 B | key u16 | len u16 | body | tail 4x ff`,
total = 28 + body_len. Source: [../wifi-vendor-cmds/TABLES.md](../wifi-vendor-cmds/TABLES.md)
T5 [V].

| off | size | value | note |
| ---: | ---: | --- | --- |
| 0 | 1 | `0x00` | group 0 |
| 1 | 1 | `0x01` | dst nibble 0 << 4 \| alloc 1 |
| 2 | 1 | `0x00` | field A (inherited family) |
| 3 | 1 | `0x00` | field B = the VAP/module selector - the SAME value the key-0x0064 vap_add frame carries (`vap_add_index`; the dispatcher resolves `ctx(0, hdr[3])` before the worker) |
| 4 | 2 | `0x0024` | total = 36 |
| 6 | 2 | `0x0001` | id 1 = config event |
| 8 | 1 | `0x00` | fc |
| 9 | 1 | `0x00` | dst |
| 10 | 2 | `0x5a5a` | transport tag |
| 12 | 8 | `00 00 00 00 01 00 00 00` | inherited preamble (identical to the create/txq frames; token[4] = the only non-zero byte) |
| 20 | 2 | `0x0000` | **the config key** |
| 22 | 2 | `0x0008` | body length 8 |
| 24 | 6 | AP MAC[0..5] | the VAP MAC = the AP netdev address (`dev->dev_addr` at `start_ap`) |
| 30 | 2 | `00 00` | pad (the vendor's two bytes are uninitialised stack; the worker reads 6) |
| 32 | 4 | `ff ff ff ff` | inherited tail |

SR node word1 = `(36 << 16) | 0x6D2B` = `0x00246D2B` (the h2d_frames
convention). The builder is byte-compared against this table in the lane
selftest (`tools/vapmacfire_gates_selftest.c`, `test_frame`).

## T2 - the firmware consumer and the vendor order

| fact | value | grade |
| --- | --- | --- |
| vendor builders | `hmac_config_add_vap_sync_all` @0x15be44 -> `hmac_config_add_vap_mac_addr` @0x15b710 -> `hmac_config_set_mac_addr` @0x735ac -> `hmac_config_send_event(desc, key 0, len 8, MAC)` @0x735e4 | [V] |
| vendor order | VAP create (0x0064) -> **set_mac_addr (0x0000)** -> (no H2D) `hmac_vap_sync_add` -> every later VAP message | [V] |
| firmware worker | CA `0x840B4`: `ldr r3,[r0,#0x190]; strb r2,[r3+0..5]` - the VAP MAC lands at `[mctx+0x190]+0..5`; dereferences the pointer with NO NULL test (a zero VAP object = data abort) | [V] |
| beacon consumer | CA `0xA3A9C`: `ldr r3,[ctx+0x190]` then 6 x `ldrb [r3+0..5]` -> the beacon BSSID/SA (`strb [beacon_hdr+4..9]`) | [V] |
| VAP-start consumer | CA `0xBD114`: copies the VAP-body MAC into `ctx+0x494`, called from the key-0x0065 worker @0x4640E | [V] |
| SMAC branch | the same worker writes the SMAC device-chain-A per-chain MAC registers (CA `0xBD038`/`0xBC830`) only when `u8[ctx+0x3E9] == 2` | [V] |
| stock send count | key 0x0000, n=2 in the 104 s census (one per VAP) | [V\*] |
| why it matters here | with the key never posted, the firmware VAP identity is unset - the F1 RX drop model ([../wifi-vendor-cmds/REPORT.md](../wifi-vendor-cmds/REPORT.md) sec. 3, [I]) | [I] |

## T3 - the driver step (`hi5622_scan_post_vap_set_mac`)

| property | value |
| --- | --- |
| fail-closed parameter | `vap_set_mac` (module param, 0444): **0 = off (default)** = the wire bytes stay exactly those of the wifi-beacon-variance module; **1 = post the 36-B frame once per AP start**; **>1 = refused (-EINVAL) before any frame** |
| plan slot | `HI5622_BEACON_STEP_VAP_SET_MAC` after `vap_add` and before `desc_table`/`ap_chan`/... ; with `vap_set_mac=1` the printed plan is 11 steps: `vap_add vap_set_mac desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start` |
| execution site | `hi5622_scan_op_start_ap`, inside the `!base_was_posted && !restart_plain` block: after the key-0x0064 `vap_add` post and its readback, before the deferred user_add and every later frame. A restart after a host-side stop does not re-post the create and therefore does not post the MAC either |
| frame body | `dev->dev_addr` of the AP netdev (the wlh / vif MAC cfg80211 created for the interface), 6 B + 2 pad |
| gate 1 (fault) | bounded read-only wait (100 ms) for `u32[mctx+0x190] != 0`; still zero -> `-EFAULT`, **no frame**, no AP frame |
| gate 2 (address) | `hi5622_vap_set_mac_addr_ok()`: rejects all-zero (unset netdev address) and multicast/broadcast (bit 0 of MAC[0]); the locally-administered bit is allowed (the driver derives the AP address that way) |
| build refusal | an unarmed plan / bad MAC / short buffer never build a frame |
| post-read (evidence only) | `vap_set_mac post: vap=<CA> fw_mac=<mac> ctx494=<w> gate3e9=<n> smac band0 idx0=<w>/<w> band1=<w>/<w> (<match|mismatch|unreadable>)` after a bounded 100 ms poll. The VAP record is read through `hi5622_reg_read_ca()` (PKTRAM region 2), `mctx+0x494` through the firmware-RAM window; never gating - a never-fired read path must not refuse a start |
| status line | `vap_set_mac: param=N (off|post|invalid) beacon_static=M last_rc=R posted=P refused=F` appended to `cfg80211_status` |
| new source files | `hi5622_vap_set_mac.c` / `hi5622_vap_set_mac.h`; `Kbuild` gains `hi5622_vap_set_mac.o`; `hi5622_scan_logic.{c,h}` gain the step enum/name and the plan argument; `hi5622_scan.c` gains the parameter, the helper, the step, the status line |

## T4 - the read-only probe pack (P1/P2/P3 + the host/scan checks)

All probes are read-only (`/root/hi5622-bar0read` = the committed
`O_RDONLY`+`PROT_READ` helper; the script has no write path). Address
conversion uses the six inbound regions ([hi5622_contract.h] in the module
tree): host BAR0 physical base `0x40000000`;
region 5 (firmware RAM, CPU 0..0x217fff): `0x406B8000 + CPU`;
region 3 (device IO, CA 0x40000000..0x4011ffff): `0x403B8000 + (CA - 0x40000000)`;
region 2 (PKTRAM_NOACP, CA 0x01000000..0x01d7ffff): `0x401D8000 + (CA - 0x01000000)`.

| # | object | address (bench values) | width | PASS expectation |
| ---: | --- | --- | ---: | --- |
| P0 | page/state/mask/staging + module sha + the two knobs | `0x829E28` / boot page / sysfs | - | golden `0x86807FEF/7/2/0xabcd`, state 1, mask 0, staging 0; module sha `7dbb7e29...`; `vap_set_mac=1 ctx_create_band=1` |
| P1 | VAP body MAC (the key-0x0000 write target): the `vap` pointer from `vap_add post: ... vap=0x01010f18` (also `u32[mctx+0x190]`), then 6 B at that CA | **PKTRAM** `0x401E8F18` / `0x401E8F1C` (CA `0x01010F18` + 0/4) | 6 B | equals the host AP netdev MAC (P4) after the post |
| P2 | `ctx+0x494` (the key-0x0065 copy, CA `0xBD114`) | firmware RAM `0x407D1BEC` (`mctx=0x00119758` + 0x494) | 4 B (+4) | zero before the 0x0065; the AP MAC's first 4 bytes after it |
| P3 | SMAC device-chain-A per-chain MAC idx0, band0 / band1 | IO `0x403FA0EC`, `0x403FA0F4` / `0x4041A0EC`, `0x4041A0F4` | u32 | nonzero iff the worker's `[ctx+0x3E9]==2` branch ran (P3 zero + A2 != 2 is the decoded conditional, not a failure of the frame) |
| A2 | the branch gate `u8[mctx+0x3E9]` | firmware RAM `0x407D1B40` (byte 1) | u8 | 2 enables the SMAC write |
| P4 | host AP netdev MAC | `cat /sys/class/net/wlan0/address` | 6 B | the value the frame body carried (the `vap_set_mac: posted ... body` line) |
| P5 | host scan BSSID for the SSID | host observer | 6 B | the AP MAC once the firmware identity lands (secondary PASS) |

**Address-correction note [V]** - the sibling tables repeat
`../wifi-5g-smac-keys/TABLES.md` T6 P6 (and `../wifi-vendor-cmds/TABLES.md`
N3) as host-phys `0x403DA0EC / 0x403FA0EC` for the band0/band1 chain-A words.
The same table's own verified P5 (`CA 0x4010C220 -> phys 0x404C4220`) fixes the
translation to `0x403B8000 + (CA - 0x40000000)`, which gives
**band0 `0x403FA0EC/0x403FA0F4`, band1 `0x4041A0EC/0x4041A0F4`**; the P6 pair
is off (the band0 value as printed is 0x20000 low and the band1 value repeats
the band0 CA). This lane's probe script and the driver post-read use the
derived values.

## T5 - pins (the artifact and its provenance)

| item | value |
| --- | --- |
| **installed module** | **393,344 B sha256 `7dbb7e2969bec2015ba0d7bcb0ba665f54831d4b8ed5c8b12aa3773b08090f42`** (`/home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko`, local, never committed) |
| unstripped `.ko` | 1,526,620 B sha256 `1e306ae067e85a4e1434adc86f208fb4e8c6c8d868ad357ece5163f76b8f4c85` |
| `.text` | 170,100 B sha256 `2fce8c5b2cb9249c8ea3edd9bd7b48207df9dd46d9b8179d7e7c8a7cf1c8d74d` |
| params | **70** = the beaconfix3 68 + `ctx_create_band` (the sibling's C2 band fix) + `vap_set_mac` (this lane); no historic parameter changed (KAT K4) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors (`tools/build-vapmacfire.sh`) |
| device-free gates | this lane 81/81; the sibling 2.4 extension + ctx_create_band regression 76/76 |
| KAT | 39/39 (`tools/kat-vapmacfire.sh`) |
| patches | `0000-beaconvar-series-snapshot.patch` (434 lines, sha256 `f1fbf86f1afa1bc5a25830cdf9aac6d585edd7d3ee2f95b74259f9b85d3ba613`) = the committed wifi-beacon-variance series (22 hunks / 7 files); `0001-vapmacfire.patch` (789 lines, sha256 `579ec2ec0ebb5f807ac202a3f24cc6cbc9d0b8d1e9bfbcdf96e0317fd0dea74a`) = this lane's step |
| delta-0 provenance | firepack base + `0000-...patch` in this build env reproduces the sibling's own artifact **byte-exactly**: 387,980 B sha256 `1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59` (the combined module is that exact binary + this lane's step) |
| base tree | `/home/shibbityshwab/firepack/_basetrees/beaconfix3-build` (pinned: `hi5622_scan.c` `6500e7b5...`, `hi5622_vap_start_g0.c` `a4165e7a...`, `.h` `ecb22567...`, `hi5622_band_start.c` `71019718...`, `h2d_send.c` `adb2bf18...`, `h2d_send_logic.c` `2226688e...`, `.h` `d87d237e...`) |
| delta-0 output pins | `hi5622_scan.c` `f5ad9801...`, `hi5622_vap_start_g0.c` `40525020...`, `.h` `13ea88c4...`, `hi5622_band_start.c` `ad38e51a...`, `h2d_send.c` `3681df1a...`, `h2d_send_logic.c` `f4e36d50...`, `.h` `ee9b2098...` |
| delta-1 output pins | `hi5622_scan.c` `c74783a9...`, `hi5622_scan_logic.c` `696a194d...`, `.h` `945ffe1a...`, `hi5622_vap_set_mac.c` `ea58de92...`, `.h` `02562808...`, `Kbuild` `98bca533...` |
| build env | OpenWrt 6.18.60 kernel tree + gcc-14.4.0 musl-eabi cross + OpenWrt `strip-kmod.sh` (`NO_RENAME=1`, `CROSS` exported), KDIR `/home/shibbityshwab/openwrt-lab-upstream-target/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60` |

## T6 - the fire's dmesg contract (what the bench reads)

| # | line (substring) | meaning |
| ---: | --- | --- |
| 1 | `start_ap beacon_static=1 plan (11 steps):` ... `vap_add vap_set_mac desc_table ...` | the plan is the combined order |
| 2 | `vap_add post: index=0 band=0 ctx=... vap=0x01010f18 ... bandlist_count=1` | the create bound the VAP; count=1 (the ctx_create_band fix) |
| 3 | `frame post 'vap_set_mac': g0 id1 total 36 B in SR0 slot ...` | the wire write + coalesced announce |
| 4 | `vap_set_mac: posted g0 id1 key 0x0000 body <mac> (36 B, field B=0, ...)` | **THE BENCH LINE** - the missing vendor message is on the wire, right after the create |
| 5 | `vap_set_mac post: vap=... fw_mac=<mac> ctx494=... gate3e9=... smac band0 idx0=.../... band1=.../... (match ...)` | P1/P2/P3 inline (evidence only) |
| 6 | the unchanged wifi-beacon-variance lines (G15c, the single 0x0065, G12, G16, G17, band_start, AP-ENABLED) | the 2.4 extension is intact |
| 7 | `vap_start_g0 pre: ... count=1 entry0=0 ...` | the 2.4 band VAP list holds exactly the AP-start entry |
| 8 | `vap_set_mac: param=1 (post) ... posted=1` (sysfs `cfg80211_status`) | the step's outcome for the record |

## T7 - the honest unknowns

| # | unknown | what the fire discriminates |
| ---: | --- | --- |
| U1 | whether the PKTRAM region-2 read of the VAP record returns the identity (the driver read path is new in this lane; the VAP record is outside the firmware-RAM window that produced the sibling lanes' `0xFFFFFFFF` artifact) | the post-read line: `match` = the read path works and the write landed; `unreadable` = the region-2 window refused -> use P1 from the box probe; `mismatch` = the worker did not land |
| U2 | whether `u8[mctx+0x3E9]` is 2 on the bench boot (the SMAC chain-A branch) | P3 zero + A2 != 2 is the decoded conditional; then the next decode is the 0x3E9 writer, not another H2D key |
| U3 | whether the 0x0000 identity write is sufficient for RX delivery (the causal link is [I]) | the fire's PASS (`g1 id13 > 0`), plus the secondary BSSID/scan readback |
| U4 | the `vap_start_g0` position relative to the set_mac (we keep the vendor order create -> MAC; the 0x0065 stays where the 2.4 extension put it) | if the identity pre-read is clean but delivery is still 0, the next rung is `0x0069`/`0x0073` (vendor-cmds FIRE-RECIPE sec. 3) |
