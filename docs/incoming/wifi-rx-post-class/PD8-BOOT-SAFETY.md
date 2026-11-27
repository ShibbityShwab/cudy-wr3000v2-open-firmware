# PD8-BOOT-SAFETY - the PD8 boot degradation: boot variance or PD8 side effect? And the conditional safe split test (PD8B)

**Lane:** wifi-rx-post-class (the PD8 follow-up). **HOST-ONLY static decode**: this report
never touches the router. It reads the pinned vendor image and the local patched copies in
place and cross-checks the 2026-11-28 bench evidence the Lead recorded. `CA = file offset +
0x40000`; host-RAM phys = CA + 0x406B8000; device-IO phys = CA + 0x3B8000. Tool:
[tools/pd8_boot_safety_re.py](tools/pd8_boot_safety_re.py) `--selftest` **35/35 PASS**;
every claim marked [V] is asserted there. Bench facts are cited, not re-fired.

Companions: [REPORT.md](REPORT.md), [FIRE-RECIPE-PD8.md](FIRE-RECIPE-PD8.md),
[PD8-SPLIT.recipe.json](PD8-SPLIT.recipe.json),
[PD8B-CONDITIONAL.recipe.json](PD8B-CONDITIONAL.recipe.json),
[FIRE-NOTE-PD8B.md](FIRE-NOTE-PD8B.md), [evidence/](evidence/).

**Status:** PD8 is **retired** (the unconditional split force). The boot-page degradation of
PD8 attempt 1 is the **boot variance**, not a PD8 effect - segment 3 is provably inert during
the pure boot chain. PD8 is nonetheless **not safe to fire** once frames flow: its only
behavioural delta vs the clean PD5B boot is to divert vendor-local management frames
(split-8, D2 == 0x40) onto the host delivery route during the AP window, and that is exactly
the window in which attempt 2 failed. The conditional replacement **PD8B** is built and
KAT-pinned: it only reroutes the split-8 frames that the vendor local path itself rejects.

---

## 0. The answer in one paragraph

The PD8 split force lives only in the post-class builder (`CA 0xB9780`), which is reachable
only through the RX message chain (consumer `0xBBC9C` -> per-descriptor `0xBA1C8` -> call site
`0xBA48A` -> builder); no boot-chain code branches into it, the boot task posts its own
messages directly to the post `0x102760` (`CA 0x47D54`), and no RX frame can flow before the
host-driven MAC start - so **PD8 cannot explain the attempt-1 boot-page degradation; that
boot is the known boot-variance family** (its page tuple `0x1/0x0/0x1B9000/0x3` does not
contain the image handshake magic `0xABCD` at `+C` nor the `+8 == 2` S1 ack, and the magic is
written in the same 8-byte store as `+8`, so the image's handshake store is not what that
page reports). The "forced delivery route dereferences an uninitialised queue" fault
candidate is **refuted** at the queue/post stage: the queue lookup returns 0 for a missing
table and the notifier fetch exits silently on NULL (`0x1024CE` / `0x1027FE`). PD8 is still
**unsafe in the AP phase**, because it steals frames that the vendor's local management
consumer owns: attempt 2 booted golden and only degraded after the W2/C2/AP steps (mask
`0x04000010` = undef + software marker, a trap, not a data abort), and the only delta vs the
clean PD5B boot is segment 3. **PD8B** is the conditional safe variant: PD5B's class compares
plus one 4-byte retarget of the vendor D2-reject branch (`bne.w 0xB9E9E` -> `bne.w 0xB9EAA`),
so only frames the vendor path would drop (`log 0x6FC`) are offered to the delivery route;
frames the vendor consumes locally keep their route.

---

## 1. Q1 - what flows through `0xB9D1E` during the boot chain, and the delivery route's init order

### 1.1 The only path to the split [V]

`0xB9D1E` is a single instruction inside the post-class builder. The builder's reachability
was re-censused by decoding every even file offset for a direct BL/BLX:

