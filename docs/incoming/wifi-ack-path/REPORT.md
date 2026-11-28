# REPORT - the missing ACK: the hard MAC's receive address, the two chain pairs, and why the record flags are not the gate

**Lane:** `wifi-ack-path` (host-only, bounded), 2026-11-28 (repo-ledger clock).
**HOST-ONLY:** no router contact, no write, no build. Every **[V]** claim is re-derived by
[tools/kat_ack_path.py](tools/kat_ack_path.py) (**89/89 PASS**); the instruction dumps are
[evidence/decode.txt](evidence/decode.txt) and
[evidence/vendor-wal-body.txt](evidence/vendor-wal-body.txt); the firmware's H2D config census is
[evidence/h2d-key-tables.txt](evidence/h2d-key-tables.txt).

## 1. The question and the state it inherits

The box's 2.4 GHz software stack is now complete: the two-cycle bind, the firmware-written
record, the vendor's `0x0073` state-4 RX enable, the beacon on air, probes delivered, the client
visible. The one remaining failure is the client's **unicast AUTH**: the client sends it three
times ("authentication timed out"), the box's counters do not move, and there is no ACK [V\*].
The mission: decode the MAC's RX→ACK path, the vendor's AP-bring-up ACK/RX programming, and
the record flag `bit3`, and return the exact fix.

The single most important bench fact is the **counter**: `per-link+0xCC0` (the RX entry counter
in the producer CA `0xB53A4`) does not move across the auth, while the broadcast probe is
delivered [V\*]. That fixes the level of the drop: it is **upstream of the firmware RX
producer**, i.e. inside the hard MAC's receive admission. The ACK is decided at the same level
(a 802.11 ACK is due within SIFS, before any host software could act), so the ACK and the RX
descriptor share one gate: the per-address receive match. Everything below is the decode of
that gate and of the firmware code that is supposed to program it.

## 2. The RX→ACK chain: no firmware ACK step exists [V]

The chain the sibling lanes pinned and this lane re-verified:

| stage | CA | fact |
| --- | ---: | --- |
| ARM vector | `0x40064` | `sub lr,lr,#4; srsdb; blx 0xC2EFC` |
| dispatcher | `0xC2EFC` | `id = [0x4016010C] & 0x3FF`; handler = `[0x17D398+0x98+4*id]` |
| band-0 wrapper | `0xB54C8` | `r3 = [0x180814]` (literal `0x180814`); `r0 = [r3+8]` = band object; `b 0xB53A4` |
| **producer** | **`0xB53A4`** | `r3 = [band_object+0x2A0]` (SMAC base); `r3 = [r3+0xE8]` (event mask); `lsls r3,#0x1D`; `bmi` → **return if mask bit2 set**; else `ldrb/strb [per-link+0xCC0]` (counter++), dequeue CA `0xB084C`, frame chain CA `0xB0C88`, host post CA `0x102760`; on failure `[SMAC+0xE4] = 4` (W1C) |

The producer's entire body is counter → dequeue → forward → W1C. It calls no address encoder
(`0xBD038`, `0xBC830`, `0xF4744`, `0xBD114`, `0xF4F48`), builds no 802.11 ACK, and touches the
SMAC block only at `+0xE4` (its own event ack). There is therefore **no firmware ACK step to
"add"**: the ACK is the hard MAC's own response, issued only for a frame its receive admission
accepts. The event mask (`SMAC+0xE8`, 1 = masked) is a whole-band RX-complete gate; the bench
has already read it clear at bit2 (`0xC6000002`) [V\*], and it cannot explain a broadcast/unicast
asymmetry inside one boot anyway.

Corollary (the decisive argument): if the ACK were separately programmable from the host, the
frame would still produce a descriptor and the `+0xCC0` counter would move with no ACK. The
bench shows no counter movement, so the frame is rejected **before** any ACK-specific step could
matter: only the receive address match can restore the ACK (and the delivery, and the counter)
together.

## 3. The receive-address surface: two 6-byte pairs per chain slot [V]

Two encoders write the per-chain address entry in the per-band SMAC block. Both take
`r0 = helper = u32[vap+0x4AC]`, `r1 = the 6-byte MAC buffer`, then:

