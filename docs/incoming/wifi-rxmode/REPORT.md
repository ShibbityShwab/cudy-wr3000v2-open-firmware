# REPORT — the 2.4 GHz RX-mode field: what CA 0xF4EF4 / the key-0x0069 worker really write, and why the bench "`+0x54` CLEAR" datum was the wrong register

**Lane:** `wifi-rxmode` (host-only, bounded). **Written:** 2026-11-28 (repo clock).
**Host-only:** no router contact, no network, no build, no write outside this lane and
`/home/shibbityshwab/rxmode/`. No vendor binary/bytes are committed: only CAs, host-phys
addresses, mnemonics and derived values.

Inputs (local, read in place — never copied into the repo):

| artifact | value |
| --- | --- |
| vendor firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…c3ef311b`, **CA = file offset + 0x40000** |
| decompiler | Ghidra 12.2 headless dump `/tmp/ghfw/dump.c` (1,820 functions, `-loader-baseAddr 0x40000`); functions missed by the dump decoded instruction-by-instruction with rizin (`-m 0x40000`, `asm.bits=16`) |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`, 3,564,728 B, sha256 `de78ec07…fd9521`, not stripped; **Ghidra addr = symbol addr + 0x10000** |
| driver sources read for the plan order / readback lines | `/home/shibbityshwab/vaporder/build/tree-vaporder/` (the current fire tree; read-only) |

Address conventions (driver contract, `hi5622_contract.h` / `hcc_core.h`, [V]):
device-IO CA `0x40000000..0x4011FFFF` → host phys `= CA + 0x3B8000`; firmware-RAM CA →
host phys `= CA + 0x406B8000`. `bar0read*` takes **host phys**.

Grades: **[V]** re-derived here from the pinned artifacts; **[V\*]** committed earlier
lane/bench; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (decisive, one paragraph)

The vendor firmware's key-0x0069 worker (`CA 0x839B4`) calls `CA 0xF4EF4` **unconditionally** as
its last band-touching step, passing `r0 = u32[bandobj+0x1A00]` (the per-band RX context) and
**`r1 = body[1]`, the band byte**; the `ldrb r1,[r6,#1]` at `0x83A56` is still live in `r1` at
the `bl 0xF4EF4` at `0x83A66` (the decompiler hides the second argument — the asm is in §2). `0xF4EF4` then does exactly two things, gated **only** by that band value:

* `band == 0` (2.4 GHz): clear bit 0 of the control word pointed to by `u32[rxctx+0x2CC]`, and
  **set bits 25:26 = `0b10` (bit 26) in all 16 stride-0x40 entries at
  `u32[rxctx+0x2A4] + 0x54 + 0x40*i`**;
* `band == 1` (5 GHz): set that control bit 0, and **bits 25:26 = `0b01` (bit 25)** in the same
  16 entries;
* any other `band` value: **no write at all** (the function returns through the `cmp r1,#1; bne`
  path).

**The mode 10 is NOT a condition for these bits. Neither are the bandwidth, the ACI, nor the VAP
operation-class word.** Those only drive the worker's other steps (the VAP FSM `CA 0xD4048`,
`FUN_000FDCE4`, `mctx[0x18D]` bit 2, `mctx[0x18E]` bit 0, the op-class paths `CA 0x5FA6C` /
`CA 0xF4DEC`). The bits are written for **any** mode as long as the worker runs.

**The field is not where the last fire read it.** The 16-entry field base is
`u32[rxctx+0x2A4]`, and the pinned image's boot SMAC init (`CA 0xD1B68`) writes that word as
**`0x40044000` (band 0) / `0x40064000` (band 1)** — the *second* word of the per-band device-base
chain stored at band-object `+0x2A0` (`0x40042000`/`0x40062000`, then `+0x2000` per word). The
host-phys word the last fire read, **`0x403FA054`, is CA `0x40042054`: the first block of that
chain (`+0x54`), a mode/status word that the band-start transient saves/writes — it is not
addressed by either `0xF4EF4` call site.** The real readback addresses are:

| band | field word i (i=0..15) | control word |
| --- | --- | --- |
| 0 (2.4) | **`0x403FC054 + 0x40*i`** (CA `0x40044054 + 0x40*i`) | `**u32[rxctx+0x2CC]` = word at CA `0x40080800` → phys **`0x40438800`**, bit 0 |
| 1 (5) | **`0x4041C054 + 0x40*i`** (CA `0x40064054 + 0x40*i`) | word at CA `0x400B0800` → phys **`0x40468800`**, bit 0 |

