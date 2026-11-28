# wifi-5g-gates - the 0x0065 VAP-start pre-allocation gates (host-only RE lane)

Bounded fix-or-kill lane for the 5G beacon-staging skip: **which gate of the
key-0x0065 worker `FUN_00046394` skips the staging before the two PD19
allocations, and what is the cheapest fix.**

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the decode: gate instructions + log ids, the dispatcher/field-B analysis, the hard exclusions (G0/G3), the named gate (G1/G2 = the create-bind pair), the driver fix |
| [PROBE-PACK.json](PROBE-PACK.json) | the read-only FW-RAM/phys map + the decision rows for one fresh boot |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended rung: P0 gate-naming boot, P1 driver build, P2 fire |
| [tools/fw_5g_gates_re.py](tools/fw_5g_gates_re.py) | the device-free KAT (`--selftest` **28/28 PASS**, `--decode`, `--tables`) |
| `evidence/` | the Ghidra deck excerpts at every cited CA + the KAT outputs |

**Verdict in one line:** G0 is structurally unfailable and G3 is excluded by
the `entry1+0x48 = 0` datum (the staging translate `0xEE394` can never return
0, and the only `+0x6C6 = 1` writer is always followed by the staging), so the
pre-allocation skip is the key-0x0064 create's **conditional bind**
(`+0x4B0`/`+0x4B8`): G1 (log `0x51E`) if it never landed, G2 (log `0xFA`) if
the start resolved a different ctx (field B). The cheapest fix is a driver
plan order/gate change (run `vap_add` after the band publish + wait on the
bind before the 0x0065), **not a firmware patch** and not a host write (the
create's memset wipes any write and the plan is posted inside one `start_ap`
call).

Reproduction: `.provision-venv/bin/python tools/fw_5g_gates_re.py --selftest`
(reads the pinned local `FIRMWARE.bin`, sha256 `7fc87e20…311b`; never emits
vendor bytes, never touches a device).