```
idx   = u8[helper+2]                 (0..0xF; >0xF -> error)
band  = u8[helper+1]
chip  = u8[helper+0]
gate  = u8[helper+3] != 5
ctx   = CA 0xF4F48(chip, band)       (band object: CA 0x174BF0 band0 / 0x175A18 band1)
base  = u32[ctx+0x2A0]               (SMAC device base: 0x40042000 / 0x40062000)
slot  = base + idx*0x80
```

| encoder | gate | stores | role |
| --- | --- | --- | --- |
| CA `0xBD038` | helper != 0 **and** the shared gates | **pair A**: `+0xEC = rev16(mac[0..1])`, `+0xF0 = rev16(mac[2..3])<<16 \| mac[4]<<8 \| mac[5]` | the slot's link/identity copy; written by the create path (CA `0x4516A` from `u32[mctx+0x190]`), the STA-join path, the `0x0073` state-4 start path, and set_mac |
| CA `0xBC830` | shared gates (**no NULL-helper test**) | **pair B**: the same two words at `+0xF4` / `+0xF8` | the "peer programmed" register: written only by explicit MAC-set paths and set_mac, and **cleared by the release path** CA `0x93A6E` (which also clears `u8[user+0x52E]`) |

For the bench AP MAC `02:00:68:69:35:01` both pairs are `0x00000200` / `0x68693501` [V].

The call census (rizin `axt`, re-derived here):

* `0xBD038` ← `0x44988`, `0x4516A` (create), `0x5E1C6`, `0x5E244` (join), `0x6483C` (`0x0073`
  state-4 start path), `0x8416E` (set_mac chain branch);
* `0xBC830` ← `0x5E2CA` (runtime user MAC set), `0x62F5A` (runtime VAP MAC set, which also copies
  the MAC to `vap+0x494` via CA `0xBD114`), `0x8417C` + `0x84192` (set_mac chain branch),
  `0x93A6E` (release).

So per attempt, the hard MAC's receive address for the AP VAP is written by **exactly one
bring-up path**: the set_mac chain branch. (The `0x0073` state-4 start writes pair A only; the
create writes pair A only; the two runtime paths are used for MAC changes after the VAP exists.)

## 4. The set_mac worker's branch: why our flow skips the address write [V]

`g0 id1 key 0x0000` (table A) → worker CA `0x840B4`. Its body, instruction by instruction:

```
0x840BA  r6 = u32[vap+0x4AC]                 ; helper
0x840C0  if body != 0: copy body[0..5] -> [u32[vap+0x190]]   ; the VAP MAC
0x840DE  r3 = u8[vap+0x3E9]                  ; the mode byte (= VAP create body[6])
0x840E2  cmp r3,#2
0x840E4  bne 0x8416A                         ; mode != 2 -> CHAIN-ADDRESS BRANCH
         ; ---- mode == 2: the firmware hash-DB record ----
0x840EC..0x84102  copy MAC -> [vap+0x190]
0x84104  zero-fill a 0x16-byte stack record
0x84114..0x84138  record[0..5] = u32[vap+0x190][0..5]      (the MAC)
0x8413C  record[6..7] = u16[vap+0x522]                     (the "role" source)
0x84144  record[8] = 1                                     (the bit3 source)
0x8414A  if u32[vap+0x4B0] == 0: log fw error 0x25E, return 0
0x8415C  record[9] = u8[u32[vap+0x4B0]+1]                  (the band)
0x84164  CA 0xF4744(record)                  ; the 12-byte admission record
0x84168  b 0x84156                           ; *** RETURN - the chain branch is skipped ***
         ; ---- mode != 2: the chain-address branch ----
0x8416A  r0 = r6 (helper), r1 = body
0x8416E  CA 0xBD038                          ; pair A
0x84172  if u8[vap+4] == 2 (AP):             ; the VAP type
0x8417C      CA 0xBC830                      ; *** pair B for the AP VAP ***
0x84180  if u8[vap+4] == 1 (STA) and u8[vap+0x52E] == 0:
0x84192      CA 0xBC830                      ; pair B for a STA
```

