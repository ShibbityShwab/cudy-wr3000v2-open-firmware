# STEP-2 REPORT - the stock-boot, real-client-session dual-reference capture (STRATEGY B)

**Lane:** stock-session (STRATEGY B, step 2 of build/audit/adversarial-strategy-audit.md section 4-B).
**Date:** 2026-12-06 (host clock). **Nature:** host-only planning/verification; NO device/SSH/router
contact; no fire; no commit; the only writes are build/stock-session/ (runbook + scripts + local
artifacts) and this report file. The companion executable plan is
**build/stock-session/RUNBOOK-CLIENT.md** (818 lines, sha256
2883c154e06ab5a6889320d5b1d9a47109a70cfaf4a72ab7e9082c1215112902).

Grades: **[V]** verified by this lane from a named local artifact/command; **[V*]** decoded by an
earlier committed lane and cited; **[M]** measured on the bench by an earlier committed lane;
**[I]** inference; **[U]** unknown.

---

## 1. Verdict

1. **The reference capture is feasible and the instrument exists. [V]** The stock H2D sampler is
   proven on this board (v2 mmap instrument; EP1 window 0x583f2000; the 1,129-record / 86.6 s
   AP-start census in build/wifi-stock-h2d-census/h2d-stock.log). The client session is proven on
   this box/silicon/FIRMWARE.bin (2026-11-28 23:15 ledger: vendor 5.10 stack, laptop wpa_state=
   COMPLETED, WPA2-PSK, RX 11,935 B / TX 7,147 B; BSSIDs Cudy-1C73 / Cudy-1C73-5G, i.e. the stock's
   own APs). The two have never been combined; the runbook combines them with phase markers.
2. **The firmware-object read is feasible on the stock boot, read-only. [V]** The vendor debug
   module wifi_debug.ko exposes savemem: a device-CPU-address dump through the vendor translator
   (oal_pcie_debug_savemem @ .text+0x174c; readmem @ .text+0x8b0 proves the family is host-side
   devca_to_hostva + read, not an H2D request; TABLES-debug-interfaces.md T4/T5). It was MEASURED on
   a stock 5.10.201 boot: phase7/firmware-ram-dump.md:250 dumps 1,835,008 B of WRAM and :415 dumps
   a calibration window, both via "savemem 0 0x<addr> <len> <path>" (grammar at :181-206). The
   A43/A45/A46/A47/A48 object CAs are exactly such device-CPU addresses. Only /overlay files are
   written; the dispatcher's write commands are never used, plat_debug.ko is never loaded, and the
   module is never rmmod'ed (it goes away with the T8 reboot).
3. **The current pair-A stock differs from the 11-28 boot in userspace only, not in the Wi-Fi
   stack. [V]** Pair A currently holds the 2.4.15 stock (mem-entries 2026-11-29 00:20; 2026-12-01
   section 149), while 11-28 ran 2.5.24. Both stock roots carry the SAME vendor firmware and driver:
   FIRMWARE.bin sha256 7fc87e20...311b and hi5622v100_wifi.ko md5 1745ef77.../sha256 22fa789a... in
   both rootfs-2.4.15 and rootfs-2.5.24. The H2D reference semantics therefore hold; the userspace
   hostapd/wpad build difference is recorded as a caveat and the live stock version is read in T2.
4. **The object path is optional but designed fail-closed.** If wifi_debug.ko/savemem is
   unavailable, the session proceeds messages-only and the gap table marks object rows
   NOT-CAPTURED (declared loss, runbook section 13.4). No /dev/mem poking, no bar0read3, no
   hand-rolled CA reader: those are excluded precisely because the vendor translator is the part
   that makes the reads fail-closed on unmapped CAs.
5. **Process honesty:** the runbook is attended-only, fail-closed per step, keeps the recovery door
   armed throughout, never flashes, never rmmods, and its deliverable is the parity gap table (not a
   driver change).

## 2. What was read and verified for this plan (evidence trail)

* **Existing lane:** wifi-rx-h2d-trace/RUNBOOK.md T0-T7 (the procedure extended), REPORT.md sections
  2 and 7 (readability, honest limits), README.md, H2D-FORMATS.md; wifi-rx-h2d-window/
  RUNBOOK-DELTA.md (v2 instrument, EP1 0x583f2000) [V].
