# REPORT — the 2.4 GHz unicast-auth admission: the two per-VAP MAC/RX configuration messages the stock sends and our bring-up does not

**Lane:** `wifi-vendor-assoc` (host-only, bounded). **Written:** 2026-11-28 (repo clock).
**Host-only:** no router contact, no network, no build, no write outside this lane and
`/home/shibbityshwab/vendorassoc/`. No vendor binary/byte is committed: only CAs, symbol
addresses, mnemonics and derived values.

Inputs (local, read in place — never copied into the repo):

| artifact | value |
| --- | --- |
| vendor firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…c3ef311b`, **CA = file offset + 0x40000** |
| vendor host module | `/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`, **3,564,728 B**, sha256 `de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521`, md5 `4737fcb21a1a2262a96f84d780ad8b35`, ELF32 ARM EABI5 relocatable, not stripped (4,566 functions) |
| decompiler (firmware) | Ghidra 12.2 headless: `-import FIRMWARE.bin -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000`; builder tree = `CalleeTree.java 0xB9780` depth 2 (85 functions) |
| decompiler (module) | Ghidra 12.2 headless ELF import, full dump (4,566 functions); **Ghidra address = symbol address + 0x10000** |

Grades: **[V]** re-derived here from the pinned artifacts by Ghidra; **[V\*]** committed
earlier lane/bench; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (one paragraph)

It is a **CODE path we have not replicated**, not silicon. The vendor firmware's RX builder
(`CA 0xB9780` + its callees) contains **no condition that could admit a frame**: every gate
between the MAC descriptor and the host-delivery enqueue reads either a **MAC-stamped
descriptor field** (the class nibble at raw `rxinfo+0x1F`, the route bits at raw
`rxinfo+0x2A`) or a firmware-resident module/destination table; **no gate reads the SMAC
chain pairs, the per-user table `0x00416480+0x118*idx`, or the band mode/status word
`+0x50`**. The admission decision is therefore taken inside the MAC before the firmware sees
the frame — but the host **can** change the MAC's receive mode: the stock's AP bring-up sends
two per-VAP `g0 id1` config messages that our ladder never sends — **key `0x0069`
set_mode_event** (4 B `{mode, band, bandwidth}`) and **key `0x0073` vap_state_syn** (1 B FSM
state). Their firmware workers program the per-VAP/band RX context: `0x0069` → worker
`CA 0x839B4` writes the VAP mode/band (`vap+0x0F/+0x11/+0x12/+0x1D`), runs the VAP FSM
(`CA 0xD4048`) and calls the RX-context config `CA 0xF4EF4` (**a hardware control-register
bit0 + a 16-entry RX-mode field rewrite**, + `CA 0xF4DEC` channel timing); `0x0073` → worker
`CA 0x84920` writes the VAP FSM state and, for **state 4**, calls the per-VAP start
`CA 0x971D8` (+ `CA 0xB1E60`). Without these two messages the AP VAP never receives the
vendor's RX mode, so the client's unicast mgmt frames are classified off the host route (the
bench's split-8) and die upstream of every counter. The masked `+0x50` accept-all write is a
**red herring**: the stock never writes accept-all either — it reaches the working origin
through these two messages. **Fix:** post the two messages in the vendor order (after
`0x0064` vap_add / `0x0000` set_mac, around `0x0127`/`0x0065`) and re-run the auth stimulus;
the causal step is **[I]** until that one fire.

---

## 1. The RX-path condition census — every gate from the MAC descriptor to the host enqueue

Decoded from the Ghidra decompile of `CA 0xB9780` (~560 lines of C) + its callee tree and
cross-checked against the sibling KAT `../wifi-rx-post-class` (41/41). The builder runs only
*after* the hard MAC has written the descriptor; the sibling lane's producer counters prove the
frames arrive (`+0xCC0`/`+0xCC1` both move, 12/12 on the auth).

| # | CA | condition (pass criterion) | state it reads | failure path |
| --- | ---: | --- | --- | --- |
| **G1** | `0xB97EE` | `u32[chip_rxctx+0x1A00] != 0` | firmware RX-context pointer | log `0xA4E`, ret `0x8B2D` |
| **Gsel** | `0xB981A`–`0xB9832` | raw frame flag bit6 (`raw[-0x1F]`); if set, class is re-stamped by `CA 0xB2CF4` from `u8[state+7]&0xF0` | MAC descriptor (raw prefix) | log `0xA5D`, `0x8B2D` |
| **Gclass** | `0xB9864` | class nibble (`raw[-0x1D]>>4`) **not in {0,3}** | **MAC-stamped class** (`rxinfo+0x1F` hi nibble) | log `0xA6A`, lists freed by `CA 0xC510A`, **no counter** |
| **S3** | `0xB9A84` | `u8[rxinfo+2] <= u16[rxinfo+0x11]` (len) | descriptor length fields | log `0x9A4` |
| **S4** | `0xB9A9A`/`0xB9B30` | `rxinfo[4]` type-window family | descriptor type | logs `0x9F5`/`0x9EE`/`0x9FF` |
| **S5** | `0xB9B72`/`0xB9B9E` | module lookup `0x961AE` / `0xF4B58` != 0 | firmware module & per-link tables | logs `0x384`/`0x36F` |
| **P** | `0xB9BDC` | `[rxctx+0xE20]!=0`, `u8[+0x70]!=0`, `*desc&0xFC==0x40`, `0xBDE98==0` | RX ctx + BA state | logs `0xA28`/`0x1B3`; builds the g1 id`0x27` report |
| **Gmgmt#1** | `0xB9CFE` | `rxinfo[8]&0xF0 == 0x10` | `rxinfo[8]` (class copied by the normalize `0xB99CC`) | log `0x984`, `0x8B2D` |
| **SPLIT** | `0xB9D1E` | `rxinfo[0x15]&0xC != 8` → host route; `==8` → the firmware's local management-report route (g1 id`0x14`/`0x15`) | **MAC-stamped route bits** (raw `+0x2A`) | local route: no g1 id13 ever built |
| **R1** | `0xBA07E` | `0xFE578(0, rxinfo[6]) != 0` (module ctx) | firmware module table | log `0x8A5`, no counter |
| **R2** | `0xBA092` | `0x914CC(frame, ctx, host-list) == 0` | host-delivery list | log `0x822`, no counter |
| **G8** | `0xBA110` | `len+0x3C+0xC <= 0x680` | length | log `0x497`, `band+0xCC5++` |
| **G7** | `0xBA134` | `dest = 0xBC524(rxinfo[6]) != 0` | firmware dest table | log `0x49F`, free, next |
| **POST** | `0xBA17A` | `0x102760(msg) == 0` | q0 notifier | log `0x4B3`; **silent** if the q0 notifier is NULL (`0x1027FE`) |

After **POST** the per-frame loop builds the g1 id13 (`0xBA144`–`0xBA172`), copies the MPDU
(`0x4BDCE`) and posts to q0, which the HCC TX thread drains to the host.

### 1.1 Which of these touch the four surfaces named in the mission

| surface | touched by the RX builder? | evidence |
| --- | --- | --- |
| **SMAC chain pairs** (`u32[ctx+0x2A0] + idx*0x80`, pair A `+0xEC/+0xF0`, pair B `+0xF4/+0xF8`) | **NO** | no read of the chain base in the 85-function builder tree; the pairs have exactly one code writer each (`CA 0xBD038`/`CA 0xBC830`, the *set_mac* path), and no RX-path reader (sibling census: 133 base-load sites, 114 store-bearing, only the two encoders store) |
| **per-user table** `0x00416480+0x118*idx` | **NO** | its only writer is the user-start `CA 0xB524C`; it is not read by any builder gate. The builder's lookups are the *module* table `0x961AE`/`0xF4B58` and the *dest* resolver `0xBC524` — different state |
| **band mode/status word** `+0x50/+0x54` | **NO** | the word is written only by the band start/stop (`0x4DE9C`/`0x4DEA0`/`0x4DEA6` save+`-1`, `0x4DF68`/`0x4DF72` restore) and by the user-connect OR path; no builder gate reads it |
| **hardware register** | **NO — in the builder.** The builder consumes MAC-stamped descriptor fields only. The RX hardware mode register is written *before* RX, in the config path (`CA 0xF4EF4`, `CA 0xF4DEC`, channel `CA 0x5FB18`) — see §3 | §3 |

**Consequence:** the firmware can only *drop* a frame, never *admit* one. The pass/fail
decision is already encoded by the MAC in two descriptor bytes: the **class nibble** (raw
`rxinfo+0x1F`) and the **route bits** (raw `rxinfo+0x2A`). That is why every named host-writable
structure can be set golden and the auth still disappears: none of them is read on this path.
The one host-reachable control of the MAC's RX classification is the per-VAP configuration
message family below.

---

## 2. The vendor driver: the AP bring-up's MAC/RX configuration messages

The stock's `.start_ap` sequence (decoded in `../wifi-vendor-cmds` T3 and re-checked here on our
target module) is: `0x0124` channel → `0x0005` SSID → `0x0127` AP config → `0x0065` VAP start,
plus the per-VAP pair right after `0x0064` vap_add: **`0x0000` set_mac_addr, `0x0069`
set_mode_event, `0x0073` vap_state_syn**. Our 10-step ladder sends `0x0064`, `0x0124`, `0x0005`,
`0x0127`, `0x0065`, `0x0006`, `0x0242`, `0x01F7` and (via the D1 module) the `0x0000`-effect
through the patched set_mac path — but it **never sends `0x0069` or `0x0073`** (`../wifi-vendor-cmds`
§2.2 rows 3–4) **[V]**.

### 2.1 The two senders in our target module (Ghidra decompile, module symbol address; Ghidra addr = +0x10000)

```
hmac_set_mode_event            symbol 0x0015B8B4  (Ghidra 0x0016B8B4)
  body[0]=vap[0x0F] (mode); body[1]=vap[0x11] (band); body[2]=vap[0x12] (bandwidth)
  hmac_config_send_event(vap, key 0x0069, len 4, body)          ; the stock sends it n=7

