# REPORT - PD10: the wheel re-arm, `state[0xb]`, and the event-0x1F producer (the decode, the patch, the risk)

**Lane:** wifi-fw-wheel, 2026-11-28. **HOST-ONLY**: static decode, local build,
device-free KAT. No device contact, no fire. The Lead fires with
[FIRE-RECIPE.md](FIRE-RECIPE.md). Companions: [README.md](README.md),
[TABLES.md](TABLES.md), [PD10.recipe.json](PD10.recipe.json),
[tools/wifi_fw_wheel_re.py](tools/wifi_fw_wheel_re.py), [evidence/](evidence/).

Grades: **[V]** re-derived here from the pinned firmware by the committed tool
(387/387 `--selftest` PASS); **[V\*]** bench-measured by a committed fire
(quoted, never re-assumed); **[I]** inference; **[U]** needs a device read.
Firmware CPU address convention: **CA = file offset + 0x40000** of the pinned
`FIRMWARE.bin` (928,920 B, sha256 `7fc87e20…311b`); host RAM phys =
`CA + 0x406B8000`, device phys = `CA + 0x3B8000`. Base image: PD4 (sha256
`cfe24bfb…037b1`). Patch: **PD10** = PD4 + S1 + S2 + S5a + S5b, sha256
`b9642722…ee07`.

## 0. TL;DR - the three mission answers

1. **The wheel re-arm path, precisely.** The common-timer callback CA `0x4C6DC`
   (boot-installed as `[obj+0xC8C]` from the boot literal CA `0x49130` =
   `0x0004C6DD`) has three parts: the pre-gates, the `state[1]==3` **drive
   block** CA `0x4C752..0x4C774`, and the **shared tail** CA
   `0x4C778..0x4C79C`. The tail calls the VAP resolver CA `0x4AE7C` and exits
   at CA `0x4C77E` when it returns 0; it then tests `state[0xb]` and exits at
   CA `0x4C784` when the flag is 1; only then does it bump `state[0xd]` and
   call CA `0x4B120` -> CA `0x41594` (insert the state's node at
   `state+0x10` into the deadline wheel, head `CA 0x117FD8` in wheel
   `CA 0x117C00`) -> CA `0x405C8` (program the hardware channel from table
   CA `0x10E6BC`, countdown cap CA `0x1A36E`). The expiry action is
   boot-installed as `[state+0x18]` = CA `0x4B149` (literal CA `0x49128`);
   CA `0x4B148` bumps `state[8]`, publishes event 0x1F, and re-arms while
   `state[7] > state[8]`. **The event-0x1F sub-type alternates on `state[8]`:
   odd -> 3, even -> 2** - and the **sub-3 handler CA `0x4C082`/`0x4C246` is
   the firmware's per-slot beacon build/submit path**: `state[1]=3`, slot
   resolve CA `0x961E0`, frame build CA `0xA3A00`, submit CA `0xA6F14`,
   `[slot+0x14] |= 0x20`, `[slot+0x8c4] = state[0x34]`, `state[0x60]++`; its
   tail also calls the per-band **MAC/TX disable CA `0xBE294`**, so the
   vendor's sub-3/sub-2 pair is a **stage/reset + arm** pair. The sub-2 handler
   CA `0x4C344` runs the MAC start CA `0x4AF0C` (which early-returns at
   `state[1]==2`), CA `0x8F71C` and CA `0x4B88C`.
2. **Why S2 does not re-arm the wheel.** S2 neutralises the `state[1] != 3`
   branch at CA `0x4C750`, i.e. it opens the drive block only. The re-arm is
   **not** in the drive block - it is the shared tail after it, which S2 does
   not touch, and that tail has two independent exits (CA `0x4C77E`
   resolver-0, CA `0x4C784` `state[0xb]==1`). The drive block's own event post
   is sub-type 2, whose handler never sets `state[1] = 3`. So with S2 the drive
   runs (event-0x1F sub-2 traffic, a no-op MAC start, two per-VAP updates) but
   the wheel stays unarmed and the sub-3 that stages the beacon never runs.