* **Instrument facts:** BENCH-FACTS.md section 7 (v2 mmap, mandatory -p gate; pread_control=EFAULT
  is the measured v1 defect), section 8 (pair switch: loader mismatch path; the stock-side return
  recipe), section 9 (TFTP transfer proven byte-exact, "the 2026-11-28 trace moved the v2 sampler
  and the logs this way") [V/M].
* **Restore-container mechanics:** cudy-backup-root/REPORT.md sections 3-4 (LuCI restore runs
  "sysupgrade -r" and reboots; arbitrary relative paths are extracted as root; cost: the restore
  backup; fallback if a root shell exists is the proven TFTP path) [V].
* **Client recipe:** build/supplicant-client-cold.sh (mask system D-Bus supplicant at runtime, free
  wlan0, real wpa_supplicant -dd, poll link) and the 2026-11-29/30 ledger entries (external-scan
  cancellation pitfall; no monitor concurrency on the single MT7922) [V*/M].
* **Object-path decode:** wifi-rx-h2d-trace/TABLES-debug-interfaces.md T3/T4/T5 and
  evidence/DECODE-LOG.md section 2 (the sysfs dispatcher, the read-only command class, savemem);
  phase7/firmware-ram-dump.md (the stock measurement); objdump of wifi_debug.ko
  oal_pcie_debug_readmem @ .text+0x8b0 (host-side devca_to_hostva + ldr loop + printk, sscanf of
  two fields at :8f8-:91c) and oal_pcie_debug_savemem @ .text+0x174c (sscanf of three fields, calls
  oal_pcie_savemem) [V].
* **Object addresses and expected failure signature:** trackA A43-sta-vap-info.md lines 35-41 (band
  valid/rate rows, user meta table, per-AC counters), A46-live-user-band-gate-decode.md section 2.7
  (the band block CA 0x1A8480 + 0x380*chip + 0x1C0*band + 0xA4; +0xAA flag; rate entries; only
  writer CA 0x66920), A47-resolver-witness.md lines 70-78 (selector CA 0x1A6C18+4*idx+2),
  A48-h5-band-select-decode.md (selector/per-band block writers; the g0-id2 type-0x101 route),
  A49-band-ctx-fix.md (the two 44-B g0-id2 type-0x101 cfg-param frames 0x2BD/0x321 and the wire
  geometry body[0..1]=id, body_len 16), A45 walk/witness (user object fields) [V*].
* **The A49-line "ours" side:** wave round298-a48/a28/dmesg.txt (sha256 52beb9ab...; the actual
  frame-post lines at 10-20 s AP start), a28/h2d_status.txt, rx_attrib.txt, dp_tx_status.txt,
  cfg80211_status.txt, box-out.log (sha256 1afb94c4...) [V].
* **The AP-start census decoded by this lane:** build/wifi-stock-h2d-census/h2d-stock.log header is
  the v2 mmap instrument (ts0=68391, duration=90, period_ms=10) with 1,129 M / 261 R / 89 E records;
  the new extractor found the stock's g0-id2 type-0x101 host cfg-param stream at AP start: cfg-param
  0x0E11 (once, body 11 B, value 2) and 0x0E18 (three times, value 1) - messages our A49 line never
  sends. The per-association 0x2BD/0x321 (+ the [U] 0x322/0x323 rate entries) are absent from this
  AP-start-only capture exactly as A48 predicted; the client-session capture is where they should
  appear. [V from the raw log + this lane's extractor]

## 3. What was built (host-only; local artifacts under build/stock-session/)

| artifact | what | pin/status |
| --- | --- | --- |
| RUNBOOK-CLIENT.md | the attended T0-T9 procedure (all commands, expected outputs, STOPs, evidence paths, object plan, decode plan, parity-table spec, operator card) | 818 lines, sha256 2883c154...112902 |
| tools/omo_h2dsampler-client.c | v2 mmap sampler + v3 client-session extensions: -M marker file (E msg=marker lines with box utc + hex text), -B log-size cap, wall-clock anchor, stopped-reason | built and host-tested (12/12) |
| bin/omo_h2dsampler-client | static ARM/musl, stripped | 54,364 B, sha256 e71c6e79765aced6e1c4788327acad51916b71a6274da57fe0588eb5b22728b4 |
| tools/run-host-tests-client.sh | device-free tests: selftest 17/17, fake-window capture, marker lines, -B cap | 12/12 PASS |
| tools/omo-h2dtrace-client | one-shot S08 aid (starts sampler before the vendor stack; -t 600 -r 10 -W 180 -B 12 MB) | sha256 6abb9a59... |
| tools/omo-objdump-client.sh | read-only object dumper (15 whitelisted savemem windows; manifest; OBJECT-PATH-UNAVAILABLE fail-closed) | sha256 f0a8afe4... |
| build-sampler-client.sh / make-payload.sh | reproducible build + payload tree + encrypted restore container (craft_backup.py emit --dir) | container built: backup-h2d-client.bin 33,306 B sha256 dc41ccdc... |
| host-client.sh | the laptop wlan0 WPA2 client: runtime-masks the system supplicant, -dd -t supplicant log, 4-way/COMPLETED detector, host+box phase markers, 15-20 s ARP data stimulus, wlan0 byte counters, restore | sha256 e536a7ec... |
| tools/boxmark.sh | writes a phase tag into the stock sampler marker file (read-only w.r.t. box state) | sha256 cdade726... |
| tools/annotate_phases.py | joins sampler markers + host markers + decoded JSONL into phase-tagged records and a phase/family summary; reports box-vs-host offset samples | sha256 8d5d2c93... |
| tools/extract_cfgparam.py | extracts g0-id2 type-0x101 cfg-param records (type @20, body_len @22, cfg id @24) from the log/JSONL; already run on the AP-start census | sha256 6ea9f9c6... |
| tools/extract_a49_posts.py | extracts our line's actual frame-post multiset from the A49 dmesg (tested: 15 distinct posts / 6 g0-id1 names) | sha256 659a9663... |

## 4. Session shape, time estimate and prerequisites

**Attended bench time:** T1-T8 = ~1h55-2h30; with the day-of T0 preflight/build ~2h25-2h55. **T9
(host-only decode/diff/parity table) = 60-90 min after the sitting.** The audit estimated one
attended session (~2-3 h) + ~0.5 day host diff; this plan matches.

**Prerequisites the operator must arrange:** a human at the bench for the whole session; bench link
PASS (tools/bench-link.sh) and recovery card READY with the tested 2.5.24 image (md5 bc405809...);
the **pair-B -> stock-A warm switch routine armed** (the loader mismatch path via the sysctrl_pair
attribute module; the currently deployed A49-line module does not carry it - this is the one
bench-process dependency, mem-entries 2026-12-01 section 152/169); the stock root channel
(current pair A is the 2.4.15 stock: MQTT/telnet via tools/box-provision.sh; if it turns out to be
2.5.24, the encrypted restore-container path via LuCI and the stock LuCI credential from
.omo-secrets); the live stock WPA2-PSK read read-only from the box and stored only in .omo-secrets;
the host wlan0 free (internet on the USB tether, NetworkManager untouched); the A49 wave artifacts
present; >=30 MB free stock overlay.

## 5. Top 3 risks and mitigations

1. **The client cannot complete the WPA2 4-way on this stock boot (the premise test).** If the live
   stock wireless config has no WPA2-PSK VAP on 2.4 GHz, or the stock AP is off-air, the 11-28
   reference is not reproduced. Mitigation: T2 reads the live config and gates the client rung
   BEFORE the capture boot commitment; the runbook defines the open-VAP case as NOT the reference;
   the capture is still valid as an AP-start capture; if the client fails after a clean run, that is
   the audit's explicit kill criterion (re-baseline), not a reason to burn more boots.
2. **The pair switch / recovery process (the only destructive-adjacent step).** No flash is used, but
   the warm-switch race is fragile (cold cycles re-stamp the cell; the switch module is a per-boot
   load). Mitigation: T0/T1 gates (recovery READY, image hash, UART running), the exact proven
   warm-write-then-immediate-reboot sequence, and T8's documented stock-side return (bootflag b +
   boot_reg 0x11 in one command). A switch failure leaves the box on a known stock boot, not
   stranded.
3. **Capture-instrument or evidence-integrity failure (ring not seen/wrong window; log polluted by
   the object module; TFTP truncation).** Mitigation: the T2.5 -p gate on the stock before the
   capture boot (EP1 0x583f2000; access=mmap; base in 0x80000000..0x87ffffff; depth 0x1f;
   pread_control=EFAULT expected); the v3 sampler's own win-probe/ring-seen lines and misreads
   accounting; the object module load is annotated between M0 markers and emits no H2D (host-side
   reads only); the log-size cap protects the overlay; every transfer is sha256-verified on both
   sides and the box copy is not deleted until the host copy verifies. A STOP is a finding, not a
   retry.

Additional risk carried honestly: **wifi_debug.ko is a third-party kernel module loaded on the
stock boot.** It was loaded successfully on stock in phase 7 [M], it is never unloaded (reboot
only), and only its read-only savemem command is used; if it refuses to load, the object half is
dropped (messages-only), not forced.

## 6. Evidence layout and the parity-gap deliverable

Evidence root: build/stock-session/<UTC-timestamp>/ with host/, uart/, box/, client/, objects/,
decode/ (details in RUNBOOK-CLIENT section 0.2 and T7). Box-side files: h2d-trace.log/.err/.mark,
obj-<TAG>-*.bin + MANIFEST, session-meta.txt, session-dmesg.txt, all TFTP-pulled and sha256-checked.
Host: sampler build/tests/pins, pair-switch, UART log, client supplicant -dd + status + scan +
counters, host-markers.log.

The deliverable is the **parity gap table** (runbook section 12.1): every stock message in the
assoc -> 4-way -> data window classified as PRESENT / DRIFT / MISSING-IN-OURS /
UNMATCHED-FAMILY against the A49-line post list, every object row compared against the A49 witness
values (selector sel, block MAC = client MAC, rate entries/rows, AID rows), each with bytes, phase,
evidence path and [V]/[I]/[U]. PASS = CAPTURE VALID + markers M0..M5 + client COMPLETED (or at least
the 4-way) + every assoc/data-window message classified. If the window diff is EMPTY, the missing-
host-message hypothesis is refuted at the message level and the decision moves to the A50
air/client-RX question.

## 7. The exact first step (T0) and the doc path

    cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
    E=build/stock-session/$(date -u +%Y%m%dT%H%M%SZ); mkdir -p build/stock-session/$E/{host,uart,box,client,objects,decode}
    echo "build/stock-session/$E" > build/stock-session/LAST-SESSION.txt
    tools/session-brief.sh | tee build/stock-session/$E/host/session-brief.txt
    tools/bench-link.sh    | tee build/stock-session/$E/host/bench-link.txt      # must PASS
    tools/recovery-card.sh | tee build/stock-session/$E/host/recovery-card.txt   # must be READY
    bash build/stock-session/tools/build-sampler-client.sh
    bash build/stock-session/tools/run-host-tests-client.sh
    bash build/stock-session/tools/make-payload.sh
    tools/uart-capture.sh start --label stock-session --timeout 5400

**Doc path:** build/stock-session/RUNBOOK-CLIENT.md (the executable plan).
**This report:** opensource/docs/incoming/wifi-emission-control/next/stock-session/
STEP2-STOCK-CLIENT-DUAL-REFERENCE.md.

## 8. Honest limits of this step-2 plan

* The object-read path is [V] at the disassembly and phase-7-measured level, but the specific 15
  windows on a WORKING stock boot are not yet measured; the dumper is fail-closed (missing/empty
  file -> FAILED in the manifest) and the expected values in section 13.2 are predictions to be
  checked, not results.
* The pair-switch routine is the Lead's documented bench operation, not a host-side script in this
  repo (the current module lineage lacks the attribute); T1 depends on it.
* The current pair A is the 2.4.15 stock: its wireless *defaults* differ from the 2.5.24 session of
  11-28. The Wi-Fi firmware/driver are byte-identical (so the H2D reference is valid), but the
  userspace/AP-profile difference is real and must be recorded; the WPA2 reference rung may need the
  live psk2 VAP (vap3 hidden "Cudy-default", or whatever the live uci config holds), which the T2
  read decides.
* The existing AP-start census already shows two vendor-only g0-id2 type-0x101 cfg params
  (0x0E11/0x0E18) but this lane did not decode their semantics; the client-window capture is
  expected to add the 0x2BD/0x321 family - a prediction, not a result.
* No device was touched by this step. The run remains the Lead's fire; every gate, address and
  command above is written to be executed by a human at the bench with the recovery door armed.
* Provenance note: during this host-only step, OTHER files also appeared under build/stock-session/
  (client-session.sh, restore-upload.sh, http/, http2/, run/, backup-stock-client.bin) that this
  lane did NOT write and does not vouch for; they are not referenced by RUNBOOK-CLIENT.md. This
  lane's artifacts are exactly the tools/, bin/, payload/, backup-h2d-client.bin, host-client.sh,
  host-tests/ and RUNBOOK-CLIENT.md listed in section 3.
