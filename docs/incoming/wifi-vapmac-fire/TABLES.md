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
| **installed module (turn 3)** | **407,112 B sha256 `e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124`** (`/home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko`, local, never committed) |
| superseded | turn 2: 402,872 B `6d39436f...`; turn 1 (the CLASS C fix build): 393,344 B `7dbb7e29...` - wire-identical with the newer lane knobs at 0 |
| unstripped `.ko` | 1,564,920 B sha256 `6954e70363a85d277717e09caf5eb85bb7a46badf291013367558ac3383e90be` |
| `.text` | 172,884 B sha256 `b1b3ad9f1f2a9b11a2f31a708b7c0d3bb81995aaf9ba65ae740c45e4fd4ed0f6` |
| params | **75** = the beaconfix3 68 + `ctx_create_band` (the sibling's C2 band fix) + `vap_set_mac` + `set_mode_event` + `vap_state_syn` + `vap_start_fsm_mode` + `chan_tx_cali` + `plan_chan_first`; no historic parameter changed (KAT K4) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors (`tools/build-vapmacfire.sh`); a clean-tree rebuild reproduces the exact artifact |
| device-free gates | this lane 177/177; the sibling 2.4 extension + ctx_create_band regression 76/76 |
| KAT | 50/50 (`tools/kat-vapmacfire.sh`) |
| patches | `0000-beaconvar-series-snapshot.patch` (434 lines, sha256 `f1fbf86f1afa1bc5a25830cdf9aac6d585edd7d3ee2f95b74259f9b85d3ba613`) = the committed wifi-beacon-variance series (22 hunks / 7 files); `0001-vapmacfire.patch` (2441 lines, sha256 `983434ede550ba937b5b2821128920a016489b2bd0a1450d1248ef06504e6f57`) = this lane's steps (12 files) |
| delta-0 provenance | firepack base + `0000-...patch` in this build env reproduces the sibling's own artifact **byte-exactly**: 387,980 B sha256 `1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59` |
| base tree | `/home/shibbityshwab/firepack/_basetrees/beaconfix3-build` (pinned: `hi5622_scan.c` `6500e7b5...`, `hi5622_vap_start_g0.c` `a4165e7a...`, `.h` `ecb22567...`, `hi5622_band_start.c` `71019718...`, `h2d_send.c` `adb2bf18...`, `h2d_send_logic.c` `2226688e...`, `.h` `d87d237e...`) |
| delta-0 output pins | `hi5622_scan.c` `f5ad9801...`, `hi5622_vap_start_g0.c` `40525020...`, `.h` `13ea88c4...`, `hi5622_band_start.c` `ad38e51a...`, `h2d_send.c` `3681df1a...`, `h2d_send_logic.c` `f4e36d50...`, `.h` `ee9b2098...` |
| delta-1 output pins | `hi5622_scan.c` `92a56be7...`, `hi5622_scan_logic.c` `74a74f0f...`, `.h` `df084eff...`, `hi5622_vap_set_mac.c` `ea58de92...`, `.h` `02562808...`, `hi5622_vap_fsm.c` `382d6a5b...`, `.h` `497f060f...`, `hi5622_chan_txcali.c` `4854f58a...`, `.h` `21c84af5...`, `hi5622_vap_start_g0.c` `81ce2f1b...`, `.h` `02cb5029...`, `Kbuild` `a28e88d7...` |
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

---

## T8 - the Rung 2/3 extension: what the fix fire's CLASS C boot motivated

The turn-1 fix fire (module `7dbb7e29...`) passed **every** RX marker [V\*]:
`count=1 entry0=0`, the `vap_set_mac` line, G15c/G16/G17, the band-0 MAC arm
`0x40108214 = 0xF` - and the 2.4 AP still did not beacon (host scan = 0).
That is **CLASS C** in the wifi-beacon-variance classifier: the per-link
beacon state exists, the MAC is armed, everything host-side is complete, no
emission. This lane's next decode therefore targeted the vendor's two
remaining per-VAP messages - `0x0069 set_mode_event` (stock n=7) and `0x0073
vap_state_syn` (stock n=4) - which our plan never posted, and found the
key-0x0065 FSM-mode clobber on the way.

## T9 - the key-0x0069 set_mode_event frame (32 B)

Same carrier: `HCC header 12 | preamble 8 | key 0x0069 | len 4 | body 4 | tail ff ff ff ff`,
total = 28 + 4 = 32.

The 12-byte header is the T1 header with: `hdr[3]` = the VAP/module
selector, `hdr[4..5]` = total `0x0020`, `hdr[6..7]` = id 1, `hdr[10..11]` =
`0x5a5a`; then the inherited 8-byte preamble `00 00 00 00 01 00 00 00`.
The distinctive bytes:

| off | size | value | note |
| ---: | ---: | --- | --- |
| 20 | 2 | `0x0069` | key |
| 22 | 2 | `0x0004` | body length |
| 24 | 1 | mode | **body[0]**: wireless mode 5/6/10 (HT/VHT/HE), the same enum as the ap_cfg body[0x8E] |
| 25 | 1 | band | **body[1]**: the band (0 = 2.4 GHz) |
| 26 | 1 | `0x00` | **body[2]**: the vap+0x12 cfg field (0 = AP) |
| 27 | 1 | `0x00` | body[3]: never read by the worker (vendor leaves it 0) |
| 28..31 | 4 | `ff ff ff ff` | inherited tail |

## T10 - the key-0x0073 vap_state_syn frame (29 B)

`HCC header 12 | preamble 8 | key 0x0073 | len 1 | body 1 | tail ff ff ff ff`,
total = 28 + 1 = 29 (the same shape as the fired 0x01F7 dfs_mode frame).

| off | size | value | note |
| ---: | ---: | --- | --- |
| 4 | 2 | `0x001d` | total = 29 |
| 20 | 2 | `0x0073` | key |
| 22 | 2 | `0x0001` | body length |
| 24 | 1 | state | **body[0]**: the new VAP FSM state (1..7; 1 = the AP-up branch) |
| 25..28 | 4 | `ff ff ff ff` | inherited tail |

## T11 - the firmware worker decode behind the two frames [V]

Re-read from the pinned FIRMWARE.bin (CA = file offset + 0x40000) for this
lane; the vendor emitters are from the local 2.5.24 module (addresses only).

| key | worker | body mapping (instruction-level) | effect |
| ---: | ---: | --- | --- |
| 0x0069 | CA 0x839B4 | `body[0]` -> `mctx+0x0F` **and** the VAP FSM argument (CA 0xD4048); `body[1]` -> `mctx+0x11` and `bandobj+0x19B1`; `body[2]` -> `mctx+0x12` and `mctx+0x1D`; `body[3]` unread | mode 6/10 + band 0 set a flag at `mctx+0x18D` bit2; mode > 4 runs the large VAP-start path (0x7D718, 0x5FA6C, 0xA4DB0, 0xF5C54 and the RF programme CA 0x40684); mode 10 also calls 0xFDCE4 |
| 0x0073 | CA 0x84920 | `body[0]` -> `mctx+0x0E` | create type 2 (AP): state 1 = the dedicated AP-up path (0x84A04: optional 0x61E14 + per-chip message CA 0xB1E60 arg 1 + log 0xB28); every other state only sends the per-chip message with the state; the type-1 (STA) branches state 4 -> band start CA 0x971D8, state 7 -> 0x97008, state 1 -> 0x4F214/0x4E4DC are **not reachable from an AP context** |
| 0x0065 | CA 0x46394 | `body[1]` -> **the VAP FSM argument CA 0xD4048**; `body[2]` -> `mctx+0x11`; `body[3]` -> `mctx+0x12`; `body[4..7]` -> `mctx+0x444` | the AP branch (type 2) then calls CA 0xBD114 (the MAC -> `mctx+0x494` copy) and sets `mctx+0x0E` = 1 |
| the FSM | CA 0xD4048 | stores the argument at `mctx+0x0F` | mode <= 4 vs > 4 take different `mctx+0x18C` bit paths; mode 6 / 8..10 special-case `mctx+0x195` |

**THE CLOBBER FINDING.** The vendor emitters read the same host field: the
key-0x0065 emitter (vendor CA 0x15AF88) writes `vap+0x0F` into its `body[1]`,
and the key-0x0069 emitter (vendor CA 0x15B040) writes `vap+0x0F` into its
`body[0]`; both firmware workers pass it to the same FSM CA 0xD4048, which
stores it at `mctx+0x0F`. Our key-0x0065 has always sent `body[1] = 1`, so a
`set_mode_event` mode posted **before** the VAP start is overwritten by the
VAP start itself. That is why the turn-2 artifact adds
`vap_start_fsm_mode` (default 0 = the historic byte 1, byte-identical): with
1/5/6/10 the 0x0065 carries the wireless mode, which is what the stock does.

## T12 - the Rung 2/3 parameters (fail-closed, one meaning per load)

| param | values | effect | refusal |
| --- | --- | --- | --- |
| `vap_state_syn` | 0 = off (default); 1..7 = post | the 29-B 0x0073 frame with that FSM state, right after the mode step | >7, or a non-zero value without `beacon_static=1`, refused before any frame |
| `set_mode_event` | 0 = off (default); 1 = derive; 5/6/10 = explicit | the 32-B 0x0069 frame with the mode derived from the beacon tail IEs (255->10, 191->6, 45->5) or the explicit value | other values, or a non-zero value without `beacon_static=1`, refused before any frame; 1 with no HT/VHT/HE element refuses -ENOENT (never guess) |
| `vap_start_fsm_mode` | 0 = off (default, historic body[1] = 1); 1 = derive; 5/6/10 = explicit | the key-0x0065 `body[1]` FSM argument becomes the wireless mode (so the VAP start does not clobber a posted mode) | other values, or a non-zero value without `vap_start_g0=1`, refused before any frame |

The plan with all of them on is 13 steps: `vap_add vap_set_mac vap_set_mode
vap_state_syn desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval
vap_start_g0 band_start ap_vap_start`; with the mode/state knobs off the plan
stays the turn-1 11 steps, and with `vap_set_mac` off too it is the sibling
10-step order.

## T13 - the new dmesg lines (the bench's rung verification)

| line (substring) | meaning |
| --- | --- |
| `frame post 'vap_state_syn': g0 id1 total 29 B ...` | the wire write for key 0x0073 |
| `vap_state_syn: posted g0 id1 key 0x0073 body {1} (29 B, field B=0) ... (state 1 = the AP-up branch ...)` | **the Rung 2/3 bench line** |
| `vap_state_syn post: mctx[0x0e]=... mctx[0x0f]=... (state landed at mctx+0x0E ...)` | the read-only effect check |
| `vap_set_mode: posted g0 id1 key 0x0069 body {...} (32 B, field B=0) ...` | the 0x0069 bench line (when that rung is used) |
| `vap_set_mode post: mctx[0x0e]=... mctx[0x0f]=... mctx[0x11]=... mctx[0x12]=... (mode landed ...)` | the mode write check |
| `vap_start_g0 body[1] FSM argument = the wireless mode N ...` | the clobber correction is active |
| `vap_fsm: set_mode=... state_syn=1 (post) ... posted=1` (sysfs) | the knob/outcome status |

## T14 - the key-0x07E8 chan_tx_cali_sync frame (29 B)

Same carrier: `HCC header 12 | preamble 8 | key 0x07E8 | len 1 | body 1 |
tail ff ff ff ff`, total = 28 + 1 = 29 (the 0x01F7/0x0073 shape). The stock
sends it PER CHANNEL (n=17 in the 104 s capture, from `hmac_chan_start_bss` /
channel switch / DFS) - our plan never posted it.

| off | size | value | note |
| ---: | ---: | --- | --- |
| 4 | 2 | `0x001d` | total = 29 |
| 6 | 2 | `0x0001` | config-event id |
| 10 | 2 | `0x5a5a` | tag |
| 20 | 2 | `0x07e8` | key |
| 22 | 2 | `0x0001` | body length |
| 24 | 1 | band | **body[0]**: the band (0 = 2.4 GHz) - worker CA 0x429B0 stores it at `bandobj+0x1D` |
| 25..28 | 4 | `ff ff ff ff` | inherited tail |

Worker CA 0x429B0 [V]: resolves the band object via CA `0xBCDC4(ctx[0])`
(a NULL return only logs and returns 100 - no fault), then
`body[0] -> bandobj+0x1D` (the TX-calibration band selector).

## T15 - the turn-3 plan order and the two new knobs

* **`chan_tx_cali`**: 0 (default) = no 0x07E8 frame; 1 = one 29-B frame with
  body = the AP band, posted immediately after the key-0x0124 channel step
  (post + activation wait + gates), before the AP config/VAP start; >1 refused
  before any frame; requires `beacon_static=1`.
* **`plan_chan_first`**: 0 (default) = the long-standing order (`ap_chan` after
  `desc_table`/`dfs_mode`); 1 = hoist the channel step (with its
  `chan_tx_cali` companion) to directly after the VAP create/identity steps -
  the stock's start_ap posts `0x0124` FIRST; >1 refused before any frame;
  requires `beacon_static=1`.
* The execution follows the plan: the channel step is extracted into one
  helper and called early (hoisted) or at the default position, never twice.
  With `plan_chan_first=1` the plan line reads `vap_add vap_set_mac [mode]
  [state] ap_chan chan_tx_cali desc_table dfs_mode ap_ssid ap_cfg
  bcn_interval vap_start_g0 band_start ap_vap_start`.
* The turn-3 dmesg additions: `frame post 'chan_tx_cali': g0 id1 total 29 B
  ...`, `chan_tx_cali: posted g0 id1 key 0x07E8 body {band} ...`,
  `chan_tx_cali post: bandobject=0x... bandobj[0x1D]=N (...)`, the sysfs
  `chan_tx_cali: param=... posted=...`, and the plan line above.

## T16 - the key-0x0000 landing: the firmware worker and the identity source

Re-derived from the pinned firmware for turn 4 (addresses/offsets only):

| site | code | effect |
| ---: | --- | --- |
| CA 0x840B4 (`0x840C2-0x840DC`) | `ldr r3,[ctx+0x190]`; six `ldrb body[i]` / `strb r3[i]` | the VAP record MAC = body[0..5] |
| CA 0x840DE-0x84168 | `ldrb [ctx+0x3E9]; cmp #2` | ==2 -> build the 22-B per-chip msg to CA 0xF4744; else the chain-A branch |
| CA 0x8416A-0x8416E | `r0=[ctx+0x4AC]; r1=body; bl 0xBD038` | chain-A write (both types) |
| CA 0x84172-0x8417C | `ldrb [ctx+4]; cmp #2; bl 0xBC830` | the second chain slot for a type-2 VAP |
| CA 0xBD038 | `[chain+idx*0x80+0xEC] = rev16(u16 body[0..1])`; `[+0xF0] = rev16(u16 body[2..3])<<16 | body[4]<<8 | body[5]` | the per-chain MAC encode (idx from helper[2], guard helper[3] != 5) |
| CA 0xBC830 | same pattern at `+0xF4`/`+0xF8` | the second chain slot |
| CA 0x449E4 create worker, CA 0x44BCA | `[ctx+0x190][i] = bandobj[0x1E+i]` (i=0..5); at CA 0x44BF0 `byte5 += u8[ctx]` (the module index) | **the factory MAC's origin: the band object's +0x1E..0x23 field** - the VAP identity source of truth; the 0x0000 worker does not update it |
| CA 0x57090/0x5717C (vendor host) | group 0, id 1, `hdr[3] = vap[0]`, `hdr[2] = vap[1]`, dst = `vap[2]`, then token(8) | key(2) | len(2) | body | the vendor's own config-event header builder - identical to ours |

Expected chain-A words for a posted MAC `o0 o1 o2 o3 o4 o5`:
`+0xEC = rev16(o0 | o1<<8)`, `+0xF0 = rev16(o2 | o3<<8)<<16 | o4<<8 | o5`.
For `02:00:68:69:35:01`: `+0xEC = 0x00000200`, `+0xF0 = 0x68693501`.

## T17 - the crash record (vector mask + 17-word frame)

| object | CA | host phys (region 0 alias) | width | content |
| --- | ---: | --- | ---: | --- |
| vector mask | 0x400008 | 0x40040008 | u16/u32 | `1<<vector`: 1 data abort, 2 prefetch, 3 svc, 4 undef; observed `0x04000010` = **undef (bit 4) + marker (bit 26)** |
| context frame | 0x40000C..0x40004C | 0x4004000C..0x4004004C | 17 words | r0..r12, sp, lr, **lr_exc** (word 15, CA 0x400048), spsr (word 16) |

The fault PC is `lr_exc - 8` for an undef (the thunk subtracts 8). The box
probe's P8 prints the mask and all 17 words. The firmware's crash path is also
the only path that flushes the caches over CA 0x01000000..0x01060000 before
publishing to the host - relevant to the PKTRAM readback question (T16).
