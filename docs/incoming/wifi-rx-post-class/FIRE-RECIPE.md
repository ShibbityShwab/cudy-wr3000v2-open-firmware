# FIRE-RECIPE - the PD5B boot: the combined probe pack that discriminates A vs B

**Lane:** wifi-rx-post-class. HOST-ONLY lane: this document is the procedure only. The
Lead fires, with a human at the bench, `tools/bench-link.sh` PASS and the recovery door
READY (`tools/recovery-card.sh`). The pack is **read-only** (only the standard ladder
H2D posts, as in every prior pass). **The only artifact loaded is the already-staged
PD5B-MGMT firmware** (`/lib/firmware/hi_wifi/FIRMWARE.PD5B-MGMT.bin`, sha256
`8cbcb8fd...a6f34`); this lane builds nothing and writes no register.

**Goal:** one boot answers both branches - (A) do host g1 id13 frames deliver? and (B)
if not, **which** gate dropped them, named by the firmware's own log ring.

**PASS (branch A) = host g1 id13 > 0 with page golden:1 / mask 0.**
**Branch B = g1 id13 = 0; the log ring names the gate (TABLES T4).**

## Preconditions

1. `tools/bench-link.sh` PASS; recovery door armed; a human present.
2. Lock the tuple: the accepted R5 load line (68 params) with
   `fw_path=hi_wifi/FIRMWARE.PD5B-MGMT.bin`; one boot for the whole pack.
3. The PD5B fire recipe's `H0`-`H3` apply unchanged
   (`opensource/docs/incoming/wifi-fw-class-patch/FIRE-RECIPE-PD5B.md`): fresh power
   cycle, push + sha verify, one load, W2 heads, C2 TYPE 1, N1 = body4 `{4,0,0,0}`,
   the 2.4 AP `cudy-ap-test-he` AP-ENABLED and beaconing, no client.
4. Read helper `bar0read3` loaded; it refuses unaligned reads and the RC misc window.
   **No write path is used anywhere in this pack.**

## The pack (one pre pass, one burst, one post pass)

### P0 - baseline (read-only)

    D=/sys/bus/devices/0000:00:00.0   # (the bench's usual $D)
    cat $D/boot $D/status            # page golden:1, mask 0
    # the host D2H catalogue: ready pair + heartbeat, no g1 id13 in the pre-window

### P1 - the class source pair (the classgate3 pins; informational here)

    bar0read3 0x403B82CC    # u32 RC config class word; class nibble = (v>>9)&0xF
    bar0read3 0x403B82C4    # u32 RC config pool word; expect 0x7298
    bar0read3 0x40827BD7    # u8 template record class byte (identity address)

Record; **never write either register**. On the PD5B image the template byte is the
live nibble (PD5B does not patch the packer) - expect a byte whose low half is the
class nibble from P1a. Do not judge the fire on it.

### P2 - the counters and records (pre)

    bar0read3 0x4082D8B0    # P24 band0+0xCC0..0xCC3 (u32 lanes)
    bar0read3 0x4082D8B4    #       +0xCC4..0xCC7 (carries +0xCC5 = the G8 counter)
    bar0read3 0x4082D8B8    #       +0xCC8..0xCCB
    bar0read3 0x4082D8BC    #       +0xCCC..0xCCF (+0xCCC/+0xCCD/+0xCCE)
    bar0read3 0x40831290    # P-g1: g1 item[13].stats
    bar0read3 0x40829FB4    # P-dest0: 6 words {0,0x103FB8,0x171B70,0x171E1C,0x171F54,0x171FA8}
    bar0read3 0x40829C30    # P-q0: q0+0xC0 notifier, expect 0x00171E1C
    bar0read3 0x40814A66    # P-chip: u8 chip0+0x5E (S4 family)
    bar0read3 0x4082CF38    # P-list: band0 RX list +0x348 head
    bar0read3 0x4082CFD8    # P-list: band0 RX list +0x3E8 head

The P24 dword's byte lanes carry: `+0xCC0`/`+0xCC1` = the per-descriptor decode
counters (`0xBA240`-`0xBA248`), `+0xCC5` = the G8 cap counter (the ONLY counter in the
post-class chain), `+0xCCC` = the forward-prep fail (`0xBA3FC`), `+0xCCD` = the report
alloc fail (`0xBA41E`), `+0xCCE` = the producer post fail.

### P3 - THE LOG RING (new; the decisive read)

    bar0read3 0x407D081E    # u16 log-ring write offset; VALID iff <= 0x650
    bar0read3 0x407D0820    # u8  log-ring record count
    # then dump the ring in dwords, 0x407D01CE .. 0x407D081E (0x650 = 404 dwords)
    # (a bounded loop of bar0read3; no writes)

Validity test: if the offset word is `0xffff`/`> 0x650`, record a **window miss** for
this region and skip P3's decode (the rest of the pack stands). If it is valid, keep
the ring bytes for the post diff. The ring is the firmware's own log; records are
0x19-byte appends with magic `u16 0x17E` at +0 and the **log id at +0xE** (TABLES T4).

