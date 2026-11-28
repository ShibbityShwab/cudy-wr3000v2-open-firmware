# TABLES - the RX/ACK chain, the two address pairs, the set_mac branch, the record layout, the vendor pins, the 305-key census

Firmware 928,920 B sha256 `7fc87e20…c3ef311b`, **CA = file offset + 0x40000**.
Vendor host module 3,564,728 B sha256 `de78ec07…cfd9521`, ET_REL ARM, **Ghidra address = symbol +
0x10000**, symbol values section-relative. Grades as in [REPORT.md](REPORT.md); every [V] row is
asserted by [tools/kat_ack_path.py](tools/kat_ack_path.py) (89/89 PASS).

## T1 - the RX→ACK chain (the firmware has no ACK step)

| stage | CA | fact | grade |
| --- | ---: | --- | --- |
| ARM vector | `0x40064` | `sub lr,lr,#4; srsdb; blx 0xC2EFC` | [V\*] |
| dispatcher | `0xC2EFC` | `id = [0x4016010C]&0x3FF`; handler = `[0x17D398+0x98+4*id]` | [V\*] |
| band-0 wrapper | `0xB54C8` | `r3 = [0x180814]` (literal); `r0 = [r3+8]`; `b 0xB53A4` | [V] |
| **producer** | **`0xB53A4`** | `[band_obj+0x2A0]` → `[SMAC+0xE8]`; `lsls #0x1D`; `bmi` return; else `per-link+0xCC0++`, dequeue `0xB084C`, chain `0xB0C88`, host post `0x102760`, `[SMAC+0xE4]=4` (W1C) | [V] |
| ACK | - | issued by the **hard MAC** at PPDU end, gated by the same receive admission that writes the descriptor; no firmware code builds/transmits an ACK, and the producer calls no address encoder | [V decode / I hw] |

Consequence: no counter movement on the auth ⇒ the drop is upstream of the producer ⇒ an ACK
"step" cannot be missing from the host/firmware stack; the address match is the gate.

## T2 - the two chain address encoders (per-band SMAC block)

`helper = u32[vap+0x4AC]`; `idx = u8[helper+2]`; `band = u8[helper+1]`; `chip = u8[helper+0]`;
`ctx = CA 0xF4F48(chip,band)`; `base = u32[ctx+0x2A0]` = internal `0x40042000` (band0) /
`0x40062000` (band1); `slot = base + idx*0x80`.

| encoder | gates | stores | callers | grade |
| --- | --- | --- | --- | --- |
| CA `0xBD038` | helper != 0; `u8[helper+3] != 5`; idx <= 0xF; ctx != 0 | **pair A** `+0xEC = rev16(mac[0..1])`, `+0xF0 = rev16(mac[2..3])<<16 \| mac[4]<<8 \| mac[5]` | `0x44988`, `0x4516A` (create), `0x5E1C6`, `0x5E244` (join), `0x6483C` (`0x0073` state-4), `0x8416E` (set_mac) | [V] |
| CA `0xBC830` | `u8[helper+3] != 5`; idx <= 0xF; ctx != 0 (no NULL-helper test) | **pair B** the same words at `+0xF4`/`+0xF8` | `0x5E2CA` (user MAC set), `0x62F5A` (VAP MAC set + `0xBD114` → `vap+0x494`), `0x8417C`+`0x84192` (set_mac), `0x93A6E` (release) | [V] |

`02:00:68:69:35:01` → both pairs `0x00000200` / `0x68693501`. The release path clears pair B and
`u8[user+0x52E]` ("peer programmed") [V].

## T3 - the set_mac worker CA 0x840B4 (the branch our stack skips)

