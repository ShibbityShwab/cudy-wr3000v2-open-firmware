# wifi-macadmit-final - what admits the client's unicast AUTH at the MAC (the last 2.4 GHz gate)

**Lane:** `wifi-macadmit-final`. **Host-only** static decode of the local artifacts; no
router contact, no writes, no build, no network. Written 2026-11-28 (repo-ledger clock; the
newest ledger entries are the 11:45/12:00 ones).

**Scope.** The FINAL 2.4 GHz question of the campaign: the client transmits its unicast AUTH
3x, gets no ACK, and the box shows **zero arrival** (no counters, no `g1 id13`, no refuse
line) - with the beacon on air, the probes delivered, the admission record `0x02000009`,
**both** SMAC address pairs `0x00000200`/`0x68693501`, and the class stamp all set. This lane
asks what the MAC compares, where that state lives, and which writer (host message or
firmware path) still differs from the vendor.

**Deliverables**

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the full answer: the address-match census (one table, four words, one writer each), the vendor's real runtime MAC-set messages (user family, NOT AP), the VAP-start staging decode, the verdict, the conditional host write, falsifiers, limits |
| [TABLES.md](TABLES.md) | pins, the census, the mode/status pair writers, both dispatch tables, the runtime handlers, the staging sites, the demoted candidates, the host-phys map |
| [PROBES.md](PROBES.md) | the 15-word read-only probe pack (P1-P15) + the decision rules D1-D5 + the computed host-write fix (`0x403FA050/54 = 0xFFFFFFFF`) |
| [tools/macadmit_final_re.py](tools/macadmit_final_re.py) | the re-derivation KAT: `--selftest` (8/8 groups PASS), `--tables`, `--probes` |
| [tools/block_census.py](tools/block_census.py) | the whole-image store census through `u32[ctx+0x2A0]` |
| [tools/dump_tables.py](tools/dump_tables.py) | the two dispatch tables (`0x10C244`, `0x10CD34`) |
| [evidence/](evidence/) | selftest, the census, the tables, the probe pack, the decode dump |

**The answer in three lines**

1. The MAC's only own-address state is the per-band chain block at `u32[ctx+0x2A0]`: pair A
   `+0xEC/+0xF0` (writer `0xBD038`), pair B `+0x+F4/+0xF8` (writer `0xBC830`) - one code
   writer each, no writer at `+0x40/+0x44`, no second address table (census, [TABLES T2]).
2. The vendor's runtime MAC-set messages the mission suspected (`0x5E2CA`/`0x62F5A`) are the
   **user/station** family (dispatch table CA `0x10CD34`, keys `0x0F`/`0x10`), sent only when
   a client associates - they cannot precede the first auth. The AP start sets the pairs and
   the VAP-start staging, which we now reproduce ([REPORT] sections 3-4).
3. What remains is the band-block mode/status pair `+0x50/+0x54` (band start leaves
   `0xFFFFFFFF`, never read on the bench) or the SMAC's own comparator. [PROBES.md] reads the
   15 words in one boot and names which; under D2 the host write is
   `0x403FA050 = 0x403FA054 = 0xFFFFFFFF` after the AP start.

**Regenerate**

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-macadmit-final/tools/macadmit_final_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-macadmit-final/tools/macadmit_final_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-macadmit-final/tools/macadmit_final_re.py --probes
```

**Provenance / inputs.** Pinned vendor firmware
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B, sha256
`7fc87e20...311b`). Builds on (does not re-fire) `../wifi-macrx-admit`,
`../wifi-vendor-cmds`, `../wifi-vendor-order`, `../wifi-fw-admit`, `../wifi-fw-tbtt-arm`,
`../wifi-mac-enable-mask`, `../wifi-rx-frame-filter` and the `mem-entries.md` tail. Tooling
note: `TOOLING.md` first; the Lead's Ghidra dump was consulted for the dispatch-table
orientation, the censuses here are the committed capstone KAT.

**Writing-rule compliance.** No vendor binary/byte is tracked; only addresses, keys,
mnemonics and derived values. Scratch (`/home/shibbityshwab/macadmit/`) stays local. No other
lane's directory, `mem-entries.md`, `STATUS.md` or repo tooling was touched. No git action.