hmac_config_vap_state_syn      symbol 0x000631F8  (Ghidra 0x000731F8)
  hmac_config_send_event(vap, key 0x0073, len 1, &state)        ; called from hmac_fsm_change_state
                                                                ; the stock sends it n=4
```

No vendor-module code writes the RX class/route config words directly (no `0x400002CC`-style
register reference in the 4,566-function dump); the vendor's MAC/RX configuration is **message-
driven** — i.e. exactly the surface our implementation is missing.

### 2.2 The firmware workers the two messages reach

**`0x0069` → handler `CA 0x839B4`** (Table A slot `0x0010C264`, handler `0x000839B5`). Ghidra
decompile (`workers.c`):

```
FUN_000839b4(vap, band_obj?, body):
  chip = 0x961AE(vap[0]);  if (chip==0) return 100
  vap[0x0F]=body[0]; vap[0x11]=body[1]; vap[0x12]=body[2]; vap[0x1D]=body[2]
  vap[0x18D] bit2 = (mode in {6,10} && band==0)
  FUN_000d4048(vap, mode, band)           ; the VAP FSM
  FUN_00094518(vap)
  if (mode==10) FUN_000fdce4(vap)
  vap[0x18E] bit0 = (mode>=5 && a mode-capability table byte == 1)
  band = u32[chip+0x4B8]
  FUN_000f5e74(u32[chip+0x4B0])           ; band re-config
  band[0x19B1] = body[1]                  ; band index
  FUN_000f4ef4(u32[band+0x1A00], r1=band) ; **RX-context mode program**
  FUN_0005fa6c(band, u32[vap+0x10], …)    ; VAP operation-class word
  FUN_000a4db0(band, opclass_hi_byte)
  if (vap[4] != 1) {
      band[0x19B0]=opclass; band[0xD72]=opclass
      FUN_000f4dec(u32[band+0x1A00], &u32[vap+0x10])  ; **RX channel timing program**
      …
  }
  FUN_000b2168(u32[chip+0x4B0]); FUN_00092d28(band); FUN_000f5c54(u32[chip+0x4B0])
  FUN_00040684(vap, u32[u32[chip+0x4B0]+0xE20])
  … FUN_000b78a4/FUN_000b7904/FUN_000a52c0(vap) … FUN_0004d90c(band)