With our measured state (`mctx[0x0F]=10`, `mctx[0x0E]=4`, band byte 0) the expected result is
`0x04000000 | (w & 0xF9FFFFFF)` in **all 16 band-0 words** (bit 26 set), and control bit 0 = 0.
The `0x403FA054 = 0x00000002` datum neither measures nor falsifies this field. **The fix is a
probe correction, not a driver change** — unless the corrected probe (next fire) shows the
band-0 table still clear, in which case the missing condition is the band **binding** at message
time (`mctx[0x4B8]` must be the band object the body's band byte names) and the fix is an
ordering change (§7).

---

## 1. The decode of `CA 0xF4EF4` — the exact function [V]

Ghidra decompile (`/tmp/ghfw/dump.c`, `FUN_000f4ef4`) and the raw Thumb decode agree. The
function's complete semantics are:

```
void FUN_000f4ef4(int rxctx, int band):
    if (band == 0):
        **u32[rxctx+0x2CC] &= ~1                     ; control-reg bit0 = 0
        for i = 0..15:
            w = u32[u32[rxctx+0x2A4] + i*0x40 + 0x54]
            u32[...] = (w & 0xF9FFFFFF) | 0x04000000  ; bits25:26 = 0b10 -> BIT26 SET
    else if (band == 1):
        **u32[rxctx+0x2CC] |= 1                      ; control-reg bit0 = 1
        for i = 0..15:
            w = u32[u32[rxctx+0x2A4] + i*0x40 + 0x54]
            u32[...] = (w & 0xF9FFFFFF) | 0x02000000  ; bits25:26 = 0b01 -> BIT25 SET
    ; ANY OTHER BAND VALUE: no write, no control bit, return
```

Instruction-level proof (rizin, `asm.bits=16`; the **immediate** bit positions are the point):

```
0x000f4ef4  push  {r4, lr}
0x000f4ef6  cbnz  r1, 0xf4f1e          ; band != 0 -> test band == 1
0x000f4ef8  ldr.w r2, [r0, 0x2cc]      ; rxctx+0x2CC = pointer to the control word
0x000f4efc  ldr   r3, [r2]
0x000f4efe  bfi   r3, r1, 0, 1         ; r1 == 0 here -> bit0 := 0 (clear)
0x000f4f02  str   r3, [r2]
0x000f4f04  ldr.w r4, [r0, 0x2a4]      ; rxctx+0x2A4 = 16-entry field base
0x000f4f08  movs  r0, #2               ; 0b10 -> bit 26
0x000f4f0a  add.w r2, r4, r1, lsl 6    ; entry = base + i*0x40
0x000f4f0e  ldr   r3, [r2, 0x54]
0x000f4f10  adds  r1, #1
0x000f4f12  bfi   r3, r0, 0x19, 2      ; bits 25..26 := 0b10
0x000f4f16  cmp   r1, #0x10
0x000f4f18  str   r3, [r2, 0x54]
0x000f4f1a  bne   0xf4f0a              ; 16 iterations
0x000f4f1c  pop   {r4, pc}
0x000f4f1e  cmp   r1, #1               ; band == 1 ?
0x000f4f20  bne   0xf4f1c              ; anything else: NO WRITE
0x000f4f22  ldr.w r2, [r0, 0x2cc]
0x000f4f26  ldr   r3, [r2]
0x000f4f28  orr   r3, r3, 1            ; bit0 := 1 (set)
0x000f4f2c  str   r3, [r2]
0x000f4f2e  movs  r3, #0
0x000f4f30  ldr.w r4, [r0, 0x2a4]
0x000f4f34  add.w r0, r4, r3, lsl 6
0x000f4f38  ldr   r2, [r0, 0x54]
0x000f4f3a  adds  r3, #1
0x000f4f3c  bfi   r2, r1, 0x19, 2      ; r1 == 1 -> bits25:26 = 0b01 (bit 25)
0x000f4f40  cmp   r3, #0x10
0x000f4f42  str   r2, [r0, 0x54]
0x000f4f44  bne   0xf4f34
0x000f4f46  b     0xf4f1c
```

Notes that matter for the probe and the fix:

* **The write requires no mode/op-class input**: `param_2` (r1) is the only selector.
* **The control word is double-dereferenced**: `**(u32 **)(rxctx+0x2CC)` — `rxctx+0x2CC` holds a
  *pointer* to a register block; the bit modified is the first word of that block. The field is
  in a *different* block (`rxctx+0x2A4`).
* There is **no null check on `rxctx`**: the caller must pass the published per-band context or
  the firmware faults. `0xF4EF4` is reached only after the worker's early gates (§2).
* `0xF4EF4` has exactly **two call sites** in the whole image [V, forced-xref]:
  `CA 0x83A66` (key-0x0069 worker) and `CA 0x5FB5E` (channel-set path `CA 0x5FB18`, called with
  the same argument pair — see §2.3).

## 2. The caller — key-0x0069 worker `CA 0x839B4` [V]

Table A (`g0 id1` config keys, CA `0x10C244`, stride 8): slot 4 = key `0x0069` → handler
`0x839B5` (fn `0x839B4`) [evidence: `../wifi-macadmit-final/evidence/tables.txt`]. The worker
(`FUN_000839b4(mctx, _, body)`) runs this sequence:

| # | site | action |
| ---: | ---: | --- |
| 1 | `0x839DE` | `mctx[0x0F] = body[0]` (mode) |
| 2 | `0x839E2` | `mctx[0x11] = body[1]` (band) |
| 3 | `0x839E8` | `mctx[0x12] = mctx[0x1D] = body[2]` (bandwidth) |
| 4 | `0x839F0`–`0x83A0C` | `mctx[0x18D]` bit2 := `(mode==6 || mode==10) && band==0` |
| 5 | `0x83A10` | `FUN_000D4048(mctx, body[0], …)` — the VAP FSM (mode is its argument) |
| 6 | `0x83A18` | `FUN_00094518(mctx)` |
| 7 | `0x83A1E` | `if (mode==10) FUN_000FDCE4(mctx)` |
| 8 | `0x83A2A`–`0x83A46` | `mctx[0x18E]` bit0 := `mode>=5 && table[mctx[7]].byte0xD==1` |
| 9 | `0x83A4A` | `FUN_000F5E74(u32[mctx+0x4B0])` — per-link/chip reconfig (note: called with the **link**, not the band) |
| 10 | `0x83A52`–`0x83A5E` | `bandobj = u32[mctx+0x4B8]`; `bandobj[0x19B1] = body[1]` |
| 11 | **`0x83A60`–`0x83A66`** | **`r0 = u32[bandobj+0x1A00]; r1 = body[1]; bl 0xF4EF4` ← THE RX-MODE WRITE** |
| 12 | `0x83A6A`–`0x83A86` | `opclass = u32[mctx+0x10]`; `FUN_0005FA6C(bandobj, &opclass, opclass&0xff)`; `FUN_000A4DB0(bandobj, opclass>>16)` |
| 13 | `0x83A88`–`0x83A9C` | `if (mctx[4] != 1)` (AP, not STA): `bandobj[0x19B0]=bandobj[0xD72]=opclass&0xff`, `FUN_000F4DEC(rxctx, &opclass)` (channel timing), `FUN_000EA664`, `FUN_000BCEB4` |
| 14 | `0x83AA0`–… | the post-RX-mode tail: `FUN_000B2168`, `FUN_00092D28`, `FUN_000F5C54`, `FUN_00040684`, `FUN_000B78A4/…`, `FUN_0004D90C` |

The decompiler prints the call as `FUN_000f4ef4(*(undefined4 *)(iVar5 + 0x1a00))` — one
argument. **The machine code sets two.** The asm around the call:

```
0x00083a52  movw  r2, #0x19b1
0x00083a56  ldrb  r1, [r6, #1]        ; r1 = body[1] = band   (body = r6)
0x00083a58  ldr.w r3, [r5, #0x4b8]    ; r3 = u32[mctx+0x4B8] = band object
0x00083a5c  add   r6, sp, #8
0x00083a5e  strb  r1, [r3, r2]        ; bandobj[0x19B1] = band
0x00083a60  add.w r3, r3, #0x1a00
0x00083a64  ldr   r0, [r3]            ; r0 = u32[bandobj+0x1A00] = rxctx (published)
0x00083a66  bl    0xf4ef4            ; <-- r1 still = body[1]
```

Nothing between `0x83A56` and the call touches `r1`; the hidden second argument is
**`body[1]`**. (The same decompiler artifact appears at the other call site; both are
asm-verified.)

### 2.1 The exact conditions under which the bits are written [V]

The write at step 11 happens **iff the worker runs at all**, and the worker has only these gates:

1. `FUN_000961AE(*mctx)` (module-context lookup) must be non-zero (`0x839C0`–`0x839DA`,
   returns 100 otherwise — before any field write);
2. `mctx[0x4B8]` must be non-null **and** `u32[mctx[0x4B8]+0x1A00]` must be a usable rxctx —
   the code does not null-check either (`0x83A5E` writes `bandobj[0x19B1]`, `0x83A64` loads
   the ctx, the callee dereferences it), so a zero band object is a firmware data abort, not a
   silent skip;
3. `body[1]` must be **0 or 1**: any other value makes `0xF4EF4` do nothing (no bits, no
   control bit).

No mode/bandwidth/op-class condition exists between gates 1–2 and the `bl`. In particular the
`mode==10` special work (`FUN_000FDCE4`) and the `>=5` capability bit happen **before** the
write and cannot skip it, and the op-class/channel-timing work happens **after** it.

### 2.2 What our measured state means [V + I]

Measured: `mctx[0x0F]=10`, `mctx[0x0E]=4`, body `{10,0,0,0}`. Therefore:

* the worker ran (gate 1 passed) and wrote `body[0..2]` into `mctx[0x0F/0x11/0x12]`;
* `mctx[0x4B8]` was non-null at that moment: the **key-0x0073** state-sync worker (posted right
  after 0x0069) checks `u32[mctx+0x4B8] != 0` and returns `0x8B2D` before storing the state
  (adversarial decode: `r3 = u32[vap+0x4B8]; if (!r0 || !r3) log 0xADA, return`), so landed
  `mctx[0x0E]=4` **implies** the band object existed during the pair [I, strong];
* with `body[1]=0`, the `bl 0xF4EF4` executed the **band-0 branch** on the rxctx published by
  *whatever band object was bound* at that moment.

So the write happened. Which of the two 16-entry tables received it depends only on the band
object bound at `mctx[0x4B8]` (next section), not on the mode.

### 2.3 The second call site — the channel path `CA 0x5FB18` [V]

`FUN_0005FB18(bandobj, plan, flag)` is the channel/RF-programme path; its tail:

```
0x0005fb54  movw  r3, #0x19b1
0x0005fb58  ldrb  r1, [r4, #1]        ; band = plan[1]
0x0005fb5a  strb  r1, [r5, r3]        ; bandobj[0x19B1] = band
0x0005fb5c  ldr   r0, [r6]            ; r0 = u32[bandobj+0x1A00]
0x0005fb5e  bl    0xf4ef4            ; <-- r1 = plan[1] = band
```

Same two arguments, same band-only condition. The channel body carries the band byte through
`mctx+0x10..0x13` (channel/band/bw/valid). This path is what a stock channel change uses; the
key-0x0069 path is the per-VAP mode sync. Both write the same 16 entries; **the last call in a
boot wins** the bits.

## 3. Which band's table does the write land in? — the binding condition [V + I]

The worker takes the band object from **`u32[mctx+0x4B8]`** and the rxctx from
**`u32[bandobj+0x1A00]`**. The band *byte* (`body[1]`) only selects the bit pattern; it does not
select the object. Therefore the bit and the table agree **only if the module context is bound to
the band the message names**. That is the vendor's invariant (the stock's message is generated
from the same VAP that is already bound/configured on its band).

