# A13 - the read-only "poststate" host-forward/queue probe (the A12 sec. 7 design, one boot)

STATUS: host-only Phase-4 deliverable of lane wifi-emission-control, TrackA. A new read-only sysfs
attribute `poststate` beside `authclass`/`rx_attrib` exposes the hcc queue0 / g1 item-stats /
D2H notify / band-counter state that A12 sec. 7 designed, so the next attended fire can decide R1
(enqueued-but-not-delivered) vs R2 (queue0 not drained) vs R3 (post rejected / never reached hcc)
in ONE boot. New tracked patch 0006; patches 0004/0005 are unchanged and NOT folded in. No device
contact, no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

## 1. Why: A12's conclusion and the probe it designed

A12 (`A12-post-snapshot-lost-path.md`) decoded the post-snapshot path and concluded:

* the peer-lookup miss at 0x908E4 leads to 0x911FC with flag still 1, then 0x914A0 -> 0x9148C;
* the 0x9148C tail gate `class_obj[+4]==2 && class_obj[+0xE]==0` passes on the LIVE class table
  (round268 authclass: class00 type=2 state=1, class18 type=0 state=0 - no object with
  type==2 && state==0), so 0x8F77C returns 0 with flag 1 and the caller's append at 0x9196A runs;
* the g1/id13 host message is then built (0xBA0A0-0xBA17A) and posted via 0x102760 into hcc
  queue0 (group 1 -> qidx 0);
* therefore the loss is AFTER the append: the only surviving never-enqueued alternative is the
  post being rejected at 0xBA17A. Round268 itself is **confounded** (that boot's g1 channel was
  already dead at AP start: G18 config_syn timeout, only id1/id2 in D2H DIRECT), which is why a
  liveness normalization is mandatory.

A12 sec. 7 specifies the read-only probe `poststate` for exactly those observables. This patch
realizes it.

## 2. What was added (hi5622_cfg80211.c only)

A new `DEVICE_ATTR_RO(poststate)` + `poststate_show()`, registered in `hi5622_cfg11_attrs[]`
right after `authclass`. Same style/guards as the sibling probes: fail-closed
`!ctx || !ctx->windows_programmed` -> print and no device read; `pci_get_drvdata(to_pci_dev(dev))`;
`sysfs_emit_at()`; no writes/posts/locks/devmem; no new module parameter.

The exact reads (A12 sec. 7.1; firmware-RAM phys = CA + 0x406B8000; every access is an aligned
u32 read, bytes/u16 extracted by shifts):