| link | CA | fact (selftest) |
| --- | ---: | --- |
| builder | `0xB9780` | exactly **one** direct caller: the call site `0xBA48A` (`c_builder_single_caller`) |
| call site | `0xBA48A` | inside the per-descriptor function `0xBA1C8` (`mn(0xBA1C8) = push.w {...}`) |
| per-descriptor | `0xBA1C8` | exactly one direct caller: `0xBBD0C`, inside consumer `0xBBC9C` (`c_rx_chain_callback_registration`) |
| consumer | `0xBBC9C` | **no** direct BL/BLX caller - it is dispatched through a static image callback table |
| registration | `0x10CC28` / `0x10CC1C`, `0x10CC40` | the consumer thumb pointer `0xBBC9D` and the builder thumb pointer `0xB9781` sit in image data, not in host-provided state (`c_static_callback_table`) |

The boot chain's own message path is separate: the image entry-A/boot task calls the post
`0x102760` **directly** at `CA 0x47D54` (`c_boot_chain_posts_directly`) - it never enters the
class checks or the split. A BL/BLX census of the whole entry-A/boot region
`0x46970..0x49FFF` finds **no** branch into any link of the chain (`c_no_boot_path_branch`).

**What frames flow through `0xB9D1E` before the AP/host path is up: none.** The split is
entered only by RX frames that pass Gclass and the two management-class compares in the
builder; the builder is only entered from the RX consumer chain, which runs only on messages
posted by the RX producer `0xB53A4` (INTC RX event). The MAC RX path is host-command-driven on
the bench ladder (the accepted P8 read: MAC start wrote `0x0F` only after the host
prepare/seed/C2/interface steps [V*]), so the pure boot chain has no frames to process. This
is a code-reachability result [V]; the "no frames at boot" half is the bench-consistent
reading [V*/I].

### 1.2 Delivery-route components and their init order [V]

| component | CA | init / safety fact |
| --- | ---: | --- |
| module resolver | `0xFE578` | called at `0xBA07E`; returns 0 -> `log 0x8A5`, safe drop |
| host enqueue | `0x914CC` | called at `0xBA092` with `r2 = sp+0x60`, a **caller-owned stack list head** initialised at builder entry by `0x102514` (`0xB97BC`/`0xB97BE`); no global queue state is needed (`c_enqueue_uses_caller_list`) |
| drain / G7 / g1-id13 | `0xBA0A0` / `0xBC524` / `0xBA15C` | G7 returns 0 -> `log 0x49F`, safe drop; G8 length cap guards the copy |
| post | `0x102760` | called at `0xBA17A`; queue lookup `0x1024CE` returns **0** for a missing/untabled group (`c_post_queue_lookup`) |
| q0 / customer0 | queue base `0x171B70` = dest-table base `0x171B6C` + 4 | the base literal is loaded by the post (`0x10281C`) **and materialised by the image entry/boot code** (`0x47AE4`/`0x47AEC`/`0x47B3E`, which stores it into the static image global at `0x10CBC8`); the dest/queue structures are boot-initialised, not host-initialised (`c_dest_queue_boot_init`) |
| notifier NULL case | `0x1027FA` -> `0x1027FE` | `ldr.w r4,[r4,#0xC0]; cbz r4` -> return 0 with the message **parked**: an uninitialised consumer is never dereferenced (`c_post_null_notifier_exit`) |
| consumer threads | `0x10CFC8` / `0x10CFF8` | static image thread records: "HCC TX Thread" id 0 entry `0xC515F`; "HCC RX Thread" id 1 entry `0x102553` - firmware-defined, not host-created (`c_thread_table`) |
| ETE / d2h | host-programmed | the post's ready path wakes the customer (`0x1024BC`/`0xC2A54`); the ETE channels themselves are host-programmed (committed lanes [V*]) |

**Conclusion for the fault candidate.** The suspected failure - "the forced delivery route
dereferences an uninitialised queue at boot" - does not exist at the queue/post stage: the
lookup and the notifier both have explicit safe exits, and the dest/queue structures are
written by the image's own boot code. The residual PD8 risk is data/ownership on frames the
vendor expected to consume locally - not a NULL dereference [I].

---

## 2. Q2 - the fault decode

### 2.1 The mask `0x04000018` [V]