Bench-proven objects [V\*]:

| item | band 0 | band 1 |
| --- | --- | --- |
| per-band firmware-RAM band object (published in `u32[bandobj+0x1A00]`) | CA `0x00174BF0` (bench: CA `0x15CA08+0x1A00` reads `0x174BF0`) | CA `0x00175A18` (`= 0x174BF0 + 0xE28`; accessor `CA 0xF4F48`) |
| that object's `+0x2A4` (the `0xF4EF4` field base) | **`0x40044000`** | **`0x40064000`** |
| that object's `+0x2CC` (control block) | **`0x40080800`** | **`0x400B0800`** |

The driver's current plan order (read from the current fire tree,
`hi5622_beacon_plan`): **1 `vap_add` (key 0x0064) → 2 `set_mac` (0x0000) → 3 `set_mode`
(0x0069) → 4 `state_syn` (0x0073) → 5 `desc_table` (0x00F7) → 6 `dfs_mode` (0x01F7) →
7 `ap_chan` (0x0124) → … → 12 `vap_start_g0` (0x0065) → 13 `band_start` (0x0242)**. The plan also
has the already-committed readback lines:

```
cfg80211: vap_add post: index=U band=U ctx=0x… perlink=0x… vap=0x… bandobject=0x… bandlist_count=U published=0x… (verdict)
cfg80211: vap_set_mode post: mctx[0x0e]=U mctx[0x0f]=U mctx[0x11]=U mctx[0x12]=U (mode landed …)
```