3. **What `state[0xb]` is.** The per-band **link-timing-valid flag**, not a
   mode. Boot's band init stores 1 at CA `0x48E84` (with `r2=1` from
   CA `0x48E72`, zeroed only *after* the store at CA `0x48E86`). The only other
   writers are CA `0x4BF42` (=0) and CA `0x4BF52` (=1) inside the link-timing
   config CA `0x4BEC4`, whose only callers are the link/STA join path
   CA `0x5A458` / CA `0x5B358`. CA `0x4BEC4` computes three thresholds
   (1000·numerator/denominator from the config record `+0x24..+0x30`, or from
   the captured record at `state+0x50`), sets `state[0xb] = 0` iff
   `state[0x6c]` is inside all three, clears `state[0xc]/[0xd]/[0xe]`, and
   memsets `state+0x50` (the timing record is consumed). Semantics: *do not
   program a hardware deadline from a clock base that is not established inside
   the vendor's timing windows*. The vendor's AP-only path never calls
   CA `0x4BEC4`, so the flag stays 1 and the vendor wheel never arms. **PD10
   (S5a+S5b)** removes both tail exits, so the wheel is re-armed on every
   common-timer callback; the driver-id lane's evidence that band0's working
   wheel head is `band0 state+0x10` is the control that the insert/arm HAL
   itself works.

## 1. Inputs, method, and what this lane adds

| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…311b`; CA = file + 0x40000 |
| base | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, sha256 `cfe24bfb…037b1` (rebuilt by the KAT from the pinned blob + the committed `../wifi-irq-unmask/PD4.recipe.json`) |
| prior image | `/home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin`, sha256 `6414c5c4…eacc1` (rebuilt by the KAT from PD4 + `../wifi-fw-emission-patch/PD6-5G.recipe.json`) |
| patched | `/home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin`, sha256 `b9642722…ee07`, 928,920 B |
| builder | `../wifi-bench-tooling/tools/fw_patch_builder.py --fw <PD4> --allow-other-source --recipe-file PD10.recipe.json --deploy-name FIRMWARE.PD10.bin --build PD10` |
| disassembler | capstone 5.0.7 (Thumb) via `.provision-venv/bin/python` |
| bench inputs | 5G Fire A (2026-11-28 17:00, `build/evidence-bench-gates/2026-11-28-5g-fireA.txt`): A1 = `0x40066000`, helper pointer `0x010067A8`, slot0 = `0x27100064`, band0 control `0xdf`, state = `0x01000219`, CB9 firing, **P13 = 0**; the PD6 fire (15:30): P15a `state[0xb] = 0` |
| sibling lanes cited | `../wifi-fw-emission-patch` (PD6_5G + PART II), `../wifi-beacon-driver-id` (the cadence/emission model), `../wifi-beacon-state-0065`, `../wifi-beacon-fix-0065`, `../wifi-0127-interval-store` |

This lane re-derived the entire wheel/event chain from the pinned bytes (not
from the earlier reports). Three prior labels are corrected:

* CA `0x4B148` is the wheel **expiry action** (re-arm only, after the wheel
  fired), *not* the node insert. The insert is CA `0x4C79C` -> CA `0x4B120` ->
  CA `0x41594`.
* the callback tail's block is **gated twice** before the insert (the
  CA `0x4AE7C` resolver exit *and* the `state[0xb]` exit), so the fivererank's
  "the node insert gated on `state[0xb] != 1`" is half the gate set.
* the event-0x1F **sub-3** handler is not merely a state setter: it is the
  per-slot beacon **build/submit** plus a per-band **MAC/TX reset**
  (CA `0xBE294`) - the stage/reset half of a sub-3/sub-2 pair. This is why
  PD10 restores the **alternation** instead of forcing sub-3 forever.

## 2. The delivered path, instruction by instruction [V]

### 2.1 From the hardware timer to the callback

```
SMAC common timer IRQ 51 (band0) / 57 (band1) -> ISR CA 0xAEB80
  0xAEB8A  r3 = u32[status_window + 0xE8]; bit7 (after lsls #0x18) -> masked, return
  0xAEB92/9A  u8[obj+0xCB9]++          <- the bench discriminator (band1 fired ~10/s on Fire A)
  0xAEB9E  r3 = u32[obj+0x2BC]         <- the per-band event window (band1 0x40072000)
  0xAEBA6  r6 = u32[r3+0x2B8]          <- the hardware-owned 16-slot fire bitmap
  0xAEBB0  u32[status+0xE4] = 0x80     <- ack
  0xAEBB4  uxth r6, r6
  for i in 0..15 (r5): if bit i set:
      0xAEC3A  slot = u32[obj+0x150 + 4*i];  0xAEC42  slot == 0 -> log+skip
      0xAEBC8  id = u8[slot+5]
      0xAEBCA  r3 = u32[obj+0xC8C]      <- boot-installed callback
      0xAEBD4  blx r3                   <- CA 0x4C6DC(id, obj)
      0xAEBF6.. posts g2/id9             <- the host-visible dispatch proof
```

The callback pointer is installed by the boot band init: CA `0x48F0A` loads the
literal CA `0x49130` = `0x0004C6DD` and CA `0x48F0C` stores it at
`[slotobj+0xC8C]` [V]. The wheel action pointer is installed the same way: CA
`0x48EE6` loads the literal CA `0x49128` = `0x0004B149` and CA `0x48EEE` stores
it at `state+0x18` [V]. The id9 message is posted **inside** the per-slot
dispatch block: counting host-side `g2/id9` receipts during the fire proves the
callback itself was dispatched and run (the probe pack uses it).

### 2.2 The callback CA `0x4C6DC`: pre-gates, drive block, shared tail

```
0x4C6DC  chip = A4FC8(0, u8[bandobj+1]) -> 0x15CA08 + 0x1B68*band;  state = chip+0x14D0
pre-gates:
  0x4C738  state[0] bit3 must be set              (lsls #0x1c / bpl -> return)
  0x4C73E  CA 0x4BDB8(state): (state[0]&1) && state[1] != 0   (cbz -> return)
  0x4C746  state[0] bits 5..7 -> CA 0x4C7A0 (CA 0x4A4E4 path, not the AP path)
drive block (entered while state[1] == 3; S2 removes the ==3 test):
  0x4C768  CA 0x4C388(state): CA 0x41478(state+0x10)   <- remove the state timer node
  0x4C76E  r3 = 0
  0x4C772  state[8] = r3                                 <- event sub-type selector
  0x4C774  CA 0x4ADF8(state)                             <- publish event 0x1F (sub-2)
shared tail (both paths fall through here):
  0x4C778  mov r0,r5; 0x4C77A CA 0x4AE7C(chip)           <- the bound VAP resolver
  0x4C77E  cbz r0, 0x4C7AA                               <- EXIT #1  (S5a nops it)
  0x4C780  ldrb r3,[r4,#0xb]; 0x4C782 cmp #1
  0x4C784  beq 0x4C7AA                                  <- EXIT #2  (S5b nops it)
  0x4C78C  state[0xd]++                                 <- the insert counter (probe!)
  0x4C790  r1 = state[5]; 0x4C794 subs #0xC; 0x4C79C b.w CA 0x4B120
```

CA `0x4AE7C` is a *resolver with its own gate*: it requires
`u8[chip+0x12] == 1` (CA `0x4AE80/84/86`), then walks the chip's VAP list
(`u8[chip+i]` -> CA `0x961AE`), requiring `u8[vapobj+4] == 2`
(CA `0x4AED4`) and `u8[vapobj+0xe]` in 1..3 (CA `0x4AEDA/DE`), and returns the
object (CA `0x4AEE2`) or 0 [V]. **On the live boot this call returned a bound
VAP**: the 0x0242 sub-command-1 handler calls the same function at CA `0x4C5FA`
and proceeds to the MAC start only when it returns non-zero
(CA `0x4C60E`/`0x4C612`) - and `state[1] = 2` proves that MAC start ran
[V + V\*]. S5a therefore only removes the *possible* exit, it does not
change the live boot's behaviour; S5b removes the exit that the boot value (1)
would otherwise always take.

### 2.3 The insert and the hardware arm

```
CA 0x4B120(state, count):   0x4B128 bl CA 0x41594(state+0x10, count)
CA 0x41594(node, count):    lock wheel (CA 0x117C00, +0x3F4)
                            count == 0 -> -1
                            walk the list; the same node already present -> 0x100000 (dedup)
                            empty head: node[0] = count, node[4] = 0, node[0x10] = old head
                                        head [0x117C00+0x3D8] = node    (CA 0x117FD8)
                            0x415EE bl CA 0x405C8(wheel_ctl = CA 0x117FD8, node)
CA 0x405C8(ctl, node):      pick the channel entry from the 12-byte table CA 0x10E6BC
                            by the channel state word; delta = count - channel position;
                            clamp delta to CA 0x1A36E; countdown = delta * (0x9C40 or 0x6400);
                            program the channel base; set the channel enable bit
```

The node[0] count is `state[5] - 12` (CA `0x4C790/0x4C794`). The pre-start
CA `0x4C3FC` computed `state[5] = state[6] = interval/2 = 50` and
`state[7] = 2` for the live 100 TU interval [V], so the live insert count is
**38** (a valid positive count; the earlier "underflow" concern applies only to
a boot that never ran the 0x0242 pre-start). The dedup walk means the
callback's repeated insert of the same node is idempotent. The channel expiry
ISR CA `0x46938` walks the deadline list and calls the node action
(`[state+0x18]`) [V for the insert/arm code and literals; the channel-expiry
walk is cited from `../wifi-beacon-driver-id` §3.3].

### 2.4 The expiry action CA `0x4B148` and the event alternation [V]

```
CA 0x4B148(band):  bandobj = A4FC8(0, band); require state[1] != 0
                   state[8]++
                   CA 0x4ADF8(state)          <- event 0x1F, sub-type from state[8]&1
                   if state[7] > state[8]:
                      odd  tick: count = state[6] - state[9]
                      even tick: count = state[5] - state[8]
                      tail: CA 0x4B120(state, count)     <- the re-arm
                   else: stop (the tick budget is spent)
```

CA `0x4ADF8` builds the 6-dword event message: `msg[6] = 0x1F` (CA `0x4AE1E/28`),
`msg[0xd] = state[2]`, `msg[0xe] = state[3]` (the band identity),
`msg[0xf] = state[8]`, and **`msg[0xc] = 3 if state[8] & 1 else 2`**
(CA `0x4AE44..0x4AE52`), then posts through CA `0x102760`. The dispatch table
entry is CA `0x10CCB4` = `{key 0x1F, handler 0x0004C083}`. [V]

`state[7] = 2` live, so a wheel cycle is exactly **one odd tick (sub-3) + one
even tick (sub-2)**: sub-3 stages/resets the beacon, sub-2 re-arms the MAC.
The callback's tail sets `state[8] = 0` (CA `0x4C78E`) before each insert, so
the first tick after an insert is always the sub-3.

### 2.5 The event-0x1F sub-3 handler is the per-slot beacon build/submit *and* a MAC reset [V]

```
CA 0x4C082 (dispatched from CA 0x10CCB8):
  0x4C088  CA 0x409EA(msg)            <- validate + look up the per-band dispatch record (r6)
  0x4C092  CA 0xA4FC8(msg[0xd], msg[0xe]) -> the band object (r4); state = r4 + 0x14D0
  0x4C0EA  r3 = msg[0xc]; cmp #3; bne CA 0x4C344     <- sub-2 branch
sub-3 (CA 0x4C246):
  0x4C24A  state[1] = 3                                  <- the drive state
  0x4C24C  CA 0x961E0(vapctx)                            <- per-slot resolve / VAP step
  0x4C260  if u8[dispatch+0x5C0] == 2 -> busy: CA 0xBE294 + state[0x60]++
  0x4C286  else fill the build record: [ctx+0x520] = [vap+0x10] (the interval),
           [ctx+0x524], [ctx+0x552] = u8[vap], [ctx+0x554] = [vap+0x4B0],
           [ctx+0x558] = vap+0x834
  0x4C2B8  r3 = [slot+0x14]; 0x4C2BA orr #0x20; 0x4C2BE str       <- arm the per-slot beacon
  0x4C2C4  r1 = u16[state+0x34]; 0x4C2CA r3 = [slot+0x8C4]; 0x4C2CE bfi r3,r1,#0,#0x10;
  0x4C2D2  str                                                   <- the per-slot TBTT interval
  0x4C2EC  dispatch+0x5C0 = 2 (busy)
  0x4C308  CA 0xA3A00(bandobj, vapctx, build_record, state+0x28, ...)  <- build the frame
  0x4C32E  CA 0xA6F14(bandobj, build_record, ...)                 <- submit it to the queue
  0x4C332  dispatch+0x5C0 = 1 (ready); [ctx+0x5C4] = 0
  0x4C276  r0 = [vap+0x4B0]; 0x4C27A CA 0xBE294(r0)              <- the per-band MAC/TX DISABLE
  0x4C282  state[0x60]++                                          <- the build counter
sub-2 (CA 0x4C344):  CA 0x4AF0C(bandobj, state) (early-returns at state[1]==2)
                      CA 0x8F71C([vapctx+0x4B8]); if state[0xd] <= 8: CA 0x4B88C
```

CA `0xA3A00` is the firmware's management-frame builder (other callers
CA `0x63FC2`/`0x64046`, CA `0x96FC0`, CA `0xA6FF2`); CA `0xA6F14` is the
per-slot queue submit (it checks `[ctx+0x34] != 0`, resolves
`u8[ctx+0x32]` = the slot, and hands the frame to the queue) [V].
CA `0xBE294` is the **per-band MAC/TX disable** [V]: for band1 it writes 0 to
`0x40114500` and clears bits 0/3/5/12 of the SMAC enable `0x4010C220`; for
band0 it writes 0 to `0x40110500` and clears the low nibble of the MAC enable
`0x40108214`; it also clears the band's MAC-start bit (`0x4011080C` /
`0x4011480C`) and calls CA `0xF4504(_, 0)`. The point is decisive for the
patch choice: **sub-3 alone leaves the band's MAC disabled**; the vendor's
design needs the following sub-2 (MAC start CA `0x4AF0C`, which ORs
1/8/0x20/0x1000 back into `0x4010C220`) to re-arm it. `state[0x60]` is the
host-observable "sub-3 ran" counter, `state[0xd]` the "tail re-armed" counter.

### 2.6 The answer to "why does the S2-patched drive block not re-arm the wheel?"

Because **the re-arm is not part of the drive block**. The drive block ends at
CA `0x4C774` (the event post); the re-arm is the following shared tail, and
that tail is gated by two exits S2 does not touch. The drive's own event is
sub-type 2 (state[8]=0), whose handler is the MAC-start/no-op + per-VAP update
path, which never sets `state[1] = 3`. So S2 produces event-0x1F traffic but
cannot produce the drive state and cannot arm the wheel that would produce the
sub-3. The bootstrap is circular: sub-3 requires a wheel expiry; a wheel expiry
requires an insert; the insert requires the callback tail's two exits (and a
channel that arms). **PD10 removes exactly those two exits**; if the tail then
runs, the wheel ticks, sub-3 stages the beacon, and sub-2 re-arms the MAC.

### 2.7 `state[0xb]`: every writer, and the semantics [V]

| writer | CA | value | context |
| --- | ---: | ---: | --- |
| boot band init | `0x48E84` | **1** | `r2 = 1` at CA `0x48E72`, zeroed only after the store at CA `0x48E86`; runs for every band |
| link-timing config | `0x4BF42` | 0 | inside CA `0x4BEC4`, `state[0x6c] <= all three thresholds` |
| link-timing config | `0x4BF52` | 1 | inside CA `0x4BEC4`, otherwise |
| (message builders, not the state) | `0x4BA54`, `0x4BA7E`, `0x4BAA4` | - | the message buffer stores at disp `#0xb` in the CA `0x4BAxx` builder (excluded by context) |

CA `0x4BEC4(chip, cfg, fp)` [V]: pre-gate CA `0x4BDB8`; with `fp == 1` it reads
the config record (`+0x24` denominator, `+0x28/+0x2C/+0x30` numerators) and
computes `threshold = 1000·num/den` (CA `0x4BF00..0x4BF14`); with `fp != 1` it
computes the same three thresholds from the captured record at `state+0x50`
(CA `0x4BFB6..0x4BFDE`). It then sets `state[0xb] = 0` (CA `0x4BF42`) and
clears `state[0xc]` (CA `0x4BF44`), tests `state[0x6c]` against the three
thresholds (CA `0x4BF40/48/4C`) and sets `state[0xb] = 1` on any overflow
(CA `0x4BF50/52`), then zeros `state[0xd]/[0xe]` (CA `0x4BF94/96`) and memsets
`state+0x50, 0x10` (CA `0x4BF8C..0x4BF9E`). Its **only two callers are
CA `0x5A458` and CA `0x5B358`** - the per-link/STA join path [V] (called with
`r2=1` at CA `0x5A452`/`0x5A456` in the AP-connection branch).

**Semantics [I, strongly supported]:** `state[0xb]` is the per-band
"link-timing valid" flag. `1` = the band's current timing value `state[0x6c]`
is not established inside the vendor's three link-timing windows, so the
deadline wheel must not be armed (the wheel programs a hardware countdown from
a relative count using the time base). `0` = the timing record was validated;
the wheel may re-arm. It is **not** a mode and **not** per-VAP: each band has
its own chip (`0x15CA08 + 0x1B68*band`) and state (`chip + 0x14D0`), and the
flag lives there. The AP-only path never calls CA `0x4BEC4`, which is why the
vendor's own wheel never starts on an AP-only boot.

**The Fire A anomaly.** The PD6 fire read P15a `state[0xb] = 0` [V\*]. The
static model says a boot starts at 1. Either (a) something on that boot called
CA `0x4BEC4` (a scan/STA attempt), (b) the read hit a different base (band0's
state is at host phys `0x40815ED8`, band1's at `0x40817A40`), or (c) the probe
read the wrong byte of the word. PD10 does not depend on which: S5b removes the
exit either way. The fire reads **both** bands' flags, the link-timing record,
the `state[0x6c]` value and the wheel head to settle it.

## 3. Question 2 - the patch candidates, ranked; the one shipped

| rank | candidate | site | change | verdict |
| ---: | --- | --- | --- | --- |
| **1** | **S5a + S5b - remove the callback tail's two exits** | CA `0x4C77E`, CA `0x4C784` (files `0xC77E`, `0xC784`) | `cbz` -> `nop`, `beq` -> `nop` (**4 bytes vs PD6_5G**) | **SHIPPED.** With S2 the drive block runs at the live `state[1]=2`; the fall-through now reaches CA `0x4B120`, so the deadline wheel re-arms every common-timer callback (the callback rate) and the vendor's sub-3/sub-2 **stage/arm alternation** runs. Minimal, additive, and it preserves every vendor semantic (the event sub-type selector and the drive block are untouched; the resolver call still runs; the insert is deduped and idempotent). The Fire-A datum `state[0xb]=0` makes S5b inert on that boot, and the [V] 0x0242 evidence makes S5a inert too - i.e. the patch cannot make the live boot worse; it only removes the exits that would block the insert |
| 2 | S5b alone | CA `0x4C784` | `beq` -> `nop` (2 bytes) | inert if the live flag is 0 (the PD6 fire datum); keeps the resolver exit. Not shipped alone because it cannot re-arm if either gate is live |
| 3 | S6 - force the drive block's event to sub-3 | CA `0x4C76E` | `movs r3,#0` -> `#1` (2 bytes) | **REJECTED**: sub-3 is the stage/**reset** half (CA `0xBE294` disables the band MAC); forcing it forever means the sub-2 that re-arms the MAC (CA `0x4AF0C`) never runs from the drive, and the working band would be left with a disabled MAC if its wheel is not re-arming. It also inverts the vendor's intended alternation |
| 4 | the event dispatch table / key | CA `0x10CCB4` | - | **refuted**: the entry is correct `{0x1F -> 0x0004C083}` (asserted); nothing to patch |
| 5 | the ISR dispatch force | CA `0xAEBB4` | `uxth r6,r6` -> `movs r6,#1` (force slot-0 dispatch every fire) | only if the fire shows the callback never runs (`state[0xd]` and `state[0x60]` static **and** the host-visible g2/id9 count 0); riskier (both bands, every fire, may double-dispatch on the working band). Staged as **S7**, not built |
| 6 | force `state[1] = 3` at the MAC start | CA `0x4B05C` | `movs r3,#2` -> `#3` | **rejected**: CA `0x4AF0C`'s already-started guard is `cmp #2` (CA `0x4AF2C`), so a state of 3 re-runs the whole SMAC arm on every event -> a bounce loop |

**Why S5a+S5b is the minimal fail-safe one.** It is the only candidate that
(a) restores the vendor's own cadence rather than inventing a path, (b) leaves
every vendor semantic intact (no event-type inversion, no state forcing), and
(c) is provably inert on the live boot if its gates already pass (the resolver
returned non-zero in the 0x0242 path; the flag read 0 on the PD6 boot) - so the
only new behaviour it can produce is the one the vendor intended. Its residual
dependency is the wheel insert/arm HAL: the deadline wheel's channel arm is the
one part of the chain this lane did not fully re-derive (cited from
`../wifi-beacon-driver-id` §3.3); the fire's `state[0xd]` vs wheel-head vs
`state[0x60]` probes separate "tail re-armed" from "wheel fired".

## 4. Question 3 - the build, the artifact, the KAT

* **Built** with the bench builder from the **PD4 base**
  (`--allow-other-source`, the documented override for a non-vendor base):
  `FIRMWARE.PD10.bin`, 928,920 B, sha256
  `b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07`;
  `--verify`, `--verify-manifest` and full-image compare all PASS
  ([evidence/build.txt](evidence/build.txt), [evidence/verify-artifact.txt](evidence/verify-artifact.txt)).
* **Diff discipline:** PD10 differs from PD4 at exactly 8 bytes
  (`0x1F556`, `0x1F557`, `0xC750`, `0xC751`, `0xC77E`, `0xC77F`, `0xC784`,
  `0xC785`) and from PD6_5G at exactly 4 bytes (`0xC77E/7F`, `0xC784/85`).
  Entry words `0x00..0x07`, the reserved exception-record area `0x08..0x4F`,
  the live handler table `0x50..0xFFF` and both PD4 base windows
  (`0x916A+4`, `0xC8240+64`) are byte-identical to PD4 [V].
* **KAT** [tools/wifi_fw_wheel_re.py](tools/wifi_fw_wheel_re.py) `--selftest`:
  **387/387 PASS** ([evidence/kat.txt](evidence/kat.txt)). It rebuilds PD4
  from the vendor blob + the committed PD4 recipe and PD6_5G from PD4 + the
  emitted PD6-5G recipe (both sha256-pinned), then PD10 from PD4 + this lane's
  recipe; asserts the four segments' source bytes/sha16/patched bytes and
  decoded semantics; asserts **every** instruction of the wheel path, the
  event publisher, the sub-2/sub-3 handler, the MAC disable CA `0xBE294`, the
  MAC start, the pre-start and the link-timing config; asserts the
  literal/table pins, the BL/BLX call censuses, the `state[0xb]` writer
  census, the protected-area invariants and the probe-pack addresses. It never
  emits vendor bytes and never writes an image.

## 5. Risk assessment

| change | blast radius | risk | mitigation |
| --- | --- | --- | --- |
| **S5a** CA `0x4C77E` | the callback tail, both bands. The tail no longer exits on a 0 resolver result. | **low** - on the live boot the resolver returned a bound VAP (the 0x0242 path), so live behaviour is unchanged; a failed resolver now proceeds to the insert, and the dedup/arm path handles the node; the expiry action itself still requires `state[1] != 0` (CA `0x4B16E`), so an unstarted band cannot run sub-3 | the fire re-reads the A3/A4 VAP/interval controls; abort on a page/mask anomaly |
| **S5b** CA `0x4C784` | the callback tail, both bands. The tail no longer exits on `state[0xb] == 1`. | **low** - if the flag is 0 (the PD6 fire datum) this is a no-op; if it is 1, the wheel arms on an AP-only band for the first time - which is exactly the vendor path the flag was guarding for a *link* (STA) timing reason, not an AP reason | the fire reads both bands' flags; abort on an AP-ENABLED regression or a page/mask anomaly |
| S1 + S2 (carried) | unchanged from PD6_5G | low | the PD6-5G fire already applied them cleanly (golden:1/mask 0, AP-ENABLED) |
| **all** | 8 bytes in an otherwise byte-identical PD4 image | low | full-image verify + manifest pin; no protected area, no base-window overlap, no length change |

**Rejected alternatives** (decoded, not shipped): the six rows of §3; plus
"patch the fire bitmap slot" (hardware-owned, `../wifi-beacon-driver-id` [V
negative]) and "patch the `0x40101220/0x40101208` resume consumer" (the words
are consumed by hardware; the host write is dropped - `../wifi-beacon-driver-id`
§4).

## 6. What the fire must show, and what each outcome means

PASS = **P13 sees `cudy-ap-test-5g40` on channel 40 (5200 MHz)**. The decision
instruments are read-only and ordered in [FIRE-RECIPE.md](FIRE-RECIPE.md):

| probe | expected if S5 works | if not |
| --- | --- | --- |
| `state[0xd]` band1 (insert counter, host phys `0x40817A4D`) | advances (double sample >= 5 over ~1 s) | static -> the tail did not reach CA `0x4B120` |
| `state[0x60]` band1 (sub-3 counter, `0x40817AA0`) | advances after a short delay (the wheel tick) | static -> the wheel inserted but never fired, or the sub-3 never dispatched |
| wheel head (`0x407CFFD8`) | a band1 node (= `state+0x10`) or 0 (between cycles) | a stuck band1 node -> the arm/expiry path is stalled |
| P1 `0x4010C220` band1 (`0x404C4220`) | `0x1039` at rest; may transiently drop while a sub-3 runs (CA `0xBE294` clears bits) then recover via sub-2 | permanently dropped -> sub-3 ran but sub-2 did not re-arm: the stage/arm pairing is broken |
| g2/id9 count (host) | > 0 (~10/s if the callback fires) | 0 -> the callback is not dispatched: fire **S7** next |
| `state[1]` band1 | 2 or 3 (the drive/sub-3 transition) | 0/1 -> the band never started (boot anomaly: re-fire) |
| CB9 band1 (`0x4082E6D0`) | advancing ~10/s | static -> the common timer is dead (not a patch question) |
| P13 | the beacon | 0 -> record and hand the decision row to the next lane |

Decision table (full form in the recipe): `state[0xd]` advancing + `state[0x60]`
advancing + P13 PASS -> done. `state[0xd]` advancing + `state[0x60]` static ->
the wheel insert runs but the expiry/arm does not: the residual is the wheel
HAL / channel arm (a host-timer lane). `state[0xd]` and `state[0x60]` static
with the id9 count 0 -> the callback is not dispatched: **S7** next.
`state[0xd]` advancing + `state[0x60]` advancing but P13 = 0 ->
the beacon is staged/submitted and the MAC pair runs, so the residual is
downstream of the submit (frame content/queue/MAC TBTT): capture the build
returns and the G16/G17 lines, hand to a delivery/TX lane, do not patch blind.

## 7. Honest unknowns (the fire settles them)

* **[U] whether the band1 callback is dispatched at all.** CB9 proves the IRQ;
  the dispatch needs a bit in the hardware-owned bitmap, and the id9 message is
  posted inside the dispatch block - the host-visible id9 count is the clean
  discriminator.
* **[U] the live `state[0xb]` for band1** (PD6 fire read 0; static boot value
  1). Both bands are read, plus the link-timing record and the wheel head.
* **[U] why the Fire A helper value `0x010067A8` appeared to have
  `helper[3] = 1`**: the A3 procedure prints the helper *pointer* first; the
  helper *bytes* come from the second read (`0x406B8000 + H`). If Fire A
  recorded only the pointer word, the PD6B authorisation (`helper[3] != 2`) is
  not established - but it no longer matters: the interval is already correct
  in slot0 [V\*], so S3 is not carried and PD10 does not depend on it. The new
  recipe re-reads both.
* **[I] the exact hardware-channel identity the insert arms** (the wheel HAL is
  decoded as far as the insert/arm/limit code and the driver-id lane's channel
  table; the expiry walk is cited, not re-derived here).
* **[I] that the sub-3 handler's frame is the beacon** (it is the
  management-frame builder + the per-slot queue submit + the per-slot TBTT
  interval programming; the final proof is P13).

## 8. Reproduction

```
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-fw-wheel/tools/wifi_fw_wheel_re.py
$PY $T --selftest     # 387/387 PASS, exit 0 (device-free KAT)
$PY $T --decode       # = evidence/decode.txt
$PY $T --tables       # = evidence/tables.txt
$PY $T --verify-artifact /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin
```

The pinned firmware is local and uncommitted (`--fw` overrides the path). The
tool never writes a patched image into a git repository and never emits vendor
firmware bytes; the recipe carries only offsets, window hashes and OUR patch
bytes.
