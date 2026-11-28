# Campaign summary - the F1 -> association campaign (Cudy WR3000 v2.0, luofu v2 bench)

**Status:** definitive campaign record, host-only. **Written:** 2026-11-29 (repo-ledger clock;
the host sessions that produced the bench data ran 2026-11-27..2026-11-28). **This lane never
contacted the router**, never wrote a register, never flashed anything and never ran a fire;
it consolidates committed lanes and ledger entries only.

**Authority order used here:** the newest dated `mem-entries.md` entry wins over any older
claim; then `STATUS.md` section 4; then the lane documents. **Important:** the ledger is
append-ordered but its *dates* are not monotonic at the tail - the newest **appended** entries
are dated 2026-11-28 (the post-close live work) and outrank the 2026-11-29 18:00 entry this page
was built on (see [../audit/AUDIT.md](../audit/AUDIT.md) sec.5). The campaign's spine is the
2026-11-29 tail series of the ledger, whose last entry is **2026-11-29 18:00 - THE DEFINITIVE
FINAL STATE** (`../../../../mem-entries.md`). Quotes below are ledger/lane citations, not new
measurements. Artifact paths are shown as `~/...` (the local, gitignored evidence roots); no
vendor binary byte is reproduced anywhere in this page - only CA/phys addresses, message ids,
hashes and sizes.

**Scope note.** The ledger also carries a *parallel* 2026-11-29 series (entries 00:00-09:00,
the rx-static / wpa-static / sta-static static-RE wave and the `all-patch` module `5b587949`).
That is a different module line and is **not** this campaign's record; the newest dated entry
(18:00) is the authority for the final state. This page covers the F1 -> association campaign
built from the lanes listed in [section 7](#7-sources-of-record).

---

## 0. The result in one page

> **FINAL-STATE ADDENDUM (2026-11-28 late; this page's sections 0-2 are the campaign's running
> close and are kept as the record of that stage).** After this page was written the reversal and
> the bench work advanced materially - the superseding summary is `STATUS.md` section 4 plus
> [../reversal-master/README.md](../reversal-master/README.md). The three decisive developments:
> (1) **THE SMAC IS A SECOND ARM CORE WITH ITS OWN FIRMWARE IN THE BLOB** (the ITCM image at CA
> 0x117BC4, 43,368 B, 268 functions + the DTCM data with the 45 `smac_*` names): decoded in
> [../wifi-smac-hunt/](../wifi-smac-hunt/) + [../wifi-smac-rev/](../wifi-smac-rev/) - the previous
> "hard-MAC/silicon, unreversible" framing was a scanning artifact (the SMAC's DTCM base is
> 0x10000, so the per-link table appears as the constant 0x16480); (2) **THE STOCK'S EXACT SETUP
> WAS CAPTURED AND REPLICATED** (the 1,129-record H2D census -> the `stock_parity` rung: the
> bandwidth byte = 2 in both writers, `mctx[0x12] = 2`, the FSM 3 -> 1 with the 0x0124 re-post +
> the 0x015D + the late 0x0073 {1} before the 0x0065) in [../wifi-stock-diff/](../wifi-stock-diff/)
> + [../wifi-stock-parity/](../wifi-stock-parity/); (3) **THE CLEAN-ROOM AP MLME WAS BUILT AND
> FIRED LIVE** (the device AP SME, the in-driver auth/assoc) in [../wifi-ap-mlme/](../wifi-ap-mlme/).
> **The honest bench datum after all of that: the client (the host laptop, also driven by a clean
> wpa_supplicant - auth transmitted 3x) still gets no ACK from the box**, so the CPU0-side setup is
> NOT the remaining difference; the ACK decision is the MAC silicon's (the SMAC firmware census
> found no admission comparator, and a host write into the SMAC's DTCM faults it - the F2 fire's
> mask 0x3db50010). The one missing reference is the **stock's own boot with a real client**
> (physically attended), which reads the working ACK path.

**The campaign took a clean-room 6.18 driver from "the AP starts but no client frame ever reaches
the host" to "every host-side link of the AP + client path is proven live on the bench, and one
firmware-internal state conflict is measured".** The last link is not a bug with an unknown
cause: the campaign ended with a precisely measured circularity between the unicast-admission
record and the 2.4 GHz beacon.

### 0.1 What works live (proven on hardware, all host-side links)