```

**`0x0073` → handler `CA 0x84920`** (Table A slot `0x0010C2DC`, handler `0x00084921`). Raw
Thumb decode (the function is not auto-analysed as a function in the raw-binary project; decoded
instruction-by-instruction):

```
0x84920  push {r4,r5,r6,lr}; r4=vap; r6=u8[vap+0x0E] (old state); r5=u8[body] (new state)
0x84928  bl 0x581C8                         ; module/chip lookup
0x8492E  r3=u32[vap+0x4B8]; if (!r0 || !r3) log 0xADA, return 0x8B2D
0x84950  u8[vap+0x0E] = new_state
0x84954  if (u8[vap+4] == 1) switch (new_state):
   1 → CA 0x4F214(vap,5,0,0); CA 0x4E4DC(vap,0xB,0,0); CA 0xB1E60(u32[vap+0x4B0],1,0x18,u32[vap+0x4AC])
   4 → if (old_state != 4) { CA 0x971D8(u32[vap+0x4B8], vap); u8[vap+0x18D] &= ~0x08; }
        CA 0xB1E60(u32[vap+0x4B0], 2, 0x18, u32[vap+0x4AC])     ; **state 4 = AP-UP start**
   7 → if (u8[r3+0x1A]) CA 0x61E14; CA 0xB1E60(u32[vap+0x4B0], 0, 0x18, u32[vap+0x4AC])