### P4 - the stimulus + the decisive delivery read

1. The standard F1 auth burst from the laptop at the AP (bounded: 10 attempts,
   0.4 s apart, as the fw-f1-capture recipe).
2. **THE DECISIVE READ: the host g1 id13 count (D2H catalogue).** >0 = branch A.
3. Page / mask: `cat $D/boot $D/status` + the mask CA 0x40008 read. Any mask != 0 ->
   standard abort (record mask + P25/P26, no further stimulus, power-cycle).

### P5 - post reads (repeat P1's P-class-A2, P2, P3)

    bar0read3 0x403B82CC    # class word (unchanged - informational)
    bar0read3 0x4082D8B0    # P24 delta
    bar0read3 0x40831290    # P-g1 delta
    bar0read3 0x407D081E    # new log-ring offset
    bar0read3 0x407D0820    # new count
    # + the ring dump again; diff the new records (post offset-relative)

Compute: g1 id13 delta; P24 byte deltas; **the new log ids in the ring** (the records
between the pre and post offsets; if the ring wrapped, the records between the wrapped
positions).

## The decision table (the whole point of the boot)

| g1 id13 | P24 (+0xCC0/1) | P24 (+0xCC5) | new log ids in the ring | conclusion | next |
| --- | --- | --- | --- | --- | --- |
| > 0, golden:1, mask 0 | move | 0 | (no class/route drop id) | **BRANCH A - the mgmt class check WAS the last gate** | close the F1; the fix is the per-frame class stamp (PD5C, TABLES T5) or the vendor-class route; PD5B is retired |
| 0 | move | 0 | **0x984** or **0x6ED** | the PD5B image did not take / the compare was not the loaded one | verify the fw sha + the boot log; no further patch |
| 0 | move | 0 | **0xA6A** | **BRANCH B2 - the live class is 0/3; Gclass drops it** | the class source is unclassified: report; only a Gclass accept (Lead safety decision) or a vendor-stock boot can open it |
| 0 | move | 0 | **0x8A5** | branch B1 - the module-context lookup failed (`0xBA07E`) | report; the drop is the route, not the class; the PD5C/PD5B patches cannot help |
| 0 | move | 0 | **0x822** | branch B1 - the enqueue failed (`0xBA092`) | report; check the frame node's geometry via P-list/P-dest0 |
| 0 | move | 0 | **0x49F** | branch B1 - G7 (dest resolver `0xBC524` returned 0) | report; the classgate S6 |
| 0 | move | **moves** | 0x497 | G8 - the frame_len cap | frame-length programming; not the class |
| 0 | move | 0 | **0x4B3** | the post failed | re-check P-dest0/P-q0; the D2H channel |
| 0 | **0** | 0 | (only 0x9A4/0x9F5/0x9EE/0x384) | the frame died BEFORE the class checks (S3-S5) | report; not the class, not the post |
| 0 | move | 0 | the ring is unreadable (P3 window miss) | inconclusive for B1's site | fall back: the split is not observable statically; record and re-run the ring on the next boot |

**Note on the split (`0xB9D1E`):** if the ring shows **only** the local-path family
(`0x6FC`/`0x6ED`/`0x68E`/`0x629`/`0x63A`/`0x62F`/`0x660`) and never the host family
(`0x8A5`/`0x822`/`0x49F`/`0x4B3`), the frame took the `&0xC == 8` destination branch -
the structural no-delivery outcome. Record it; it means the MAC's descriptor marks the
frame for local consumption.

## Post-fire actions

* **Rollback** = the PD4 load line (PD5B is a separate file; PD4 is on the box). The
  diagnostic image is retired after this boot.
* One boot per tuple; no retries with another image; a failed read is recorded and
  stops the step (never retry another width/address).
* Never write CA `0x400392F0`; never read the RC misc window (host 0x10160000-class /
  firmware 0x4016xxxx); do not write the class config register (the W3 line is closed).
* Never write the log ring or its offset/count; P3/P5 are reads only.
* Record one dated `mem-entries` entry with: the g1 id13 delta, the P24 bytes, the
  decoded new log ids, the page/mask state, and the branch verdict.

## Addendum - what this pack adds to the PD5B recipe

The PD5B recipe (`wifi-fw-class-patch/FIRE-RECIPE-PD5B.md`) stops at the delivery
verdict and an optional racy descriptor walk. This addendum supersedes that optional
step with two deterministic observations:

1. **The log ring** (P3/P5): names the exact gate, including the branch-B1 sites that
   have no counter (`0x8A5`, `0x822`, `0x49F`, `0x4B3`, `0xA6A`), and separates the
   local-path split from the host route.
2. **The `0xB9D1E` destination-split** is the one structural no-delivery outcome that
   still passes both class checks; the ring's local-path ids are its signature. No
   static read of the descriptor is needed for the verdict (the live walk stays racy
   and is not required).

If the ring is unreadable, the fallback remains the P24 + P-g1 + the live descriptor
walk of the PD5B recipe - recorded as inconclusive, not as a gate.