| row | what | read | extraction | expected / meaning |
| --- | --- | --- | --- | --- |
| H0 | hcc instance | CA 0x171B6C | u32 | informational sanity (A12 image literal) |
| H1 | dest0 record + queue-array ptr | CA 0x171FB4 (+4 = map word), CA 0x171FBC | u32 | qbase expect **0x171B70** (else the queue rows are SKIPPED) |
| H2 | group-array ptr | CA 0x171FC4 | u32 | gbase expect **0x171F54** (else the group rows are SKIPPED) |
| Q1 | queue0 state | qbase+0x08 | u32 | expect **1** |
| Q2 | **queue0 list count** (pending) | qbase+0x48 | u32 | steady **0**; >0 = undrained |
| Q3 | **queue0 notifier** | qbase+0xC0 | u32 | **nonzero** = transport customer registered; 0 = never drained |
| Q4 | queue0 notifier flag | qbase+0xC4 | u32 | informational |
| G1 | group1 max_id | gbase+0xC | u32 | expect **40** |
| G2 | group1 item_array | gbase+0xC+4 | u32 | static template **0x1191B8** (follow the live value) |
| G3 | group1 qidx | gbase+0xC+8 (u16) | u32 & 0xffff | expect **0** (= queue0) |
| I1 | **g1/id13 item stats** | item_array + 13*16 + 8 | u32 | **the 0x102760 accepted-post counter** (each accepted post increments item[+8] at 0x1027C8-C); +1 per auth built/posted, delta 0 while the snapshot updated = post rejected |
| I2 | **g1/id3 item stats** (config_syn) | item_array + 3*16 + 8 | u32 | **mandatory liveness control** (same queue0 + same item-stats mechanism) |
| C0 | class00 table entry / object | CA 0x171458+0; obj = ptr + u16(CA 0x171504) | u32 | A11 table/base; round268 live: ptr=obj=0x119758 |
| C1 | class00 dest stamp word | obj+0x00 | u32 | byte0 = idx; byte1 = f1; **byte2 = the g1/id13 destination nibble** (0 = dest0); byte3 = f2 |
| C2 | class00 type / state / bmp | obj+0x04 / obj+0x0C (byte2) / obj+0x188 | u8/u8/u16 | expect **2 / 1 / 0x3c15** (round268 live values) - the A11 R1 bytes |
| B0 | band0 counters | CA 0x1758B0 (cc0/cc1), 0x1758B4 (cc5), 0x1758BC (cce) | u8 each | O6: cc0/cc1 = RX producer/decoder progress; **cc5 = CRX-builder G8 drop; cce = 0x102760 post failure** |
| A1 | band0 auth snapshot | CA 0x15E4CC (ts), 0x15E4D0 (seq) | u32 / u16 | ts jumps and seq=1 = the auth ENTERED the CPU0 block (entry witness) |
| D1 | D2H notify object ptr | CA 0x172130 | u32 | pointer cell (else the d2h row is SKIPPED) |
| D2 | **notify in-flight latch** | notify+0xB4 | u32 | steady **0** |
| D3 | **notify deferred shadow** | notify+0xB8 | u32 | steady **0** |
| O5 | out[1] D2H pending bitmap | device-IO CA 0x40039014 via `hi5622_reg_read_ca()` | u32 | 0 idle; **0x40 (bit6) stuck = host not draining the mailbox** |

Cross-checks against the driver's own constants (reused verbatim in the code): out[1] is
`hi5622_contract.h` `HI5622_CA_D2H_BITMAP` (0x40039014, read-only, not the RC misc window);
the band0 counters are `HI5622_BEACON5G_BANK0_CTX_CPU` (0x174BF0) + the rx_attrib offsets
0xCC0/0xCC4/0xCCC; the band0 snapshot ts/seq use the rx_attrib lastauth offsets on the fixed
band0 snapshot base 0x15CA08; class00 reuses the A11 authclass defines. The hcc instance 0x171B6C,
dest0 0x171FB4, [0x171FBC]/[0x171FC4], the g1 record and the D2H notify cell [0x172130] are
A12-image-derived (A12 sec. 4.3/5/7); the host driver has no constants for those
firmware-internal pointers.

## 3. New attr output format (one header + 7 fixed rows, well inside PAGE_SIZE)

`cat /sys/bus/pci/devices/0000:00:00.0/poststate` prints:

```
poststate: READ-ONLY CPU0 host-forward/queue probe (no writes, no posts). steady: qcount 0, notifier!=0, latch/shadow 0, out1 0; liveness: g1id3_stats
hcc: inst=0x171b6c word=0x%08x dest0=0x171fb4 map=0x%08x qbase=0x%08x(expect 0x171b70) gbase=0x%08x(expect 0x171f54)
queue0: state=%u(expect 1) count=%u(steady 0; >0 = undrained) notifier=0x%08x(0 = never drained) flag=%u
group1: max_id=%u(expect 40) item_array=0x%08x qidx=%u(expect 0) | g1id13_stats=%u g1id3_stats=%u(liveness)
class00: ptr=0x%08x obj=0x%08x idx=%u dest_nibble=%u f1=%u f2=%u type=%u(expect 2) state=%u(expect 1) bmp=0x%04x(expect 0x3c15)
d2h: notify=0x%08x latch=0x%08x(steady 0) shadow=0x%08x(steady 0)
band0: cc0=%u cc1=%u cc5=%u cce=%u | lastauth ts=0x%08x seq=%u (snapshot update = auth-entry witness)
out1: 0x40039014=0x%08x (D2H bitmap: 0 idle; bit6 0x40 stuck = host not draining the mailbox)
```