`u8[vap+0x3E9]` is written by the VAP create worker (CA `0x449E4`) from the create body's
byte 6: `u8[mctx+0x3E9] = body[6]` at CA `0x44C6C` [V] — the same populating path the
`wifi-vendor-order` lane pinned. The vendor's userspace AP bring-up sends the VAP add with
**`body[6] = 0`**, i.e. the stock always takes the chain branch [V: on the pinned 2.5.24
module the userspace VAP-add path `wal_hipriv_add_vap` (CA `0x147b7c`) zero-fills the 0x250-B WAL
body at `sp+0x2c` and never stores its byte +6 (the stores hit +0/+1 = `0x0064`, +2/+3 = `0x0018`,
+4 = type, +5/+21/+22/+23 via `wal_hipriv_add_vap_fill_param`, +0xa, +0xb, +0x10), so the
key-0x0064 body byte 6 — which the create worker stores into `u8[vap+0x3E9]` — is 0; the same body
is passed unchanged through `hmac_config_add_vap` → `hmac_config_add_vap_sync_all`
(relocation-verified); V\*: the stock H2D capture shows key `0x0000` at AP bring-up (n=2)]. 
Our D1 line sets `body[6] = 2` (and pokes `u8[mctx+0x3E9]` directly) to force the record
branch — and precisely by doing so it **can never** program the chain entry. That is the whole
asymmetry: the record row exists (verified), the address pair B does not (the bench's idx0 read
shows pair A `0x00000200` and pair B `0` [V\*]), and the hard MAC therefore has no RA match for
the client's unicast auth.

## 5. The vendor's AP bring-up: what it programs for ACK/RX [V]

The vendor host module's AP bring-up is a message sequence; the firmware does the MAC
programming. Decoded from the 2.5.24 module (symbols/relocations pinned by the KAT):

| step | vendor host function | message | what the firmware programs |
| --- | --- | --- | --- |
| VAP add | `hmac_config_add_vap_sync_all` @`0x15c6b8` → `hmac_config_send_event` | `g0 id1 key 0x0064` (+`.body[6] = 0`) | create: VAP object, `u8[vap+0x3E9] = body[6]` |
| VAP MAC | **`hmac_config_add_vap_mac_addr` @`0x15bf84`** → `hmac_config_set_mac_addr` @`0x73668` → `hmac_config_send_event` | **`g0 id1 key 0x0000`**, 8 B = MAC[6] + 2 pad, **immediately after the create** | **the set_mac worker CA `0x840B4`: mode 0 → pair A + pair B (the hard MAC receive address)** |
| VAP mode | `hmac_set_mode_event` | `g0 id1 key 0x0069` 4 B `{mode,band,bw}` | VAP mode + RX-context CA `0xF4EF4` (RX mode field) |
| VAP state | `hmac_config_vap_state_syn` | `g0 id1 key 0x0073` 1 B | FSM state; **state 4** → per-VAP start CA `0x971D8` (RX enable) |
| AP start | `wal_cfg80211_start_ap_write_msg` etc. | `0x0124` channel, `0x0005` SSID, `0x006D` auth (WAL), `0x0127` AP config, `0x0065` start | channel, beacon, template |
| steady | `hmac_chan_tx_cali_sync` | `0x07E8` | TX calibration |

Two consequences:

1. **The only ACK/RX-relevant programming in the vendor's AP bring-up is the set_mac chain
   branch** (the receive-address pair); everything else is channel/beacon/state. The vendor's
   host software never touches a MAC "ACK enable": the ACK is hardware.
2. **The vendor's host-side auth response** (`hmac_ap_up_rx_mgmt` @`0x4e790` →
   `hmac_rx_process_mgmt_event` → `hmac_mgmt_encap_auth_rsp` → mgmt TX) is **downstream** of the
   hard MAC's admission: the frame must be admitted and delivered before the host can answer.
   It cannot explain the missing ACK, and building it does not bypass the admission.

