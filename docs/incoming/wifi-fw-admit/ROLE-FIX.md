# ROLE-FIX (PD14) - the admission-record role byte: source trace + the fix

**Lane:** wifi-fw-admit, 2026-11-29. Host-only. Supersedes the open role item of
[D1-VAPWAIT.md](D1-VAPWAIT.md). Fire: [FIRE-RECIPE.md](FIRE-RECIPE.md) H12.

## 1. The D1 fire datum

The D1 fire wrote the record: `admission post-set_mac: bitmap=0x00000001
rows_nonzero=1 row=00000000/02000009/68693501` and `post-ap:
... rows_nonzero=2 first_slot=0 row=0106726c/02000009/68693501` (the MAC at
+6..11 = `00 02 01 35 69 68`; row0's +0 becomes the linked-list next pointer
`0x0106726C` after the plan). The role bits (bits1-2 of +4..5) are **0**
(+4..5 = `0x0009`), and the client's auth still timed out (no subtype `0x0b`).

## 2. The role source trace (host-only decode)

* The set_mac worker's record build reads the role at **CA `0x8415C`
  `ldrb r3,[r0,#1]`** with `r0 = [mctx+0x4B0]` (loaded at `0x84116`) - i.e.
  **role = u8[per-link + 1]**. Then `0x84160 strb r3,[sp,#9]` and
  `CA 0xF4744` inserts it into record `+4..5` bits1-2 (`bfi r2,r0,#1,#2`,
  with bit3 = the record byte +8 marker).
* The per-link pointer is the **published per-link context**: the bank accessor
  CA `0xB1EE4` returns bank0 ctx = CA `0x174BE0+0x10` = **`0x174BF0`** (bank1 =
  +`0xE28` -> `0x175A18`), i.e. the **boot-time bank record +0x10**. The byte
  the worker reads is therefore u8[`0x174BF1`] = the bank record's byte
  `+0x11`.
* **The boot publisher sets/uses exactly that byte** (CA `0x48A60-0x48A7E`):
  after `str.w sl,[r4,#0x1A00]` (publish the per-link at bandobj+0x1A00,
  `0x48A6C`) it does `ldrb.w r3,[sl,#1]` (`0x48A70`), clamps it
  (`cmp r3,#2; it hs; movhs r3,#2`) and stores it at **`bandobj+0xD70`**
  (`0x48A7E`). The sibling decode of the `0x01F7` DFS-mode worker already
  requires `u8(bandobj+0xD70) == 1` (the band attach flag) - so the byte is
  the **per-link role / attach enum**: vendor AP = **1**, ours = **0**
  (our host-seeded boot prelude leaves it 0; the boot clamp yields
  bandobj+0xD70 = 0, which also explains the earlier DFS-attach "absent"
  lines).
* **No create-body byte feeds it.** Unlike the data[6] -> `u8[mctx+0x3E9]`
  path, the key-0x0064 create only stores the published pointer into
  `mctx+0x4B0` (`CA 0x44BBC`); the per-link ctx (and its role byte) is built
  by the boot task from the host-seeded boot state. Therefore the role fix is
  **firmware-side** (there is no host message byte to add):
  `PD14` patches the role read itself, fail-closed inside the VAP-address
  admission branch only.

## 3. PD14 - the artifact

`/home/shibbityshwab/admitpatch/FIRMWARE.PD14.bin` = the PD13R/PD4 image +
**two 2-byte windows** (recipe [PD14-ROLE.recipe.json](PD14-ROLE.recipe.json),
manifest `manifest-PD14.json`):

| window | file | CA | base | patched | decode | effect |
| ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `0x4415C` | `0x8415C` | `43 78` | **`01 23`** | `ldrb r3,[r0,#1]` -> **`movs r3,#1`** | record role = **1 (AP)** instead of 0 |
| 2 | `0x44168` | `0x84168` | `f5 e7` | **`ff e7`** | `b #0x84156` -> **`b #0x8416A`** | after the record apply, continue into the **SMAC chain-A encoder branch** (`CA 0xBD038`/`0xBC830`) that the body6=2 record branch bypassed |

