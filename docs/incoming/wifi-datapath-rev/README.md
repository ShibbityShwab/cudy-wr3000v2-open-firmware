# wifi-datapath-rev - the complete data-path reference (TX / RX / security / power)

**Lane:** `wifi-datapath-rev` (shared task: data-path reversal completion).
**HOST-ONLY:** no router contact, no bench action, no build, no fire was performed by
this lane. It is a static-RE synthesis lane: firmware + vendor host module, read in
place.

## What this lane delivers

| file | contents |
| --- | --- |
| [DATAPATH-REFERENCE.md](DATAPATH-REFERENCE.md) | the reference: TX path (rings, descriptors, queue selection, per-station queues, BA hooks), RX path (hardware descriptor + the **complete 48-byte RX-info layout**, gates, delivery), security path (**where the crypto sits**, WPA2/WPA3, the 0x0078/0x0079/0x007A key install to hardware), power management (states, handshake, wake), frame lifecycle, honest gaps |
| [PROBES.md](PROBES.md) | read-only probe packs R0-R5: address-formula preflight, TX datapath, RX datapath, security, PM, one-glance matrix — every address with CA / BAR0 / phys / expected |
| [tools/dp_ref.py](tools/dp_ref.py) | stdlib layout tool: the RX descriptor→info normalisation, the 802.11 header-length rule, TX ring-entry encode/decode, TXQ/ring-cell indexing, BA wire builders, key-body cipher routing, D2H g1 id13 build/parse, probe address formulas — **155 known-answer checks** |

## Verify (host-only, seconds)

```sh
python3 tools/dp_ref.py --selftest   # 155 checks, 0 failed
python3 tools/dp_ref.py --layout     # the descriptor -> info table
python3 tools/dp_ref.py --probes     # probe pack with BAR0/phys
```

The tool contains only derived constants and synthetic fixtures built in the file; it
reads no vendor artifact and emits no vendor byte.

## Pins (read in place, never committed)

* firmware `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`
  928,920 B sha256 `7fc87e20…c3ef311b`; CA = file offset + 0x40000;
* vendor host module `…/lib/hisilicon/ko/hi5622v100_wifi.ko` (2.4.15, unstripped) for
  the descriptor/layout semantics with symbols;
* Ghidra dump `/tmp/ghfw/dump.c` plus rizin Thumb for the workers Ghidra folded.

## Where this document corrects or extends earlier lanes

| item | earlier lane | this lane |
| --- | --- | --- |
| RX-info `+0x15` | "route word, bits 2:3 select delivery path" | **802.11 Frame Control word**: `bits3:2` is the 802.11 type (0 mgmt / 8 data), bits 6:4 the subtype nibble, and the whole word drives the MAC-header-length rule — the bench's `+0x15 = 0x0040` is a Probe-Request FC |
| RX descriptor size | "0x28-byte device-written descriptor" | **8-byte host prefix + 32-byte hardware descriptor**; the firmware normalizes the 32 bytes and both compilers read the same extracts |
| RX-info coverage | `+0x11/+0x1F/+0x27/+0x2A` (rx_parse) | all 27 fields over 0x30 bytes, with descriptor provenance and consumer evidence per field |
| TX completion record | "16-byte record" | **8-byte** record in a 2048-B / 256-entry MAC-written `tx_ba_info` buffer; the 16-byte structure is the host's per-frame tx-dscr info copy |
| TX ring entry bits 19:16 | "tid/priority nibble" | **not TID** — the TID is the ring you post to; bits 19:16 are a per-frame header-info nibble present only with the header flag |
| TXQ object model | one "0x2524 TXQ table" | **two** objects: the 0x2524 TXQ config table (per-user blocks, H2D 0x0320) and the PKTRAM ring-descriptor table at CA 0x01060850 (12-byte cells, MAC slot-5 +0x10) |
| security install | "key cache manager in the firmware" | the install lands in **device-RAM key tables + SEC doorbell 0x40101924/28**; encryption is SMAC hardware CCMP/GCMP/TKIP/BIP, host never writes key state |
| PM | host/platform side fully decoded, "vote dead" | adds the **firmware side**: PM object CA 0x00117C00, register handshake 0x4000604C/50, mailbox-id-1 handler, and the PM state byte that gates the notify |

## Policy

No vendor binary, firmware blob, calibration data, key material or per-unit value is in
this tree. Only derived addresses/offsets/widths/bit positions and original prose are
published. Files are GPL-2.0-only where they are code (the tool carries an SPDX tag);
docs follow the campaign docs license.