The ACK-policy message is not an RX gate. `hmac_config_ack_policy` @`0x583c8` sets a 3-bit
device field (`dev[0xD2]` bits0..2) and sends key **`0x032C`**; the firmware worker CA `0x81250`
writes the same three bits into `module+0xDA` and logs them — that is the TX-side ack policy
class (also used as the BA-window class by the aggregation lanes), not a received-frame ACK
enable. `wal_config_ack_policy` is a one-instruction tail into it and has no caller in the
module; the stock H2D capture does not include `0x032C` in the AP bring-up family.

The firmware's config surface is exhaustively enumerated: **305 H2D config keys** (table A
CA `0x10C23C`, 217 entries; table B CA `0x103BF8`, 88 entries; dispatcher CA `0x43D58` reads
the key at `message+0x14` and the worker at `entry+4`, Thumb bit set). The full key→worker map is
in [evidence/h2d-key-tables.txt](evidence/h2d-key-tables.txt). There is **no** key whose worker
programs an "auto-ACK enable" or a MAC RX filter beyond the address/entry paths above; the
only ack-named sender maps to `0x032C`.

## 6. The record flags decoded: bit3 is a record-kind marker, not the ACK gate [V]

The record apply CA `0xF4744` (called from the set_mac record branch at `0x84164` and from the
peer/user path at `0x989F4`) builds a 12-byte entry in the 16-slot PKTRAM admission pool
(internal CA `0x01067260`, host phys `0x4023F260`), links it into a 512-bucket hash table
(internal CA `0x01066A60`, host phys `0x4023EA60`), and allocates the slot with the 16-bit
bitmap at internal CA `0x1ADA40` (host phys `0x40865A40`). The entry:

| field | source | meaning |
| --- | --- | --- |
| `+0` u32 | bucket link | next entry in the hash chain |
| `+4` bit0 | set at link time | **VALID** |
| `+4` bits1..2 | `record[9] = u8[band_obj+1]` (`bfi ...,#1,#2`) | **band** (0/1/2) |
| `+4` bit3 | `record[8]` (`bfi ...,#3,#1`) | **record kind**: `1` = VAP/self-address entry (the role record is skipped); `0` = peer/user entry |
| `+4` bits4..15 | `u16[record+6] & 0xFFF` (`bfi ...,#4,#0xc`), i.e. **`u16[vap+0x522]`** | **role** (a 12-bit index) |
| `+6..11` | `record[0..5]` (SMAC group-reverse encoding) | the MAC |

and, **only when `record[8] == 0`**, it also fills a 0x50-byte role record at internal CA
`0x01064260` (host phys `0x4023C260`) from `record[0xa..0x14]` (rate/security/flags): the
per-address user attributes. The firmware's own peer/user writer is the `0x0073`-adjacent
`sta_vap_info_syn` worker CA `0x83E70` (key `0x0077`), which writes the same role table through
the user's role index (`u16[user+0x18]`), confirming the table's semantics.

Now the two datums that matter:

* The set_mac worker builds `record[8] = 1` and `record[6..7] = u16[vap+0x522]`. Therefore a
  **writer-produced row is `0x0009`** for band 0 (`VALID | bit3`, band 0, role 0) / `0x000B` for
  band 1 — never `0x0001`.
* `u16[vap+0x522]` (the role) is **0** on the stock/bench path (its only writer is the create
  continuation CA `0x44DDA` in a branch that cannot set a non-zero value; sibling
  `wifi-class-route` [V]); the role bits are therefore 0 either way.

So the "`bit3` is the ACK gate / write `row+4 = 0x0009`" hypothesis is **refuted**:

1. the firmware's writer already sets `bit3=1` — a host write of `0x0009` is a no-op on a
   writer row;
2. a `0x0001` row is a *peer/user-kind* record (from CA `0x989F4`, `record[8]=0`), not the
   AP's own address record; flipping its `bit3` would mislabel a different entry kind, not
   create the VAP address;
3. the table is a firmware hash DB: its only literal consumers in the whole image are the add
   CA `0xF4744` and the lookup/remove CA `0xB2B1A`; no RX-chain site (`0xB9780`–`0xBA4A4`,
   `0xBBC9C`, `0x102744`, the producer) reads it [V];
