# evidence provenance - wifi-subsystems lane

**Tool outputs in this directory are reproducible from the pinned local firmware** (sha256
`7fc87e20...3ef311b`). They contain derived addresses/keys/field maps only - no vendor byte,
firmware byte, calibration value or secret.

| file | produced by | contents |
| --- | --- | --- |
| `fw-dispatch-tables.txt` | `tools/fw_tables.py --all` | the group-0 H2D table (id -> handler), both config-event key tables (217 + 88 keys), the alg-cfg key table, the BA/RC config-key rows |
| `fw-rc-tables.txt` | `tools/fw_tables.py --rc --readback` | the 22 RC cfg-id -> handler rows, the 26 `ar_dev_param` descriptor rows, the rate table/per-station-state base addresses, the CA->phys->BAR0 map |
| `readback-ba.txt` | `tools/readback_pack.py --ba` | the exact `bar0read3` lines + expected fields for the BA rung |
| `readback-rc.txt` | `tools/readback_pack.py --rc` | the exact `bar0read3` lines + expected fields for the RC rung |

## the decompiler evidence (kept OUT of the repo)

The decompiled-C dumps of the firmware functions are **firmware-derived expressive content**;
per `PUBLISH.md`/`AGENTS.md` they are not tracked. They live in the durable lane store:

    /home/shibbityshwab/subsystems/wifi-subsystems/ghidra/
      ghidra-handlers.c    # all group-0 H2D handlers + 0x95188/0x5FE40/0xD6A1E/0x5FEC0
      ghidra-handlers2.c   # alg-cfg keyed handlers, BA config-key handlers, TWT sibling
      ghidra-rc.c          # alg cfg-id range handlers 0x6B990/0x57E1C/0x7243C
      ghidra-rc2.c         # cfg 401/402/407/409/410/411/413/416/421 subhandlers
      ghidra-rc3.c         # ar ctx lookup, RX/TX rate record builders, MAC->index, enum maps
      ghidra-rc4.c         # rate-state base, record getter, rate-info decode, pool lookup
      ghidra-rc5.c         # per-user ctx, rate root, pool descriptor, band ctx accessors
      registers.txt, ghidra-run.log

Ghidra project: `/home/shibbityshwab/subsystems/ghproj/proj3` (imported with
`-processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000`; the handlers are
Thumb-2 at odd dispatch-table addresses and `DumpAt.java` sets the `TMode` context before
creating each function - a plain ARM decode of those addresses is garbage).

Address lists used for each batch (the reproduction inputs):

| batch | list |
| --- | --- |
| handlers | `tools/fw-addrs.txt` |
| alg/keyed/BA-config | `tools/fw-addrs.txt` (second half) |
| RC family root | `tools/rc-addrs.txt`, `rc2-addrs.txt`, `rc3-addrs.txt`, `rc4-addrs.txt`, `rc5-addrs.txt` |