Window 2 is the co-fix for the known side effect of D1: with `body6=2` the
set_mac call takes the record branch and **skips the chain-A calls**; the
patched flow runs the record apply (role 1) and then the chain-A encoder in
the same call. Both registers it needs (`r4` = the VAP identity buffer, `r6` =
`[mctx+0x4AC]`) are still live at CA `0x84168`; the chain-A branch ends in
its own `b #0x84156` returns (`0x84184`/`0x8418C`/`0x84196`). Fail-closed:
both edits are inside the set_mac VAP-address branch; nothing else changes.

**Pins:** `FIRMWARE.PD14.bin` **928,920 B sha256
`47809ab7565ae4240be6cb62a6f9aadd228bc2b25346162e59be82d99a69d264`**;
changed bytes vs PD4: **3** (file `0x4415C` `43->01`, `0x4415D` `78->23`,
`0x44168` `f5->ff`); entry words + reserved exception-record area == the
pinned vendor image; builder `--verify` and `--verify-manifest` PASS
([evidence/pd14-build-verify.txt](evidence/pd14-build-verify.txt)).

## 4. The fire (H12)

The D1 module (`hi5622_wifi.vapwait.ko`, `0cbc9e57...`, 79 params) with
**`vap_add_body6=2 vap_wait_valid=1`** + **firmware `FIRMWARE.PD14.bin`**
(`47809ab7...`) + the F1-closed R1 line + the W slot zero + the guard AP + the
client auth.

**PASS:** (1) the wait line READY (`gate3e9=2`); (2) the admission row's
**+4..5 role bits (bits1-2) nonzero** - expected row d1 = `0x0200000A`
(or `0x0200000B` with the allocator's bit0) instead of `0x02000009`;
(3) the `vap_set_mac post:` **smac band0/1 words programmed** (chain-A ran);
(4) the client's auth (subtype `0x0b`) delivered; (5) hostapd `IEEE 802.11:
authenticated`. If the role is nonzero, the chain-A words are programmed and
the auth still drops, the remaining gate is the MAC RX class/route (class
word `0x403B82CC`, chain controls `0x403FA0E8`/`0xFC`) - a clean negative for
the role hypothesis, not a reason to relax a gate.

**Rollback:** re-push the working firmware `FIRMWARE.PD13R.bin` = PD4
`cfe24bfb...` (or the box's copy); the module is unchanged from D1. No flash,
no recovery cycle.

## 5. Honest limits

* The role value 1 is inferred from the boot clamp + the `bandobj+0xD70 == 1`
  DFS-attach requirement + vendor parity (the stock host seed carries the
  role; our seed leaves 0). It is not from a vendor capture of the same byte.
  The fire's role-bits read is the acceptance test; a wrong value (e.g. 2)
  would show as a different +4..5 and can be retried with `movs r3,#2`
  (`02 23`) if the first value fails.
* Window 2 changes control flow (record -> chain-A in one call). The chain-A
  encoder is the same one that ran in every pre-D1 fire (body6=0), so the
  register/state preconditions are the same; the branch's internal gates
  (`[mctx+4]==2`, `[mctx+0x52E]==0`) are unchanged.
* No device contact; the firmware must be deployed like the other PD images
  (push the file, load with `fw_path=hi_wifi/FIRMWARE.PD14.bin`, fresh boot).

## 6. PD15 - the role-only split (the beacon-absence discriminator)

The Lead's second PD14 boot: the admission is **reproducible and complete**
(`admission post-set_mac: rows_nonzero=1 row=00000000/0200000b/68693501`;
`post-ap: rows_nonzero=2 first_slot=0 row=0106726c/0200000b/68693501` - role 1
bit1 + the VAP marker bit3; MAC `00 02 01 35 69 68`) - **but the beacon was
absent** (host scan 0), two consecutive PD14 boots, while the PD13R(=PD4) boot
had it. PD14's **window 2** (the post-record fall-through into the chain-A
encoder) is the prime suspect.

