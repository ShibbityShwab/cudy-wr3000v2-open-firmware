# A22 — the firmware D2H deposit wall: the deposit worker, the stop predicates, the 64 = 2x32 explanation, the host-leverage verdict, and a read-only witness pack

**Lane:** wifi-emission-control (Phase 8, host-only decode; no device, no SSH, no fire, no repo
edits outside this file). **Decoder:** decoder8. **Date:** 2026-12-03 (host clock, Asia/Bangkok).
**Answers the second-ranked A21 next step** ("the FIRMWARE DEPOSIT WALL decode — why publishing
stops at 64 nodes") and the deposit half of REPORT §292's next block.

**Grade convention.** **[V]** re-derived this session from the pinned artifacts by my own
objdump/Ghidra decode (file/CA quoted). **[V*]** committed lane/bench datum cited, not re-derived.
**[I]** inference from [V] facts. **[U]** unknown / needs a device read.

**Pins** (all re-verified this session):
FIRMWARE.bin sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b
(928,920 B; **CA = file offset + 0x40000**); objdump
build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump; Ghidra 12.2 headless
(/opt/ghidra_12.2_PUBLIC, forced-Thumb at 0xC63C0/0xC61E0/0xC625A for the decompiled view);
capstone 5.0.7 (.provision-venv/bin/python) for xref scans. Live state cited from the
round278-control wave (build/linux-kbuild/waves/round278-control/) and REPORT §290/§292.

**Read first (not repeated here):** A12 §4.3–4.4 (post 0x102760 -> queue0 -> HCC TX thread),
incoming/wifi-d2h-direct/REPORT.md §1.1–1.3 (DR record layout, "trigger never ran"),
incoming/wifi-ready-emit/REPORT.md §2.2–2.5 + §3 (ops table, deposit op, notify, flush,
send words), incoming/wifi-ete-wake/REPORT.md §2–§7 (the trigger chain and the hardware-only
event 0x2E; the R0 read pack), phase43/device-dr-side.md §3/§5/§6 (firmware DR init, the
no-DR-register-store negative), phase37/d2h-message-catalog.md §3 (notify contract),
REPORT §15–20, §248, §288–292, and A21 (the engine has no host start).

---

## 0. Verdict (read this first)

**0.1 Why the firmware stops publishing (the answer in four sentences).**
The firmware's D2H "deposit worker" is a firmware task (CA 0xC63C0) that moves host-bound HCC
messages out of the per-channel DR send list into the device PKTRAM source ring. Its deposit
window is min(pending messages, free ring window), where the free ring window is the packed
distance from the channel's producer (record+0xC) to a "free frontier" (record+0x18), and the
frontier may only advance up to the channel's *progress* index (record+0x10). Progress is
advanced **only** by the sending trigger (0xC625A), which is invoked **only** by the ETE
event-0x2E handler (0x4624C) when the device-hardware-authored status word CA 0x4003A874 raises
bits 24–28; in our boot that word, the per-channel send words CA 0x4003AC00+4i and the trigger
counters (record+0x344) are all zero, so the engine copy is never commanded and progress never
moves. At boot the window formula yields a single blind lap of the ring (depth = 32 per channel),
the producer wraps (phase bit flips, 0x000 -> 0x400), the frontier is still 0 => pending = 0, and
every later host-bound message (including the 11 accepted g1/id13 auth posts) stays parked in the
DR send list record+0x60 — the leading mechanism; a transport-splice drop is the alternative and
the §7 witness separates them — with **no node ever committed** either way, hence no d2h notify
and nothing for the host direct reader to read. The 64 nodes are exactly **two active DR channels x ring depth 32** (one lap
each), not a firmware queue cap; the slot-free guard (node.word1 & 0x1FFF) is a second,
independent stop at the same point because the copy that would clear node ownership never runs.

**0.2 Host-leverage verdict.** **There is no host-writable input that restarts or enlarges the
firmware deposit.** The stop is upstream of every host-owned field: the two host obligations the
protocol does define (drain out[1]; publish the DR group-B free index +0x38) are met or
irrelevant, the deposit loop ignores notify failures, and the firmware never reads the host ETE
interrupt word 0x40039508 or the host-facing status (0x40039510). The only host actions left are
two *engine-state parity* writes staged before this decode — **W1** glue chn_res
CA 0x400392E8 &= 0xFFFFFC20 (A21; a vendor-exact init write our arm never performs) and **E1a**
DR +0x38 := fill (wifi-ete-wake; matches the live vendor published == fill relationship) — each
only a falsification fire, with W1 ranked first because it is a *known-missing vendor write*.
A real restart needs a firmware patch (named in §6, staged, **not authorized**).

**0.3 One-line answers.**
* **Why stop:** deposit window collapses to 0 after one blind lap; the copy/release that would
  reopen it is never commanded (the event that commands it is hardware-only and never fires).
* **64:** ring depth 32 x 2 active DR channels (DR0 32 + DR3 32); no 64 limit exists in the path
  (firmware caps are 100 batch / 40 group1 max_id / 1 present cadence).
* **Host lever:** none.
* **Best next experiment:** the zero-write witness boot in §7 (read-only; ride the next boot;
  no new parameter) — it names the exact stop predicate and normalises any later W1/E1a fire.
* **Firmware patch:** required for a real restart; F1 (§6) is a 3-site gate bypass that would let
  the direct reader receive the auth in one diagnostic boot; **not authorized**.

---

## 1. What was already [V] — the decode boundary

| # | claim (cited, not re-derived) | source |
|---|---|---|
| 1 | Post 0x102760 = hcc enqueue: resolves dest (hdr[1]>>4) + group (hdr[0]&0xF), bumps item stats, appends to queue0 (queue+0x40), wakes notifier queue+0xC0; g1/id13 -> qidx 0. | A12 §4.3; rx-d2h-post §1–2 |
| 2 | queue0 is drained by the "HCC TX Thread" (entry 0xC515E) with a per-round credit = min(u16[qcfg+4], chip-ops credit callback) and a batch cap; the batch is handed to the transport's D2H send callback. | A12 §4.4 |
| 3 | Deposit op 0xC61E0 (ETE ops table CA 0x10CEDC slot +0x10): node {buf_dev_va, (len<<16)|0x6D2B}, ring commit 0xC192A, then d2h_notify(chip0, id 6) and record+0x340++. Commit: base=[record], idx=[record+0xC]&0x3FF, node at base+8*idx, then packed index-plus on [record+0xC]. | ready-emit §2.3; rx-d2h-post §2; d2h-direct §1.2 |
| 4 | d2h_notify (0xC6170) contract: reject chip!=0/id>0xA; g=*(CA 0x172130); lock g+0xC0; if g+0xB4 (in-flight latch) == 0 publish mask to out[1] CA 0x40039014 and OR bit0 into the doorbell CA 0x40101434; else defer into g+0xB8 (flush 0xC6108 waits out[1]==0). Notify ids 3/5/6 only; no per-message-type test. | phase37 §3; ready-emit §2.4/2.5 |
| 5 | The DR direction has **no runtime firmware register write**: the only runtime channel-register stores in the image are the SR-family CA 0xC6678 (block+0x38) and 0xC6682 (block+0x18); every DR-block access is a read (cache of DR+0x30). | phase43 §5; re-confirmed here §2.8 |
| 6 | The A->B copy is commanded by the sending trigger 0xC625A (writes the u16 target into the PKTRAM control word record+0x14 = staging+0x100, readback-compares), invoked **only** by the event-0x2E handler 0x4624C on status bits **24–28**; the status/ack/send words are hardware-authored; no image site raises event 0x2E. | ete-wake §2.2/2.4/§3/§4 (corrects ready-emit §3.4's bit 16–20 claim) |
| 7 | In our boot the trigger never ran: record+0x344 = 0 on all four records, DR send words = 0, DR fills stuck at 0x10, pub=0x400 vs fill=0x10. Vendor golden: send words live (DR0 0x041E041E, DR3 0x00050005), fill == published. | d2h-direct §4.2; ete-wake §5.1/§6 |
| 8 | rd_status nodes=64 frames=64 = the boot burst dr0 32 + dr3 32; the host-bound post counters move (g1id13 +11, queue0 drains) yet the host gets zero mgmt frames (R1 signature). | REPORT §15.2, §288–290; round278 wave |
| 9 | A21: the ETE engine is up (all 7 enables=1, ctrl=0, +0x48=1, intr 0x3F201818), the D2H input is never fed, there is no vendor host start write; W1/W2 staged default-off. | A21 §0/§3/§4 |

The **new** evidence below is the firmware-side worker itself: how the transport hands messages to
the D2H task, the exact deposit-window arithmetic, the slot-free guard, and the closure argument
that neither can reopen without the hardware event.

---

## 2. The deposit path map (CA -> instruction -> meaning)

### 2.1 The end-to-end chain, with the stop located

    host-bound message built (e.g. CRX builder g1/id13)
      -> 0x102760  hcc enqueue                 [V, A12 §4.3]      accepted: g1 id13 item stats move
      -> queue0 (+0x40 list)                   [V]                 drains: qcount returns to 0 [V*]
      -> 0xC515E   HCC TX Thread drain          [V, A12 §4.4]      credit + batch -> local list
      -> CA 0xC6364 D2H send callback           [V, this doc §2.2] splice -> DR record+0x60, wake task
      -> CA 0xC63C0 D2H task body               [V, this doc §2.3-2.5]
           window = min(msg_count[record+0x68], free_window)     <-- *** THE STOP IS HERE ***
           free_window = distance(producer[+0xC] -> frontier[+0x18]); frontier <= progress[+0x10]
           per slot: node.word1 & 0x1FFF == 0 required            <-- second, independent stop
      -> CA 0xC61E0 deposit op                  [V]                 commit node + notify(0,6) + counters
      -> CA 0xC192A commit / CA 0xC1906 idx-plus[V]                 device PKTRAM ring write
      -> CA 0xC6170 d2h_notify                  [V]                 out[1] bit6 + doorbell
      ==== release/credit side ==============================================================
      -> CA 0x4624C event-0x2E handler          [V]                 reads 0x4003A874 status bits 24-28
      -> CA 0xC625A sending trigger             [V]                 PKTRAM control word = target; progress
                                                                     = target; released counter; msg free

**Where between post and "ETE DR publish" the stop happens:** after the post/queue-drain/splice
(the message is in record+0x60, record+0x68 incremented) and **before** the deposit op's commit
(0xC192A) — i.e. no node is ever written, no d2h_notify fires for it, and the host direct reader
(which reads record+0xC) cannot see it. The "ETE DR publish" itself — the PKTRAM control-word
write in 0xC625A — is never reached at all (trigger counter 0).

### 2.2 Transport handover — the D2H send callback CA 0xC6364 [V]

The ETE/PCIe instance is the static table at **CA 0x10F1F0** (the hcc_instance of the two
dispatchers; fields quoted in §2.7). Its static data carries the D2H transport ops; the one that
matters here is at **hcc+0x78 = 0x000C6365** (Thumb entry 0xC6364):

    CA 0x10F268:  word 0x000C6365           ; hcc_instance+0x78 = D2H send callback (static data)
    CA 0x10F26C:  word 0x000C18F5           ; hcc+0x7C  (credit/SR-side op)
    CA 0x10F270:  word 0x000C6171           ; hcc+0x80 = d2h_notify (0xC6170)

FUN_000c6364(hcc, desc, ...) (0xC6364–0xC63BE), re-derived with forced-Thumb Ghidra + objdump:

    C636A  cbz r1, fail(#2)                 ; desc == NULL
    C636C  r3 = [r1+4];  C636E cbz r3       ; desc->[+4] (per-type record) == NULL
    C6370  r5 = [r3+4];  C6372 cbz r5       ; *** r5 = the DR channel record (stride 0x354) ***
    C6374  r4 = [r1+8];  C6376 cbz r4       ; desc->[+8] = the message list
    C6378  r7 = [r4+8];  cbnz r7            ; list count; empty -> return 0/-1
    C638A  r6 = r5+0x2E8; bl 0xFDF8E        ; lock the DR record
    C6396  r3 = [r5+0x338]; adds r3,r7; str ; record+0x338 += list count (messages received)
    C63A4  r0 = r4; bl 0x102530             ; list splice: local list -> record+0x60 (pending list)
    C63B2  r0 = r8; bl 0xC5128              ; wake the D2H task (event flag g+0x98 / work item g+0x50)
    C63B8  return 0

So: **the transport moves the batch into the per-channel DR record's pending list (record+0x60,
count record+0x68) and wakes the deposit task.** [V code] The caller is the HCC TX thread's
chip-ops dispatch (A12 §4.4's callback [table+0x18]); the table used by the TX thread is
runtime-installed, so I grade the *dispatch site* V* and the callback body V.

### 2.3 The DR record — exact layout (needed by every witness below) [V]

Records: **CA 0x10F2B8 + 0x354 * ch**, ch 0..3 = DR0..DR3 (staging CAs
0x01060440 / 0x01060330 / 0x01060220 / 0x01060110; channel CAs 0x4003A590/5E0/630/680; send-word
CAs 0x4003AC00/04/08/0C). Initialisation is pcie_msg_init (CA 0x49334), loop A at CA 0x4937E–0x494A4:

| off | field | init site (CA) | init value | runtime writer |
|---|---|---|---|---|
| +0x00 | device staging node array (PKTRAM) | 0x493E2 ldr r1,[rec_base+r8] | 0x01060440/330/220/110 | never |
| +0x04 | host group-B ring base (cache of DR+0x30) | — | 0 | D2H task, 0xC66F8–0xC6704 (ldr [chan+0x30]) |
| +0x08 | cfg pointer (static, CA 0x104078+12*ch; depth byte +4=0x20, ctrl byte +5=0, u16 max at +6 = 0x680) | 0x493BC str.w sl,[r5,#8] | 0x104078+12ch | never |
| +0x0C | **packed producer** (idx bits0–9, phase bit10) | 0x493BA str r6,[r5,#12] (r6=0) | 0 | commit 0xC192A tail -> 0xC1906 |
| +0x10 | **progress** (packed; the trigger's "last copied" index) | 0x4941A–0x4941E: ldr r3,[r3]; uxth r3,r3; str r3,[r5,#16] = low16 of the send word ([record+0x32C]) | 0 in our boot | **only** the sending trigger 0xC625A (0xC62FA) |
| +0x14 | PKTRAM control-word pointer (= staging + 8*depth = staging+0x100) | 0x493E2–0x493F0 mla + str r0,[r5,#20] | 0x01060540/… | never (only dereferenced by the trigger) |
| +0x18 | **free frontier** (packed) | 0x493C2 str r6,[r5,#24] | 0 | D2H task scan loop 0xC668E (idx-plus) |
| +0x1C | per-batch present cadence byte | 0x493C4 strb r1,[r5,#28] (r1=1) | 1 | never |
| +0x20 / +0x60 / +0xA0 | lists (head/prev/count: +0x20/+0x24/+0x28, +0x60/+0x64/+0x68, +0xA0/+0xA4/+0xA8) | 0x49456/0x4945A/0x4945E bl 0x102514 | empty | 0xC6364 fills +0x60; emit loop fills +0xA0; trigger moves +0xA0->+0x20; task frees +0x20 |
| +0x2E8 | per-record lock | 0x4946A bl 0xFDA0C | — | task/trigger |
| +0x31C / +0x32C | channel CA / send-word CA (static) | data | 0x4003A590+… / 0x4003AC00+… | never |
| +0x334 | ETE instance (0x10F1F0) | 0x493F8 str.w r4,[r5,#820] | 0x10F1F0 | never |
| +0x338 | messages received (from transport) | 0x4947A memset 0x338..28 B | 0 | 0xC6364 (+= list count) |
| +0x33C | nodes deposited (emit loop) | same memset | 0 | 0xC67EE |
| +0x340 | notifying deposits (deposit op, present=1) | same memset | 0 | 0xC6228 |
| +0x344 | **sending-trigger invocations** | same memset | 0 | 0xC6288 |
| +0x34C | released nodes (trigger) | same memset | 0 | 0xC62E8–0xC62F2 |
| +0x350 | freed messages | same memset | 0 | D2H task 0xC644A–0xC6454 |
| +0x324 | last computed deposit window | — | 0 | D2H task 0xC66BC |

At the end of loop A each channel is enabled: 0x49490 ldr r2,[r3] / orrs r2,r2,#1 /
0x49496 str r2,[r3] (DR +0x00 |= 1). [V]

### 2.4 The deposit task body CA 0xC63C0 and its registration [V]

pcie_msg_init registers the D2H task through the task builder 0xC745C at CA 0x4972A–0x49750
with a 4-word spec {name=0x1043DE, entry=0x000C63C1, arg=0x0010C0F4, prio={2,0xFF}} (literals at
CA 0x497D0/0x497D4; result stored [comm+0xC8]), and the same function installs the ETE dispatchers
and event enables:

    0x49576  [hcc+0x1C] = 0xC625B   ; sending trigger
    0x4957C  [hcc+0x20] = 0xC6803   ; SR receive/drain
    0x49584  [hcc+0x24] = 0xC1903   ; stub (bits 16-20 sink)
    0x4958C  [hcc+0x28] = 0xC18FF   ; stub
    0x496C8  registrar 0xC74B0(0x2D, level 5, handler 0x462F9)
    0x496D6  registrar 0xC74B0(0x2E, level 5, handler 0x4624D)
    0x496E8/0x496EE  enable events 0x2D/0x2E via 0xC6FF4
    0x496F4  mask the ETE status/control word with 0xE0E0F8F8  (hcc+0xC = CA 0x4003A86C)
    0x49700  *CA 0x172130 = 0x0010C0F4   (the notify/message object g)

The task body (0xC63C0–0xC6801, 0x442 bytes; Ghidra forced-Thumb) waits on the event flag
g+0x98 (0xC5146) and work item g+0x50 (0xC23AC), then loops the channels of the ETE instance:
first drains the record+0x20 free-list, then runs the SR (0xCC-stride) receive path, then the DR
(0x354-stride) path. Only the DR path is relevant here.

### 2.5 The deposit window and the emit loop (the stop) [V]

Per DR channel (decompiled function line-level + objdump):

    C66DC  loop channels ch = 0..3
    C66F2  if [record+4] == 0: cache host ring base = [ [record+0x31C] + 0x30 ]   ; DR+0x30
    C6708  lock record+0x2E8;  r7 = [record+0x18] (free frontier)
    C6718  r7count = [record+0x68];  if 0 -> unlock, next channel
    C6722  WINDOW-SCAN:   while ([record+0x18] != [record+0x10])           ; frontier != progress
    C672A      if ops[0x24](record, [record+0x18] & 0x3FF) == 0            ; slot at frontier FREE
    C668E          idx_plus([record+0x18], depth)                          ; advance frontier
               else break                                                  ; occupied -> stop scan
    C673C  if ((([record+0xC] ^ [record+0x18]) << 21) < 0)  ; phase differs ?
    C66A4      pending = ([record+0x18] & 0x3FF) - ([record+0xC] & 0x3FF)
    C6746  else pending = depth([cfg+4]=0x20) - ([record+0xC]&0x3FF) + ([record+0x18]&0x3FF)
    C66B2  if pending < msg_count: r7 = pending ; else r7 = msg_count       ; it hs / mov
    C66BC  [record+0x324] = pending                                        ; last window
    C66CA  r7--;  C66CE adds r3, r7, #1
    C66D0  bne C675C        ; *** pending == 0 -> unlock, next channel (THE STOP) ***
    C675C  EMIT LOOP:  if ops[0x24](record, [record+0xC] & 0x3FF) != 0      ; slot at producer BUSY
    C676E      -> C66D2 (unlock, next channel)                             ; *** second stop ***
    C6770  msg = list_pop(record+0x60); if NULL -> stop channel
    C677C  batch cadence: r8++ vs [record+0x1C](=1); else present=1
    C6792  hdr = 0x409EA(msg) ; if NULL -> free, continue
    C67AC  stamp tag 0x5A at hdr+0xA/+0xB (in the frame), 0xC1D88 = resolve device VA
    C67CE  if u16[cfg+6](=0x680) < u16[hdr+4](len): free, continue          ; oversize drop
    C67D4  deposit(chip, record, buf, len, present) via ops[0x10] = 0xC61E0
    C67E6  list_add_tail(record+0xA0, msg);  [record+0x33C]++

So the two stops are exactly:
* **pending == 0** (C66CA–C66D0) — the window gate, and after a boot lap this is the one that fires;
* **slot busy** (ops[0x24] != 0, C675C–C676E) — the per-slot guard, which would stop the second
  lap even if the window formula allowed it (see §3 P5).

ops[0x24] is the ETE ops table slot +0x24 = **CA 0xC1834** [V, static table + objdump]:

    C1834: 6803        ldr  r3, [r0, #0]        ; record[0] = device staging node array
    C1836: eb03 01c1   add.w r1, r3, r1, lsl #3 ; addr = staging + 8*idx
    C183A: 6848        ldr  r0, [r1, #4]        ; node.word1
    C183C: f3c0 000c   ubfx r0, r0, #0, #13     ; return word1 & 0x1FFF  (0 = free)

A committed node has word1 0x6D2B (present=1) or 0x0D2B (present=0), so & 0x1FFF = 0xD2B != 0
=> busy. **Nothing in the deposit path ever clears that field again**; only the consumer of the
device ring (the ETE A->B copy) would. [V negative for the deposit path; I for the engine being
the clearer — see §10 U2]

### 2.6 The deposit op, commit and notify [V]

    C61E0  deposit(chip, record, buf, len, present)
      node.word0 = buf ; node.word1 = (len16<<16) | (present ? 0x6000 : 0) | 0x0D2B
      if present == 0:  commit only (0xC6254 -> 0xC192A), return
      if present != 0:  commit (0xC621C) ; d2h_notify(chip0, 6) (0xC6224 = 0xC6170)
                        ; [record+0x340]++ (0xC6228-0xC622E)
    C192A  commit(record, node):  idx = [record+0xC] & 0x3FF; base = [record]
           str node.word0 @ base+8*idx ; str node.word1 @ base+8*idx+4
           -> 0xC1906 idx_plus(record+0xC, depth): idx+1, wrap at depth, phase bit 10 toggles
    C6170  notify: id<=0xA && chip==0; g=*(0x172130); lock g+0xC0
           if !(g+0xB8 shadow bit): shadow |= 1<<id
             if g+0xB4 (latch) == 0: latch = shadow; *out[1] = mask (CA 0x40039014)
                                     *doorbell |= 1 (CA 0x40101434); shadow = 0
             else deferred (flush 0xC6108 waits out[1]==0)

The 5th argument present is set by the emit loop's cadence code; with [record+0x1C]=1 every
emitted node takes the present=1 path in the decoded flow, but nothing in the stop analysis depends
on it. The deposit op's **return value is not checked** by the emit loop (C67E4 -> C67E6
unconditionally), so a notify failure (e.g. 0x8B2D from a set latch) does not stop deposits. [V]

### 2.7 The release/credit side — the sending trigger CA 0xC625A [V]

    C6260  if (!ctx || !ctx[0x5C](g) || !ctx[0x14](DR records)) return 2
    C6270  if (ch >= ctx[4]) return -1
    C6288  record[0x344]++                                   ; trigger counter
    C6292  target = (*(u32*)record[0x32C]) >> 16             ; high16 of the DEVICE send word
    C629C  *(u16*)record[0x14] = target                      ; PKTRAM control-word handshake
    C62A0  if (*(u16*)record[0x14] != target) return -1      ; readback gate
    C62BA  while (record[0x10] != target):
    C631E      node = ops[0x28](record, progress & 0x3FF)    ; host B-ring node word0
    C6326      spin up to 0x10000 until u16[node+0xA] == 0x5A5A   ; wait for the copied frame tag
    C634A      idx_plus(local progress, depth)
    C62FA  record[0x10] = target                             ; *** progress advance ***
    C62E8  record[0x34C] += released-count                   ; released counter
    C62FC  move 'released' messages record+0xA0 -> record+0x20   ; to be freed by the task
    C6308  wake g (0xC5128)

The trigger is the **only** writer of record+0x10 and the only writer of the PKTRAM control word.
Its two outside inputs are both **device-hardware-authored**: the status bits that select it
(event 0x2E, bits 24–28 of CA 0x4003A874) and the send word CA 0x4003AC00+4i that supplies
target. The event handler (0x4624C, registered at 0x496C8/0x496D6, enabled at 0x496E8/0x496EE):

    4624C  ctx = 0x10F1F0; r3 = [ctx+0xC] = CA 0x4003A86C; if 0 return
           status = [r3+8] (CA 0x4003A874)
           if status bit29: ack [r3+4] |= 0x20000000; ...
           [r3+4] |= (status & 0x1F1F0000)           ; ack word CA 0x4003A870
           for bit b in (status>>24)&0x1F: fn=[ctx+0x1C](=0xC625A); fn(ctx,b)   ; DR triggers
           for bit b in (status>>16)&0x1F: fn=[ctx+0x24](=stub);   fn(ctx,b)
           d2h_notify([ctx+0x58]=0, 3)

### 2.8 The DR "publish": who writes the ETE DR A-side producer register? [V]

**Answer: nobody at runtime.** The ETE DR block's group-A producer (DR+0x18) is written exactly
once by pcie_msg_init — 0x4943A ldr r2,[r5,#12]; 0x4943C ldr r3,[r5,#796]; 0x49444 str r2,[r3,#24]
— with the record producer, which is 0 at init. There is **no runtime store to any DR-block
register** in the image; the only runtime channel-register stores are the SR-family publishes in
the SR receive path (decompiled function 0xC63C0, SR branch):

    C6678  str r2,[r3,#0x38]   ; SR block +0x38 = [SR record+0x1C]  (0xCC-family; [r3]=[SR+0xB0])
    C6682  str r2,[r3,#0x18]   ; SR block +0x18 = [SR record+0x28]

(These are phase43 §5's "files 0x86678/0x86682" = CA 0xC6678/0xC6682 — reconfirmed [V].) So the
firmware's only publish vehicle toward the ETE engine for the D2H direction is the **PKTRAM
control-word handshake inside 0xC625A** (staging+0x100 = the u16 target). That is the exact
"publish" step that never runs. The engine's own group-A consumer +0x1C and group-B fill +0x3C are
engine-authored; none are touched by the firmware.

### 2.9 What the firmware expects from the host (and why none of it is the stop)

| expectation | evidence | live state | can it restart deposits? |
|---|---|---|---|
| drain out[1] (CA 0x40039014) so d2h_notify/flush can publish | 0xC6170 latch g+0xB4; 0xC6108 spin until out[1]==0 | host drains: hcc_events id6=39, latch/shadow 0 [V*] | no — deposits ignore notify returns (§2.6) |
| publish DR group-B free index +0x38 (destination buffers) | host-owned; vendor re-arms in pcie_ete_sending_trigger | ours 0x400/0x410, fill 0x10 [V*] | no — the firmware never reads it; only the engine would consume it (phase43 §6 negative) |
| group-B base/depth program | host arm; readbacks OK [V*] | OK | precondition only |
| "service the ETE completion interrupt ack" | host-facing 0x40039508/0x40039510; **no firmware reader** [V] | status 0x100 latched | no |
| out[0]/H2D ack service | hcc mailbox (works, H2D consumed 21 nodes [V*]) | OK | no |

---

## 3. The stop-predicate table

Every predicate that can halt the host-bound publish, in execution order. "Live" = our boot state
from the round278 readback / prior reads; "reversible" = can the host change it with a documented,
vendor-legal write?

| # | predicate | site (CA / instruction) | meaning | live | grade | host-reversible |
|---|---|---|---|---|---|---|
| P1 | [record+0x68] == 0 (no messages pending) | 0xC6718 ldr r7,[r4,#0x68]; 0xC671A–1C | deposit task skips the channel | false after the auth window (11 posts entered) | [V] code / [I] live | n/a (not the stop) |
| P2 | [record+0x18] == [record+0x10] (frontier == progress) -> window scan skipped | 0xC6722–0xC6728 | frontier cannot advance past progress | true (both 0) | [V] | no (firmware RAM / no host path) |
| P3 | phase([+0xC]) != phase([+0x18]) -> pending = frontier_lo - producer_lo = 0 | 0xC673C–0xC6744 (lsls r2,r3,#0x15), 0xC66A4–0xC66B0 | **THE STOP**: after one lap the producer's phase bit (0x400) differs from the frozen frontier, so the window is exactly 0 | true after the first 32 deposits/channel | [V] | no (needs progress to advance) |
| P4 | pending == 0 -> channel skipped | 0xC66CA–0xC66D0 (subs r7,#1; adds r3,r7,#1; bne 0xC675C) | window gate | true | [V] | no |
| P5 | slot busy: node.base[producer].word1 & 0x1FFF != 0 | ops+0x24 = 0xC1834; test at 0xC675C–0xC676E (bne 0xC66D2) | ring slot not released by the copy | busy = 0xD2B (committed) after the boot lap; never cleared | [V] code / [I] live | no (word1 is in device PKTRAM; only the copy clears it) |
| P6 | same busy test inside the window scan | 0xC672A–0xC673A | frontier stops at an occupied slot | true | [V] | no |
| P7 | pending-list pop NULL | 0xC6770–0xC677A | no more messages | false | [V] | n/a |
| P8 | oversize / bad message | 0xC67CE (ldrh [cfg+6]=0x680 vs len), hdr resolve NULL | per-message drop | n/a | [V] | n/a |
| P9 | notify back-pressure (latch/shadow) | 0xC6170 / 0xC6108; task entry 0xC64EA–0xC6502 | defers the mailbox publish; **does not stop deposits** | latch/shadow 0 | [V] | n/a |
| P10 | trigger entry gates: ctx/records/g non-null, ch<count | 0xC6260/0xC6264/0xC626A/0xC6270 | trigger cannot run malformed | n/a (never ran) | [V] | no |
| P11 | trigger readback gate: *(u16*)record+0x14 == target | 0xC629C–0xC62A4 | hardware handshake ack | never reached | [V] | no |
| P12 | trigger frame-tag wait: u16[node+0xA] == 0x5A5A | 0xC6326–0xC6348 | waits for the copied frame, 0x10000 timeout | never reached | [V] | no |
| P13 | **event gate**: CA 0x4003A874 bits 24–28 must rise | 0x4624C; status at [0x4003A86C+8]; ack +4 | selects the channel and calls the trigger | **never** (status 0, send words 0, record+0x344=0) | [V] code / [V*] live | **no** — hardware-owned/raised (see §5) |

Not a predicate (checked and excluded):
* the boot **exception mask** CA 0x00040008 (non-zero on some boots, e.g. 0x04000010 [V*]):
  it is the exception-log word; the D2H path does not read it, and the dispatchers are IRQ
  handlers that run regardless.
* the firmware **channel enable** DR+0x00: set to 1 at init (0x49490–0x49496) and live 1 [V*];
  not a gate that changes per-message.
* the host-facing ETE intr word 0x40039508 / status 0x40039510: no firmware reader [V].

---

## 4. The 64-node explanation (with evidence)

**64 = 2 active DR channels x ring depth 32. It is a ring-depth artefact, not a firmware queue
cap.** Evidence:

1. **Ring depth is 32.** DR+0x14 is programmed to depth-1 = 0x1F from cfg[4] = 0x20
   (pcie_msg_init 0x4942E–0x49438; cfg table CA 0x104078+12*ch has depth byte +4 = 0x20 [V]).
2. **The window formula gives exactly one lap initially and zero afterwards.** With
   producer = frontier = progress = 0 the phase branch at 0xC6746 computes
   pending = 32 - 0 + 0 = 32; the emit loop then deposits 32 nodes (the slots were zeroed/committed
   for the first time), the commit's idx-plus wraps the producer 0x000 -> 0x400 (phase bit 10).
   Now pending = (0x18&0x3FF) - (0xC&0x3FF) = 0 - 0 = 0 (phase differs, 0xC66A4 path), and the
   channel is skipped from then on. [V arithmetic, from the quoted instructions]
3. **Two channels carried the boot burst.** rd_status on the stalled boot: nodes=64 frames=64
   = dr0 32 + dr3 32 (REPORT §15.2) [V*]; the D2H node histogram g1 28 + g3 4 + g4 32 = 64
   (REPORT §248.1) [V*] is consistent with one 32-node lap on each of two channels. Which
   message class goes to which DR record is decided by the per-type lookup in the transport
   (FUN_000c6364: r5 = [[desc+4]+4] = the DR record), and the per-type table is
   runtime-staged — exact mapping [U].
4. **No 64 constant exists anywhere in the path.** The firmware caps are the queue batch cap
   u16[qcfg+4] = 0x64 = 100 (A12 §4.4), group1 max_id = 40 (A12 §4.3), and the per-batch
   present cadence byte record+0x1C = 1. The host direct reader's own rd_status 64 is just
   "32 nodes read on each of two rings". [V]
5. **Why it is exactly at boot:** the boot task deposits its ready/OAM/heartbeat messages before
   any engine service; they fill one lap on the two records they route to. The ring is then
   "full" from the deposit side forever, because the copy that would release it is never commanded
   (P13) — so the client auth's 11 accepted g1/id13 posts (REPORT §288/289) arrive with the window
   already closed.

---

## 5. Host-leverage table

| # | candidate host lever | evidence for | evidence against | verdict |
|---|---|---|---|---|
| H1 | H2D messages / ETE availability announce (hcc_sr_announce, pcie_msg_send(chip,5)) | the SR path works (21 nodes consumed) | round-227 announce negative [V*]; no H2D id reaches event 0x2E (raise census: no site raises 0x2D/0x2E, ete-wake §4) | **no** |
| H2 | mailbox out[1] drain / ack (0x40101438) / re-arm (0x40101414) | required for notify liveness | deposit ignores notify returns; latch/shadow are 0 and the stream is still dead (§2.9) | **no** (already satisfied) |
| H3 | DR group-B +0x38 republish / +0x38 := fill (E1a, ete-wake §5.1) | the vendor working boot shows published == fill; ours is out of phase (0x400 vs 0x10) | round-225 hcc_dr_republish (pub=0x410) negative [V*]; the firmware never reads +0x38 (phase43 §6) so it cannot unblock the deposit gate; only the engine could benefit | **[I] untested, one fire** |
| H4 | ETE completion status ack (W2, A21 §4) | vendor host acks its own status | no firmware reader of 0x40039508/0x40039510 (whole-image negative, ete-wake §3); our status has no DR bits | **no (diagnostic only)** |
| H5 | glue chn_res RMW CA 0x400392E8 &= 0xFFFFFC20 (W1, A21) | a vendor-exact init write we never perform; pre = 0x3FF vs vendor post 0x20 [V*]/[V] | semantics of the cleared bits [U]; SR direction works, so it cannot be a whole-engine gate | **[U], best fire candidate** |
| H6 | write DR send words CA 0x4003AC00+4i | they are host-accessible region-3 registers | device-authored state; no image writer; writing them cannot raise event 0x2E (no software raise site) — would be fabricating hardware state | **no** |
| H7 | write ETE status/ctrl CA 0x4003A86C/+0x870/+0x874 | same window | firmware clears/masks it at init; the dispatcher is IRQ-vectored, not polled — a host write neither invokes it nor acks for it | **no** |
| H8 | write firmware RAM to fake progress/frontier (driver has fw-RAM write paths) | record fields are host-readable | not a vendor-legal write; the frontier scan still stops at the committed node word1 (P5), so fake progress alone does not reopen the window; it would need device-PKTRAM word1 writes too | **no (non-vendor, insufficient)** |
| H9 | host PCIe config / remap / iATU | — | A21: the only vendor host ETE writes are already present; remap enable fired negative (REPORT §18.2) | **no** |
| H10 | host-side DMA/ring re-layout to make the engine's B ring in phase | — | +0x38 is exactly H3; base/depth already vendor-exact | **no new lever** |
| H11 | host heartbeat/idle messages, G18 response waits, etc. | — | unrelated to the DR deposit task; no path to 0x4624C/0xC625A | **no** |

**Verdict: firmware-only.** The stop is inside the firmware task and is armed by a device-hardware
event the host cannot author. The only honest host-side experiments left are the two engine-state
parity writes (H5 W1 first, H3 E1a second), and neither is a documented lever — both are
falsification fires against the hypothesis that the engine would start and raise 0x2E if the
missing vendor state were supplied.

---

## 6. What would need a firmware patch (staged, **NOT authorized**)

Same class as PD4/PD16/PD27/PD28 (attended fire, diagnostic image, reboot-reverted). All CAs below
are firmware CPU addresses; patches are 2-byte Thumb instruction edits.

**F1 — bypass the deposit gates, let the host direct reader receive the auth (cheapest decisive).**
Goal: make the firmware deposit each queued host-bound message into the device PKTRAM ring
regardless of the engine's release state, so the already-working direct reader can read it. Three
2-byte edits in the D2H task:
1. CA 0xC66D0 bne.n 0xC675C -> b.n 0xC675C (always enter the emit loop; the loop still stops
   on a null message list and after r7 iterations — with the pending calc patched below r7 is the
   message count);
2. CA 0xC66B4 it hs + CA 0xC66B6 mov r7,r3 -> nop; nop (do not clamp the loop count to the
   computed window; r7 keeps the message count from 0xC6718);
3. CA 0xC676E bne.n 0xC66D2 -> nop (do not stop on a still-busy slot; the ring wraps and the
   host stays current).
Risk (must be stated in the fire plan): the firmware would overwrite not-yet-read device-ring
slots; the direct reader polls at tens of ms and a client auth burst is ~11 messages against depth
32, so an overrun is unlikely but possible — the reader's overruns counter must be watched and
frame delivery must be checked immediately. Expected PASS: the next auth window produces
rd_status nodes > 64, a new g1/id13 node, mgmt path rx_delivered > 0, and the client's auth is
answered (association may still hit other walls). This answers "is deposit -> host delivery the
only remaining gap?" in one boot. Cost: patch build + one attended cold boot (~2–3 h + 30 min).

**F2 — play the hardware role: command the copy from firmware (tests the DR engine itself).**
Patch 0xC625A so target = [record+0xC] (the producer) instead of hi16(send word):
replace CA 0xC6292 ldr r3,[r4,#0x32C] + CA 0xC6296 ldr r5,[r3] + CA 0xC629A lsrs r5,r5,#0x10
with a 2-instruction sequence that loads the packed producer into r5
(e.g. ldr r5,[r4,#0xC] + nop), then call the trigger from the deposit task after the emit loop
(one extra hook/patched BL). Expected PASS: record+0x344/+0x34C move, DR fills advance past
0x10, 0x4003A874 bits 24–28 rise, progress advances and the window reopens — i.e. the DR engine
can copy. Expected FAIL: record+0x344 > 0 but fill/status static => the engine itself is gated by
device state (door/global), closing the engine line for good. Cost: patch build + attended boot
(~3–4 h + 30 min). **F2 is the only test that separates "firmware never commands" from "engine
cannot copy".**

**F3 — engine-role patch from the host side: not possible.** No host write can invoke 0xC625A
(no H2D/mailbox route reaches it; the only caller is the hardware-event handler).

---

## 7. Read-only witness pack (next boot; zero writes)

Purpose: on the *next* boot (any boot, no fire needed beyond the boot itself), show exactly which
stop predicate fired, and whether the device ever raised the DR service state. Everything below is
a read of a word some existing probe already reads or of a bounded, documented window; **no
writes, no new module parameter, no /dev/mem, no locks**. Add the rows to the existing ete_dump
(device IO + ETE window) and to rd_status/poststate (firmware RAM and PKTRAM).

Address formulas: **CPU RAM -> BAR0 = 0x6B8000 + CPU** (region 5); **device IO CA -> BAR0 =
0x3B8000 + (CA - 0x40000000)** (region 3); **PKTRAM CA -> BAR0 = 0x1D8000 + (CA - 0x01000000)**
(region 2). Records: CA 0x10F2B8 + 0x354*ch.

| id | what | CA (CPU or CA) | BAR0 | width | expected / interpretation |
|---|---|---|---|---|---|
| V1 | ETE status word | 0x4003A874 | 0x3F2874 | u32 | 0 = hardware never raised DR service (our boots); bits 24–28 = per-DR-channel service events (should rise if the engine requests work) |
| V2 | ETE ack word | 0x4003A870 | 0x3F2870 | u32 | firmware's write-1-clear of the status; nonzero residual bits = an ack path issue |
| V3 | ETE status/control | 0x4003A86C | 0x3F286C | u32 | init-masked with 0xE0E0F8F8, bits 12/29 cleared |
| V4 | DR send words | 0x4003AC00/04/08/0C | 0x3F2C00/04/08/0C | u32 each | {hi16 target, lo16 progress} packed; 0 on our boots; vendor live DR0 0x041E041E, DR3 0x00050005 [V*] — nonzero = the device/engine side has run |
| V5 | DR0–3 producer | 0x10F2C4 + 0x354*ch | 0x7C75C4 + 0x354*ch | u32 packed | the node-commit counter: changes only when the deposit op commits |
| V6 | DR0–3 progress | 0x10F2C8 + 0x354*ch | 0x7C75C8 + … | u32 packed | **the decisive one**: 0 forever = trigger never advanced; nonzero = engine service path ran |
| V7 | DR0–3 free frontier | 0x10F2D0 + 0x354*ch | 0x7C75D0 + … | u32 packed | 0 with V6=0 = window frozen |
| V8 | DR0–3 pending messages | 0x10F2B8+0x68 + 0x354*ch | 0x7C75D8 + … | u32 count | **the smoking gun**: >0 after an auth window while V5 unchanged = messages parked before the deposit (the predicted state) |
| V9 | DR0–3 last window | 0x10F2B8+0x324 + 0x354*ch | 0x7C77DC + … | u32 | 32 on the boot lap, then 0 |
| V10 | DR0–3 counters | 0x10F2B8+0x338/+0x33C/+0x340/+0x344/+0x34C/+0x350 + 0x354*ch | 0x7C75F0, F4, F8, FC, 0x7C7604, 0x7C7608 + … | u32 each | msgs-in / deposits / notifying deposits / **trigger count** / released / freed; a +0x68>0 with +0x33C static = stop at the window; +0x344>0 = trigger ran |
| V11 | node word1 at the producer index | [record+0] (staging CA) + 8*(prod&0x3FF) + 4, via PKTRAM window | 0x1D8000+(CA-0x01000000) | u32 | low 13 bits: 0xD2B = committed/busy (ring full from the deposit side, copy never released it); 0 = free (then only the window is the stop) |
| V12 | node word1 at slot 0 | staging + 4 | same | u32 | 0xD2B after the boot lap = the exact slot the emit loop would reuse |
| V13 | host census (unchanged) | hcc_events / rd_status / mgmt path | sysfs | — | nodes, frames, id6 count, latch/shadow, mgmt rx_delivered |

**Decision matrix (one boot, pre/post client auth window):**

| V6 progress | V10 trigger | V1 status | V8 pending | V11 word1 | verdict | next |
|---|---|---|---|---|---|---|
| 0 | 0 | 0 | >0 on >=1 channel | 0xD2B | **predicted**: the window wall + hardware event never raised. Deposit path stops before commit; host lever impossible; the engine line is closed unless W1/E1a can start the hardware | W1 fire (§8 N2), then firmware patch F1 if the goal is association |
| 0 | 0 | bits 24–28 set | >0 | 0xD2B | firmware event-delivery gap (dispatcher/IRQ), not hardware — investigate the 0x2E registration/enable and the boot exception state | read the 0x2D/0x2E registration words + mask |
| 0 | >0 | any | >0 | any | the trigger ran but progress did not move (readback/tag wait) — engine accepted the command, copy did not happen | F2 becomes the engine-state test |
| >0 | >0 | bits 24–28 rising | 0 | 0 | the engine path works and deposits continue; the stall is elsewhere (e.g. no further messages) | close this line |
| any | any | any | 0 with g1id13 stats moved | any | the transport splice (0xC6364) dropped the batch — check its four gates (type record / DR record / list) | probe the per-type table |

**Where to add it (zero writes):**
* ete_dump_show() (hi5622_cfg80211.c:2653) already maps the ETE BAR0 (HI5622_ETE_BAR0) and the
  host intr block: append V1–V4 (they are ETE_BAR0+0x86C/0x870/0x874 and +0xAC00+4i; both are
  inside the same mapping class the attribute already reads).
* rd_status_show() in d2h.c already reads the DR records (HI5622_D2H_REC_CPU0, stride 0x354,
  prod_shadow) and the PKTRAM node window: append V5–V12 (per-channel extra words + the two node
  words). All reads fit the existing fail-closed gates (!ctx || !ctx->windows_programmed,
  record layout self-check) and the same bounds checks; output grows by ~4 x 11 words plus 6 status
  words, well under PAGE_SIZE.
* The witness does not need a new module parameter; it is safe on any boot and on the currently-up
  round278 boot (a fresh boot is preferable only because a client auth attempt must land in the
  window).

---

## 8. Ranked next steps (with cost)

**N1 (rank 1, zero writes) — take the §7 witness pack on the next boot.**
Cost: host-side edit to two existing read-only attributes + one ordinary boot (no write class, no
new parameter, ~1–2 h build + 15 min reads). It decides, in one boot, between "window wall"
(predicted), "event delivery gap", "transport splice drop", and "engine actually copies". Every
later fire (W1, E1a, F1, F2) is uninterpretable without this baseline; run it first.

**N2 (rank 2, one fire) — W1: glue chn_res parity, CA 0x400392E8 &= 0xFFFFFC20.**
This is A21 §4's ete_arm_parity=1, default-off, fail-closed. My decode does **not** retire it:
it is the only *vendor-exact* ETE write our arm is missing, and it is the only host-side write
that could plausibly change per-channel engine resources (its bits 0–4/6–9 are [U], A21). If the
engine then starts, V6/V4/V1 rise and the deposit wall opens — everything else is already in place.
Predict FAIL (A21), but it is worth exactly one falsification fire because the payoff is the whole
D2H path. Cost: one attended cold boot (~20–30 min fire + analysis); the write is 32-bit MMIO,
readback-verified, reboot-reverted. **W2 (status ack) should ride along only as a diagnostic
(no expected D2H effect — no firmware reader); do not count it as a second lever.**

**N3 (rank 3, one fire) — E1a: DR +0x38 := fill.**
wifi-ete-wake's host-owned state delta (vendor published == fill; ours 0x400 vs 0x10). Plausible
only under the "host publish/re-arm raises 0x2E" mechanism; round-225's out-of-phase 0x410
republish was negative. Cost: one attended boot. Rank after W1.

**N4 (rank 4, diagnostic firmware patch) — F1 (§6).**
If the goal is the client association rather than the engine, F1 (3 two-byte edits) is the only
path that can deliver the auth to the host, because it works with the direct reader and ignores
the engine. Cost: patch build (~2 h) + one attended cold-boot fire with the firmware-patch
procedure + analysis (~30 min); risk bounded (ring wrap) and stated in the fire plan. **Staged,
NOT authorized** — needs the Lead's decision.

**N5 (rank 5) — F2 (§6): command the copy from firmware, test whether the DR engine can copy.**
Only if N4/F1 shows the deposit path is otherwise fine and the project wants the vendor-style
engine path. Cost ~3–4 h + one boot.

**N6 (rank 6, close-out) — retire the host-ETE-start line.** A21 already proved no host start
exists; this decode shows the deposit loop is not host-gated either. Keep the W1 fire (N2) as the
single falsifier; do not spend further fires on host ETE register work (W2, +0x38 variants beyond
E1a, remap, ctrl/+0x48, channel enables).

---

## 9. EVIDENCE-INDEX row draft (next free id at decode time: **EV-470**)

| ID | phase | claim | tag | refs | regen |
|---|---|---|---|---|---|
| **EV-470 | 8.2 | A22 — THE FIRMWARE D2H DEPOSIT WALL: publishing stops after one ring lap because the deposit window collapses to zero and only the device-hardware ETE service event (never raised in our boot) could reopen it; no host lever; read-only witness pack specified (2026-12-03, host-only decode of the pinned FIRMWARE.bin).** Decoded the firmware deposit worker end-to-end. Transport handover: the D2H send callback at the static ETE-instance field CA 0x10F268 (= hcc+0x78 = 0x000C6365, FUN_000c6364) checks desc/per-type/DR-record/list pointers, locks record+0x2E8, adds the list count to record+0x338, splices the message list into the DR channel record's pending list (record+0x60, count record+0x68) and wakes the D2H task (0xC5128). D2H task CA 0xC63C0 (registered by pcie_msg_init CA 0x4972A–0x49750 via 0xC745C with entry 0xC63C1, arg g=0x10C0F4; event flag g+0x98, work item g+0x50) runs per DR record (stride 0x354, base CA 0x10F2B8; layout +0x00 staging / +0x08 cfg / +0x0C producer / +0x10 progress / +0x14 PKTRAM-control-word ptr / +0x18 free frontier / +0x1C cadence / +0x20,+0x60,+0xA0 lists / +0x2E8 lock / +0x31C chan CA / +0x32C send CA / +0x334 hcc / +0x338 msgs / +0x33C deposits / +0x340 notifying deposits / +0x344 triggers / +0x34C released / +0x350 freed). Deposit window: scan 0xC6722 advances frontier over free slots only while frontier != progress; pending = 0xC6746/0xC66A4 packed distance; min(pending, msgcount) (0xC66B2); pending==0 skips the channel (0xC66CA–0xC66D0). Emit loop 0xC675C–0xC67F8: slot-free guard = ETE ops+0x24 CA 0xC1834 returning node.word1 & 0x1FFF (0xD2B when committed); pop msg; stamp tag 0x5A; resolve dev VA 0xC1D88; u16[cfg+6] (=0x680) size gate; deposit op 0xC61E0 (ops+0x10): node {buf, len<<16 | present?0x6D2B:0x0D2B}, commit 0xC192A (node at staging+8*(prod&0x3FF), packed idx-plus 0xC1906 with phase bit 10), present=1 -> d2h_notify(0,6) 0xC6170 (out[1] CA 0x40039014 + doorbell CA 0x40101434, latch g+0xB4/shadow g+0xB8) + record+0x340++; the loop does not check the notify return. Release side: the ONLY writer of progress and of the PKTRAM control word is sending trigger 0xC625A (target = hi16 of device send word CA 0x4003AC00+4i, handshake write/readback into record+0x14, waits frame tag 0x5A5A, sets progress=target, adds released, moves messages +0xA0->+0x20, wakes g), invoked ONLY by ETE event-0x2E handler 0x4624C (registered 0x496D6, enabled 0x496EE) on status CA 0x4003A874 bits 24–28 (ack +4 CA 0x4003A870); status/send words are hardware-authored (no image writer; no image site raises 0x2E). The firmware's only runtime channel-register publishes are the SR-family stores CA 0xC6678/0xC6682; the DR A-side producer register (DR+0x18) is written once at init (=0), so the DR "publish" is only the trigger's PKTRAM control-word handshake. Boot state (round278 + prior reads): record+0x344=0, send words=0, status 0, rd_status nodes=64 = dr0 32 + dr3 32 = one blind lap on each of TWO DR channels => 64 = 2x32 ring-depth artefact, NOT a queue cap (caps: 100 batch / 40 max_id / 1 cadence). The 11 accepted g1/id13 auth posts therefore park in record+0x60 with no commit -> no notify -> nothing for the direct reader (the R1 signature). Host-leverage verdict: NO host-writable input restarts the deposit (splice/notify/deposit ignore host state; send/status words hardware-owned; no H2D path to 0x4624C/0xC625A); only the two engine-state parity writes remain (W1 glue chn_res CA 0x400392E8 &~... first, E1a +0x38:=fill second); a real restart needs a staged firmware patch (F1 gate-bypass = 3 x 2-byte edits at CA 0xC66D0/0xC66B4/0xC676E; F2 fake-hardware trigger). Read-only witness pack §7 (V1–V13: ETE status/send words; DR record producer/progress/frontier/pending/counters; node word1 at producer) with decision matrix. | [V] code (own objdump + forced-Thumb Ghidra of the pinned image) / [I] engine-clears-word1 and channel-mapping / [U] what raises 24–28 in a working boot | next/trackA/A22-firmware-deposit-stop.md; A12 §4.4; d2h-direct §1.1–1.3; ete-wake §2–§7; ready-emit §2; phase43 §5; REPORT §290/§292 | $OD -D -b binary -m arm --disassembler-options=force-thumb --adjust-vma=0x40000 --start-address=0xC61E0 --stop-address=0xC6802 .../FIRMWARE.bin (deposit op/task/emit); --start-address=0xC1834 --stop-address=0xC1860 (ops accessors); --start-address=0xC192A --stop-address=0xC196C (commit/idx-plus); --start-address=0xC625A --stop-address=0xC6356 (trigger); --start-address=0x4624C --stop-address=0x462F0 (dispatcher); --start-address=0x49334 --stop-address=0x494B0 (record init); --start-address=0x49550 --stop-address=0x49810 (installs/events). Ghidra forced-Thumb: 0xC63C0/0xC61E0/0xC625A/0x4624C. Static table: bytes 0x10CEDC 80, bytes 0x10F1F0 256, bytes 0x104078 48 |

---

## 10. Honest uncertainties

| tag | claim | status / what would move it |
|---|---|---|
| [U1] | What raises the ETE status bits 24–28 in a working boot (copy completion vs host +0x38 re-arm vs a MAC/device send request) | not decidable from the image: no image writer/raiser; the vendor golden read of 0x4003A874 was also idle [V*]; moves only with a working-boot trace (vendor) or a firmware F2-style experiment |
| [U2] | Who clears node.word1 & 0x1FFF after a deposit | the deposit path never does [V negative]; the only device-ring consumer is the ETE A->B copy, so the hardware must clear ownership [I]; F2/V11 would confirm |
| [U3] | Why the boot burst landed on DR0 and DR3 (and which record the auth's g1/id13 takes) | the per-type -> DR-record lookup is inside FUN_000c6364 via a runtime-staged per-type table ([[desc+4]+4]); witness V8 per channel answers the auth case |
| [I1] | The D2H task's argument is the notify object g (0x10C0F4) and its hcc instance is reached via [[[g]]] | follows the task registration spec (entry 0xC63C1, arg 0x10C0F4) and the body's g+0x98/g+0x50 waits; the object graph above g is runtime-initialised (bss) and not statically resolvable |
| [I2] | The TX-thread -> FUN_000c6364 dispatch | the callback body and the static field hcc+0x78 are [V]; the TX-thread-side ops table is runtime-installed so the dispatch line is cited from A12 §4.4 as [V*] |
| [I3] | The "free frontier" semantics (window scan bounded by progress) | verified from the decompiled loop and the arithmetic matches the observed 32 -> 0 lap exactly [V code + I live]; a boot with the witness pack would show the frontier/progress pair directly |
| [U4] | Whether W1 or E1a can make the device raise 0x2E | the two staged falsification fires; no static evidence either way (bits/relationship semantics [U]) |
| [U5] | Whether F1's ring-wrap risk is acceptable for the direct reader | depends on the reader's poll rate vs the auth burst; the existing overruns counter is the guard; staged-not-authorized |
| [V-neg] | The deposit loop cannot be unblocked by host state | splice/notify/deposit read no host field; out[1]/latch/shadow only defer the mailbox publish (P9); +0x38 is never read by firmware (phase43 §6); the host-facing ETE intr word has no firmware reader (ete-wake §3) |

---

## 11. Pins and reproduction

    OD=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    sha256sum $FW   # 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b

    # firmware windows (CA = file offset + 0x40000; force-thumb; objdump SIGSEGVs on some starts, retry +2..+4)
    $OD -D -b binary -m arm --disassembler-options=force-thumb --adjust-vma=0x40000       --start-address=0xC61E0 --stop-address=0xC6802 $FW     # deposit op -> D2H task body (incl. emit loop)
    $OD ... --start-address=0xC17EC --stop-address=0xC1880 $FW # ETE ops accessors (+0x24 = slot-free)
    $OD ... --start-address=0xC1906 --stop-address=0xC196C $FW # idx-plus + commit
    $OD ... --start-address=0xC6108 --stop-address=0xC625A $FW # flush + notify + deposit op
    $OD ... --start-address=0xC625A --stop-address=0xC6356 $FW # sending trigger
    $OD ... --start-address=0x4624C --stop-address=0x462F0 $FW # event-0x2E dispatcher
    $OD ... --start-address=0x49334 --stop-address=0x494B0 $FW # pcie_msg_init DR record init loop
    $OD ... --start-address=0x49550 --stop-address=0x49810 $FW # installs, event registration, task spec

    # static tables (bytes; all [V]): ops table CA 0x10CEDC; ETE instance CA 0x10F1F0;
    # DR cfg entries CA 0x104078+12*ch (depth byte +4 = 0x20, ctrl +5 = 0, u16 max +6 = 0x680)
    PY=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python
    cd opensource/docs/incoming/wifi-ready-emit/tools
    $PY fwdis.py bytes 0x10CEDC 80 ; $PY fwdis.py bytes 0x10F1F0 256 ; $PY fwdis.py bytes 0x104078 48
    $PY fwdis.py dis 0xC1834 44    # slot-free accessor
    $PY fwdis.py callers 0xC6170   # notify callers: 0xC6224 (deposit op), 0xC6998
    $PY fwdis.py callers 0xC625A   # none by imm (it is a data-table slot: hcc+0x1C)
    $PY fwdis.py callers 0xC63C0   # none by imm (task entry: pcie_msg_init 0x497D4 data)

    # forced-Thumb decompile (host-only, /tmp scratch; script under /tmp/gh_scripts)
    ghidra-headless /tmp/ghfw2 proj -import $FW -processor ARM:LE:32:v7 -loader BinaryLoader       -loader-baseAddr 0x40000 -scriptPath /tmp/gh_scripts       -postScript ForceThumb.java /tmp/ghfw/f_thumb.c 0xC63C0 0xC61E0 0xC625A -deleteProject

    # live evidence cited (not re-derived): build/linux-kbuild/waves/round278-control/box-out.log,
    # REPORT sections 290/292 (rd_status nodes=64, hcc_events id6=39/id2=1, queue0 drained,
    # g1id13 +11, mgmt rx_delivered=0), ete_dump intr block values, glue chn_res 0x3FF / ETE status 0x100.

---

*Host-only decode. Nothing outside this file was written; the driver tree and all repo files are
untouched; no commit. Reproduction commands are above and the EVIDENCE-INDEX draft is §9.*