```

The state-4 call `CA 0x971D8` is the per-VAP start path (`../wifi-vendor-cmds` T4 flagged it as
"the only stock-only key whose worker reaches the band-start"): it takes the band object and VAP,
logs `0x463`, calls `0xA4CA4(vap)` (VAP→SMAC-object resolver), walks the per-VAP lists
(`vap+0x820/0x834/0x8E8`), and drives the SMAC state start. **Our ladder omits the message that
triggers it.**

### 2.3 The RX hardware program behind `0x0069` (the exact registers)

`CA 0xF4EF4` (decompiled, `rxcfg.c`), called only from the `0x0069` worker (`0x83A66`) and the
channel path (`0x5FB5E`), takes the RX context `u32[band+0x1A00]` and the band (0 or 1):

```
FUN_000f4ef4(rxctx, band):
  if (band==0):  **u32[rxctx+0x2CC] &= ~1        ; control-register bit0 = 0
                  for (i=0;i<16;i++) u32[u32[rxctx+0x2A4]+i*0x40+0x54] =
                      (w & 0xF9FFFFFF) | 0x04000000   ; bits 25/26: only bit26 set
  if (band==1):  **u32[rxctx+0x2CC] |= 1         ; control-register bit0 = 1
                  for (i=0;i<16;i++) u32[u32[rxctx+0x2A4]+i*0x40+0x54] =
                      (w & 0xF9FFFFFF) | 0x02000000   ; bits 25/26: only bit25 set