**PD15 = role-only** (`/home/shibbityshwab/admitpatch/FIRMWARE.PD15.bin`):
window 1 kept (file `0x4415C` `43 78` -> **`01 23`** = `movs r3,#1`), window 2
**not applied** (the source is PD4, where CA `0x84168` is already the original
`f5 e7` = `b #0x84156` return). Recipe
[PD15-ROLEONLY.recipe.json](PD15-ROLEONLY.recipe.json), source = the PD4 pin,
one 2-byte window, manifest `manifest-PD15.json`.

**Pin:** `FIRMWARE.PD15.bin` **928,920 B sha256
`eb4692b819259db7dd60529c9b4fbabdd6f8d0d8f999a202574a1ada170166de`**; changed
bytes vs PD4: **2** (`0x4415C 43->01`, `0x4415D 78->23`); vs PD14: exactly one
byte (`0x44168 ff->f5`, the window-2 revert); entry/exception area == vendor;
builder `--verify` + `--verify-manifest` PASS
([evidence/pd15-build-verify.txt](evidence/pd15-build-verify.txt)).

**Fire (FIRE-RECIPE H13):** the D1 module (`0cbc9e57...`, 79 params) + the
F1-closed R1 line with `fw_path=hi_wifi/FIRMWARE.PD15.bin vap_add_body6=2
vap_wait_valid=1` + slot zero + guard AP. **FIRST check the beacon** (host scan
sees `cudy-ap-test-he`, BSSID `02:00:68:69:35:01`); then the rows (`+4..5 =
0x000B`, MAC `00 02 01 35 69 68`, post-set_mac + post-ap); then the client
auth (subtype `0x0b`, hostapd `authenticated`). If the beacon returns with the
role retained, **PD15 is the winner**; if it stays absent, the role/0x3E9 path
itself affects the beacon and the next split is the body6/0x0065 ordering
(e.g. `vap_add_body6=0` + the role firmware, or a plan-order change).

## 7. Post-PD15 analysis and the host-role-write path (H14)

* **PD15** (role firmware only, chain-A return kept) = 2/2 boots with the H2D
  lane closed by a previous-post timeout at the mgmt-filter/vap_add posts (the
  AP plan never runs). **PD14** (role + chain-A fall-through) = admission
  complete 2/2 but **no beacon** 2/2. **PD13R/PD4** = beacon, empty rows.
  Best firmware = **PD14** (admission), best beacon = **PD4**.
* **The chain-A fall-through suppresses the beacon** (PD14 window 2). The
  PD15 failure is *earlier* than the record path (the posts before the
  set_mac), so it is not the same mechanism - likely the lane-timeout
  flakiness plus the missing chain-A leaving the SMAC state stale, but it is
  not yet discriminated; do not spend another boot on it.
* **The clean path = the host write of the role byte (H14):** the role is
  `u8[per-link+1]` = **FW-RAM host phys `0x4082CBF1`** (u32 `0x4082CBF0`,
  byte 1), readable/writable through the same window the driver and the
  bar0 tools already use. Write it (RMW) after the golden gate and before the
  AP start, on the **PD4 firmware** with the D1 module: the record's role
  becomes 1, the beacon stays on air, and no firmware role patch is needed.
  **The Lead's address `0x40816409` is wrong** - that is byte 1 of the
  published-word slot (the per-link pointer); writing it corrupts the bind
  pointer. The correct target is `0x4082CBF1`.
* If H14 works, PD14/PD15 are superseded: the deliverable line becomes PD4 +
  the D1 module + two RAM writes (slot zero + role byte).