4. empirically, the boots whose record read `0x0009` (and one with both the record and both
   address pairs) still did not complete the auth [V\*].

The **role source is `u16[vap+0x522]`** — the VAP/peer role index that indexes the 0x50-byte
role record, i.e. a firmware bookkeeping field of the peer DB. It is not a hardware AP-role
field, and the hardware ACK cannot depend on it (the DB is not hardware-visible in any decoded
path).

## 7. The ranked causes

1. **[PRIMARY] The hard MAC's per-chain receive address (pair B, `+0xF4/+0xF8`) is not
   programmed.** Our create `body[6]=2` selects the set_mac record branch, which returns before
   the chain encoders; the vendor's `body[6]=0` selects the chain branch, which writes pair A
   and (AP type) pair B. The hard MAC matches the client's auth RA/BSSID against that address;
   no match → no ACK, no RX descriptor, no counter. Broadcast probes bypass the match, which is
   exactly the bench asymmetry. Fix A (vendor parity) or Fix B (host write of pair B).
2. **[SECONDARY] The chain branch ran, but at the wrong `(band, idx)`.** The encoders take the
   slot from the helper's bytes `u8[helper+1]`/`u8[helper+2]`; the bench has observed the chain
   write landing on band 1 and the 2.4 VAP-list entry at 4 (`ctx_create_band=1` and the entry-4
   datums) [V\*]. Then pair B exists at a slot the AP does not serve. Same fix class: locate the
   slot with P4/P5 and write/ensure the pair at the AP's own slot (or fix the create/band
   binding so the helper points at band0/idx0).