Out-of-range/unexpected pointers print `SKIPPED (… no deref)` for that row only; when the
windows are not programmed the attribute prints only
`poststate: windows not programmed; no reads` and reads nothing. Worst-case content is ~1.6 KB.

## 4. Read-only / bounded proof

* only `hi5622_fw_ram_read()` (fixed CAs + derived pointers) and one `hi5622_reg_read_ca()`
  (out[1]) in `poststate_show()`; there is **no** `hi5622_fw_ram_write`,
  `hi5622_reg_write`, frame post, lock or /dev/mem in the block (grep-able);
* **at most five indirect objects** (queue0 via [0x171FBC], group1 via [0x171FC4], the g1 item
  array via [group1+4], class00 via the A11 table+base, the D2H notify object via [0x172130]);
  each is bounds-checked (`0x00100000..0x0217FD0`, the same rule as A11/A12) **BEFORE** any
  dereference, and zero/unexpected/out-of-window values print SKIPPED - never dereferenced;
* fixed-CA reads otherwise; ~28 aligned u32 words + 1 device-IO word worst case; all byte/u16
  fields are extracted from aligned words by shifts (no unaligned reads);
* fail-closed guard first (no iATU windows -> no read);
* **no new module parameter** (93 before/after) and no KAT change needed (read-only emit; the
  three KAT blocks still pass 116/116, 87/87, 85/85);
* default-off behaviour byte-identical: the attribute only runs when catted - no behavioural
  path; no writes/frames/new params.

## 5. One-boot decision matrix (read pre-burst and post-burst, same boot)

| I1 delta (g1/id13 stats) | Q2 (queue0 count) | D2/D3 or out[1] | host census auth30 | verdict / next |
| --- | --- | --- | --- | --- |
| **0** | 0 | any | 0 | **R3** - the g1/id13 was built but 0x102760 rejected it (or it was never built): read C1 dest_nibble; if != 0 the destination routing byte is the gate; if 0, the remaining R3 form is a NULL record (log 0x49F) or the G8 counter (B0 cc5) |
| **>=1** | returns to 0 | latch/shadow != 0, out[1] bit6 stuck | 0 | **R1 - ENQUEUED-BUT-NOT-DELIVERED**: delivery stalls in the transport/notify/host stage; instrument the ring producer/host reader (the auth is not an RX-path drop) |
| **>=1** | stays >=1 | any | 0 | **R2 - enqueued but queue0 not drained**: inspect Q3 (notifier 0 = no customer) and the TX-thread credit |
| >=1 | 0 | 0 | auth30>=1 | the path works; the earlier no-delivery was the station's host-side state - close |

**Mandatory liveness normalization:** read I2 (g1/id3 config_syn stats) and the D2H latch/shadow
and out[1] in the same boot. If the g1/id3 control counter or the D2H path is dead, the boot
cannot convict the auth path - round268 was such a boot (G18 config_syn timeout, D2H DIRECT only
id1_seen=1 id2_seen=1), which is exactly why the matrix is only valid with live counters.

## 6. Pins

