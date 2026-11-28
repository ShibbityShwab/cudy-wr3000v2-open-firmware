# evidence — how the [V] rows are regenerated (derived-only notes)

This lane's evidence is **generated**, not captured: every [V] claim in
[../REPORT.md](../REPORT.md) / [../TABLES.md](../TABLES.md) is re-derived from the pinned local
artifacts by [`../tools/kat_bootpath.py`](../tools/kat_bootpath.py) (**20/20 PASS**, exit 0).
No vendor bytes are stored here — the committed text carries addresses, offsets, mnemonics and
decoded structure only; the raw disassembly windows live in local scratch
(`/home/shibbityshwab/bootpath/EVIDENCE.txt`, never committed).

## Artifacts read in place (never copied)

| artifact | identity | used for |
| --- | --- | --- |
| `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` | 928,920 B, sha256 `7fc87e20…311b`; CA = file + 0x40000 | the CPU0 boot init (`0xD3B40..0xD3C20`), the per-link pointer map, the frame-submit handshake (`0x52FB4..0x531F4`), the `+0x40` staging function (`0x97CA8..0x98324`), the pointer table at `0x5D5C0`, the literal pools |
| `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_plat.ko` | 364,660 B | the negative census (only the endpoint-iATU region-1 table reaches the TCM window) |
| `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` | 3,564,728 B | the negative census (no SMAC-DTCM entry pointers) |

## What the self-test asserts (20 checks)

1. **T2/T4 boot init (CPU0):** the `strh 0x0100` store at entry `+0x114` (CA `0xD3BF2`) and the
   `0x0100` value loaded just before; the five pointer-slot stores (`&+0x48` at `0xD3BDC`,
   `&+0x40` at `0xD3BFA`, `&+0x114` at `0xD3C06`, `&+0x115` at `0xD3C0A`, `&+0x44` at
   `0xD3C1A`); the entry-table literal `0x00416480` at CA `0xD3C5C`.
2. **T2/T3 frame-submit handshake (CPU0):** the `+0x114` busy-check load at `0x5307E`; the
   gate **set 1** (`0x5308A`) and **clear 0** (`0x531B0`) stores through `fp`; the submit
   counter store (`0x531AA`); the `0x52FB5` entry in the Thumb-pointer table at `0x5D5C0`.
3. **T3 `+0x40` staging (CPU0):** the `&entry+0x40` slot load (`0x980DE`, `[r6,#0x6c8]`), the
   address-translator call (`0x980E6` → CA `0xEE394`), and the staging store (`0x9810A`,
   `[r8]`).
4. **T5 negative census:** the exact SMAC entry CA/phys words are absent from both vendor
   modules; `plat.ko`'s only TCM-window words are the endpoint-iATU region-1 table entries; no
   `wifi.ko` word in the TCM window is entry-like.

## Quoted (not re-derived) rows

The SMAC response-builder decode (`FUN_00004DA0`: frame type 8, the `+0x115` poll, the
`+0x40` descriptor, the `+0x114` busy byte) is the `wifi-smac-rev` lane's [V] work
(31/31 self-test there); this lane re-checked it against the bin and relies on it as
**[V\*]**. The bench anchors (the 2026-11-28 22:45 F1 probe readings, the 2026-11-28 22:00 F2
SMAC fault, the 2026-11-29 probe-scale PASS, the mgmt-filter key `0x02EA`) are quoted from the
ledger and `../wifi-mgmt-carrier/` as **[V\*]**.

## Regeneration

```bash
PY=.provision-venv/bin/python
$PY opensource/docs/incoming/wifi-boot-path/tools/kat_bootpath.py
# -> 20/20 PASS, exit 0; any drift in the pinned artifacts fails a named check
```

Local scratch tooling (not committed): `/home/shibbityshwab/bootpath/fwdis.py` (CA-window
disassembler; branch operands in CA space), `findfn.py`, `scan_movwt.py`, and
`EVIDENCE.txt` (the raw excerpts and the full census output).
