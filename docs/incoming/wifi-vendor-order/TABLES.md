# TABLES - the stock order, our order, the per-link map, the writer census, the vendor pins, the fire matrix

Firmware: 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`,
**CA = file offset + 0x40000**, FW-RAM host phys = CA + `0x406B8000`,
PKTRAM host phys = CA - `0x01000000` + `0x401D8000`. Vendor host module: 3,581,748 B
sha256 `22fa789a3d431f49f9c52c76c402e5740d1d14118b5e47a347f2cc247532c7d2`
(section-relative symbol offsets; the local objdump text is
`/home/shibbityshwab/vendorcmds/out/wifi.dr.dis`). All values re-derived by
[tools/kat_vendor_order.py](tools/kat_vendor_order.py) **54/54 PASS**; grades as in
[REPORT.md](REPORT.md).

## T1 - the stock AP bring-up order (userspace -> host messages -> firmware workers)

| phase | item | pin | firmware consumer |
| --- | --- | --- | --- |
| userspace | rc.d: `S09 hsan_prepare`, `S15 hsan_start`, `S16 hsan_appm`, `S18 hyfibrd`, `S18 softapd`, **`S19 wpad`**, `S20 network` | `/etc/rc.d/*` | - |
| userspace | one hostapd `-s -g /var/run/hostapd/global` (procd) | `/etc/init.d/wpad` | - |
| userspace | AP VAPs `vap0`,`vap3` (2.4) and `vap8`,`vap11` (5G) | `/etc/config/wireless` | - |
| VAP add | hipriv `vap add` -> WAL cfg **cmd `0x0064`, len 24**; body[0]=2 (AP), **body[6]=0** | `wal_hipriv_add_vap` CA `0x147554`: cmd `0x1479b4`, len `0x1479c0`, send `0x1479f8`, body[0] `0x147988`, body[6] `0x147998` | create CA `0x449E4` (writes `u8[mctx+0x3E9] = body[6]` at `0x44C6C`) |
| VAP add | create `g0 id1 key 0x0064` (dyn mac_vap body) | `hmac_config_add_vap_sync_all` CA `0x15be44`, send `0x15becc` | create CA `0x449E4` |
| VAP add | **set_mac `g0 id1 key 0x0000`, 8 B** - immediately after the create | `hmac_config_add_vap_mac_addr` CA `0x15b710` (call `0x15bf30`) -> `hmac_config_set_mac_addr` CA `0x735ac` (key 0 `0x735e0`, send `0x735e4`); body `get_random_bytes(6)`/configured (`0x15b788`/`0x15b7f4`) | set_mac CA `0x840B4` |
| VAP add | (no H2D) `hmac_vap_sync_add` | `0x15bf38` | - |
| VAP mode | `g0 id1 key 0x0069` set_mode (4 B) | `hmac_set_mode_event` | CA `0x839B4` |
| VAP state | `g0 id1 key 0x0073` vap_state_syn (1 B) | `hmac_config_vap_state_syn` | CA `0x84920` |
| AP start | WAL `0x0124` channel | `wal_cfg80211_start_ap` CA `0x10342c` (first) | CA `0x841B8` |
| AP start | WAL `0x0005` SSID | `wal_send_set_ssid_event` | CA `0x82878` |
| AP start | WAL `0x006D` auth | `wal_cfg80211_set_auth_mode` | WAL only |
| AP start | WAL `0x0127` AP config (interval/template) | `wal_cfg80211_start_ap_write_msg` | CA `0x84DA4` |
| AP start | WAL `0x0065` **VAP start, once** | `wal_start_vap` CA `0x114e10` | CA `0x46394` (per-link beacon state + template) |
| steady | `g0 id1 key 0x07E8` chan_tx_cali (per channel) | `hmac_chan_tx_cali_sync` | CA `0x429B0` |
| steady | `0x0078/0x0079`, `0x02BD/0x02C2`, `0x07E7`, `0x000B/0x003C/0x006F`, `0x00F7` | per family | - |

## T2 - ours vs the vendor (only the deltas that matter to the per-link/beacon)

| item | ours | vendor | effect |
| --- | --- | --- | --- |
| create | C2 `ctx_create_band=1` (g0 key `0x0064`, 48 B, type 1) + plan `vap_add` (20 B, type 2) | userspace WAL `0x0064` (24 B) + g0 key `0x0064` (dyn) | the C2 pre-populated the 2.4 VAP list until `ctx_create_band=1` bound it to band1 |
| set_mac | `vap_set_mac=1` in the plan | **immediately after the create**, once per VAP | ordering; not the byte |
| record branch | **D1 `vap_add_body6=2` + mode poke + second set_mac** | **mode byte 0; chain-A branch only** | **bench-only; makes the worker read `u8[per-link+1]`** |
| per-link byte | **H14 host write `u8[0x4082CBF1]=1`** / H2 temp 1+restore | **never written** | **the beacon suppressor (per-VAP index 1 vs 0)** |
| interval | extra `g0 0x0006` bcn_interval | via `0x0127` (VAP+`0x10`) | ours needed it |
| band start | extra `0x0242` band_start | absent | ours needed the MAC arm |
| DFS | extra `0x01F7` dfs_mode | absent | ours needed it |
| `0x0065` | historically twice | once | the double post tears the first build down |
| `0x0069`/`0x0073`/`0x07E8` | added late (`set_mode_event`, `vap_state_syn`, `chan_tx_cali`) | per VAP/FSM/channel | parity now |

## T3 - the per-link map (the byte that decides both)

| field | value | evidence |
| --- | --- | --- |
| per-link object (band0 / band1) | CA `0x174BF0` / `0x175A18` = bank base + `0x10` | `0xB1EE4` (bank base `0xB1F4C`, stride `0xE28`, `+0x10` `0xB1F26`); host phys `0x4082CBF0` / `0x4082DA18` |
| bank record base / size | CA `0x174BE0`, 0x1C68 B (2 x 0xE28 + 0x18) | `0xD1B68` (`movw #0x1c68`, zero-fill call) |
| live gates | `u8[bank+9]==1`, `u8[bank+0xE28*idx+0x1D2]==1` | `0xB1F0C`, `0xB1F2E` |
| boot publish | `band+0x1A00 = per-link`, `band+0xD70 = min(u8[+1],2)` | `0x48A68/0x48A6C`, `0x48A70-0x48A7E` |
| create bind | `mctx+0x4B0 = u32[band+0x1A00]` | `0x44B76/0x44B7A` -> `0x44BBC` |
| beacon consumer | `0x00416480 + 0x118*u8[+1]`, stamp `+0x116`; `>1` skips the stamp | `0xA3B8C`-`0xA3BA8` |
| record consumer | `record[9] = u8[+1]` -> row `+4` bits 1-2 | `0x8415C`/`0x84160` -> `0xF4744` |
| data path | `0xFC0*u8[+0] + 0x7E0*u8[+1]` off CA `0x173800` | `0x74600`-`0x74612` |
| teardown | clears `0x00416480 + 0x118*u8[+1] + 4*mctx[0]` | `0x5E958` |
| fresh-boot value (2.4) | **0** (boot zero-fill; no writer) | T4 + the live BEACONING body6=0 boots [V\*] |

## T4 - the firmware writer census of `u8[per-link+0/+1]`

| census | instrument | sites | byte stores to `+0/+1` |
| --- | --- | ---: | ---: |
| per-link through `mctx+0x4B0` | exact `ldr.w rX,[rY,#0x4b0]` encodings, then straight-line (stop at control flow / register clobber) | 278 | **0** |
| per-link through the bank getter | `bl 0xB1EE4` call sites (sibling `bootgate.py callers`), then straight-line on `r0` | 41 | **0** |
| literal-seeded entries into the bank/per-link CAs | sibling `bootgate.py writers 0x174BF0` | 2 literal homes | only the release path `0xD477A` (`+0x1C2`), `0xD47A0` (`+0x6D0`) |
| the published pointer band+`0x1A00` | whole-image store census (record-apply lane) | 1 writer | the boot publish `0x48A6C` (stores the pointer, not the bytes) |

Consequence: the only `u8[+0]/u8[+1]` writes in this campaign are the bench's
host BAR0 writes (`0x4082CBF0` word: byte 1 = 1); the vendor host module has no
reference to the per-link CA at all.

## T5 - the vendor host module pins (the record branch the stock never enters)

| fact | pin | decode |
| --- | --- | --- |
| create -> set_mac -> sync_add in one function | `0x15becc`, `0x15bf30`, `0x15bf38` | `hmac_config_send_event(key 0x64)` / `hmac_config_add_vap_mac_addr` / `hmac_vap_sync_add` |
| set_mac body length | `0x15b82c` `mov r1,#8` -> `0x15b834` call | 8 B = MAC[6] + 2 pad, key `0x0000` |
| set_mac MAC source | `0x15b788` `get_random_bytes(6)`; `0x15b7f4` configured-MAC override | not the per-link byte |
| key `0x0000` emitter | `0x735e0` `mov r1,#0`; `0x735e4` send | `hmac_config_send_event(ctx, 0, 8, body)` |
| cfg80211 add_virtual_intf | CA `0x103878`, `0x1038a0 mvn r0,#10` | stub, `-EOPNOTSUPP`: VAPs are not created via cfg80211 |
| hipriv VAP add | CA `0x147554`: cmd `0x1479b4` (`#100`), len `0x1479c0` (`#24`), send `0x1479f8` | WAL cfg `0x0064`, 24-B body |
| hipriv body[0] = 2 (AP) | `0x14774c` `[sp+0xc]=2` -> `0x147988` `strb [sp,#0x30]` | body[0] = 2 |
| **hipriv body[6] = 0 (the firmware mode byte)** | `0x147748` `[sp+0x10]=0` -> `0x147998` `strb [sp,#0x36]` | **mode byte 0** |
| hipriv failure cleanup | `0x147ae8` `ip=0x66`, `0x147aec` `strh`, `0x147af8` send | WAL cmd `0x0066` = VAP delete |

The stock sends no `0x0242`/`0x01F7`/`0x0006`, no double `0x0065`, no
`set_mac_twice`, and no role write.

## T6 - the fire decision matrix (one line per fresh boot)

| run | configuration | PASS datum | verdict -> next |
| ---: | --- | --- | --- |
| V0 control | the F1-closed R1 line (combined module, `vap_add_body6=0`, no role write), PD4 | beacon on air, `gate3e9=0`, chain-A `+0xEC/+0xF0` set, **no record row**, auth **not** delivered | reproduces "no record -> no unicast admission" (case C); the setup is the vendor state minus the record |
| **V1 (decisive)** | the doublemac/H2 module `role_temp_write=0 set_mac_twice=1` + `vap_add_body6=0 vap_wait_valid=1`, PD4, **no host role write**, `mgmt_tx=1 mgmt_filter=1` + fixed `rx_parse=2` (or `mgmt_rx=1 rx_parse=0`) | row `+4..5 = 0x0009` + MAC `00 02 01 35 69 68`; `u8[0x4082CBF1]=0`; chain-A set; beacon on air; auth subtype `0x0b` delivered; hostapd `authenticated` | **the circularity is dead** -> R2 association / the next rung |
| V1- | beacon on air + record, auth still absent | the frame arrives? read P24 + `g1 id13` subtype | if frames arrive but the parser refuses: the parse channel check; if no frames: the RX route/split-8 line (PD9/PD8B finding) |
| V2 | V1 with `rx_parse=0 mgmt_rx=1` (the legacy delivery, R1-proven) | same as V1 | separates parser from RX route |
| NEVER | H14 role write / PD14 `movs r3,#1` / PD16 / the **armed** PD17 role-1 cell | - | these are the beacon suppressors; do not re-run them |
| CANDIDATE (unfired) | **PD17-ROLERESTORE** (`4fa45dab...`, 106/106) - the ARM-GATED role restore that follows the record apply (unarmed = PD4-identical) | fire only after the KAT + the arm-cell protocol; the *unarmed* boot is the safety witness | see `../wifi-fw-record-apply/README.md` + `../wifi-fw-record-apply/FIRE-RECIPE.md` |

## T7 - artifact pins

| item | pin |
| --- | --- |
| pinned vendor firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| **fire firmware (vendor parity)** | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` 928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (= `FIRMWARE.PD13R.bin`) |
| vendor host module | `/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko` 3,581,748 B sha256 `22fa789a3d431f49f9c52c76c402e5740d1d14118b5e47a347f2cc247532c7d2` |
| local objdump text (host-local) | `/home/shibbityshwab/vendorcmds/out/wifi.dr.dis` 17,261,510 B sha256 `2a54de231f03fc2981a5427a9f689a345b8c9b58004668c87e67397cab0cb1c9` |
| fire module (role 0, no role write) | `/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko` 427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`, 81 params (`role_temp_write=0`) |
| alternative fire module (no role window) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` 423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`, 80 params |
| KAT | [tools/kat_vendor_order.py](tools/kat_vendor_order.py) 54/54 |