| # | link | what is proven | evidence |
| ---: | --- | --- | --- |
| 1 | **RX delivery (the F1)** | Client frames received by the MAC reach the host as D2H `g1 id13` full-frame messages - the first four delivered frames: `len=375 hdr g=1 id=13 total=0x177 tag=0x5a5a tag=OK len=OK payload[363]`, four in one boot, zero exceptions, page `0x86807FEF` golden, mask 0 | ledger 2026-11-29 02:20; [../wifi-vapmac-fire/README.md](../wifi-vapmac-fire/README.md) (turn 3, module `e63ebb62`) |
| 2 | **Management AP<->client exchange** | The client's probe request (`subtype 0x04`) is delivered to hostapd and hostapd's probe response (`subtype 0x05`) is transmitted through the corrected raw HCC `g0 id6` carrier - at scale: 4 probe requests delivered, 4 probe responses transmitted; first exchange 26 B + 192 B | ledger 2026-11-29 03:40, 05:50; [../wifi-mgmt-carrier/README.md](../wifi-mgmt-carrier/README.md); carrier correction [../wifi-sibling-gpl/MGMT-CARRIER-CORRECTION.md](../wifi-sibling-gpl/MGMT-CARRIER-CORRECTION.md) |
| 3 | **Reliable AP start** | The sanctioned four-step start is deterministic: stop `wpad` -> stop `wifi` -> recreate `wlan0` -> C2 (`h2d_ctx_create`, **TYPE 1**) -> **one** hostapd; the guard refuses a retry, so one boot = one AP start | ledger 2026-11-29 04:15, 04:45; `tools/apstart-guard.sh` (box-side; see [../wifi-fw-admit/FIRE-RECIPE.md](../wifi-fw-admit/FIRE-RECIPE.md) H4) |
| 4 | **On-air 2.4 GHz beacon (on the beaconing class of boots)** | The AP beacons and an **independent external observer** (the host's Wi-Fi NIC, not the box) really sees it; the final run sees the BSS `02:00:68:69:35:01` and the client connects to the right BSSID | ledger 2026-11-29 18:00; [../wifi-beacon-variance/REPORT.md](../wifi-beacon-variance/REPORT.md) per-boot table |
| 5 | **The unicast-admission record, written from the HOST with no firmware patch** | The 12-byte MAC admission row is written on PD4 firmware by the double-`set_mac` host route + the per-link role write + the band-0 chain-A write: rows `+4..5 = 0x0200000B` (role 1 + VAP marker bit 3), MAC `00 02 01 35 69 68`; the record persists after the mode-byte restore | ledger 2026-11-29 10:15, 11:00, 12:50, 13:10, 14:15; `STATUS.md` sec. 4.3; [../wifi-double-setmac/README.md](../wifi-double-setmac/README.md) (module `f2d277e9`) |


### 0.2 The final boundary: the admission/beacon circularity (with the exact evidence)

The boundary is **not** a missing message, a missing decode or a missing host write - every one
of those was found and proven. It is a firmware state conflict measured on the bench:

1. **The unicast auth needs the full-role admission record.** Broadcast probes pass without any
   admission entry; the client's **unicast** auth frames to the AP MAC never reach the box
   (Case C: the client transmitted the auth, the box's RX counters did not move, the class
   witnesses stayed 0) - the MAC drops them because the VAP's MAC is not admitted. The
   12-byte admission table (CA `0x01067260`, host phys `0x4023F260`) is written by the
   `set_mac` worker (CA `0x840B4`) through CA `0xF4744`, and the record's role bits must be
   the full **`0x000B`** (role 1) for the admission. Ledger 2026-11-29 07:20, 07:50, 10:15,
   11:00.
2. **The role that admits also suppresses the beacon.** With the per-link role byte
   `u8[per-link+1]` at **0** for the whole boot, the record (role `0x09`) **and** the 2.4 GHz
   beacon **coexist** (the host scan = 1). With the full role-1 record (`0x0B`) the beacon is
   absent (H2: the byte was set to 1 for the second `set_mac`, the record was written, the
   byte was restored to 0 before the beacon build - and the beacon was still absent). The
   discriminator is the **record's role bits**, not the live byte. The beacon build itself
   reads `u8[per-link+1]` (CA `0xA3B8C`, must be <= 1) and indexes the per-VAP TBTT table
   `0x00416480 + 0x118*byte` (TBTT at `+0x116`). Ledger 2026-11-29 15:15, 15:40, 16:30; the
   full decode: [../wifi-fw-record-apply/README.md](../wifi-fw-record-apply/README.md) (T5,
   CA `0xF4744` exonerated: it writes only the admission row, the hash link, one allocator bit
   and a per-link mutex pair - no beacon-path store).
3. **The two states cannot be held at once on this boot.** The tested matrix: PD4 + `body6=0`
   = beacon, no record; PD4 + the host record route = record, **no beacon**; PD10 + the record
   + the chain-A = record, **no beacon**. The reconciling firmware patches PD13/PD15/PD16 all
   broke the boot/H2D (section 2), and the host-side restores (H3, and H2's inside the
   `set_mac_twice` step) do not re-trigger the beacon build. Ledger 2026-11-29 14:45, 15:15,
   16:30.
4. **The vendor does both.** The stock firmware/ordering reaches the beacon **and** the
   admitted unicast path; its boot/create ordering differs in a way not yet replicated (grade
   [U]). Ledger 2026-11-29 18:00. The final host-as-real-client run is the clean datum: the
   box delivers the probe (`g1 id13 len=102`, subtype `0x04`) but the unicast auth never
   arrives (the counters `0x00330B11` = producer 17 vs descriptor 11 gap), and every
   role-1 boot has no beacon for the client to associate to.
5. **A parser defect (corrected 2026-11-28): the channel/unset-cache gate.** On an H1-config
   boot (beacon + role-0 record) a `g1 id13` frame arrived and our own `rx_parse` refused it
   with `reason=bad-channel`. **Correction:** the header byte 4 = `0xb0` was originally read as
   an auth frame control; it is the transport total-length low byte (176 = 116 + 60), and the
   frame control lives at payload+0x30 (never printed by the pre-fix refusal) - so the
   "auth arrived and died in the parser" conclusion is **withdrawn**. The parse defect is real
   and fixed: the RX-info channel byte at +7 reads `0x00` (the firmware's unset per-chip cache
   on a host-driven AP), the strict gate rejected it, and `rx_chan_check=0` (or the fixed
   strict rule) delivers the frames - the later delivered frames are probes (subtype `0x04`),
   and the unicast auth itself **never arrives** (the SMAC boundary). See
   [../wifi-rx-chan-fix/LAYOUT.md](../wifi-rx-chan-fix/LAYOUT.md) (the corrected layout) and
   [../audit/AUDIT.md](../audit/AUDIT.md) (the claim audit).

**One-line answer (as of the campaign close; later corrected - see the note below):** *every
host-side link of the F1 -> association chain is proven live; the campaign's wall is a measured
firmware-internal XOR - the per-VAP role state the MAC admission needs (role 1 / row
`0x0200000B`) is the state the beacon build cannot tolerate, the role-0 state keeps the beacon
but the MAC drops the client's unicast auth, and the vendor's boot/create ordering that
satisfies both has not yet been replicated.*

> **Correction (2026-11-28, after this page's close):** the later live work supersedes the XOR
> framing. The role byte `u8[per-link+1]` was decoded as the **band index** (not a role); the
> unicast-admission record proved to have **no RX-path reader**; both SMAC address pairs were
> programmed by the firmware (PD18-PAIRB, `80561b6f`) and the unicast auth still never arrives;
> and the band mode/status word `+0x50` (`0xF3BD027B`) has its accept-all write
> **hardware-masked** (`0xFFFFFFFF` -> `0xF3FF03FF`). The 2.4 frontier is therefore the **SMAC
> hard-MAC comparator**. The 5G frontier is the **SMAC beacon staging** (`entry+0x48 = 0`,
> skipped before the allocation hooks). The authoritative final state is `STATUS.md` sec.4 +
> [`../audit/AUDIT.md`](../audit/AUDIT.md); a later part of this page's section 0.2 narrates the
> campaign's own running close and is kept as the record of that stage.

---

## 1. The complete fix chain

### 1.1 The F1's five discoveries (the driver-side fix, closed 2026-11-29 02:20)

The F1 (the RX delivery gate: the client frames arrive in the MAC but never reach the host) was
closed by five host-side discoveries, all found in one session and all now in the F1-closed
line. The order below is the ledger's order.

| # | discovery | what it fixed | where |
| ---: | --- | --- | --- |
| 1 | **The `set_mac_addr` VAP identity** - the vendor posts `g0 id1` config key **`0x0000`** (8-byte body = the VAP MAC) right after the `0x0064` VAP create; the firmware worker writes `[mctx+0x190]+0..5` (the BSSID source of the beacon and the MAC copied into the SMAC VAP record at VAP start) | our ladder posted the create but never the MAC, so the firmware VAP identity was written by nobody and the client frames resolved to no VAP | [../wifi-vendor-cmds/README.md](../wifi-vendor-cmds/README.md); [../wifi-vapmac-fire/README.md](../wifi-vapmac-fire/README.md) |
| 2 | **The `ctx_create_band` C2 fix** - the C2 (`h2d_ctx_create`) is itself a key-`0x0064` frame whose hardcoded `body[0x12]=0` binds the created module to the band-0 object and **pre-populates the 2.4 GHz VAP list with entry 4**; the AP start's VAP add then appends 0 -> `count=2, entry0=4`, but the firmware band-VAP resolver requires **count == 1**. A new fail-closed param `ctx_create_band=1` binds the C2 context to band 1, leaving the 2.4 list empty -> `count=1, entry0=0` | the 2.4 start passed its own gates (the first beaconvar2g block was blocked at G2 on every boot) | [../wifi-beacon-variance/README.md](../wifi-beacon-variance/README.md) sec. "the first fire block"; module `1bcf0758` |
| 3 | **`chan_tx_cali`** - the per-channel `0x07E8 chan_tx_cali_sync` message the stock sends 17x and we never did (the missing TX-side message for emission) | the 2.4 beacon emits (the host scan sees it) | [../wifi-vapmac-fire/README.md](../wifi-vapmac-fire/README.md) turn 3 |
| 4 | **The W-PD12C panic-slot zero** - a host-side RAM write of `0` to `0x407D0AEC` (a slot the firmware prelude stamps with a `BUG()` stub); part of the F1-closed line, RAM-only, reversible by a power cycle | killed the panic on the first channel-expiry (`udf`/NULL-store BUG stub) | ledger 2026-11-29 01:10, 01:35, 02:20; F1-closed line in [../wifi-mgmt-carrier/README.md](../wifi-mgmt-carrier/README.md) (safety) |
| 5 | **The mode/state phase** - the two per-VAP messages the stock also sends (`0x0069 set_mode_event`, `0x0073 vap_state_syn`; `0x0073 body[0]=1` = the dedicated AP-up branch) plus the key-`0x0065` `body[1]` FSM-mode field, so our own VAP start cannot clobber a posted mode back to 1 | the AP start sequence and the F1 line became deterministic | [../wifi-vapmac-fire/README.md](../wifi-vapmac-fire/README.md) turn 2 |

**The F1 closure evidence:** the fix fire (module `e63ebb62`, the W-PD12C slot zero, PD4
firmware, the ch6 AP beaconing) produced **four D2H direct `g1 id13` messages** carrying the
received client frames, zero exceptions, mask 0, page golden (ledger 2026-11-29 02:20). Note the
write-only-attribute lesson in the same entry: an apparently empty script section was just a
write-only sysfs attribute read; the dmesg was the proof.

### 1.2 The management path (the corrected carrier + the frame-registration filter)

- **The carrier correction.** The device-facing management-TX carrier is the **raw HCC group 0 /
  id 6 control message** - a 48-byte device TX-control block followed by the 802.11 frame
  inline - **not** the WAL cfg-event TLV `0x01F2` (which the PD4 firmware config-key table A
  does not even contain, CA `0x10C23C`). Decode and patch: [../wifi-sibling-gpl/MGMT-CARRIER-CORRECTION.md](../wifi-sibling-gpl/MGMT-CARRIER-CORRECTION.md)
  (task-151); port verified in [../wifi-mgmt-carrier/README.md](../wifi-mgmt-carrier/README.md).
- **The four host-side gaps** fixed in the management lane: `.mgmt_tx` refused a channel-less
  request with `-EINVAL` although the `g0 id6` carrier has no channel field (hostapd's AP path
  may omit `NL80211_ATTR_WIPHY_FREQ`); the mgmt RX decode was a hard vendor cross-check that
  could silently black-hole real frames (now a lenient length decode + diagnostics); the device
  completion event `0x01F3` is not decoded, so the TX status stays on the post consumption
  (proven local fact) with a log-only observer; and the dst/band pair is built from one value
  because the H2D validator requires `hdr[9] == hdr[1]>>4`.
- **The frame-registration filter.** `.update_mgmt_frame_registrations` translates the cfg80211
  bitmap into the vendor's `g0 id1` config event, key **`0x02EA`** (u16 management-subtype pass
  bitmap -> VAP object `+0x188`; the firmware host-list enqueue tests `(filter >> subtype) & 1`).
  Without it the firmware filter was 0. Behind `mgmt_filter=1` (default 0 = H2D-inert).
- **What it proved:** the probe exchange first (03:40), then at scale (4/4, 05:50), then the
  unicast gate: probes (broadcast) pass, **the client's auth frames do not** -> the Case-C
  decode moved the campaign from the RX class to the unicast admission record (06:50, 07:20,
  07:50). The management lane's turn-6 merged build (`0cbc9e57`, 79 params) is the D1 build.

### 1.3 The beacon path (determinism, the 2.4 variance, and the role byte)

- **The variance.** Across ~15 boots of the same load line and ladder the 2.4 AP beacons on some
  boots and not on others, with `AP-ENABLED` logging in **both** classes and the page/mask
  golden - so the variance is in the **emission chain**, not the control plane. The static
  reason it can vary: the 2.4 ladder is the **ungated legacy 5-step plan** (`vap_add ap_chan
  ap_ssid ap_cfg ap_vap_start`); every gate added for 5 GHz is explicitly a band-1-only no-post
  for band 0, so the host never posted the vendor green_ap (`0x0242` -> CA `0x4AF0C` MAC arm),
  never staged/verified the `band+0xDB8` interval mirror, and never verified the per-link beacon
  state (+0x6C4/0x6C6) or the template. The one non-beaconing boot with probes (the createland
  pass) proves the loss is **downstream of the common-timer cadence**: `+0xCB9` 0x7A->0x83
  ~9/s (the cadence fires) and `0x40101220 = 0x0b` (the band-0 resume bit set), page golden,
  mask 0. [../wifi-beacon-variance/REPORT.md](../wifi-beacon-variance/REPORT.md) sec. 0-2.
- **The fix build: `beaconvar2g`** - the beaconfix gate set made band-generic (G15c/G16/G17 +
  the single gated `0x0065` + the vendor `0x0006` re-stage) **plus the vendor green_ap arm for
  band 0**, plus the C2 band fix of 1.1 #2: 387,980 B, sha256 `1bcf0758...3c6f7f59`, 69 params,
  0 warnings, device-free gates 76/76, KAT 31/31. The fire's PASS = the 2.4 AP beacons on
  **3 consecutive boots**; the one-boot classifier [../wifi-beacon-variance/PROBE-PACK.md](../wifi-beacon-variance/PROBE-PACK.md)
  turns any boot into class B (beacon state absent) / A (state present, MAC not armed) / C
  (all host-side state present -> firmware emission residual). The `beaconvar2g` fire PASS on
  3 boots was **not recorded in the ledger tail** - it is the deterministic-stimulus item
  (section 4, O3).
- **The role byte.** The beacon build reads `u8[per-link+1]` (CA `0xA3B8C`, must be <=1) and
  indexes the FW-RAM per-VAP table `0x00416480 + 0x118*byte` to stamp the per-band TBTT value
  at `+0x116`; the same two bytes are the per-VAP/per-user indices of the data-path event
  callbacks (CA `0x745E0`/`0x7469C`) and of the VAP teardown CA `0x5E958`. This is the state the
  admission record fights (section 0.2). [../wifi-fw-record-apply/README.md](../wifi-fw-record-apply/README.md).

### 1.4 The admission path (Case C -> D1 -> role -> the host record route)

1. **Case C: the MAC drops the unicast auth before the RX counters.** Probes pass; the auth
   from the client's MAC does not (07:20: the client's transmission was confirmed on the host,
   the box's counters did not move, the PD11 witnesses stayed 0). Root cause (07:50): the 12-byte
   MAC admission table at CA `0x01067260` (host phys `0x4023F260`) is empty because the
   `set_mac` worker (CA `0x840B4`) applies the record through CA `0xF4744` only when
   `[vap+0x4B0] != 0`; the create worker had not stored it. The vendor's boot brings both bands
   up first (the parity gap; [../wifi-mgmt-carrier/README.md](../wifi-mgmt-carrier/README.md) turn-5).
2. **The create-worker gate.** The key-`0x0064` create worker (CA `0x449E4`) stores
   `[vap+0x4B0] = u32[bandobj+0x1A00]` (the band object's published per-link word) at CA
   `0x44BBC`, behind the G-d test `cbnz r3, 0x44BBC` (CA `0x44B7C`). With the C2 bound to band 1
   (the beaconvar fix), the plan's band-0 AP `vap_add` is the **first** 2.4 create, so the
   published word is still 0 and the store is skipped. [../wifi-mgmt-carrier/README.md](../wifi-mgmt-carrier/README.md)
   turn-5/T11; [../wifi-fw-admit/README.md](../wifi-fw-admit/README.md).
3. **The ordering race (D1).** The driver's own dmesg proved `[mctx+0x3E9] == 0` and
   `ctx494 == 0` at the `set_mac` post time (the create continuation CA `0x44C6C` writes
   `mctx+0x3E9 = 2` **later**) - an ordering race, not a bad gate value. **D1** = the driver's
   fail-closed wait for `[mctx+0x190]!=0 && [mctx+0x4B0]!=0 && [mctx+0x3E9]==2` before posting
   the key-`0x0000` frame, plus the create-body byte 6 = 2 (`vap_add_body6=2`,
   `vap_wait_valid=1`). The **D1 fire wrote the record** (bitmap `0x3`, 2 rows, MAC at +6..11)
   but the role bits were 0. Ledger 2026-11-29 09:45, 10:15; module `0cbc9e57` (418,488 B,
   79 params).
4. **The role bits.** The admission row's `+4..5` must be `0x0200000B` (role 1 bit1 + the VAP
   marker bit3) for the admission. The role is derived from the create body; the host route
   posted it as: **the per-link role byte write** (host phys `0x4082CBF1` = `u8[per-link+1]`,
   word `0x4082CBF0`, per-link CA `0x174BF0`) set to **1 before the AP start**, plus **the
   band-0 chain-A write** (`0x403FA0EC = 0x00000200`, `0x403FA0F0 = 0x68693501`). On the PD4
   firmware with the D1 module + the slot zero + that role write the rows are
   `0x0200000B` + the MAC, reproducible 3/3 - **no firmware patch** (11:00, 12:30, 12:50,
   13:10). `PD14` was the firmware-side equivalent and worked (rows complete, 2/2) but cost the
   beacon (section 2).
5. **The double-`set_mac` host route.** After the firmware-patch route was exhausted
   (PD13/15/16, section 2), the clean route is the host-message + FW-RAM sequence: the driver
   posts key `0x0000` `set_mac` **twice** with a host write of `u8[mctx+0x3E9] = 2`
   (FW-RAM `0x407D1B41` for the historical mctx CA `0x00119758`; the driver computes it from
   the live mctx) between them - the first post runs the SMAC chain-A encoder (the branch every
   beaconing `body6=0` boot ran), the second runs the 12-byte admission-record branch; then the
   mode byte is restored to 0 so the later `0x0073 vap_state_syn` worker sees the `body6=0`
   mode. Module `f2d277e9` (`set_mac_twice=1`, 423,896 B, 80 params, 0 warnings).
   [../wifi-double-setmac/README.md](../wifi-double-setmac/README.md). The fire wrote the
   record and left it present after the restore (14:15).
6. **The host-side alternatives and the follow-ups.** `H3` (restore the role byte after the AP)
   does not re-trigger the build (15:15). `H1` (role byte 0 throughout) confirms the suppressor
   and shows record + beacon coexisting, at the cost of the auth (15:40). `H2` = the driver-side
   temporary role write inside `set_mac_twice` (module `d27174c7`, 427,528 B, 81 params,
   `role_temp_write=1`): the mechanics were perfect - record `0x0200000B`, byte restored to 0
   before the build - yet the beacon was absent, which moved the discriminator from the live
   byte to the **record's role bits** (16:30). [../wifi-h2-role/README.md](../wifi-h2-role/README.md).
   `PD17` (arm-gated restore cave at the record-apply call site) is the boot-safe firmware
   candidate, built and KAT'd 106/106, **not fired** (2026-11-30 lane).

### 1.5 The delivery half of the F1 (why the frames died even when they arrived)

The `g1 id13` full-frame message is built by the firmware post-class chain and decoded by the
driver as **12-byte HCC header + 48-byte RX-info + 802.11 MPDU** (`375 = 12 + 48 + 315`;
`total = frame_len + 0x3C`, `hdr[6] = 13`, `hdr[1].7:4 = dest nibble`, 0 = host delivery;
`frame_len` at RX-info+0x11, channel at RX-info+7, RSSI at RX-info+39, frame = total-60).
[../wifi-rx-payload2/README.md](../wifi-rx-payload2/README.md) + [PAYLOAD-MAP.md](../wifi-rx-payload2/PAYLOAD-MAP.md).

The post-class chain ([../wifi-rx-post-class/README.md](../wifi-rx-post-class/README.md)):
after CA `0xB9D04` the frame must pass the **destination-bits split** at `0xB9D1E`
(`rxinfo[0x15]&0xC == 8` routes it to the firmware's **alternate host report** `g1 id0x14/0x15`
via `0xBD738`, which never emits the `g1 id13` full-frame delivery), then the module route
`0xFE578(0, rxinfo[6])` (`0xBA07E`), the enqueue `0x914CC` (`0xBA092`), the per-frame loop's
G8 cap (band+0xCC5, the only counter in the chain), the G7 dest resolver `0xBC524`, the
`g1 id13` build, and the post `0x102760` (one silent NULL-q0-notifier exit). The split-8 branch
is **a decision, not a sink**: a frame there goes to the vendor local-management consumer
(`D2 == 0x40`, `g1 id14/15`) or is dropped by it (`D2 != 0x40`, log `0x6FC`). A `PD5B` boot with
"0 g1 id13" may therefore still have delivered id20/21 reports - check those before calling it
a drop. The live class is **0/3** (the only drop in front of the item path is Gclass at
`0xB9864`, the class-`{0,3}` drop), which is why PD5C (arm-gated Gclass open + class-1 stamp)
is the corrected class fix and PD11 (a filter at the split) had nothing to filter. The final
driver-side defect: our own `rx_parse` channel check refuses a delivered auth (`bad-channel`,
ledger 17:00).

---

## 2. Tested and rejected: the PD-series firmware patches

All PD images are 928,920 B, `CA = file offset + 0x40000`. The base is the deployed research
image **PD4** (`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`), itself the
pinned vendor blob (section 3.1) re-derived byte-exactly with the committed PD4 recipe. A
firmware image is a RAM load only - no flash, no partition write; rollback is the PD4 load
line plus a power cycle.

| patch | what it changed | fire result | verdict |
| --- | --- | --- | --- |
| **PD5-CLASS** | stamps the RX template class byte to the vendor value 1 in the chip-type-3 init packer (CA `0x47588`, `ubfx` -> `movs r3,#1`) | fired: the template byte `0x01` landed, but host delivery stayed **0 `g1 id13`** (golden:1 / mask 0, AP beaconing) | **rejected** - the template->descriptor propagation was falsified; a diagnostic [../wifi-fw-class-patch/README.md](../wifi-fw-class-patch/README.md) |
| **PD5B-MGMT** | the gate-side alternative: rewrite **only** the two management `class==1` compares (`0xB9CFE`, `0xB9D3C`) to accept the live class 7 | fired: **negative** (g1 id13 = 0, golden:1 / mask 0) | **rejected as a fix** (it rejects genuine class-1/2 frames; kept as a diagnostic) |
| **PD8** | force the destination split: one opcode byte makes the `cmp r3,#8` at `0xB9D1E` an unsatisfiable `cmp r3,#0xF` so the split-8 branch is always taken | fired 2x: **degraded box** (mask `0x04000018` / `0x04000010`, the AP failed) | **retired as unsafe**; the split was out of bounds. Boot-safety decode later showed the force is inert during the *pure* boot chain but diverts AP-phase frames |
| **PD8B** | conditional variant: PD5B compares + ONE 4-byte retarget (`bne.w 0xB9E9E` -> `bne.w 0xB9EAA`) so only frames the vendor path itself drops are offered to the delivery route | fired 2 attempts: **degraded as well** (mask `0x04000010` after the AP, the AP failed) | **retired as unsafe** - the conditional split still diverts AP-phase frames |
| **PD9** | the delivery-funnel **instrument**: 8 register-preserving trampolines on the delivery route, each bumping a per-stage counter and tail-calling the original callee (no re-routing; counters at CA `0x108318` / phys `0x407C0318`) | fired: the funnel proved the frames **arrive but never enter the delivery route** | accepted as a **diagnostic**, not a fix |
| **PD11** | the frame-discriminating redirect: a host-armed filter (arm byte `CA 0x108390 = 0x5A`) that hands only client-origin management **requests** to the vendor delivery entry, leaving every other frame (and every pre-arm frame) on the vendor route | fired 2 attempts: the **cave never ran** (the 6 witness counters stayed 0 with the arm cell armed and the AP beaconing) | **superseded** - the live class is 0/3 (Gclass drops first), so PD5C is the corrected class fix |
| **PD5C** | the corrected class fix: arm-gated Gclass open + arm-gated class-1 stamp at the per-frame normalization site `CA 0xB99CC` (both behind the host arm cell CA `0x108390`), plus the PD9 funnel counters so the same boot is decisive | built (`470dfd53...c11`); its first PD5C boot ran clean (page golden, no fault; the arm-cell write is the only device write); the **armed** Phase-2 fire is staged in [../firepack/NEXT-BLOCK.md](../firepack/NEXT-BLOCK.md) and is **not in the ledger tail** | the correct next RX-class experiment; not a campaign blocker |
| **PD10** | the deadline-wheel firmware family, tried with the record + the chain-A + all host writes | **the beacon still did not emit** (2 boots) | not the missing piece for the circularity (14:15, 14:45) |
| **PD12C** | the host-side slot zero at phys `0x407D0AEC` (not an image) | **accepted** - part of the F1-closed line | fixed the first channel-expiry panic (RAM only) |
| **PD13** (F3) | the admission bind: turn the G-d gate into an unconditional branch and store the **band object** into `[vap+0x4B0]` so the `set_mac` worker writes the record | fired: **faulted during the AP start** (mask `0x04000018`, page `0xC42302E9/0x0/0x1B9000/0x1B9F38`, golden:0, the admission table never reached) | **rejected** - `[mctx+0x4B0]` is the per-link pointer consumed by the firmware per-link data/event path; storing the band object corrupts it |
| **PD13R** | the revert (the original gate+store) | output is **byte-identical to PD4** (`cfe24bfb...`) | rollback / base |
| **PD14** | role fix + chain-A fall-through: role = 1 at the record site (`CA 0x8415C`) + fall through from the record apply into the original chain-A branch (`CA 0x84168` -> `0x8416A`) | fired 2x: admission **complete and reproducible** (`0x0200000B` + the MAC) but the **beacon absent** | **best admission build**, superseded by the host-role route (which needs no patch) |
| **PD15** | role-only split: window 2 reverted to the original `b #0x84156`, role kept | fired: **early fault** (mask `0x04000010`) -> the H2D lane closed (`vap_add` REFUSED "H2D lane closed by a previous timeout"), the AP never started (2/2) | **rejected** |
| **PD16** | the both-path build: keep the mode byte at 0 (no `body6=2`), nop the `0x3E9` gate at CA `0x840E4` to force the record branch, patch the record role at `CA 0x8415C`, and fall through into the chain-A branch - one `set_mac` writes the record **and** the chain-A with the `body6=0` configuration | built + KAT **88/88**; fired: **the firmware did not boot** (garbage page `0x0000006F`, random state, the iface add failed) 2/2 | **rejected** - the `0x3E9`-gate nop breaks the boot's create path. This exhausts the firmware-patch route for the trade-off |
| **PD17** | the boot-safe restore: an arm-gated cave at CA `0x1083A0` (the PD4 zero static-data gap) replacing the record-apply call site CA `0x84164`; unarmed it calls CA `0xF4744` with the vendor's own arguments and returns to `0x84168` (behaviour-identical), armed it restores `u8[perlink+1]` from a host cell **inside the same worker call, after the apply** | built + KAT **106/106**, **not fired** | the safe firmware candidate; the preferred alternative remains host-side |

### The boot-safety lesson

The failures are not random: **every rejected patch that touched the create/`set_mac` path broke
the boot or the H2D lane** (PD13's store corrupts the per-link pointer; PD15's early fault closes
the H2D lane; PD16's gate nop stops the boot), while **PD8/PD8B** - which touched the AP-phase
delivery route - degraded the AP even though the same change is inert during the pure boot chain
(the boot-task posts to the post directly; the delivery route's queue post is NULL-safe). The
pattern that works is therefore: **host-side compensation first** (the role and chain-A writes,
the double-`set_mac` route - no firmware change at all), and when a firmware change is
unavoidable, an **arm-gated, behaviour-identical-until-armed cave** built and KAT'd host-side
(PD11, PD5C, PD17), with the arm written only *after* AP-ENABLED + beacon and a load-line
rollback to PD4. Never patch a site that executes during boot; never fire a patch whose diff
touches the create/set_mac path without a boot-safety decode. (Sources:
[../wifi-rx-post-class/PD8-BOOT-SAFETY.md](../wifi-rx-post-class/PD8-BOOT-SAFETY.md),
[../wifi-beacon-chain/README.md](../wifi-beacon-chain/README.md),
[../wifi-fw-record-apply/README.md](../wifi-fw-record-apply/README.md),
[../wifi-fw-admit/README.md](../wifi-fw-admit/README.md).)

---

## 3. Artifacts

Artifacts are **not** committed: the built `.ko`, the patched firmware and the vendor blob live
under the local gitignored evidence roots (`~/vapmacfire`, `~/beaconvar`, `~/mgmtcarrier`,
`~/doublemac`, `~/h2role`, `~/admitpatch`, `~/recordapply`, `~/firepack`, `~/beaconchain`,
`~/fwpatch*`, `~/firmware-rescue`, `~/recovery-extract`). The repo tracks pins, recipes, sources
and logs only (`PUBLISH.md`; a `/tmp` wipe once cost the bench a whole artifact set, so `/tmp` is
never evidence). All modules are `vermagic 6.18.60 SMP mod_unload ARMv7 p2v8`, depend `cfg80211`,
license GPL, built with 0 warnings.

### 3.1 Firmware images (all 928,920 B unless noted; `CA = file offset + 0x40000`)

| pin | sha256 | purpose / status |
| --- | --- | --- |
| vendor `FIRMWARE.bin` | `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` | the pinned vendor blob (read in place); every PD image is re-derived from it |
| **PD4** | `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` | the deployed research base; the F1-closed line and all host-route fires run on it; never packaged |
| PD5 | `36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125` | class patcher (fired; rejected) |
| PD5B | `8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34` | two class compares (fired; negative) |
| PD5C | `470dfd536bebc4c698f837b7acfdd2547e2c0caa00fe941894a6c3ef31351c11` | arm-gated class fix (unarmed boot clean; armed fire staged) |
| PD8 | `bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd` | split force (fired; unsafe, retired) |
| PD8B | `55de6153bde8f568f91ea18933829ae47821fee9ebea36799195b3100b5f48e2` | conditional split (fired; degraded; retired) |
| PD9 | `4bdc73b4107f6ae1ed7eb994c350ecfd7f965991969919fab449b62105cdb771` | delivery funnel (fired; diagnostic) |
| PD10 | `b9642722...` (prefix only in the sources) | deadline-wheel family (tried; not the piece) |
| PD11 | `7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e` | frame filter (fired; cave never ran; superseded) |
| PD12C | (host RAM write `0x407D0AEC = 0`) | the panic-slot zero, part of the F1-closed line |
| PD13 | `d08d8c5e0db45c488a2cee47f4b5b4d4996e81f6ba03f6d9774e594ca80a4408` | admission bind (fired; faulted; rejected) |
| PD13R | `cfe24bfb...` (byte-identical to PD4) | the revert / rollback image |
| PD14 | `47809ab7565ae4240be6cb62a6f9aadd228bc2b25346162e59be82d99a69d264` | role + chain-A (fired; admission complete, no beacon) |
| PD15 | `eb4692b819259db7dd60529c9b4fbabdd6f8d0d8f999a202574a1ada170166de` | role-only split (fired; H2D closed; rejected) |
| PD16 | `41c754845375cf199ae49e75398bb4ddb401dc6d8fbeb62ac2a648acc9368ec2` | both-path build (KAT 88/88; fire broken 2/2; rejected) |
| PD17 | `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9` | arm-gated role restore (built 106/106; not fired) |
| `wifi_block.bin` | `0b4ef918...` (2,472 B) | the 618-word vendor PHY/custom block staged via `mkblocks.py`; local only, never packaged |

### 3.2 Campaign modules (`hi5622_wifi*.ko`)

| module | sha256 | size (B) | params | purpose |
| --- | --- | ---: | ---: | --- |
| `beaconvar2g` | `1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59` | 387,980 | 69 | the 2.4 determinism build (band-generic gates + green_ap + `ctx_create_band`) |
| **F1-closed** (`vapmacfire` turn 3) | `e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124` | 407,112 | 75 | identity + mode/state + `chan_tx_cali` + channel-first; the F1 closure artifact |
| `rx_parse` (rxpayload2) | `6ad591187fe53c3796352829635e1ebfd13abe6195a24f23f991fdbfb72b7ead` | 411,536 | 76 | decodes the `g1 id13` payload and delivers to cfg80211 (`rx_parse`) |
| mgmt-carrier single | `cba8b73cb9e92c5d58b05a7e07743e55e551cbe76e3b7026587ff47893096dbf` | 411,568 | 76 | `.mgmt_tx` channel fix, lenient RX decode, completion observer, `mgmt_filter` |
| mgmt + rx_parse (combined) | `2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3` | 415,996 | 77 | the turn-2 fire artifact (carrier + parse) |
| **D1** (`combined-admit`) | `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3` | 418,488 | 79 | + `vap_add_body6=2` + `vap_wait_valid=1` (the admission wait) |
| **double-`set_mac`** | `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b` | 423,896 | 80 | + `set_mac_twice=1`; the module that wrote the admission record on PD4 |
| **H2 role** | `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c` | 427,528 | 81 | + `role_temp_write=1` (the temporary role write in the `set_mac_twice` step) |

Firepack controls (lineage/rollback; rebuilt and pin-verified, `_controls/`): `image3-a717c86d`
(shipped IMAGE #3 rollback, 358,544 B, 64 params), `r5-24f7221b` (383,240 / 65),
`r5merged-e0f3a2df` (376,556 / 68), `beaconfix-e23b4fd9` (381,972 / 68),
`beaconfix2-99b6677a` (385,484 / 68), `dfs-set-1b47f0da` (391,388 / 66),
`dfs-order-a5ec150c` (391,408 / 66), `dfs-relax-6c50d796` (392,868 / 66),
`5ghz-ready-13366151` (351,008 / 57). Pin table: [../firepack/MANIFEST.md](../firepack/MANIFEST.md)
(offline `verify.sh` = 18/18 match, 0 drift).

### 3.3 Firepack feature-rung modules (staged, one module = one boot)

| rung/build | sha256 | size (B) | params | purpose |
| --- | --- | ---: | ---: | --- |
| `w3knob` | `0e237c620f47bd693b94e12eeb879650dc645dff29a7c3f5ad16b41de319d2ae` | 388,724 | 68 | the W3 RX class-field knob (host-armed; the class field is host-unwritable -> W3 closed) |
| `beaconfix3` | `32b1655c822642f7edc10a033ce411b639937d3ba99072b3948e295e6486fc06` | 386,308 | 68 | the 5 GHz beacon interval gates (P13 still firmware-internal) |
| `dfs160b` | `006a94cf6bcb6f53887c83aa4ad3a0f057358301d9a350a139ae178acac0a183` | 383,020 | 68 | the 6.18-UAPI-correct 160 MHz width selector (never fired) |
| `monitor2` | `8e7974170ca125eec3a06ac564c8c9810c14a1094aa95b551d2aff783e94832a` | 1,471,772 | 65 | the metadata-only monitor R1 (never fired; two fresh boots) |
| `ba-tx` | `234b3d4b961037e1a5465cc4cc38ab4603b2c71c451d06ac5ba7212b0104d841` | 406,168 | 66 | the BA TX core, `ba_enable=1`, no peer |
| `ba-skeleton` | `784608410b4dd8e4c74be9b923d62465d4c397d12e84ee2ce58710efcc33de02` | 359,992 | 58 | the BA B1/B2 inert skeleton |
| `rc2` | `3d43a3cd261d28245e47a964161a0d605caae97a70baa81bea1eee630e294536` | 401,884 | 67 | rate control with the corrected C2 (activity strip) |
| `twt` | `ed13145a99a4b5dacc3b043abccddec333d51e8d129410c1c869d94544c01f93` | 362,540 | 65 | TWT enable on the 2.4 HE AP |
| `app-ie` | `2a2fff3508bdbffad4a23d04c31c17ef91f7ce46ae190fdae090119bcb6263e2` | 364,516 | 66 | the vendor IE (0xDD) collection + `g0 0x20` post |

Commanded sequence and per-rung PASS/rollback: [../firepack/FIRE-ORDER.md](../firepack/FIRE-ORDER.md);
the consolidated next block: [../firepack/NEXT-BLOCK.md](../firepack/NEXT-BLOCK.md).

### 3.4 Bench tools used by the campaign

| tool | where | what |
| --- | --- | --- |
| `apstart-guard.sh` | [../../../../tools/apstart-guard.sh](../../../../tools/apstart-guard.sh) (box-side copy) | the sanctioned four-step AP start; refuses a retry; stop `wpad` + `wifi` first |
| `authrx-probe.sh` | [../wifi-mgmt-carrier/tools/authrx-probe.sh](../wifi-mgmt-carrier/tools/authrx-probe.sh) | the read-only H9/Case-C probe (counters, admission table, chain-A, log ids) |
| `hi5622-bar0read` | [../wifi-bench-tooling/tools/bar0read.c](../wifi-bench-tooling/tools/bar0read.c) | O_RDONLY/PROT_READ `/dev/mem` reader; refuses the RC misc window |
| `beaconvar-2g-probe.sh` | [../wifi-beacon-variance/tools/beaconvar-2g-probe.sh](../wifi-beacon-variance/tools/beaconvar-2g-probe.sh) | the read-only one-boot 2.4 classifier (class B/A/C) |
| `fw_patch_builder.py` | [../wifi-bench-tooling/tools/fw_patch_builder.py](../wifi-bench-tooling/tools/fw_patch_builder.py) | the recipe builder/verifier; refuses same-window composition and drift |
| `firepack/verify.sh` | `~/firepack/verify.sh` | the offline pin verifier (18/18) |

---

## 4. Open items and the recommended next steps

The owner-facing list, ordered by what unblocks the association chain. All items are host-only
until a fire is scheduled; any fire is human-attended with the recovery door armed.

| # | open item | why it is open (evidence) | recommended next step |
| ---: | --- | --- | --- |
| **O1** | **The `rx_parse` channel gate** | a delivered auth was refused by our own parser (`reason=bad-channel`; RX-info `+7 = 0x00`, expected 6) - ledger 17:00 | fix the channel offset/check in the rx-payload decode (or use the proven legacy `mgmt_rx=1` path), then fire the H1 config (beacon + role-0 record) + a client auth; PASS = `cfg80211_rx_mgmt` for subtype `0x0b` |
| **O2** | **The admission-role vs beacon circularity** | H1/H2/H3 measured; the record's role bits `0x0B` suppress the beacon; the vendor does both (18:00) | decode what the role bits change in the beacon build (the per-VAP TBTT index) and the vendor's boot/create ordering; parallel candidates: fire **PD17** (built 106/106) or the host-side restore from [../wifi-fw-record-apply/REPORT.md](../wifi-fw-record-apply/REPORT.md) sec. 7 (drop the role write / restore the per-link byte after the record) - cheapest first |
| **O3** | **2.4 beacon determinism** | the beacon is a boot lottery (~half of boots); every RX/association fire below it is non-deterministic - [../wifi-beacon-variance/README.md](../wifi-beacon-variance/README.md) | fire `beaconvar2g` (387,980 B, `1bcf0758`) with the accepted load line; PASS = the AP beacons on **3 consecutive boots**; classify any miss with the read-only probe pack |
| **O4** | **The delivery-class verdict** | once admission + beacon coexist, the firmware delivery route is still the post-class chain; the live class is 0/3 and the armed PD5C fire has not run | run the PD11 **unarmed** witness boot first (the 6 counters + the D2 class during the AP start), then the PD5C Phase-2 armed fire (`0x407C0390 = 0x5A`; PASS = `g1 id13 > 0`) - [../firepack/NEXT-BLOCK.md](../firepack/NEXT-BLOCK.md) |
| **O5** | **The vendor boot/create parity gap** | the stock reaches the beacon **and** the admitted unicast path; its ordering is not replicated (grade [U]) | a host-side comparison: capture the stock's create/set_mac/role sequence (kprobe or the vendor H2D trace) and diff it against our ladder; the campaign's biggest open decode |
| **O6** | **The curated publication sync** | the fix batch is staged and UNCOMMITTED; the four fail-closed findings are cleared; the push is the owner's - [../publication-status/SYNC-STAGING.md](../publication-status/SYNC-STAGING.md) | the Lead commits the 29-path fix batch (19 `M` + 10 staged `D`), then the owner gives the sync go; the push stays a separate owner decision |
| **O7** | **The upstream v2 review form** | the v2 30-patch form applies 30/30 but the compile gate is **FAIL**: the v2-0012 insert is anchored into `luofu_tvsensor_remove()` (3 undeclared locals); 14 masked binding-example schema errors in 7 files; the v2 target image chain and the attended boot of the active-DTS change remain - [../upstream-v4/README.md](../upstream-v4/README.md), [../upstream-v4/VERIFY-COMPILE.md](../upstream-v4/VERIFY-COMPILE.md) | regenerate v2-0012, re-run the compile gate, fix the 14 binding examples, then the v2 image chain + one attended boot |
| **O8** | **Owner identities / legacy history** | MAINTAINERS/DCO identity, the curated sync and the legacy history purge are all owner-gated (SYNC-STAGING sec. 7) | owner decision; nothing for a host lane |
| **O9** | **Feature rungs (secondary)** | the firepack's 9 feature artifacts are pinned and staged; the W3 gate is closed host-side, the 5 GHz emission is firmware-internal (P13 miss), the rest are re-confirmations | fire the timeboxed minimum (R1/R2/R3/R4 R1a/R5) when the association chain does not need the bench; not a blocker for O1-O5 |

**Recommended order:** O3 (make the stimulus deterministic) -> O1 (stop losing delivered frames) ->
O2 (the circularity) -> O4 (the delivery class) -> O5 (vendor parity). O6-O8 are owner/branch
work that can proceed in parallel with no bench time.

---

## 5. The key lessons (each cost at least one fire, one stranded box or one wrong conclusion)

1. **The false-negative grep.** A log file that the program never writes proves nothing: the
   `apstart-guard`'s AP-UP check grepped the `hostapd -f` log, but this hostapd build writes
   nothing there, so a healthy AP read as a failure ("the guard's log check is wrong for this
   hostapd build (-f writes nothing) - verify AP-UP via `iw info` + the scan"). The same class:
   a write-only sysfs attribute reads empty and is not evidence (the F1 fire: "the empty script
   section was just the write-only attr read; the dmesg proves it"). Verify with the interface
   state and the dmesg, not with a grep of a file whose writer is unknown. Ledger 2026-11-29
   05:15, 02:20.
2. **The wpad conflict.** The stock image runs its own `wpad` service (the ujail hostapd
   `-s -g /var/run/hostapd/global`) which procd respawns and which holds the wiphy's global
   hostapd state; a manual AP start then fights it (2-3 instances, an empty `-f` log, "Unable to
   setup interface"). Stop `/etc/init.d/wpad` + `wifi` first, verify zero instances, then start
   **one** hostapd - this likely explains the intermittent AP-start failures across the earlier
   fires. Ledger 2026-11-29 04:15; `tools/apstart-guard.sh`.
3. **The AP-start order.** The C2 (`h2d_ctx_create`) must follow the interface add and precede
   the hostapd: a C2 before the interface reads "Resource busy", and a stacked/failed hostapd
   start wedges the driver's AP state until a fresh boot (a `-dd` hostapd kill can leave the
   firmware's AP running while its hostapd is dead - the interface must be recreated for a new
   hostapd). The guard does all four steps and refuses to retry. Ledger 2026-11-29 04:45.
   Related: the C2 is **TYPE 1, never 3** (type 3 leaves the firmware mask `0x12` and the H2D
   dispatcher stops acking) - [../firepack/FIRE-ORDER.md](../firepack/FIRE-ORDER.md).
4. **The self-scan is not the real observer.** The box cannot prove its own emission: the 2.4
   beacon evidence is the **host observer scan** (an independent radio), and the classifier/scan
   text says so explicitly ("the host scan - the only on-air proof; the box cannot prove its own
   emission"). Never record a beacon PASS from the box's own scan of its own AP, and record the
   observer's raw scan output, not only a `grep -c` count - a failed/blocked scan and an absent
   BSS both print the same zero. [../wifi-beacon-variance/PROBE-PACK.md](../wifi-beacon-variance/PROBE-PACK.md) E,
   [../wifi-beacon-variance/FIRE-RECIPE.md](../wifi-beacon-variance/FIRE-RECIPE.md) (on-air check).
5. **The boot variance.** The 2.4 AP beacons on some boots and not on others **with the same
   image, the same module and the same plan** (PD9 attempt 1 vs verdict; PD11 attempt 1 vs
   attempt 2): the variable is the firmware/hardware state at the 2.4 AP start. The control
   plane (AP-ENABLED, page golden, mask 0, cadence) can be perfect on a non-beaconing boot, so
   a single boot proves nothing - use the class B/A/C classifier, and only a 3-consecutive-boot
   PASS proves a determinism fix. [../wifi-beacon-variance/REPORT.md](../wifi-beacon-variance/REPORT.md) sec. 1-2.
   Corollary (same class, from the lane): a fix claim needs a like-for-like, n>=5 comparison
   (`LESSONS.md` rules 1-2, 16).

Also carried forward: artifacts belong outside the repo in durable roots (`/tmp` is not
evidence - a `/tmp` wipe once cost a whole artifact set); a firmware patch is a RAM load with a
load-line rollback, never a flash; one module load per boot, never `rmmod` after the CPU
release; and the ledger is append-only - the newest dated entry wins.

---

## 6. What the campaign did NOT do (honest limits)

- The campaign did **not** achieve a client association, a 4-way handshake or a ping on the
  bench; the last measured state is a probe delivered, no unicast auth arriving (or a delivered
  auth refused by our parser), and the admission/beacon circularity.
- The circularity's root is **not** decoded to the instruction level: the role-bit consequence
  in the beacon build and the vendor's boot/create ordering are [U] (section 4, O2/O5).
- The 2.4 determinism fix (`beaconvar2g`) is built and KAT'd but its 3-boot PASS is not in the
  ledger tail; the armed PD5C class fix and PD17 role restore are built but unfired.
- The 5 GHz band and the feature rungs are outside this campaign's proof; the 5 GHz emission
  remains firmware-internal (P13 miss, `beaconfix3`), and the W3 class gate is closed host-side.
- The parallel 2026-11-29 static-wave entries in the ledger (rx-static / wpa-static / etc.)
  are a different module line; they are not part of this campaign's evidence chain.

---

## 7. Sources of record

| source | what it contributes here |
| --- | --- |
| `mem-entries.md`, 2026-11-29 tail series (00:30-18:00) | the campaign spine: every fire, result and correction; the 18:00 entry is the final state |
| [`STATUS.md`](../../../../STATUS.md) sec. 4 (2026-11-29 14:55) | the four proven pieces and the one-firmware-conflict statement |
| [../wifi-rx-post-class/](../wifi-rx-post-class/) | the post-class delivery chain, PD8/PD8B/PD9/PD5C, the boot-safety decode |
| [../wifi-rx-frame-filter/](../wifi-rx-frame-filter/) | PD11 (the filter, the witnesses, the class-0/3 verdict) |
| [../wifi-fw-class-patch/](../wifi-fw-class-patch/) | PD5-CLASS and PD5B-MGMT (the class-gate decode, the two rejections) |
| [../wifi-vendor-cmds/](../wifi-vendor-cmds/) | the `set_mac_addr` discovery (vendor sequence vs our plan) |
| [../wifi-vapmac-fire/](../wifi-vapmac-fire/) | the F1 fix chain (module `e63ebb62`; the five discoveries; 177/177 gates) |
| [../wifi-beacon-variance/](../wifi-beacon-variance/) | the 2.4 variance, `beaconvar2g`, the classifier, the C2 band fix |
| [../wifi-beacon-chain/](../wifi-beacon-chain/) | PD16 and the mode-byte/chain-A decode (the firmware-patch route plateau) |
| [../wifi-fw-admit/](../wifi-fw-admit/) | PD13/PD13R/PD14/PD15 and the D1 module (`0cbc9e57`) |
| [../wifi-fw-record-apply/](../wifi-fw-record-apply/) | the CA `0xF4744` write census, the per-link role byte, PD17 |
| [../wifi-double-setmac/](../wifi-double-setmac/) | the double-`set_mac` host route (module `f2d277e9`) |
| [../wifi-h2-role/](../wifi-h2-role/) | the H2 temporary role write (module `d27174c7`) and the H1/H3 context |
| [../wifi-mgmt-carrier/](../wifi-mgmt-carrier/) | the mgmt-TX/RX decode, the `0x02EA` filter, the merged D1 build |
| [../wifi-rx-payload2/](../wifi-rx-payload2/) | the `g1 id13` payload layout and the `rx_parse` implementation |
| [../wifi-sibling-gpl/](../wifi-sibling-gpl/) | the raw HCC `g0 id6` mgmt-TX carrier correction (task-151) |
| [../firepack/](../firepack/) | the 9 feature artifacts + 9 controls, the fire order and the next block |
| [../publication-status/SYNC-STAGING.md](../publication-status/SYNC-STAGING.md) | the curated sync staging, the owner-gated items |
| [../upstream-v4/](../upstream-v4/) | the v2 review-form acceptance state and the compile FAIL |
| `tools/apstart-guard.sh`, `tools/authrx-probe.sh`, `tools/bench-link.sh`, `tools/recovery-card.sh` | the bench procedure the fires obey |
| `LESSONS.md`, `BENCH-FACTS.md`, `RUNBOOK.md`, `PUBLISH.md` | durable rules and the artifact/publication policy |

**Regenerate this page's evidence:** the lane tools are run host-only with
`.provision-venv/bin/python` (e.g. `wifi_rx_post_class_re.py --selftest`, `kat_pd17.py`,
`rx_payload_decode.py --selftest`); the firepack pins are re-verified with
`sh ~/firepack/verify.sh` (18/18). This lane contributes no new measurement, no device contact
and no artifact.
