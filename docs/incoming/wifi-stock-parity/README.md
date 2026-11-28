# wifi-stock-parity — the stock's own AP-setup parity, implemented, built, KATed and pinned

**Lane:** `wifi-stock-parity` (2026-11-28, sub-lane of the `stockdiff` ranked-fix mission).
**Host-only:** no router contact, no fire, no git, no firmware change. Writes only under this
directory and `/home/shibbityshwab/stockparity/`. No vendor binary bytes appear in these files:
message ids, config keys, body lengths and derived field values only (the same publication rule
as `../wifi-stock-diff`).

## The answer

The stock's own setup parity is implemented as **one fail-closed module parameter**,
`stock_parity=1` (**default 0 = byte-identical to the accepted apmlme artifact**). It applies
the three ranked fixes of `../wifi-stock-diff` (REPORT §5, FIRE-RECIPE V1–V3), each in the
stock's own captured values:

1. **THE BANDWIDTH BYTE.** The real cfg80211 chandef width is threaded through the plan into
   **both writers of `mctx[0x12]`**: key-`0x0069` (`set_mode_event`) **body[2]** and
   key-`0x0065` (`vap_start_g0`) **body[3]**. Stock-observed mapping: **20 MHz → 2** (the stock
   2.4 GHz frames) and **80 MHz → 7** (the stock 5G frames); every other width is **refused
   `-EOPNOTSUPP`** before any frame (fail closed — never a guessed byte). The existing dmesg
   readbacks now print `mctx[0x0f]`/`mctx[0x12]` after the VAP start as well as after the mode
   step (`mctx[0x12]=2` on both for a 20 MHz AP).
2. **THE FSM SEQUENCE.** The early key-`0x0073` now posts the stock's **`{3}`**
   (`hmac_config_start_vap_ap` top — it supersedes the historic early `{1}`), and a **late
   state-1 unit** runs immediately before `VAP_START_G0`: the key-`0x0124` **channel re-post**
   + the key-`0x015D` **40 M-intolerance sync** `{bandwidth,0,0,0}` + the key-`0x0073`
   **`{1}` AP-UP state** (the branch that runs the stock's `0x4F214`/`0x4E4DC` effects and the
   per-chip message `CA 0xB1E60`). As in the stock, the state sync is posted only when the
   channel follow succeeded — enforced by read-only readbacks; a mismatch aborts **before**
   the `0x0065`, never a fabricated vendor state.
3. **THE `0x0124` BODY[1].** The stock's **channel-width enum** (`1` = 20 MHz, `7` = 80 MHz)
   replaces our VAP id byte, on **both** the early channel post and the late AP-UP re-post.

The stock's three fixes are a **fire-ready rung**: the accepted `wifi-ap-mlme` H2 load line plus
`stock_parity=1` (the exact line is in [FIRE-RECIPE.md](FIRE-RECIPE.md)). The accepted line's
`vap_state_syn=1` is intentionally superseded (the rung forces `{3}` and logs it); the rung
refuses every flow combination it cannot ride.

## The deploy / strip answer (the accepted artifact's fatal defect)

The accepted `wifi-ap-mlme` artifact (`332,540 B`, sha256 `7bd9efa2…`) was produced by a
**plain `strip`**: it has **no `.symtab`/`.strtab`**, so the kernel module loader cannot apply
its relocations — it was dead on arrival. This lane's build script **never plain-strips**:

| deploy form | size | sha256 | loadable? |
| --- | ---: | --- | --- |
| `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.ko` — the kbuild output **verbatim (unstripped)** | 1,761,400 B | `9d964b53…a0b0fe050` | **yes** — 3,451 symbols, 34,414 relocations |
| `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko` — **`strip --strip-debug` only** | 498,460 B | `495faeda…535fbbb5` | **yes** — 3,392 symbols, 8,436 relocations, no `.debug_*` |
| a plain-strip form (NEVER produced/deployed) | 343,524 B | — | **no** — 0 `.symtab`/`.strtab` (the `7bd9efa2` failure mode) |