```

So the firmware selects the per-band RX mode by (a) a **hardware control-register bit0** and
(b) a **16-entry mode field** (bits 25/26 of `+0x54`, stride `0x40`). `CA 0xF4DEC` additionally
programs the channel-timing registers (`[rxctx+0x2CC]+0xC`, `[rxctx+0x2D8]+0x2FC`,
`[rxctx+0x2DC]+0x38`, `[rxctx+0x598]` bit0) from the VAP's operation-class word
`u32[vap+0x10]`. This is the host-reachable MAC/RX configuration surface that our bring-up
never exercises.

---

## 3. The band mode/status word `+0x50` — what it is and why it is not evidence of silicon

The bench facts **[V\*]**: `0x403FA050 = 0xF3BD027B`, `0x403FA054 = 0x00000002`; the
firmware's own start transient (write `-1`) at `+0x50` reads back `0xF3FF03FF` and at `+0x54`
`0x000001FF` — writable bits are hardware-masked (bits 10–15, 26–27 at `+0x50`).

Decoded context **[V]** (sibling `../wifi-macadmit-final` + re-check of the writers):

* `+0x50/+0x54` are the band block's **mode/status pair**, saved by the band start
  (`0x4DE88`–`0x4DE98`), overwritten with `-1` (`0x4DEA0`/`0x4DEA6`) and restored on stop
  (`0x4DF68`/`0x4DF72`). The `-1` transient is a permissive window during reconfiguration, not
  an admission switch.
* It is **not read by any gate of the RX builder** (§1.1) and **no vendor-module code writes it
  directly**; the vendor's working origin is not an accept-all write.
* Therefore "the accept-all write is masked" does not prove the unicast admission is
  unconfigurable silicon. It only proves there is no *host poke* that forces accept-all — a
  property the stock shares. The stock reaches admission by running the **normal firmware
  configuration path** (the two messages above), which is a code path, not a hidden silicon bit.

---

## 4. THE FIX (exact messages, order, readbacks)

**Add the two per-VAP `g0 id1` config messages to the AP bring-up**, in the vendor's order:
after the `0x0064` vap_add and the `0x0000` set_mac (vendor parity: `vap_add` body[6] = 0 so
set_mac takes the chain-A branch), and before/at the `0x0065` VAP start:

1. **`g0 id1 key 0x0069`**, body 4 B = `{mode, band, bandwidth}` taken from the VAP object
   (`vap+0x0F`, `vap+0x11`, `vap+0x12`; the stock's own sender uses exactly those bytes).
2. **`g0 id1 key 0x0073`**, body 1 B = the AP FSM state — **state 4 after the VAP start**
   (this is the transition whose worker calls `CA 0x971D8` + `0xB1E60`); if a state 1 emits
   first, send it too (the worker handles 1/4/7).

The existing `0x0124` channel and `0x0242` band start in our ladder call the *band-level* path
(`CA 0x5FB18` → `0xF4EF4`/`0xF4DEC`); they are necessary but not sufficient — the `0x0069`
worker additionally passes the **VAP operation-class word** `u32[vap+0x10]` and sets the VAP
mode fields, and `0x0073` state 4 is what runs the per-VAP start `CA 0x971D8`.

**Read-only pre/post probes (one boot, before the auth stimulus):**
* VAP object: `+0x0E` (FSM state), `+0x0F/+0x11/+0x12` (mode/band/bandwidth), `+0x18D` bit3.
* RX context `u32[band+0x1A00]`: the control word `**u32[rxctx+0x2CC]` bit0, and the 16-entry
  mode field `u32[u32[rxctx+0x2A4]+i*0x40+0x54]` (expect bits 25/26 per band: band0 → bit26,
  band1 → bit25).
* The RX counters/log ladder: producer `+0xCC0` and descriptor `+0xCC1`; log `0xA6A`
  (Gclass), `0x6FC`/`0x6ED` (local route), `0x49F` (G7), `0x4B3` (post), and `g1 id13`.

**Fire plan:** one attended boot with the two new messages posted, read the probes, then the
auth stimulus. PASS = the unicast auth arrives (`g1 id13`, `rx_parse` subtype `0x0b`) and is
delivered; that confirms the causal step **[I]** → **[V]**. If it still drops and the probes
show the RX mode is set exactly as decoded, the residual is the SMAC comparator itself and the
next probe is the raw descriptor class/route byte of the auth (the two MAC-stamped fields).

**Do not** chase: host writes to `+0x50` (masked); the record's role bits (bench-proven
beacon trade-off); the chain pairs (already set by PD18 and not read by the RX path); the
per-user table (not read by the RX path).

---

## 5. Falsifiers / limits

* The message senders and the firmware workers/consumers are **[V]** (Ghidra decompile of the
  exact artifacts). The causal link "these messages set the MAC class/route for the AP VAP and
  thereby admit the client auth" is **[I]** until the one fire above.
* `CA 0x971D8`'s full effect is not line-decoded here; it is established structurally (the
  state-4 worker calls it with the band object + VAP, and it is the per-VAP start path the
  vendor-cmds lane flagged). Its deeper decode is the follow-up if the fire needs a tighter
  instrument.
* An alternative residual remains if the fire fails: the MAC's raw class/route stamp for the
  auth is not what the AP VAP needs (then the fix lever is the per-VAP state ordering, not more
  messages). The probe pack in §4 separates the two in one boot.
* This report **corrects** the ledger's 2026-11-28 12:30 "SMAC hard-MAC comparator (confirmed)"
  entry: that conclusion assumed every host-reachable surface had been set. The decode shows two
  host messages whose firmware workers program the RX mode were never sent; the silicon verdict
  was premature. No decompiled evidence supports "the vendor's stack also cannot set it".

## 6. Evidence inventory (local scratch; not committed)

| artifact | path |
| --- | --- |
| builder + 85-callee Ghidra decompile | `/home/shibbityshwab/vendorassoc/fw/B9780-tree.c` |
| `0x0069` worker + neighbours | `/home/shibbityshwab/vendorassoc/fw/workers.c` |
| `0xF4EF4`/`0xF4DEC`/`0xF5E74`/`0xD4048` decompile | `/home/shibbityshwab/vendorassoc/fw/rxcfg.c` |
| full vendor-module decompile (4,566 functions) | `/home/shibbityshwab/vendorassoc/ko25-dump.c` |
| Ghidra scripts used | `/home/shibbityshwab/vendorassoc/ghidra/{CalleeTree,DumpAt,DumpFuncs}.java` |

Regenerate:

```bash
# firmware builder tree (85 functions) — first import, then -process
ghidra-headless /home/shibbityshwab/vendorassoc/ghfw proj \
  -import /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin \
  -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000 \
  -scriptPath /home/shibbityshwab/vendorassoc/ghidra \
  -postScript CalleeTree.java /home/shibbityshwab/vendorassoc/fw/B9780-tree.c 0xB9780 2
ghidra-headless /home/shibbityshwab/vendorassoc/ghfw proj -process FIRMWARE.bin -noanalysis \
  -scriptPath /home/shibbityshwab/vendorassoc/ghidra \
  -postScript CalleeTree.java /home/shibbityshwab/vendorassoc/fw/B9780-tree.c 0xB9780 2
ghidra-headless /home/shibbityshwab/vendorassoc/ghfw proj -process FIRMWARE.bin -noanalysis \
  -scriptPath /home/shibbityshwab/vendorassoc/ghidra \
  -postScript DumpAt.java /home/shibbityshwab/vendorassoc/fw/rxcfg.c 0xF4EF4,0xF4DEC,0xF5E74,0xD4048

# vendor module (3,564,728 B) full decompile
ghidra-headless /home/shibbityshwab/vendorassoc/ghko proj \
  -import <repo>/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko \
  -scriptPath /home/shibbityshwab/vendorassoc/ghidra \
  -postScript DumpFuncs.java /home/shibbityshwab/vendorassoc/ko25-dump.c
```