`CA 0x40008` is the image exception vector mask. The image stager `0xC6E14` ORs `1 << r1`
into its halfword (`0xC6E90`: `ldrh r2,[r3]; orrs r1,r2; strh r1,[r3]`, literal `0x00040008`,
asserted). The vector -> class mapping comes from the image header handler table (file
`0x50..0x64` = `0x103140` reset, `0x103114`, `0x1030E8`, `0x1030BC`, `0x103090`), the ARM
veneers (`0x103B40/48/68/70` literals) and the thumb thunks (`0xC6FC8` r1=4, `0xC6FD6` r1=3,
`0xC6FE0` r1=2, `0xC6FEA` r1=1):

| bit | value | class |
| ---: | ---: | --- |
| 1 | `0x00000002` | data abort |
| 2 | `0x00000004` | prefetch abort |
| 3 | `0x00000008` | svc |
| 4 | `0x00000010` | undef |
| 26 | `0x04000000` | software marker (upper halfword `0x4000A`) |

Two non-exception writers touch only the marker halfword: the benign "seen" marker helper
`0x404FE` (`[0x4000A] |= 0x400`, returns normally) and the panic stub `0xC19E2`
(`[0x4000A] |= u16[*r0]`, then `str r3,[r3]; udf #0xff`). The exception stager never touches
the upper halfword. So the observed values decode as (`c_mask_decodes`):

| datum | mask | decode |
| --- | ---: | --- |
| PD8 attempt 1 | `0x04000018` | **svc + undef + marker**, no data abort |
| known boot variance | `0x0000001a` | **data abort + svc + undef**, no marker |
| PD8 attempt 2, post-AP | `0x04000010` | **undef + marker**, no data abort |
| attempt 2, at boot | `0x04000000` | marker only (no exception bit) |

The mask records *which exception class entered the image vectors*. PD8's patch sites
(`0xB9D04`, `0xB9D42`, `0xB9D54`, and `0xB9D1E` for PD8) can never write it; the mask can only
report a fault, never "PD8 ran" (`c_pd8_cannot_write_mask`). Which of the two marker writers
ran is not decidable from the mask alone [U]; the `undef` bit in attempts 1/2 shows a real
trap-entry in the same class as the known live-stimulus fault `0x04000010`.

### 2.2 The handshake page `0x1/0x0/0x1B9000/0x3` vs `0x1/0x0/0x1BC000/0x100` [V + V*]

Layout (committed lane wifi-rom-s01 [V*], re-anchored here [V]): `+0` boot-progress bitmap,
`+4` flags, `+8` inter-core handshake status (image writes 0; the ROM S1 partner writes 2),
`+C` handshake magic `0xABCD`; `+0x10` is the cache-clean range end. The image's **single**
store of `{+8,+C}` is entry A at `CA 0x473D4` (`strd r2,r3,[r4]` with `r3 = 0xABCD`), then it
polls `+8 == 2` at `0x473F0` (`c_page_entry_a_writes`). The page +8 literal occurs exactly
twice in the image (the argument and the wait-path range; `c_page_literal_census`).

Applying it to the 2026-11-28 tuples:

| tuple | reading |
| --- | --- |
| `0x86807FEF/7/2/0xABCD` | complete image handshake + S1 ack (the driver's golden string; other committed boots read `+4 = 3` - that word is entry-state flags, not the handshake) |
| `0x1/0x0/0x1B9000/0x3` (attempt 1) | **no `0xABCD`, `+8 != 2`**: not a completed image handshake; the page holds a pre-handshake boot stage |
| `0x1/0x0/0x1BC000/0x100` (variance) | same: no magic, no ack |
| `0x17DF44/0x0/0x1BC000/0x0` (attempt 2 post-AP) | `+0` is the committed "ROM fallback" signature family [V*]: a ROM/pre-image boot state after the fault |

The two differing page words are **not a PC**: `+8` is the S1 status (or, in a non-handshake
boot, a leftover boot-stack/arena word - `0x1B9000`/`0x1BC000` sit in the boot stack region;
`0x1BD000` is the image's crash-dump region-0 source and `0x1BC000` the boot-task stack base
per the committed lanes [V*]), and `+C` is the magic when the handshake ran (`0xABCD`) or a
stage/leftover value when it did not. The **PC/state distinction is carried by the mask**:
the variance boot took a *data abort* (`0x1a`), attempt 1 took *svc+undef+marker*
(`0x04000018`) - different exception classes, both without the image handshake; attempt 2 took
the *undef+marker* trap after a golden handshake. The decisive common fact for attempt 1 is
that the page never held the image's handshake store, and the store is one `strd` of `{+8,+C}`
- so the image post-class builder (PD8's only changed code) was not executing before that
boot state was recorded. **Attempt 1 = boot variance; PD8 is not implicated in it.**

---

## 3. Q3 - PD8B: the conditional safe split test

### 3.1 Why PD8 is unsafe but PD8B is the safe subset

PD8's force makes the split delivery branch **unconditional** for every frame that reaches
`0xB9D1E` (the `and #0xC` domain is `{0,4,8,0xC}`, so `cmp #0xF` can never match:
`c_split_domain`). With the PD5B class compares in place, the frames that reach the split are
class-7 frames, and among them the split-8/D2==`0x40` subset is **exactly the subset the
vendor's local management path owns and consumes**. PD8 steals those frames onto the host
delivery route during the AP window - a state/ownership perturbation, and the only delta vs
the clean PD5B boot (PD5B: golden page, mask 0, AP-ENABLED + beaconing, auth stimulus clean).
PD8 attempts were 2/2 degraded, one at boot (the variance) and one after the W2/C2/AP steps.

PD8B keeps the vendor split and only changes the **D2-reject edge**:

| # | file | CA | patched | effect |
| ---: | ---: | ---: | --- | --- |
| 1 | `0x79D04` | `0xB9D04` | `cmp r3,#0x70` | class 7 passes Gmgmt#1 (unchanged from PD5B) |
| 2 | `0x79D42` | `0xB9D42` | `cmp r1,#0x70` | class 7 passes Gmgmt#2 (unchanged from PD5B) |
| 3 | `0x79D54` (4 B) | `0xB9D54` | `bne.w 0xB9E9E` -> `bne.w 0xB9EAA` | the D2-reject path (vendor: `log 0x6FC` then drop) is rerouted to the delivery entry |

The split compare at `0xB9D1E` is **left at the vendor `cmp r3,#8`**; PD8's `0x0F` byte is not
in PD8B. A frame is forced only when it (a) selected the local split (dest bits 2-3 == 8),
(b) passed the class compares, and (c) has D2 field bits 4-6 != `0x40` - i.e. the vendor path
itself rejected it (`log 0x6FC` -> free/drop). Frames the vendor consumes locally (D2 ==
`0x40`) continue untouched at `0xB9D58`. Register liveness is asserted: between `0xB9D24` and
`0xB9D52` no instruction writes `r4`/`r5`/`r6`, the registers the delivery entry needs
(`c_pd8b_register_liveness`).

### 3.2 Build, KAT, pins [V]

* recipe (tracked): [PD8B-CONDITIONAL.recipe.json](PD8B-CONDITIONAL.recipe.json)
  (schema `hi5622-fw-patch-recipe/1`, source pin PD4 `cfe24bfb...3037b1`, 3 segments; window
  hashes `d4c91cf4c789c996` / `48bdf18e74045282` / `8ab3ff914a3c4d66`).
* artifact (local, gitignored): `/home/shibbityshwab/fwpatch8/FIRMWARE.PD8B.bin`
  - **928,920 B**, **sha256 `55de6153bde8f568f91ea18933829ae47821fee9ebea36799195b3100b5f48e2`**
  - builder `--verify` PASS and `--verify-manifest` PASS (PD8 + PD8B, PD4 base)
    ([evidence/pd8b-build.txt](evidence/pd8b-build.txt))
  - diff census: vs PD4 `{0x79d04, 0x79d42, 0x79d56}`; vs the fired PD5B **one byte**
    (`0x79d56`); vs PD8 `{0x79d1e (reverted), 0x79d56}` (`c_pd8b_artifact_diff`)
  - the retarget re-encodes to `bne.w #0xb9eaa` and the encoder reproduces two unpatched
    branches of the image byte-for-byte (`c_pd8b_encoding`)
* the manifest `fwpatch8/manifest.json` carries both builds; the PD4 base artifact is
  unchanged.

### 3.3 What PD8B can and cannot answer

* **can**: whether a split-8 frame that the vendor path rejects at D2 can be delivered
  (host `g1 id13 > 0`). This is the only split subset that can be rerouted without stealing a
  vendor-consumed frame.
* **cannot**: force the split-8 frames that the vendor *accepts* (`D2 == 0x40`). No safe
  firmware patch in the 2/4-byte in-place model can do that - a host-armable gate would need
  extra instructions/literals and code relocation, which the builder model does not support
  [U]. If the auth frames are in that accepted subset, the live answer is "the vendor local
  management path consumed them", and the split is the F1's wall in the *firmware's offload
  path*, not something a host fire can flip.
* **does not fix F1 by itself** - it is a diagnostic image, retired after the test.

### 3.4 The open datum this lane corrects

The 2026-11-28 16:40 ledger entry concluded "the auth frames never took the split branch"
from "the PD5B catalogue showed NO g1 id14/15". The captured PD5B evidence
(`build/evidence-bench-gates/2026-11-28-pd5b-fire.txt`) records `g1 id13 = 0`, golden:1/mask 0
and explicitly says the **log-ring read was inconclusive** - it does **not** record the g1
id0x14 (20) / id0x15 (21) counts. The split hypothesis is therefore **not excluded** by that
boot; a read-only catalogue re-fire (below) can settle it without any new firmware.

---

## 4. Fire recommendation

1. **Do not fire PD8 again.** Retired: 2/2 degraded, its intended effect is irrelevant to the
   frames that do not take the split, and its only real delta is the unsafe one.
2. **First fire = read-only**: re-fire the already-built PD5B (or PD4) and capture the full
   D2H catalogue (g1 id13 **and** id0x14/id0x15) plus the decoded log ring
   (`0x6FC`, `0x63A`, `0x660`, `0x822`, `0x8A5`, `0x49F`, `0x4B3`) with the P25 staged frame
   on any fault. Zero patch risk; it decides whether the split hypothesis is even live.
3. **Only if a live conditional split test is still wanted**: fire PD8B per
   [FIRE-NOTE-PD8B.md](FIRE-NOTE-PD8B.md) - fresh power cycle, same accepted ladder,
   PASS = host `g1 id13 > 0` with page golden:1 / mask 0; any degraded page or nonzero mask
   after the AP phase = stop, power-cycle, roll back to PD4 (expected failure mode = the known
   AP-phase variance).
4. Rollback everywhere is a **load-line change** to `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin`
   (already on the box); no flash, no partition write, no register write.

## 5. Risk statement

One line: **PD8B is a one-branch diagnostic on a vendor drop path, not a shippable fix; a
failed fire lands on the known AP-phase variance (page/mask degraded), so every fire stays
human-attended with the recovery door armed, one load attempt, and a PD4 rollback line.**

## 6. Reproduce (host-only)

    .provision-venv/bin/python tools/pd8_boot_safety_re.py --selftest    # 35/35 PASS
    .provision-venv/bin/python tools/pd8_boot_safety_re.py --reach
    .provision-venv/bin/python tools/pd8_boot_safety_re.py --fault
    .provision-venv/bin/python tools/pd8_boot_safety_re.py --page
    .provision-venv/bin/python tools/pd8_boot_safety_re.py --gate
    .provision-venv/bin/python tools/pd8_boot_safety_re.py --diff

    # rebuild the conditional artifact (local evidence dir only):
    .provision-venv/bin/python opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py \
        --build PD8B --recipe-file opensource/docs/incoming/wifi-rx-post-class/PD8B-CONDITIONAL.recipe.json \
        --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin \
        --out /home/shibbityshwab/fwpatch8 --allow-other-source \
        --deploy-name FIRMWARE.PD8B.bin

Evidence: [evidence/pd8-boot-safety-selftest.txt](evidence/pd8-boot-safety-selftest.txt),
[evidence/pd8-boot-safety-decode.txt](evidence/pd8-boot-safety-decode.txt),
[evidence/pd8b-build.txt](evidence/pd8b-build.txt).

## 7. Grades and scope

[V] asserted by the tool against the image in place; [V*] committed lane or Lead bench
evidence cited; [I] inference from code; [U] needs a device read. The lane touched no device,
built one local artifact under `/home/shibbityshwab/fwpatch8/`, and wrote no vendor bytes into
tracked text (offsets, mnemonics, literal values and pins only).