Built with `/home/shibbityshwab/stockparity/tools/build.sh` (EXPECT_CC=63, EXPECT_PARAMS=94),
pinned OpenWrt 6.18.60 luofu kernel + pinned cross gcc.

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, params=94, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, ALL GATES PASS |
| builds | built TWICE; module sha256 identical both times; saved build-1/build-2 modules byte-identical (`cmp`). The shared artifact was later rebuilt by A15 (poststate item/stat extension), A16 (W1/W2 witness rows), A18 (SMAC/mask witness rows), A19 (SMAC state-machine rows/corrections) and N1 (D2H witness pack): current pins are in the artifact rows below, while the A13-round record is 1,879,068 B / `b4505cc6...` (evidence/A13-pins.txt) |
| tree module `tree/hi5622_wifi.ko` | **1,917,024 B, sha256 `17ffc5ec2aa41b1fdf8448d6318066d07c39ddb984a94c7a59224bb2398d1d25`** (shared post-A25 build; A13-round was 1,879,068 B / `b4505cc6...`) |
| unstripped deploy artifact | same 1,915,556 B / sha256 as the tree module (build.sh copy, shared post-A25 build) |
| **strip-debug deploy artifact** (the fire wrapper's file) | **564,392 B, sha256 `6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901`** (shared post-A25 build; A13-round 543,224 B / `0a8fc835...`, A15-round 544,604 B / `96c8eb2b...`, A16-round 546,660 B / `01f1cc6a...`, A18-round 549,496 B / `a6cfcafa...`, A19-round 550,692 B / `b1f4790d...`), 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| new patch `patches/0006-poststate-probe.patch` | sha256 `c190670834d036f7a57453d5f54f8cb1a379a56a5591d2dca435343f274733b9`, 14,063 B, 278 lines, 2 hunks, 1 file |
| patch base (fresh pre-edit `hi5622_cfg80211.c`, the A11 state) | sha256 `f93094d1d32fadf8242b206fdacff783ead8fe520275e415c3365997e19d9470` (87,807 B) |
| edited `hi5622_cfg80211.c` | sha256 `2618664af392f314c7f304b93741caaeff9fe21d9116f96b6c3831af3b48fb66` |
| patches 0004/0005 | UNCHANGED (`d15adc9a...`, `673096c6...`) |
| KAT sources (unchanged) | sso `95499e6a...` (87/87), rx-attrib `cc0733a4...` (85/85), stock-parity `d7c3ff04...` (116/116) |

Host-side artifact check: `nm` shows `poststate_show` and `dev_attr_poststate`, and `strings`
shows the new output header, so the attribute really is in the fire artifact.

## 7. Regeneration commands

```sh
# 0. pre-edit copy of the only changed file
mkdir -p /tmp/a13/snapshot
cp -p /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c /tmp/a13/snapshot/
sha256sum /tmp/a13/snapshot/hi5622_cfg80211.c   # f93094d1...

# 1. clean build TWICE (both overwrite tree/artifacts; record the shas)
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a13/build1
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
/home/shibbityshwab/stockparity/tools/build.sh /tmp/a13/build2
sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko \
          /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
# expect both pairs identical: b4505cc6... and 0a8fc835...

# 2. host KAT (all three blocks; unchanged)
OUT=/tmp/a13 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
# expect 116/116, 87/87, 85/85

# 3. regenerate the tracked patch from the pre-edit copy + the edited tree
cd /tmp/a13
diff -u --label a/hi5622_cfg80211.c --label b/hi5622_cfg80211.c \
     snapshot/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
     > 0006-poststate-probe.patch
sha256sum 0006-poststate-probe.patch   # c1906708...
cp 0006-poststate-probe.patch \
   /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

# 4. verify the patch applies cleanly to the pre-edit copy and reproduces the tree
rm -rf /tmp/a13/verify && cp -a /tmp/a13/snapshot /tmp/a13/verify
cd /tmp/a13/verify && patch -p1 < ../0006-poststate-probe.patch
cmp /tmp/a13/verify/hi5622_cfg80211.c /home/shibbityshwab/stockparity/tree/hi5622_cfg80211.c \
    && echo "IDENTICAL hi5622_cfg80211.c"
```

## 8. Evidence map / constraints

* `evidence/A13-build-gates.txt`, `A13-build-determinism.txt`, `A13-build1/2.log`,
  `A13-build1/2-gates.out` - the two clean builds and their identical shas
* `evidence/A13-kat.txt` - the full run-kat.sh output (116/116, 87/87, 85/85)
* `evidence/A13-patch-verify.txt` - patch dry-run/apply + byte-for-byte source comparison
* `evidence/A13-pins.txt` - every sha/size above + the cross-check list
* local (gitignored) build evidence: `build/linux-kbuild/a13/`
* A12 was NOT edited: its pins section names only the firmware/tools/round268/doc (no artifact
  pins that this build would supersede). A10/A11 reports' shared-artifact pin rows were updated
  to the post-A13 module/deploy values (their round records stay in evidence/A10-*.txt and
  evidence/A11-*.txt).
* host-only: no router/SSH/fire/bench contact; `REPORT.md`, `EVIDENCE-INDEX.md`, `STATUS.md` and
  the ledger were not touched; nothing committed or pushed.