Fire/deploy either loadable form; `--strip-debug` is the small one. The build script asserts
`.symtab` + `.strtab` + relocations survive and runs the negative control (see
`evidence/strip.txt` and `tools/pin.sh`).

## Pins (host-side gate — STOP if any differs)

| item | value |
| --- | --- |
| base tree (the 88-param AP-MLME lineage) | `/home/shibbityshwab/apmlme/tree`; built `.text` sha256 `87055ecf…9b4cd79c676` = the accepted `7bd9efa2` artifact's code; its module params **88** |
| lane tree | `/home/shibbityshwab/stockparity/tree` (base + `patches/0001-wifi-stock-parity.patch`) |
| build | OpenWrt lab `linux-6.18.60`, `arm-openwrt-linux-muslgnueabi-` gcc 14.4.0; **clean: 61 `CC [M]`, 0 warnings, 0 errors** |
| module params | **89** (the 88-param lineage + `stock_parity`) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` (depends `cfg80211`) |
| deployed module | unstripped **1,761,400 B** sha256 `9d964b5390e945920dce56a091be1cd1a723c8eb07368d644878380a0b0fe050`; `--strip-debug` **498,460 B** sha256 `495faeda50b0654fa4b5a906dabd26d2d621b2b9875de057f8f8dc06535fbbb5` |
| `.text` | sha256 `061de68e0a9f30995bcabff1aea9e8b10087f5f0a9e1a5cd6099ecbecd077f98` |
| patch | `patches/0001-wifi-stock-parity.patch` 14 files, 1,484 lines, sha256 `292403707f16a31bc79b34a50f48c46d9a4bc345588bfed86417582f80df5b51` (text only) |
| host KAT | **116 passed, 0 failed** (the 0x0069/0x0065 bodies at bw=2, the 0x0124 body[1], the 0x015D frame, the FSM order, the default identity) |
| pin gate | **30 PASS / 0 FAIL** (`tools/pin.sh`) |
| patch reproduction | the patch applied to a fresh base copy rebuilds **`.text`-identical** (`evidence/repro.txt`) |

## Files

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the implementation: base, the exact code changes per file, the plan order, the KAT vectors, the build/repro method, limits |
| [TABLES.md](TABLES.md) | T1 pins, T2 the implemented stock bodies, T3 KAT byte vectors, T4 readbacks, T5 plan order, T6 the parameter contract, T7 strip facts |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the load line (`… stock_parity=1`), the readbacks (`mctx[0x12]=2` after the mode and after the VAP start, FSM 3→1, auth/assoc), stop rules, what NOT to do |
| [patches/](patches/) | `0001-wifi-stock-parity.patch` — the lane's source delta against the accepted base |
| local scratch (outside the notebook, like the sibling lanes) | `/home/shibbityshwab/stockparity/artifacts/` — the two **loadable** deploy modules (unstripped + `--strip-debug`) and `/home/shibbityshwab/stockparity/tree` — the lane build tree |
| [tools/](tools/) | `build.sh` (clean build + the strip fix), `run-kat.sh`, `pin.sh`, `repro.sh`, `mk-patch.sh`, `stockparity_kat.c` |
| [evidence/](evidence/) | build log, KAT log, pin log, patch info, repro proof, strip analysis, the fire line, modinfo/params |

## Reproduce (host-only)

```bash
L=opensource/docs/incoming/wifi-stock-parity
bash $L/tools/build.sh          # clean build + the two loadable deploy artifacts
bash $L/tools/run-kat.sh        # the host KAT + the default-identity gate
bash $L/tools/mk-patch.sh       # regenerate the patch from the base tree
bash $L/tools/repro.sh          # fresh base copy + patch + rebuild = .text-identical
bash $L/tools/pin.sh            # ALL PINS PASS (29/29)
```