| CA | instruction | effect | grade |
| --- | --- | --- | --- |
| `0x840BA` | `ldr.w r6,[r0,#0x4ac]` | `helper = u32[vap+0x4AC]` | [V] |
| `0x840DE` | `ldrb.w r3,[r5,#0x3e9]` | the mode byte = VAP create `body[6]` (stored by CA `0x44C6C`) | [V] |
| `0x840E4` | `bne #0x8416A` | mode != 2 → **chain-address branch** | [V] |
| `0x84114`–`0x84138` | copy `u32[vap+0x190]` → `record[0..5]` | the MAC | [V] |
| `0x8413C` | `ldrh r3,[r5,#0x522]`; `strh r3,[sp,#6]` | `record[6..7] = u16[vap+0x522]` (the role source) | [V] |
| `0x84144` | `movs r3,#1`; `strb r3,[sp,#8]` | `record[8] = 1` (the bit3 source) | [V] |
| `0x8414A` | `cbnz r0` on `u32[vap+0x4B0]` | record requires the band bind (else fw error `0x25E`) | [V] |
| `0x8415C` | `strb r3,[sp,#9]` from `u8[[vap+0x4B0]+1]` | `record[9] = band` | [V] |
| `0x84164` | `bl #0xF4744` | write the DB record | [V] |
| `0x84168` | `b #0x84156` | **return — chain branch skipped** | [V] |
| `0x8416E` | `bl #0xBD038` | pair A | [V] |
| `0x84172` | `ldrb r3,[r5,#4]`; `cmp #2` | VAP type (2 = AP) | [V] |
| `0x8417C` | `bl #0xBC830` | **pair B for the AP** | [V] |
| `0x84186` | `ldrb.w r3,[r5,#0x52e]`; `cmp #0` | STA peer flag | [V] |
| `0x84192` | `bl #0xBC830` | pair B for a STA when unprogrammed | [V] |

Vendor userspace: `wal_hipriv_add_vap` (CA `0x147b7c`) zero-fills the 0x250-B WAL body and never
stores its byte +6 (stores: +0/+1 = `0x0064` cmd, +2/+3 = `0x0018` len, +4 = type, +5/+21/+22/+23
via `wal_hipriv_add_vap_fill_param` CA `0x147aa0`, +0xa, +0xb, +0x10) → the g0 key-0x0064 body
byte 6 (what the create worker stores to `u8[vap+0x3E9]`) is **0** → the stock always takes the
chain branch. Our D1 line sends `body[6] = 2` and pokes `u8[mctx+0x3E9]=2` at host phys
`0x407D1B41` → the record branch, pair B never written. (Evidence:
[evidence/vendor-wal-body.txt](evidence/vendor-wal-body.txt); KAT-asserted.)

## T4 - the admission-record apply CA 0xF4744 (the flags decoded)

Pool: internal CA `0x01067260` → **host phys `0x4023F260`**, 16 slots × 12 B.
Bucket heads: internal CA `0x01066A60` → host phys `0x4023EA60` (512 × u32; hash = (sum of the 6
MAC bytes) & 0x1FF). Slot bitmap: internal CA `0x1ADA40` → host phys `0x40865A40` (u16).
Role table: internal CA `0x01064260` → host phys `0x4023C260` (0x50 B × role).

| entry field | writer instruction | source | meaning |
| --- | --- | --- | --- |
| `+0` u32 | bucket link | hash chain | next |
| `+4` bit0 | `entry+4 \|= 1` at link | - | **VALID** |
| `+4` bits1..2 | `bfi r2,r0,#1,#2` | `record[9] = u8[band_obj+1]` | **band** |
| `+4` bit3 | `bfi r2,r0,#3,#1` | `record[8]` (set_mac: **1** always) | **record kind** 1 = VAP/self, 0 = peer/user |
| `+4` bits4..15 | `bfi r2,r5,#4,#0xc` | `u16[record+6] & 0xFFF` = `u16[vap+0x522]` | **role** index into the 0x50-B role table |
| `+6..11` | `strh`/`str` | `record[0..5]` (SMAC group-reverse) | MAC |
| role table | filled only when `record[8]==0` | `record[0xa..0x14]` | per-peer rates/security/flags |

Consequences: a set_mac row is `0x0009` (band 0, VALID+bit3) / `0x000B` (band 1) — never
`0x0001`; a `0x0001` row comes from the peer/user path CA `0x989F4` (`record[8]=0`); the role is
0 on the stock path (only writer CA `0x44DDA`, no non-zero path [V]); the table has no RX-chain
reader (only add `0xF4744` and lookup/remove `0xB2B1A`).

## T5 - the vendor host-module pins (2.5.24 module, sha256 `de78ec07…`)