`bandobject` = `u32[mctx+0x4B8]`, `published` = `u32[bandobject+0x1A00]`. (If the fire's tree
predates these log lines, the same two words are read with the S1.1 probes of
`FIRE-RECIPE.md`.) **The previous fire's own dmesg already answers which table was addressed** —
no new probe is needed to settle this: if `bandobject = 0x0015CA08` (band 0) and
`published = 0x00174BF0`, the `0x0069` wrote the **band-0** table (`0x403FC054 + 0x40*i`,
bit 26). The 2.4 GHz plan create carries band 0, so the
bind (gated in the worker on `u32[bandobj+0x1A00] != 0`, which is live from boot on band 0) should
have produced exactly that [I, strong — confirmed by the dmesg in the next fire].

If instead `bandobject` is the 5 GHz object (the `ctx_create_band=1` boot C2 binds the *boot
module 4* to 5 GHz; the AP's own create is module 0 / `vap_add_index`), then the `0x0069` wrote
the **band-1** table with the band-0 bit 26 — a band/bit mismatch, and the band-0 table never
gets its bit. That is the only plausible way the corrected probe can still read clear for band 0
while the worker demonstrably ran. The fire recipe discriminates the two with the existing dmesg
plus one read-only probe (§7, and `FIRE-RECIPE.md`).

## 4. The real field addresses — derivation [V]

The field base is `u32[rxctx+0x2A4]`. The boot SMAC init `CA 0xD1B68` memsets 7,272 B at
`0x174BE0` and loops the band objects `r4 = 0x174C30 + band*0xE28` (so `r4 = bandobj+0x40`),
storing the two device-base chains and the control blocks. The stores that pin our addresses:

```
; chain A: r4 = bandobj+0x40  =>  [r4+0x260] = bandobj+0x2A0
0x000d2044  ldr   r3, [0xd20f4]      ; literal 0x40042000   (band 0 chain-A base)
0x000d2046  str.w r3, [r4, 0x260]    ; bandobj+0x2A0 = 0x40042000
0x000d204a  add.w r3, r3, 0x2000
0x000d204e  str.w r3, [r4, 0x264]    ; bandobj+0x2A4 = 0x40044000   <-- 0xF4EF4 base
0x000d2052  add.w r3, r3, 0x2000
0x000d2056  str.w r3, [r4, 0x268]    ; bandobj+0x2A8 = 0x40046000   (CA 0xF4F64 base)
… (10 words)
0x000d2094  ldr   r3, [0xd20f8]      ; literal 0x40062000   (band 1 chain-A base)
0x000d2096  b     0xd2046            ; -> bandobj+0x2A0 = 0x40062000, +0x2A4 = 0x40064000

; chain B (control blocks):  [r4+0x288] = bandobj+0x2C8
0x000d20fc  ldr   r3, [0xd22e4]      ; literal 0x40080000
0x000d20fe  str.w r3, [r4, 0x288]    ; bandobj+0x2C8 = 0x40080000
0x000d2106  str.w r3, [r4, 0x28c]    ; bandobj+0x2CC = 0x40080800   <-- control word ptr
…
0x000d217c  ldr   r3, [0xd22e8]      ; literal 0x400B0000 (band 1 -> +0x2CC = 0x400B0800)
```

`r4 = 0x174C30 = bandobj(0x174BF0) + 0x40`, so `[r4+0x260] = 0x174E90 = bandobj+0x2A0` and
`[r4+0x264] = 0x174E94 = bandobj+0x2A4`. The driver's own object accessor agrees:
`CA 0xF4F48` = `band_object(band) = 0x174BF0 + 0xE28*band`.

Field word `i` is therefore at:

* band 0: CA `0x40044054 + 0x40*i` → host phys **`0x403FC054 + 0x40*i`**
  (i = 0..15 → `0x403FC054`, `0x403FC094`, `0x403FC0D4`, `0x403FC114`, `0x403FC154`,
  `0x403FC194`, `0x403FC1D4`, `0x403FC214`, `0x403FC254`, `0x403FC294`, `0x403FC2D4`,
  `0x403FC314`, `0x403FC354`, `0x403FC394`, `0x403FC3D4`, `0x403FC414`);
* band 1: CA `0x40064054 + 0x40*i` → host phys **`0x4041C054 + 0x40*i`** (…`0x4041C414`).

**What `0x403FA054` actually is.** CA `0x40042054` = the **first** block of the per-band
device-base chain (`bandobj+0x2A0` = `0x40042000`), at `+0x54`. It is a different register from
`0xF4EF4`'s first entry (`0x40044054`), and the two blocks are 0x2000 apart. The first block is
the per-chain MAC/status family (chain MAC words at `+0xEC/+0xF0` with 0x80 stride, status
`+0xE8`, ack `+0xE4` — the lanes' `0x403FA0E4/0xE8/0xEC` probes). Its `+0x50/+0x54` pair is the
mode/status pair the band-start transient saves and writes (`-1` at CA `0x4DEA0/0x4DEA6`, restored
by the stop path), plus a bit-0 writer from key `0x017D`. The observed `0x403FA054 = 0x00000002`
with `0x403FA050 = 0xF3BF037B` are those status words — **not** the RX-mode field, and they can
neither confirm nor refute the vendor path. (The earlier `0x403FA054 = 0xFFFFFFFF` write
readback `0x1FF` was also about this block.)

Sanity cross-checks [V]:

* another worker in the config-handler family (`FUN_00081AC8(mctx, _, body)`) writes the **same**
  field with the **same** formula:
  `CA 0x81AC8` does `u32[u32[bandobj+0x1A00]+0x2A4] + idx*0x40 + 0x54` and sets **bit 27** (mask
  `0xF7FFFFFF`, `(byte&1)<<27`) — so the field is a 16-slot per-slot RX-mode word with bits
  25/26 = band select and bit 27 = another per-slot flag;
* `CA 0xF4F64` uses the *next* chain-A block (`bandobj+0x2A8` = `0x40046000`) with a 0x80 stride
  and `+0xC` — confirming that the per-band device-base array's words are distinct 16-slot
  tables, each with its own stride/offset;
* a per-user writer (`CA 0x6A35A`-region, dump line 17996) stores an index (8/9) into bits 8–15
  of a `+0x54` word of a similarly-based block (`u32[u32[obj+0x4B0]+0x2A4] + 0x54`). The object
  chain differs from `0xF4EF4`'s, so this is supporting colour only: the `+0x54` word is a
  multi-field per-slot register, not a single band bit.

## 5. What our state should produce — the expected readbacks [V]

Assuming the band object bound at the `0x0069` post is band 0 (`bandobject=0x0015CA08`,
`published=0x00174BF0` — the expected 2.4 GHz create result) and the AP's module index is 0
(`vap_add_index=0`; for another index `k`, the module context is `slot[k] + base`, where slot `k`
is at CA `0x171458 + 4*k`):

| probe (host phys) | what | expected after the 0x0069 with `band=0` |
| --- | --- | --- |
| `0x40829458` (u32) | module-table slot 0 (CPU `0x171458`) | `0x00119758` (runtime ctx array base) |
| `0x4082A504` (u16) | module-table base offset (CPU `0x172504`) | `0` |
| `0x407D1C10` (u32) | mctx0 `+0x4B8` band object (`mctx0 = 0x119758`, phys `0x407D1758` + `0x4B8`) | `0x0015CA08` (band 0) |
| `0x40816408` (u32) | bandobj `+0x1A00` published rxctx | `0x00174BF0` |
| **`0x4082CE94`** (u32) | **rxctx `+0x2A4` = the field base** | **`0x40044000`** |
| **`0x403FC054 + 0x40*i`** (u32 ×16) | **the RX-mode words, band 0** | **`0x04000000 \| (w & 0xF9FFFFFF)` — bit 26 SET** (typically `0x04000000` for unused slots) |
| `0x4082CEBC` (u32) | rxctx `+0x2CC` = control-block pointer | `0x40080800` |
| `0x40438800` (u32) | the control word (bit 0) | bit 0 = **0** for band 0 |
| `0x4082DCBC` (u32) | band-1 rxctx (`0x175A18`) `+0x2A4` — cross-check | `0x40064000` |
| `0x4041C054 + 0x40*i` (u32 ×16) | band-1 RX-mode words | bit 25 if the 5 GHz path ran last, else unchanged |
| `0x403FA054` (u32) | **negative control**: CA `0x40042054`, first block `+0x54` | a small status word (e.g. `0x…2`); does not move when `0xF4EF4` runs |

The band-0 words are expected to read back bit 26 because the firmware store and the host read
are the **same aperture**: firmware chain-A/control stores are routinely read by the host at
`CA + 0x3B8000` (e.g. the chain MAC words the key-0x0000 worker writes, read at `0x403FA0EC`/`F0`
in `../wifi-vapmac-fire`), so a firmware store to `CA 0x40044054` is visible at `0x403FC054`.

If the corrected probe reads clear, distinguish the three possible causes in this order:

1. wrong band table (binding) — the write hit band 1; see §3 (the dmesg `bandobject`/`published`
   fields already tell);
2. masked/other semantics — the host read/write aperture of *this* register may mask bits 25/26
   (the only host-write datum available is for the *first* block's `+0x54`, which masked them);
   the fire's optional host RMW instrument tests exactly this;
3. the worker did not reach the call — impossible if `mctx[0x0F]`/`[0x0E]` landed, unless the
   message was routed to a different module context than the one probed.

## 6. The vendor's stock values — what the stock actually sends [V for encoding, I for runtime values]

The vendor `.ko` sender (symbol `0x0015B8B4`, Ghidra `0x16B8B4`):

```
int hmac_set_mode_event(hmac_vap *vap):
    body[0] = vap[0x0F]   ; protocol / wireless mode
    body[1] = vap[0x11]   ; band (0 = 2.4 GHz, 1 = 5 GHz)
    body[2] = vap[0x12]   ; bandwidth
    return hmac_config_send_event(vap, key=0x0069, len=4, body)
```

The 4th byte is **uninitialised stack padding** in the vendor build (only three locals are
assigned before the 4-byte send); the firmware worker reads only `body[0..2]`, so a zero pad is
harmless. The sender is called from `hmac_config_set_mode` (symbol `0x0015EBD0`, Ghidra
`0x16EBD0`), the handler of the host's mode/channel configuration; the stock produced **n = 7**
sends in the boot capture (it re-syncs on every channel/bandwidth/mode change; the last send of
the boot wins the bits).

The protocol enum is validated in the module's `FUN_0016A7BC` switch (Ghidra addr):

| protocol | meaning (module check) |
| ---: | --- |
| 0–4 | legacy (no capability check) |
| 5, 7, 9 | HT modes (needs HT cap) |
| 6, 8 | VHT modes (needs VHT cap) |
| **10** | **HE (needs HE cap; `<3` refused)** |
| band byte | 0 = 2 GHz, 1 = 5 GHz (the same switch's band capability check) |
| bandwidth | `mac_vap_bw_mode_to_bw(body[2])` (0 = 20 MHz) |

So for the stock's 2.4 GHz 11ax AP the body is `{10, 0, 0, pad}`. **Our `{10,0,0,0}` is exactly
the vendor-consistent body** (mode 10 = HE, band 0 = 2.4 GHz, bw 0 = 20 MHz). The vendor's stock
runtime values are **[I]** (no capture body was decoded in the pinned artifacts), but the
encoding, the enum, and the firmware worker's field use are **[V]**.

## 7. The fix — what is actually missing

**Primary (do this first): no driver change. The field was read at the wrong address.** Re-run
the read-only probe pack of `FIRE-RECIPE.md` at `0x403FC054 + 0x40*i` (band 0). If bit 26 is set
— the expected outcome from the decode and from the 14:30 fire's own `vap_set_mode post` line —
then the RX-mode premise ("our state leaves the field clear") is **refuted**, the driver's
key-0x0069 message is doing its job, and the remaining question is whether the field is the
admission gate at all (the auth stimulus of the fire decides).

If the 14:30 fire's dmesg already shows `bandobject=0x0015CA08` / `published=0x00174BF0` (the
band-0 binding), then the expected S1 readback is bit 26 **set** and the honest conclusion is
that the field was already set **during that fire** — i.e. the auth drop was never explained by
this field, and the "missing input" is not a missing RX-mode bit at all. The next decode in that
case is the vendor-assoc report's own residual branch (the MAC-stamped class/route, the
SMAC-internal comparator), not another message. S1 still matters: it turns an inference into a
live datum and it stops the campaign from re-firing a message that is already working.

**Secondary (only if the corrected probe is still clear on band 0, while band 1 shows bit 26):
the missing condition is the band binding.** The message's band byte must name the band the
module context is bound to at post time (`u32[mctx+0x4B8]`). The current plan posts `set_mode`
(step 3) long before the channel bring-up (step 7) and the band start (step 13), so the write
uses whatever the create bound at step 1. The fix is an **ordering / re-post** change, no new
message semantics:

* **re-post** the same `g0 id1 key 0x0069` body `{10,0,0,0}` once more **after** `band_start`
  (the vendor sends it 7 times per boot; a late re-post is vendor-shaped), or
* adopt the in-flight `vap_order_fix=1` (the create group — incl. `set_mode`/`state_syn` — moves
  after `desc_table → dfs_mode → ap_chan`), which makes the step-3 message run after the band
  publish/binding.

**Last resort (instrument only): the host read-modify-write** of the 16 band-0 words
`(w & 0xF9FFFFFF) | 0x04000000` plus clearing control bit 0. It is safe-shaped (device-IO
register, power-cycle reversible) but it is a **causal instrument**, not the fix: if it sticks
and the auth then arrives, the field is proven to be the gate and the permanent fix is the
firmware message (primary) — if it does not stick, the bits are firmware-write-only in this
aperture and the fire must rely on the message ordering.

The probe pack, the expected values and the decision tree are in **[FIRE-RECIPE.md](FIRE-RECIPE.md)**.

## 8. Falsifiers / limits

* The band binding at the `0x0069` post is **[I]**: the decode cannot prove which band object
  the previous fire had at `mctx[0x4B8]`. The fire's own dmesg `vap_add post: bandobject=…
  published=…` line settles it without a new probe; the new field reads settle it on the device.
* Whether the 16 band-0 words are readable with bits 25/26 intact through the host aperture is
  **[U]** until the fire. The firmware RMW-reads the same words (bit-27 writer `CA 0x81AC8`,
  bits 8–15 writer), so they are readable in principle; a host write test separates "masked" from
  "not written".
* If the corrected probe shows bit 26 SET and the client auth still never arrives / the counters
  never move, then the RX-mode field is **not** the unicast admission gate; the vendor-assoc
  report's §2.2→§4 causal step is then falsified and the next target is the SMAC-internal
  classification (the report's own residual branch), not this field.
* The "16 entries" are per-slot RX-mode words (bit 27 and the bits-8–15 index writers prove the
  multi-slot structure); this report does not decode the remaining bit fields (the low 8 bits,
  bits 16–24, 28–31) beyond what the mask proves.
* `0x403FA054` is the first device block's `+0x54`; this report does not fully decode that
  register's bits either — it only proves it is not `0xF4EF4`'s field.

## 9. Evidence inventory (local scratch; not committed)

| artifact | path |
| --- | --- |
| firmware decompiler dump (1,820 functions) | `/tmp/ghfw/dump.c` (pinned; regenerate per `TOOLING.md`) |
| `FUN_000f4ef4` Thumb disassembly | `/home/shibbityshwab/rxmode/evidence/000f4ef4.asm.txt` |
| key-0x0069 worker `0x839B4` disassembly | `/home/shibbityshwab/rxmode/evidence/000839b4.worker.asm.txt` |
| channel path `0x5FB18` disassembly | `/home/shibbityshwab/rxmode/evidence/0005fb18.channelpath.asm.txt` |
| key-0x0124 worker `0x841B8` disassembly (context; it does **not** call `0xF4EF4`) | `/home/shibbityshwab/rxmode/evidence/000841b8.key0124.asm.txt` |
| boot SMAC init chain-A / chain-B base stores | `/home/shibbityshwab/rxmode/evidence/000d1b68.chainA.asm.txt`, `…chainB.asm.txt` |
| `.ko` decompile (4,566 functions) | `/home/shibbityshwab/vendorassoc/ko25-dump.c` |

Regenerate:

```bash
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
# decompiler dump (TOOLING.md):
ghidra-headless /tmp/ghfw proj -import "$FW" \
  -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000 \
  -scriptPath "$PWD/tools/ghidra" -postScript DumpFuncs.java /tmp/ghfw/dump.c -deleteProject
# forced single-function decompile (vendorassoc DumpAt):
ghidra-headless /home/shibbityshwab/vendorassoc/ghfw proj -process FIRMWARE.bin -noanalysis \
  -scriptPath /home/shibbityshwab/vendorassoc/ghidra \
  -postScript DumpAt.java /tmp/rxmode-rxcfg.c 0xF4EF4,0xF4DEC
# instruction-level (mixed Thumb; rizin binds the base):
rizin -q -b 32 -a arm -e asm.bits=16 -e asm.arch=arm -m 0x40000 \
  -c 'e io.va=true; s 0xf4ef4; pd 40' "$FW"
# the device-base literals the init loads:
python3 -c 'import struct;f=open("'"$FW"'","rb").read();b=0x40000;print(hex(struct.unpack_from("<I",f,0xd20f4-b)[0]), hex(struct.unpack_from("<I",f,0xd20f8-b)[0]))'
```
