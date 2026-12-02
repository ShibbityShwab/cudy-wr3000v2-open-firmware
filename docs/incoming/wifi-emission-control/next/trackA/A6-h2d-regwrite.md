# A6 — H2D key 0x014D ("generic register write"): end-to-end grammar, vendor write census, verdict and bench-probe proposal

**Agent:** a6-014d (TrackA-6, task-16). **Date:** 2026-12-02. **Mode:** host-only static
analysis — no device contact of any kind, no git, no writes outside `next/trackA/`.
**Deliverable path:** `opensource/docs/incoming/wifi-emission-control/next/trackA/`.
Note: machine-readable claims are in **`A6-claims.json`** (A1 already owns
`next/trackA/claims.json`; this lane did not overwrite another agent's file).

## Pins (all verified this session)

| artifact | pin |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`; **CA = file offset + 0x40000** |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` 3,564,728 B sha256 `de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521` (ET_REL, symbols); Ghidra dump address = module address + 0x10000 |
| vendor debug module | `rootfs-2.5.24/lib/modules/5.10.201/wifi_debug.ko` sha256 `eea98b94fcfff7faac08f475621417055f17ceb4821923cd2bcb5623c7da47a9` (also `lib/hisilicon/ko/wifi_debug.ko` sha256 `b5111503289a2732b24382aeb7253122abb68e9c364d39366c3258c290ef1995`, the one the init scripts insmod — symbol addresses below are identical in both) |
| 2.4.15 vendor tree | `rootfs-2.4.15/lib/hisilicon/ko/hi5622v100_wifi.ko` sha256 `22fa789a3d431f49f9c52c76c402e5740d1d14118b5e47a347f2cc247532c7d2`; same reg_write family at 0x15F214 / 0x12B278 |
| our driver tree | `/home/shibbityshwab/stockparity/tree` (read-only for this lane) |
| evidence | `next/trackA/evidence/a6/` (pins, mnemonics-only disassembly, KAT output, censuses) |
| tools | `next/trackA/tools/a6_regwrite_frame.{h,c}`, `a6_regwrite_kat.c`, `a6_regwrite_run.sh` |

Grades: **[V]** re-derived here from a named pinned artifact with a regeneration command;
**[V\*]** committed project datum re-cited (file+section); **[I]** inference; **[U]** unknown.

---

## THE ANSWER (one paragraph)

Key **0x014D is a real, fully decoded host->firmware generic 32-bit register/memory write**, but
**it is not the missing host-side RX-config lever and it does not explain Mode B.** The firmware
side is end-to-end recovered: HCC group 0 / message id 1 -> handler CA **0x43D58** (the same
config-event dispatcher that services our accepted 0x0000/0x0127 posts) -> key lookup in
table A (CA 0x10C23C, 217 x 8 B) -> entry **[105] key 0x014D -> worker CA 0x42284** -> the worker
parses an **ASCII text body of the form `soc|mac|phy <hex-addr> <hex-value>`** (space-delimited;
all three group words are accepted and equivalent) and executes `u32[addr] = value` at CA
**0x4237A**, gated only on the module-context device pointer `[ctx+0x4B0] != 0` and a 4-byte
alignment test. The vendor **host** side is equally clear: the only sender is
`hmac_config_reg_write` **0x15FA88** (key 0x014D, body passed through verbatim), which has **zero
direct call sites** in the 3.56 MB module — it exists only as an exported symbol and as a
function pointer in an .rodata WAL command table; its sole stock user is the optional
**debug/factory module `wifi_debug.ko`** (private command string `"regwrite"`,
`wal_hipriv_reg_write` 0x13320 -> WAL cfg event cmd 0x014D), which is loaded only when
`/etc/hi_version` contains `"turbo"` (the pinned stock rootfs has none) or in factory mode, and
**no stock script or binary in either the 2.5.24 or the 2.4.15 rootfs ever issues `regwrite`.**
So the vendor's normal AP path never writes MAC RX-filter/class state through 0x014D, which means
the vendor AP that does deliver the unicast auth does so **without** this primitive: 0x014D cannot
be the state our image is missing. What it **is** — and what this lane delivers — is a previously
undecoded, genuinely new **bench instrument**: the only host->firmware path that can write the
MAC band blocks (0x4004xxxx/0x4006xxxx), the RC config window (0x40000280-0x40000300 incl. the
class field at 0x400002CC) and the live bank 0x40050000, exposed under a hard allowlist with exact
wire bytes below. Verdict in one line: **grammar = YES, vendor normal-path lever = NO, controlled
probe lever = YES (bench-only).**

---

## 1. Dispatch chain, end-to-end

### 1.1 Carrier and firmware registration [V + V\*]

The key rides the ordinary **g0 id 1** config-event frame (the same carrier our driver already
posts; see `h2d_frames.h`: HCC header 12 B | 8-B token | u16 key | u16 len | body | 4-B tail).

* The committed firmware H2D receive-table catalogue maps `(group 0, id 1) -> CA 0x43D59`
  (`h2d_catalogue.inc`, `h2d_fw_handlers` entry `{ 0, 0x01, 0x00043d59u }`) **[V\*]**, and the
  pointer word `0x00043D59` is present at **CA 0x10CD0C** in the image **[V]**.
* CA 0x43D58 is the g0/id1 dispatcher. Decoded from FIRMWARE.bin
  (`evidence/a6/fw-dispatcher-g0id1-0x43d58.dis`) **[V]**:
  - `0x43D6C: bl 0x409EA` -> message context `ctx` (`FUN_000409EA` validates the msg pointer and
    the header slot/class fields, `FUN_000408F8` returns the context);
  - `0x43D72/0x43D74: ldrb r1,[ctx+3]; movs r0,#0; bl 0xFE578` -> `module_ctx =
    FUN_000fe578(0, hdr[3])`; **hdr[3] (field B) is the module/context index**; zero -> log 0xA1E
    and reject;
  - `0x43D90: ldrh r2,[ctx+0x14]` -> the **key is u16 at payload+8**;
  - loop 1: table A base `0x0010C23C` (literal at CA 0x43E18); `cmp.w r3,#0x6C8` (217*8 B);
    compare `u16[entry]` with the key; loop 2: table B base `0x00103BF8` (literal at 0x43E1C);
    `cmp.w r3,#0x2C0` (88*8 B) — both layouts are `{u16 key; u16 pad; u32 worker}` **[V]**;
  - found: `0x43DCE: ldr r3,[entry+4]` (worker pointer; Thumb bit set); null -> log 0xA36;
  - call: `0x43DEC: add r2,ctx,#0x18` (body pointer = payload+0x0C), `0x43DF0: ldrb r1,[ctx+0x16]`
    (length byte = payload+0x0A low byte), `0x43DF2: blx r3` with r0 still `module_ctx` — so the
    worker signature is `worker(module_ctx, u8 len, const char *body)` **[V]**;
  - a non-zero worker return is logged (log id 0xA3F, key + field B) and the dispatcher returns
    0x3E8; a zero return is silent (no D2H response). Unknown key -> log 0xA2C, return 0x3E8.

### 1.2 Table entries for the read/write pair [V]

`evidence/a6/fw-tables-key014c-014d.txt` (re-derived by reading the image at CA 0x10C23C):

| table A index | key | worker (Thumb) | function | meaning |
| --- | --- | --- | --- | --- |
| A[104] | **0x014C** | 0x0423A9 | CA 0x423A8 | `reg_info` — **read/dump** (logs a memory range) |
| A[105] | **0x014D** | 0x042285 | CA 0x42284 | `reg_write` — the **store** decoded here |

The host-side naming matches: `hmac_config_reg_info` @0x15FA2C sends key **0x14C**
(`mov r1,#332 ; 0x14c`), `hmac_config_reg_write` @0x15FA88 sends key **0x014D**.
This also corrects the verifier's attribution (see sec. 6): the `phy2g0..mac5g4` name literals
belong to the **0x014C** worker (0x423A8), not to 0x42284.

---

## 2. The body grammar (worker CA 0x42284) [V]

Full mnemonics: `evidence/a6/fw-worker-0x42284-key014d.dis`; helpers in
`fw-helper-strtok-0xc1dc0.dis`, `fw-helper-parse-0x4bcfe.dis`, `fw-helper-strtoll-0x406f6.dis`,
`fw-helper-16-print-0x814c0.dis`.

### 2.1 Tokens

* Body is a NUL-terminated ASCII string, tokenized with `strtok_r` (helper CA 0xC1DC0) using the
  single-byte delimiter string `" "` at CA **0x1040D8**.
* Token 1 is compared by `memcmp` (helper CA 0x103A40, length = `strlen(token1)+1`, helper
  strlen CA 0x1039E0) against the exact lowercase literals at CA **0x1040DA "soc"**, **0x1040DE
  "mac"**, **0x1040E2 "phy"**, **0x1040E6 "16"**. Matching is exact (uppercase is refused, and the
  comparison includes the NUL, so a prefix is not accepted).

### 2.2 Grammar table

| token 1 | accepted form | action |
| --- | --- | --- |
| `soc`, `mac`, `phy` | `<grp> <hex-addr> <hex-value>` (3 tokens, single spaces) | **write** `*(u32*)addr = value` |
| `16` | `16 <label> <hex-addr> <hex-value>` (4 tokens) | helper CA **0x814C0** only **logs** (ids 0x68D odd-addr / 0x692 pair / 0x698 no-device); **no store** |
| anything else | 4-token stream where token 2 is discarded, token 3 is the address, token 4 the value | same write path (undocumented quirk; our builder never emits it) |

* **Address/value encoding:** both parsed by CA 0x4BCFE -> CA 0x406F6, a full 64-bit `strtoll`
  with **base 16** passed in r2 (0x4BCFE skips leading spaces, handles one leading `-`). A `0x`/
  `0X` prefix is accepted; the low 32 bits of the result are used (the store is a 32-bit
  `str r2,[r3]`). Negative values wrap to two's complement in the low word.
* **Group semantics:** none. The group token is only validated; `soc`, `mac` and `phy` are
  **byte-for-byte equivalent** and the address is absolute (no per-group base table in this
  worker). Whatever target the text names is what gets written.
* **Alignment:** `(addr & 3) == 0`, else log id **0x677**, **no write**, return 0.
* **Device gate:** `[module_ctx+0x4B0] != 0` (the module's runtime device object), else log id
  **0x672**, **no write**, return 0. This is the same field the accepted `set_mac` worker
  0x840B4 reads at `0x84116` before writing the SMAC chain registers — see sec. 3.
* **The store:** CA **0x4237A** `str r2,[r3]` (32-bit); log id **0x67C** before it. Return 0.
* **Error paths:** missing/short token stream -> return **0x8B2D** (the generic firmware
  "malformed" code); refused writes return **0** with only a firmware log line (the host never
  sees a per-write NAK — the dispatcher has no D2H response for this key).
* **Length caveat:** the worker does **not** use the len argument; it relies on the NUL inside the
  copied body. A host that sends `len` without the NUL lets `strtok_r` read past the payload. The
  vendor's own userspace wrapper (`wifi_debug.ko`) therefore sends `strlen+1`; the builder here
  always includes the NUL in `len`.

### 2.3 Worked body examples

```
mac 0x400420f4 0x00000200      -> u32[0x400420F4] = 0x00000200   (band-0 chain pair B word 0)
mac 0x400420f8 0x68693501      -> u32[0x400420F8] = 0x68693501   (band-0 chain pair B word 1)
mac 0x400002cc 0x00000200      -> u32[0x400002CC] = 0x00000200   (RC class field = 1, bits 9:12) [hypothetical; NOT allowlisted in v1]
16 lbl 0x400420ec 0x00000200   -> print-only (no write)            [curiosity: the "16" path]
```

### 2.4 Why the address is a *device* address

The firmware's own chain-pair writer CA 0xBD038 computes
`base = u32[bandctx+0x2A0]` and stores `[base + idx*0x80 + 0xEC]` / `[base + 0x80*idx + 0xF0]`
(`evidence/a6/pair-writer-0xbd038.dis` lines at 0xBD08C-0xBD0B0) — i.e. the firmware CPU writes the
MAC band block directly at those addresses. The same holds for the RC window 0x40000280-0x40000300
that the SMAC RX-init template packer loads (Track B1: packer CA 0x46F84 + getter CA 0x40D60).
So a 0x014D write of `0x400420F4`/`0x400002CC` from the firmware lands on the real MAC/RC device
registers. Conversely the same primitive can write the **firmware image/RAM** (CA range
0x40000-0x122C98 is below 0x40000000) — that is why sec. 8's allowlist is not optional.

---

## 3. Reachability from our driver [V + I]

* Same carrier: our accepted ladder already posts g0/id1 config events (0x0000 set_mac, 0x0064,
  0x0069, 0x0073, 0x0124, 0x0127, 0x015D, 0x0065). Those frames are serviced by the *same*
  dispatcher CA 0x43D58 (catalogue) and therefore by the same generic table-A lookup — a new key
  0x014D needs no new registration/ACK state **[I, high]**.
* Field B: set `hdr[3]` to **the AP VAP's module/ctx index — the same value the accepted line's
  existing posts carry** (the driver prints it as "field B=" in its dmesg lines; the stock capture
  mapped chip 7 to the first 2.4 GHz AP VAP, A2-captures sec 2.2). The canned ladder's
  `H2D_CTX_USER` is 4 (`h2d_send_logic.h`); the builder takes it as a parameter and refuses
  > 0x12 (module-table bound, same bound as `hi5622_vap_set_mac.h`).
* The `[ctx+0x4B0]` gate is **already proven non-NULL on our boot**: the accepted `set_mac`
  worker 0x840B4 loads `ldr.w r0,[r5,#0x4b0]` at 0x84116 and its writes demonstrably land (the
  chain pairs are programmed on the good boots — MASS correction 1 / V-B1). A 0x014D post from
  the same dispatcher path therefore reaches the store **[V for the gate being live; I for the
  new key specifically]**.
* Host-side proof is only partial: posting the frame proves the mailbox accepted it, not that the
  write happened. The firmware logs id 0xA3F only on a non-zero worker return; the success path is
  silent, and a gated refusal is silent apart from 0x672/0x677. The bench must therefore judge by
  the *observable* RX behaviour, or by re-reading the register from the host BAR0 (read-only).

---

## 4. Vendor host write census (the decisive census)

### 4.1 Senders, callers, timing

| # | site (pinned 2.5.24 module) | what it does | references in the whole module | when |
| --- | --- | --- | --- | --- |
| 1 | `hmac_config_reg_write` **0x15FA88** | `hmac_config_send_event(vap, key=0x14D, len, body)`; body copied raw (no NUL appended) | **zero direct call sites**; 2 relocations only: the WAL thunk JUMP24 and the `__ksymtab` export ABS32 | never in the normal path |
| 2 | `wal_config_reg_write` **0x12B6B8** | 1-instruction tail thunk -> 0x15FA88 | 1 relocation: function pointer in the .rodata WAL command-handler table at `.rodata+0x8A10` (adjacent handlers carry host-side ids; write entry id 0x29D, info entry id 0x14D). Consumer `wal_recv_config_cmd` @0xFD80C exists but was not line-decoded (not needed: no caller) | on an explicit private/WAL command only |
| 3 | `wal_config_reg_info` **0x12B6B4** | tail thunk -> `hmac_config_reg_info` 0x15FA2C (key **0x14C**, the read/dump sibling) | .rodata table pointer | debug only |
| 4 | `wifi_debug.ko: wal_hipriv_reg_write` **0x13320** | builds `{u16 cmd=0x014D; u16 inner_len=strlen+1; text+NUL}`, `wal_send_cfg_event(vap, wait=1, strlen+5, hdr)` (WAL carrier); error logs `{wal_hipriv_reg_write::...}` | registered under the user-visible private command string **"regwrite"** (`.rodata.str1.4` file offset 0x3EB74); sibling `wal_hipriv_reg_info` 0x1343C uses cmd 0x14C | only if userspace sends the private "regwrite" command |

Evidence: `evidence/a6/vendor-regwrite-census.txt`, `ko-hmac_config_reg_write-0x15fa88.dis`,
`ko-wal_config_reg_write-0x12b6b8.dis`, `debug-wal_hipriv_reg_write-0x13320.dis`,
`debug-regwrite-strings.txt`, `ko-rodata-walcmd-table.txt`. All three symbols also exist in the
2.4.15 vendor module (`rootfs-2.4.15-regwrite-census.txt`), same topology.

The body the vendor host would put on the wire is the same text grammar the firmware parses; the
construction below is decoded from 0x13320: copy the text to a stack buffer, NUL-terminate at
`len`, store `cmd=0x014D` at body+0, `inner_len=len+1` at body+2, then
`wal_send_cfg_event(vap, 1, len+5, &body)`. Note this WAL path wraps the text in an extra 4-byte
`{cmd,inner_len}` header; the g0/id1 `hmac_config_send_event` path (paths 1/2) passes the text raw
(payload+8 = key, +10 = len, +12 = text). Our driver can use the simpler g0/id1 form.

### 4.2 Can it express the mission's registers? Yes — but the vendor never asks it to

The write target is an absolute 32-bit text address with no group mapping (§2.2), so the
primitive *can express* every block in the task: band0 MAC 0x4004xxxx incl. 0x40042000 (mode
words +0x50/+0x54, chain pairs +0xEC..+0xF8), band1 0x40062000, RC config 0x40000280-0x40000300
incl. the class field at 0x400002CC, and the live bank 0x40050000. **But the census above shows
the vendor host never emits it in the normal path**, so this capability is never used to program
the stock RX state:

* no boot init, VAP add, AP start or runtime code calls `hmac_config_reg_write` /
  `wal_config_reg_write` / `wal_hipriv_reg_write` (zero call sites; the only references are
  export/table registration);
* the debug module that exposes it is not loaded in a normal boot (turbo gate) and no stock
  userspace program issues the "regwrite" command;
* the vendor's own AP-start key set (A1/A2) programs VAP/band/beacon/TXQ state through other
  keys; none of those reaches this primitive.

### 4.3 Stock userspace path [V]

* `rootfs-2.5.24/usr/bin/wifi_init.sh:82-85`: `version=$(cat /etc/hi_version |grep turbo)`;
  only if non-empty -> `insmod /lib/hisilicon/ko/wifi_debug.ko`. The pinned
  `rootfs-2.5.24/etc/hi_version` contains **no** "turbo" (grep count 0).
* `rootfs-2.5.24/usr/bin/wlan_factory_init:38,42,48`: loads `wifi_debug.ko` in **factory mode**
  (the script is not called from `/etc/init.d`; normal boot calls `wifi_init.sh` from
  `/etc/init.d/hsan_start:45`).
* Rootfs-wide string census (both trees): the string `regwrite` occurs **only inside
  `wifi_debug.ko`** (2.5.24 `lib/modules/5.10.201/` and `lib/hisilicon/ko/`, and the 2.4.15
  `lib/hisilicon/ko/` copy). No script, no `iwpriv`/calibration binary, no `hisan` app sends it.
* The 2.4.15 tree has the identical load gating (`wifi_init.sh:84` turbo gate) and the same
  debug module. `evidence/a6/stock-userspace-census.txt`, `rootfs-2.4.15-regwrite-census.txt`.

**Therefore: the stock's userspace never programs RX state via 0x014D at boot, and our image is
missing no such host-side state.**

---

## 5. The prebuilt decompiler dump gap (must be noted for regenerators)

The Ghidra dump `/home/shibbityshwab/fwruntime/dump.c` **does not contain the functions decoded
here**: it has 56 functions in CA 0x40000-0x45E00, its sequence is `... FUN_00041FF2` ->
`FUN_00042740 ... FUN_00042F88` -> `FUN_00045D98`, and it has **no** `FUN_00042284` and **no**
`FUN_00043D58` (`evidence/a6/dump-functions-0x40000-0x45e00.txt`; grep count 0 for both). The
reason is structural: table-A/B workers and the config dispatcher are only reachable through data
tables, so the auto-analysis never marked them as functions. Every firmware address in this report
was therefore re-derived directly from `FIRMWARE.bin` with capstone/objdump (see the .dis
evidence files and the regeneration section), exactly as the operation brief instructed.

---

## 6. Corrections to V-A1's 0x014D paragraph

The verifier's *conclusion* ("a generic H2D register/debug-write primitive exists and A1's
central negative is over-stated") is **correct** and this lane confirms it. Its *decode* needs
four corrections:

1. **Worker mix-up.** The literals `phy2g0`..`mac5g4` are parsed by **CA 0x423A8 = table A[104]
   key 0x014C**, the read/dump sibling; **0x42284 (table A[105] key 0x014D)** parses
   `soc`/`mac`/`phy`/`16` only. Quoting V-A1: "worker CA 0x42284 ... parses ... `phy2g0`" ->
   CORRECTED (both are register-debug entry points, but one writes and one dumps).
2. **The "small mask check" is not a group mask.** The write gate is
   `[module_ctx+0x4B0] != 0` plus `(addr & 3) == 0`; there is no per-group address validation.
3. **The "16" path is print-only** (helper 0x814C0 logs `addr`/`value`, rejects odd addresses
   with log 0x68D). It is not a 16-bit-write mode.
4. **V-A1's regen line is not executable as written**: `objdump -dr --start-address=0x42284 ...
   $KO` disassembles the *module*, where 0x42284 is not the firmware worker (CA = firmware image
   address; `FIRMWARE.bin` with rizin/objdump-`-b binary` is the right artifact). The same
   line also caps at 0x42390, one byte into the literal pool.

---

## 7. VERDICT

**Does 0x014D provide the missing host-side RX-config lever? No.**

* The primitive is real and can write RX-class/filter/route state, but **the vendor host stack
  never exercises it outside an optional debug/factory module**, and the stock userspace never
  invokes that module's command. The vendor's working full-offload AP (which *does* deliver the
  unicast auth to the vendor driver) therefore achieves that delivery **without any 0x014D
  register write**. There is no host-side state delta on this axis between the stock and our
  image.
* The one faithful version of TrackA's negative after this decode is: *"no **normal-path** H2D
  message or host register write in the vendor stack programs the MAC RX classification/filter
  state; 0x014D is a debug-only escape hatch that could, but the vendor never uses it."* That is
  still a negative for "a missing vendor AP-start message", and TrackA should close as
  "AP-start message parity is complete".
* Residual [U], out of scope here: the vendor driver could still program RX state by **direct
  BAR0 MMIO** in `hi5622v100_plat.ko`/`hi5622v100_wifi.ko`; that is Track A4's census
  (task-9), not this key. Nothing in the 0x014D evidence depends on it.
* The 0x014D primitive remains valuable as a **deliberate, fail-closed bench probe** — the only
  host->firmware path that can force-write these registers without a driver patch per register.
  Secs. 8-10 give the exact bytes, the policy and the fire recipe for that use.

---

## 8. Fail-closed proposal

### 8.1 The exact bytes (pinned by the host KAT)

The builder is `next/trackA/tools/a6_regwrite_frame.{h,c}`; the KAT
(`a6_regwrite_kat.c`, run by `a6_regwrite_run.sh`) passes **58/58** and pins the byte strings
below. Frame geometry (g0/id1 config event, identical family to the accepted `set_mac` frame):
12-B HCC header | 8-B token (inherited live pattern, u32 at payload+4 = 1) | u16 key 0x014D |
u16 len (including the NUL) | ASCII body | 4-B zero tail; total = 12 + 16 + len + 4.

**v1 probe frame 1** (`mac 0x400420f4 0x00000200`, module/field-B 7, total 54 = 0x36):

```
00 01 00 07 36 00 01 00 00 00 5a 5a   HCC: g0, alloc1/dst0, fa 0, fb 7, total 0x36, id 1, fc 0, tag
00 00 00 00 01 00 00 00               token (inherited live pattern; workers do not parse it)
4d 01                                 key 0x014D (payload+8)
1a 00                                 len 0x1A = 26 (text + NUL) (payload+10)
6d 61 63 20 30 78 34 30 30 34 32 30   "mac 0x4"
66 34 20 30 78 30 30 30 30 30 32 30   "00420f4 0x0000020"
30 00                                 "0" NUL
00 00 00 00                           tail
```

**v1 probe frame 2** (`mac 0x400420f8 0x68693501`, total also 54): identical except
payload+24..: `6d 61 63 20 30 78 34 30 30 34 32 30 66 38 20 30 78 36 38 36 39 33 35 30 31 00`.
Both strings are the *known-good chain-pair words from the decisive-boot BAR0 readback*
(`0x200`/`0x68693501`, MASS corrections item 1), so the v1 shot can only restore state the
firmware itself programmed on a good boot.

**Hypothetical class write (documented, deliberately NOT allowed in v1)** —
`mac 0x400002cc 0x00000200`, total 54:

```
00 01 00 07 36 00 01 00 00 00 5a 5a 00 00 00 00 01 00 00 00 4d 01 1a 00
6d 61 63 20 30 78 34 30 30 30 30 32 63 63 20 30 78 30 30 30 30 30 32 30 30 00
00 00 00 00
```

(setting class = 1 in `ubfx(u32[0x400002CC],9,4)`; must be paired with a host BAR0 read of
0x400002CC to preserve the other bits — see 8.3 — and it is only meaningful **before** the SMAC RX
init template packer runs, i.e. early in the start_ap ladder).

### 8.2 Module parameter semantics (`regwrite_probe`)

```
regwrite_probe=0   (default)  no BAR0 read, no frame, no behavioural change -
                              the kernel image is byte-identical to the accepted line;
regwrite_probe=1   one shot: post probe frame 1 then frame 2 (band-0 chain pair B restore,
                              values = the known-good words above), ONCE per module load,
                              immediately after the AP-start ladder posted the key-0x0127
                              ap_cfg (so the firmware's own set_mac has already run and nothing
                              later rewrites the pair); log the wire bytes + out0 for both posts;
regwrite_probe>1   refuse (-EINVAL) before any frame is built/posted.
```

Failure-closed rules (each one KAT-tested, `a6_rw_plan_init`/`a6_rw_shot_*`):

1. **Hard target allowlist** (v1): only the four band-0 chain words 0x400420EC/F0/F4/F8, each with
   exactly one permitted value (the known-good word). Nothing else can be built even if a caller
   asks: the policy gate returns A6_RW_ETARGET.
2. **Never-write windows, refused before the allowlist** (`a6_rw_target_forbidden`):
   `target < 0x40000000` (firmware image/RAM/ROM/DRAM — the image CA range is 0x40000-0x122C98),
   `0x40039000-0x40039FFF` (**includes CA 0x400392F0**, the never-write HCC mailbox word, and the
   pending/doorbell words), and `0x10160000-0x10161FFF` (the forbidden RC misc window). The
   current build's allowlist is disjoint from these, but the gate must stay in front of the
   allowlist so a future entry cannot accidentally reintroduce one.
3. **One-shot per load**: `a6_rw_shot_claim()` refuses a second claim; at most 2 frames per shot;
   `parm>1` refused at `a6_rw_shot_begin()` before any wire byte exists.
4. **Grammar self-check both sides**: the builder re-parses its own rendered text
   (`soc|mac|phy` lowercase, 4-aligned, 1-8 hex digits, NUL inside len) and `a6_rw_frame_check`
   re-decodes the wire; corrupt tag/key/len/tail/token all fail closed.
5. **Field B** (module index) is taken from the live AP VAP plan and bounded to 0x12 (the
   module-table bound); never 0 unless the accepted line itself used 0.
6. **No silent retry**: one post attempt per frame; a post error aborts the rung, the AP start
   continues unchanged (the probe is not allowed to fail the AP).

### 8.3 v2 (do NOT enable without a new review)

* **Class-word RMW** (`mac 0x400002CC`): requires a **host BAR0 read** of the same word first
  (translation `BAR0 = 0x3B8000 + (CA - 0x40000000)` per `h2d_frames.h`), verifying the expected
  mask of the non-class bits, computing the new full word with only bits 9:12 changed, and then
  posting one 0x014D write. Position: before the key-0x0127/0x0065 start frames (the RX-init
  template packer reads the class field). Until that readback gate exists the target stays out of
  the allowlist — a blind full-word write would clobber unknown RC bits.
* The band-1 block (0x40062000) and the +0x50/+0x54 mode words are the obvious next allowlist
  entries, each needing its own readback-derived value pair.

---

## 9. Fire recipe (conditional — instrument validation, not a state-parity fix)

The vendor-census branch of the task ("if the vendor does write RX-filter/class words via
0x014D") is **NO**, so this fire is *not* a "copy the vendor's missing state" experiment. It is
the minimal attended test that (a) proves the primitive works on our boot, and (b) gives Track B a
controlled way to force the chain-pair state if V-B1 leaves a state delta open. The Lead decides
whether to stage it; staging it costs one boot.

**Preconditions (all must hold before the fire; abort otherwise):**
* recovery door **READY** (`tools/recovery-card.sh`) and a human physically at the bench;
* bench link PASS by MAC `00:e0:4c:68:02:14` with 192.168.1.88/24 (TFTP) + 192.168.10.44/24
  (`tools/bench-link.sh`); recovery can be performed by the human, not the agent;
* one **cold boot** (the one-shot state is per load; record the boot counter / uptime);
* exactly **one** load of the new module, **no rmmod** (never rmmod the vendor modules);
* the probe boot uses the accepted stockparity ladder (hostapd HT20 ch6, one 2.4 GHz AP VAP,
  pinned client BSSID 02:00:68:69:35:01) with `vap_set_mac=1` (the accepted line);
* the module parameter line is echoed in dmesg ("regwrite_probe=1 ... armed one shot") before any
  post.

**Run:**
1. cold-boot into the existing accepted-line image; UART capture armed (read-only,
   `tools/uart-capture.sh` to an absolute path under `build/uart-logs/`);
2. load the probe module build (`regwrite_probe=1`) and start the AP through the normal
   start_ap path;
3. confirm in dmesg: the two probe frames built/posted with their exact lengths (54/54), out0 ack,
   and no policy refusal; the AP still radiates and hostapd is up;
4. let the **pinned client** attempt authentication (one attempt; no re-join storms);
5. collect: dmesg (driver counters: `mgmt RX delivered` by subtype, `ap_mlme wire:
   auth_rsp_tx=0 rx queued=0`), the UART capture including the firmware log ring, and a read-only
   BAR0 readback of 0x400420F4/F8 (if the probe's own read-back hook is built) or of the same
   words through the existing `bar0read3` helper.

**PASS (the instrument works and Track B is informed):**
* firmware log ring shows **no 0xA6A / 0x984** drop codes around the auth attempt, **and**
* the driver logs **`mgmt RX delivered` subtype **0x0b**, with `ap_mlme wire rx_queued > 0`
  and hostapd reporting the client authenticated.
* (with the v1 pair-B restore this is *not expected*: B1 says the pair is already present; PASS is
  then "frame posted, pair readback unchanged, delivery unchanged" = "primitive works, hypothesis
  stays closed".)

**FAIL (honest negative):** counters and firmware log unchanged, pair readback unchanged/zero,
and no policy refusal was logged -> the primitive did not change the RX state (either the write
was refused silently — check the ring for 0x672/0x677 — or the state is not the gate).

**INVALID:** no cold boot / uptime not reset; module loaded twice or rmmod used; no client auth
attempt captured; the probe was not armed before the AP start; the device did not complete
firmware boot (log ring absent).

**Observability caveat:** the firmware does **not** send a D2H response for this key; a posted
frame proves only mailbox acceptance. Non-zero worker returns are logged (0xA3F); refused writes
are silent except 0x672/0x677. Never judge PASS on "post ok" alone.

**Rollback:** rebuild/boot with `regwrite_probe=0` (default) — that path is byte-identical to the
accepted line (no BAR0 read, no frame, no new code executed). The probe never touches the H2D
mailbox words or the RC misc window (policy-refused).

---

## 10. Limits / what remains [U]

1. **WAL-carrier path to the worker was not decoded.** `wifi_debug.ko` sends the same key over
   the WAL cfg-event carrier (cmd 0x014D). The pinned firmware's handler for that carrier is
   CA 0x81695 (catalogue `{0,0x00,0x00081695}`), which is inside the Ghidra dump gap; that it
   eventually reaches table A is inferred from the WAL command-id/key symmetry elsewhere, not
   re-derived. Irrelevant to the verdict (our driver uses the g0/id1 carrier, which IS decoded),
   but it is the residual decode gap for the vendor's exact debug path.
2. **Current device values** of 0x400420F4/F8, 0x400002CC, +0x50/+0x54 are [U] without a bench
   read; v1 deliberately writes only readback-known values.
3. **The write's actual effect on our boot** is [U] until a fire; the gate chain is live-proven
   only by analogy with the accepted `set_mac` worker's [ctx+0x4B0] read.
4. **`wal_config_reg_write`'s .rodata table consumer** (`wal_recv_config_cmd` 0xFD80C) was not
   line-decoded; the "host command id 0x29D" reading of the adjacent word is [I] and irrelevant to
   the "zero callers" census.
5. Track A4 (direct BAR0 MMIO by the vendor host, task-9) and V-B1/V-A1 verdicts are separate
   lanes; this report neither depends on nor overturns them.

---

## 11. Regeneration

```bash
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
PY=.provision-venv/bin/python
OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
NM=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-nm
A=opensource/docs/incoming/wifi-emission-control/next/trackA
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
KO=rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
DKO=rootfs-2.5.24/lib/modules/5.10.201/wifi_debug.ko

# pins
sha256sum "$FW" "$KO" "$DKO"

# table A[104]/A[105] entries (key 0x014C/0x014D worker pointers)
$PY - "$FW" <<'PY'
import struct,sys
fw=open(sys.argv[1],'rb').read(); CA=0x40000
def r16(ca): return struct.unpack_from('<H',fw,ca-CA)[0]
def r32(ca): return struct.unpack_from('<I',fw,ca-CA)[0]
for i in (104,105):
    e=0x10C23C+8*i
    print("A[%d] key=0x%04x worker=0x%06x"%(i,r16(e),r32(e+4)))
PY

# firmware evidence (mnemonics only, no raw bytes)
FWOBJ="$OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --no-show-raw-insn $FW"
$FWOBJ | sed -n '/^ *42284:/,/^ *42390:/p'   # worker 0x42284 (key 0x014D)
$FWOBJ | sed -n '/^ *423a8:/,/^ *4265c:/p'   # worker 0x423a8 (key 0x014C, read/dump)
$FWOBJ | sed -n '/^ *43d58:/,/^ *43e20:/p'   # g0/id1 dispatcher
$FWOBJ | sed -n '/^ *4bcfe:/,/^ *4bd20:/p'   # text->hex parser wrapper
$FWOBJ | sed -n '/^ *406f6:/,/^ *4078a:/p'   # 64-bit strtoll (base 16)
$FWOBJ | sed -n '/^ *814c0:/,/^ *81500:/p'   # "16" print-only helper

# vendor senders (module symbols)
$NM --defined-only "$KO" | grep -E 'hmac_config_reg_write|wal_config_reg_write|wal_config_reg_info'
$OBJ -d --no-show-raw-insn --start-address=0x15fa88 --stop-address=0x15fae4 "$KO"
$OBJ -r "$KO" | grep -E 'hmac_config_reg_write|wal_config_reg_write'
$OBJ -d --no-show-raw-insn --start-address=0x13320 --stop-address=0x1343c "$DKO"
strings -a -t x "$DKO" | grep -E 'regwrite|wal_hipriv_reg_write'

# userspace census
grep -rIl -a 'regwrite' rootfs-2.5.24/ rootfs-2.4.15/ 2>/dev/null
grep -n 'wifi_debug' rootfs-2.5.24/usr/bin/wifi_init.sh rootfs-2.5.24/usr/bin/wlan_factory_init
grep -c turbo rootfs-2.5.24/etc/hi_version     # 0

# host KAT (58 checks; builds to /tmp only)
sh $A/tools/a6_regwrite_run.sh | tee /tmp/a6kat.out

# dump-gap proof
grep -c 'FUN_00042284' /home/shibbityshwab/fwruntime/dump.c   # 0
grep -c 'FUN_00043d58' /home/shibbityshwab/fwruntime/dump.c   # 0
```

## 12. Artifacts written by this lane

| path | content |
| --- | --- |
| `A6-h2d-regwrite.md` | this report |
| `A6-claims.json` | machine-readable claims (id/claim/grade/evidence/regen/confidence) |
| `tools/a6_regwrite_frame.h` / `.c` | byte-exact builder + grammar validator + fail-closed allowlist/one-shot gates |
| `tools/a6_regwrite_kat.c` / `a6_regwrite_run.sh` | host KAT (58 checks, exact byte pins) |
| `evidence/a6/` | pins, mnemonics-only disassembly of every cited firmware/vendor address, reloc/string/table/userland censuses, KAT output, dump-gap census |