| symbol | CA | size | this lane's use | grade |
| --- | ---: | ---: | --- | --- |
| `hmac_config_add_vap_sync_all` | `0x15c6b8` | `0x2a4` | AP VAP add: send key `0x0064` → `hmac_config_add_vap_mac_addr` → `hmac_vap_sync_add` | [V] |
| `hmac_config_add_vap_mac_addr` | `0x15bf84` | `0x160` | build the 8-B body (MAC[6]+2 pad) → `hmac_config_set_mac_addr` | [V] |
| `hmac_config_set_mac_addr` | `0x73668` | `0xac` | send key `0x0000` (8 B) | [V] |
| `hmac_config_send_event` | `0x57238` | `0x184` | the g0 id1 config carrier | [V] |
| `hmac_config_ack_policy` | `0x583c8` | `0xb4` | 3-bit TX ack policy in `dev+0xD2` + key `0x032C` | [V] |
| `wal_config_ack_policy` | `0x162914` | 4 | tail branch into `hmac_config_ack_policy` | [V] |
| `hmac_config_vap_info` | `0x5d930` | `0xfdc` | key `0x0072` (VAP info logging/rate sync) | [V] |
| `hmac_config_sta_vap_info_syn` | `0x637c0` | `0xa4` | key `0x0077` (role-table fill via `0x83E70`) | [V] |
| `hmac_config_set_mgmt_frame_filters` | `0x57c48` | `0xb4` | key `0x02EA` (host-delivery subtype filter; downstream of admission) | [V] |
| `hmac_ap_up_rx_mgmt` | `0x4e790` | `0x27e4` | vendor host-side auth/assoc handling (downstream of admission) | [V] |
| `hmac_rx_process_mgmt_event` | `0x49fe0` | `0x1e8` | RX mgmt event -> host processing | [V] |
| `mac_res_set_mac_bitmap` / `mac_res_get_mac_addr` | `0x30080` / `0x3013c` | `0x38`/`0x17c` | host-side MAC resource table (not the MAC RX address) | [V] |

Relocation-verified call edges: `add_vap_mac_addr → set_mac_addr → send_event`;
`add_vap_sync_all → send_event + add_vap_mac_addr`; `ack_policy → send_event`;
`wal_config_ack_policy → hmac_config_ack_policy` [V].

## T6 - the firmware's H2D config census (305 keys)

Dispatcher CA `0x43D58`: key = `u16[message+0x14]`; search table A CA `0x10C23C` (217 × 8 B),
then table B CA `0x103BF8` (88 × 8 B); worker = `u32[entry+4]` (Thumb bit). Full map:
[evidence/h2d-key-tables.txt](evidence/h2d-key-tables.txt).

| key | worker | lane relevance |
| ---: | ---: | --- |
| `0x0000` | `0x840B4` | **set_mac: the AP receive address / ACK gate** |
| `0x0064` | `0x449E4` | VAP create (stores `u8[vap+0x3E9]=body[6]`) |
| `0x0065` | `0x46394` | VAP start (staging; copies VAP MAC via `0xBD114`) |
| `0x0069` | `0x839B4` | VAP mode + RX-context CA `0xF4EF4` |
| `0x0073` | `0x84920` | FSM state; state 4 → per-VAP start (RX enable) |
| `0x0072` | `0x83C98` | VAP info (logging/rates) |
| `0x0077` | `0x83E70` | role-record fill (peer/user) |
| `0x00B2` | `0x83B7C` | add user |
| `0x0124` | `0x841B8` | channel |
| `0x0127` | `0x84DA4` | AP config |
| `0x0242` | `0x4C524` | band start |
| `0x02EA` | `0x49E54` (table B) | mgmt-frame delivery filter |
| `0x032C` | `0x81250` | **the only ack-named key: TX-side 3-bit ack policy (`module+0xDA`)** |
| `0x07E8` | `0x429B0` | chan_tx_cali |

No key in the 305 programs an RX auto-ACK enable or a MAC receive-address table other than the
`0x0000`/`0x0065`/`0x0073` paths above.

## T7 - host-phys map (as used by [PROBES.md](PROBES.md))

| object | rule | example |
| --- | --- | --- |
| firmware RAM (CA-based object) | `phys = 0x406B8000 + CA` | per-link CA `0x174BF0` → `0x4082CBF0`; VAP CA `0x01010F18` → `0x401E8F18` (PKTRAM) |
| PKTRAM (CA `0x0100xxxx`) | `phys = 0x401D8000 + (CA − 0x01000000)` | pool CA `0x01067260` → `0x4023F260` |
| Wi-Fi chip internal register | `phys = 0x403B8000 + (addr − 0x40000000)` | SMAC band0 `0x40042000` → `0x403FA000`; band1 `0x40062000` → `0x4041A000` |
| AP slot pair A / pair B | `base + 0x80*k + 0xEC/0xF0` and `+0xF4/0xF8` | band0 k=0: `0x403FA0EC/F0/F4/F8` |

The KAT fixes the CA→phys formulas and the encoder offsets; the live base is read back (P2) and
must be used if it differs.