3. **[SECONDARY] The per-VAP SMAC record (`vap+0x494`) or the per-user table
   `0x00416480 + 0x118*idx` is not programmed.** CA `0xBD114` copies the VAP MAC into
   `vap+0x494` from the `0x0065` start / `0x0073` state-4 path and from the runtime VAP MAC
   set; the per-user device pointers are written by the user-start path CA `0xB524C`. Neither is
   proven missing; probe P5/P7 separates them. If pairs are correct and the auth still drops,
   this is the next surface (and the ordering fix: the set_mac must land **before** the start
   path's copy so the record holds the real MAC).
4. **[REFUTED] The record flag `bit3` / role.** See §6: the writer sets `bit3`, the role source
   is 0, the table is a firmware DB with no RX reader, and the bench rows with `0x0009` did not
   help. A host write of `0x0009` is a diagnostic only (P11).
5. **[REFUTED] An explicit MAC "auto-ACK enable" register or message.** See §2/§5: the ACK is
   the hard MAC's automatic response; the firmware's RX ISR has no ACK/TX step; the 305-key H2D
   census has no RX-ACK-enable key (only the TX-side `0x032C`); the vendor AP bring-up programs
   no such register. The band enable words (host `0x40108214`/`0x4010C220`) and the per-VAP
   state-4 RX enable are already in place [V\*], and the SMAC mode words `+0x50/+0x54` are
   hardware-masked (the accept-all host write read back `0xF3FF03FF`/`0x1FF` and did not help)
   [V\*].

## 8. The fix (exact)

### FIX A - vendor parity at the message level (preferred)

Change the VAP create body's **byte 6 from `0x02` to `0x00`** and post exactly **one**
`g0 id1 key 0x0000` set_mac after the create is consumed (8-byte body = the AP MAC + 2 pad
bytes; the same carrier/geometry as the proven key-0x0000 frame). Remove the mode poke
(`u8[mctx+0x3E9]=2` at host phys `0x407D1B41`), the second set_mac, and the role write; drop
the record expectation. Keep everything else in the current complete stack (the two-cycle bind,
`0x0069` mode, `0x0073` state 4 after `0x0065`, `0x07E8` chan_tx_cali, slot zero, PD4).
Result: the firmware's worker takes CA `0x8416A`, writes pair A with CA `0xBD038` and pair B
with CA `0xBC830` at slot `(helper[1], helper[2])`. Verify with P4 (both pairs
`0x00000200`/`0x68693501` at the AP's band/slot) before the auth.

### FIX B - host write of pair B (no module rebuild)

After the AP is up (the release path clears pair B) and before the stimulus:

```
# band0: base host phys 0x403FA000 ; band1: 0x4041A000 ; k = P4/P5 slot
bar0write4 0x403FA0F4+0x80*k  0x00000200      # pair B word 0
bar0write4 0x403FA0F8+0x80*k  0x68693501      # pair B word 1
bar0read4  0x403FA0F4+0x80*k  0x403FA0F8+0x80*k   # VERIFY readback
cat $D/boot $D/status                        # page golden:1 / mask 0
```

This mirrors byte-for-byte what the vendor's set_mac writes via CA `0xBC830` for an AP VAP.

### FIX C - firmware fallback (demoted)

At CA `0x84168` change the 2-byte Thumb `b #0x84156` (`f5 e7`) to `b #0x8416A` (`ff e7`): the
mode-2 record branch falls through into the chain branch, so one set_mac programs the record
**and** both pairs. This is exactly the built, verified `PD18-PAIRB` artifact. It was fired once
with the D1 line and the auth did not complete, but that boot lacks a confirmed client
transmission; the only confirmed-TX negative (PD5C gate fire) had pair B unproven. Re-test only
with FIX A/B as the primary and only on a fresh, beaconing boot.

### FIX D - the `bit3` record write (diagnostic only)

If (and only if) the row's `+4..5` reads `0x0001` **and** the row's `+6..11` is the AP MAC and
the bucket links to it, write `u16 0x4023F260 + 12*slot + 4 = 0x0009` (band0) / `0x000B`
(band1), verify readback, and re-test. Expect a no-op per §6; this is the falsifier for the
PKTRAM-as-hardware-filter reading, not the recommended fix.

## 9. Falsifiers / limits

* The hardware match step ("pair B is the RA comparator") is **[I, strong]**: the decode proves
  the encoders, the writer, and the branch that skips them; it cannot execute the silicon
  comparator. P4 settles it: if pair B is non-zero at the AP's slot and the auth is still not
  ACKed, the surface moves to cause 3 (P5/P7) and this report's primary fix is falsified.
* The bench already contains one boot with both pairs written and the auth not completing
  (`2026-11-29-pairb-final.txt`, PD18-PAIRB + D1). That boot does **not** record a confirmed
  client transmission; the session-long MT7921e flakiness is documented in the same ledger.
  The one confirmed-TX negative (PD5C gate fire) had the record/pair-A state, not pair B. The
  discriminating fire must confirm the client's TX (host dmesg "send auth try 1..3/3") **and**
  read P4/P5 in the same boot.
* The chain-base object ambiguity (`u32[band_obj+0x2A0]`) is resolved by the probe (P2), not
  here; the `0x40042000`/`0x40062000` values are [V\*].
* No vendor bytes are reproduced; only CAs, mnemonics and derived values.

## 10. Reproduce

```
cd <repo-root>
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-ack-path
$PY $L/tools/kat_ack_path.py --selftest        # 89 PASS / 0 FAIL
$PY $L/tools/kat_ack_path.py --decode          # verbose

# firmware anchors (rizin, Thumb, -m 0x40000 against the pinned FIRMWARE.bin)
rizin -q -b 32 -a arm -e asm.bits=16 -e io.va=true -m 0x40000 -c 's 0x840B4; pd 120' FIRMWARE.bin
rizin ... -c 's 0xF4744; pd 250' FIRMWARE.bin
rizin ... -c 's 0xBD038; pd 40' FIRMWARE.bin
rizin ... -c 's 0xBC830; pd 40' FIRMWARE.bin
rizin ... -c 's 0xB53A4; pd 36' FIRMWARE.bin
rizin ... -c 's 0x43D58; pd 42' FIRMWARE.bin

# vendor module anchors (objdump; symbols present)
T=build/linux-kbuild/toolchain/bin
$T/arm-none-linux-gnueabihf-objdump -d -j .text rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko \
  --disassemble=hmac_config_ack_policy
$T/arm-none-linux-gnueabihf-objdump -d -j .text ... --disassemble=hmac_config_add_vap_mac_addr
```
