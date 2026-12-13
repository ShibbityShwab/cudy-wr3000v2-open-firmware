# LOCAL-FIRMWARE CAMPAIGN SHEET - M1 baseline (2026-12-11)

**Purpose:** M1 baseline of the LOCAL-FIRMWARE-COMPLETENESS gate (A1-A5) on the CURRENT deployment, no flashing.
**Package:** A118-fix71b (module `bffe25d5`/2,356,664/121, deploy `9fe0d0bd`/738,200/121, patch 0088 `0a412953`; wave round466-a118fix71b, launcher /tmp/launch-fireA118fix71b.sh).
**Protocol per boot:** host supplicant stop + mt7921e reset + NM unmanaged + bench-link PASS + recovery-card READY; box `sync; reboot -f`; fresh-boot check (uptime<300, module not loaded); audited rung (`timeout 600`); preserve attempt; record A33 gates, A69 monitor, A96 ping (where the rung reports it), mgmt_del, wedge/cls5 signature, dmesg faults; teardown.
**Verdict fields:** AP-dud?, ap_ready, eapol_posts/eapol_tx/msg1, client_eapol_rx, connected, A69 eapol_to_client/fromds_client/prot_data, ping c->AP, ping AP->c, wedge signature, errors.

| # | time (CE) | AP dud? | ap_ready | eapol_posts/tx | msg1 | client_rx | connected | A69 eapol_to_client / fromds / prot_data | ping c->AP | ping AP->c | wedge/cls5 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-11 18:14 CE | no (attempt1, no retry) | 1 | eapol_posts=4 eapol_tx=4 | msg1=4 | 1 | 0 | eapol_to_client=0 fromds=0 prot_data=1 | n/a (rung has no A96 ping step) | n/a | wedge=0/0/0/0 dfdb=0 dfda=0 | AP gate PASS; msg1 posted but NOT on air; client not connected - NOT the WPA2 working configuration |

| 2 | 2026-12-11 20:00 CE (proven-env A111 baseline fire, fix74) | no dud | 1 | eapol_posts=3 eapol_tx=3 | msg1=1 | 1 | **CONNECTED=1** | **eapol_mon=2 msg1_131=1; fromds=2 to_client=2 prot_data=19** | 2/0 (0%) | 0/3 (0%) | n/a (A111 era) | **EAPOL msg1 radiant + WPA2 4-way complete (MSG1 ON AIR, 131 B FromDS); ping/data plane still failing; run label INVALID via A28 validity (a28_valid=0) only** |

| 3 | 2026-12-11 21:05 CE (proven-env repeat #1) | no | 1 | eapol_posts=4 eapol_tx=4 | msg1=4 | 0 | 0 | eapol_mon=0 msg1_131=0 fromds=0 | n/a | n/a | n/a | no-air; client_authed=0 (A28 tx_completions=7; boot activity beacons 79/mon 152) |
| 4 | 2026-12-11 21:25 CE (proven-env repeat #2, v6 wave) | no | 1 | eapol_posts=4 eapol_tx=4 | msg1=4 | 0 | 0 | eapol_mon=0 msg1_131=0 fromds=0 | n/a | n/a | n/a | no-air; client ASSOCIATED (A37 assoc=1 after 2s) but no 4-way; AC0 stop classified POST-BUILDER (builder_ran=1 submitted=0 db=2/st=1 head!=tail) |
| 5 | 2026-12-11 21:45 CE (proven-env repeat #3, pending) | | | | | | | | | | | |

| 6 | 2026-12-11 22:50 CE (v9 in-window fire) | no | 1 | eapol_posts=0 eapol_tx=0 | msg1=0 | 0 | 0 | eapol_mon=0 msg1_131=0 fromds=0 | n/a | n/a | n/a | in-window sampler WORKS (8 rows/90s, BEGIN trigger=AP-up, SUMMARY, END); boot class = CLIENT-ASSOC DUD (A37 assoc=0 after 90s); AC0 idle; no DP window exercised; proven-env rate now 1/4 air+connected |

| 7 | 2026-12-11 23:50 CE (v12 classification fire) | no | 1 | eapol_posts=3 eapol_tx=0 | msg1=0 (A50 msg1_131=1) | 1 | **CONNECTED=1** | eapol_mon=2 msg1_131=1 fromds=5 to_client=2 prot_data=10 prot_to_client=0 | 2/0 | 0/3 | n/a | GOOD boot: msg1 on air, 4-way complete, connected; AP TX protected posts=16 completed=0 full=27; ping fails => DP TX completion/MAC-consumer stall is the remaining blocker |

| M1-A1 | 2026-12-12 14:22 CE | QUIET (beacons=81 ap=27) | no | 6/2 | msg1=4 client_rx=0 | 0 | 0 | 0 | n/a | quiet boot -> documented retry |
| M1-A1r | 2026-12-12 14:32 CE | ACTIVE (beacons=939 ap=476) | no | 4/0 | msg3=1 client_rx=1 | 1 | CONNECTED=1 | eapol_mon=2 msg1_131=1 | 2/0 | PASS-FULL (scope-A) |

| M1-A2 | 2026-12-12 14:42 CE | DUD (band_ctx=0/0) | no | 0/0 | eapol=0 | 0 | 0 | 0 | n/a | DUD boot -> documented retry |
| M1-A2r | 2026-12-12 14:52 CE | DUD/QUIET (beacons=82 ap=12) | no | 0/0 | eapol=0 auth=0 | 0 | 0 | 0 | n/a | retry also DUD => attempt 2 FAIL |

## M1 protocol variant: warm reboot vs COLD power-cycle (test from 2026-12-12 ~15:05)

Rationale: PASS-FULL boots correlate with high AP emission (beacons ~900-1050, ap_beacons ~470-490); failing/quiet boots show beacons ~80-180 even though AP_START=OK. Test whether a COLD power-cycle (operator unplugs power 10 s, replugs; host verifies uptime<120 and module-not-loaded) changes the quiet-boot frequency versus a warm reboot (sync; reboot -f).

Per attempt: record cycle=warm|cold, A50 beacons/ap_beacons, A49 band_ctx, A33 class, A52 VALID-AP, DP counters, ping, verdict. One documented fresh-boot retry allowed on QUIET/DUD (same as protocol v1). Compare quiet-boot rate warm vs cold before adopting one.

| M1-A3c | 2026-12-12 15:17 CE (COLD) | QUIET (beacons=180 ap=143) | no | 8/0 | msg1=2 client_rx=1 | 0 | 0 | 0 | n/a | cold boot: PASS-STEP-NO-4WAY => documented cold retry |

| M1-A3cr | 2026-12-12 15:32 CE (COLD) | DUD (beacons=111 ap=9) | no | 0/0 | eapol=0 | 0 | 0 | 0 | n/a | cold retry DUD => attempt 3 FAIL |

| M1-A4s | 2026-12-12 15:45 CE (settle ~200s) | AP-START DUD (ap_ready=0, beacons=101 ap=21) | no | 0/0 | eapol=0 preattach=6 | 0 | 0 | 0 | n/a | settle did NOT help => attempt 4 FAIL; quiet boots = low AP beacon emission (firmware/MAC emission lottery) |

| M1-A5 | 2026-12-12 15:47 CE | DUD (beacons=92 ap=9) | no | 0/0 | eapol=0 | 0 | 0 | 0 | n/a | DUD; fifth consecutive low-emission boot => persistent degraded state; rest hypothesis; retry pending |

| M1-A5r | 2026-12-12 16:10 CE (COLD) | PASS-STEP-NO-4WAY (beacons=116 ap=90) | no | 4/0 | msg1=1 tx=1 client_rx=1 | 0 | 0 | 0 | n/a | cold retry no-4way => attempt 5 FAIL; hypothesis: client-adapter state (test PCI reset) |

| M1-A6 | 2026-12-12 16:18 CE | ACTIVE (beacons=1201 ap=483) | no | 4/0 | msg3=2 client_rx=1 | 1 | CONNECTED=1 | eapol_mon=2 msg1_131=1 | 2/0 | **PASS-FULL with PCI-level client reset (MT7922 new ifindex 669) => dominant variable = client-adapter state** |

| EC-B1 | 2026-12-12 19:07 CE | HIGH (beacons=991 ap=428) | PCI reset | 4/0 | msg3=1 client_rx=1 | 1 | CONNECTED=1 | eapol_mon=3 msg1_131=1 | client_to_ap=3 ap_to_client=0 | HIGH class captured (PASS-FULL) |

| EC-B2 | 2026-12-12 19:18 CE | LOW (beacons=165 ap=134) | module-only reload (degraded) | 8/0 | msg1=1 msg3=0 client_rx=1 | 0 | 0 | 0 | client_to_ap=0 | LOW class captured (PASS-STEP); EH snapshot byte-identical to HIGH; msg2/msg3 = client TX state |

| M1-A7 | 2026-12-12 19:29 CE | PASS-STEP (beacons=173 ap=134) | PCI reset only (PS reverted on) | 12/0 | msg1=1 msg3=0 client_rx=1 | 0 | 0 | 1 | client_to_ap=0 | FAIL (PS on) |
| M1-A8 | 2026-12-12 19:40 CE | HIGH (beacons=1100 ap=486) | PCI reset + PS OFF (verified) | 3/1 | msg1=1 msg3=1 client_rx=1 | 1 | CONNECTED=1 | eapol_mon=2 msg1_131=1 | client_to_ap=0 | PASS-FULL (protocol v2b) |

| M1-A9 | 2026-12-12 20:00 CE | LOW (beacons=98 ap=21) | PCI reset + PS off (verified) | 7/1 | msg1=4 client_rx=0 | 1 | 0 | 0 | n/a | FAIL - box-side low-emission class persists |

| M1-R1 | 2026-12-12 20:24 CE | RESTED cold boot (beacons=181 ap=131) | PCI reset + PS off verified | 7/1 | msg1=0 client_rx=1 | 1 | 0 | 0 | n/a | PARTIAL-TX: AP data-tx completed=0 => box-side TX wedge; rest did NOT clear |

## M1 retry protocol v3 (owner-approved 2026-12-12 20:50, D353)

Per attempt: client PCI reset + PS off (verified) -> box warm reboot -> fresh check (uptime<120, module 0) -> audited orchestration -> classify HIGH (PASS-FULL + high AP activity) / PASS-STEP / LOW (ap_beacons<=50 or no client activity) / AMBIGUOUS. LOW/DUD boot = DISCARDED attempt (preserved+logged, not counted) and reboot-retry, cap 6 boots per counted attempt. Only HIGH-activity boots count as scope-A attempts with their PASS/FAIL outcome. Every boot row records class + discarded/counted. No hiding; recovery armed; live A118 pair restored each boot.

| R1-b2 | 2026-12-12 20:57 CE | PASS-STEP/PARTIAL-TX (beacons=174 ap=146) | PCI reset+PS off | 8/0 | msg1 incomplete (posts=5 completed=0) | 1 | 0 | 0 | n/a | counted FAIL |
| R1-b3 | 2026-12-12 21:09 CE | PASS-STEP (beacons=165 ap=138) | PCI reset+PS off | 8/0 | msg1=1 msg3=0 client_rx=1 | 1 | 0 | 0 | n/a | counted FAIL (msg2 not received) |

| R1-b5 | 2026-12-12 21:34 CE | PASS-STEP (beacons=171 ap=135) | PCI reset+PS off | 8/0 | msg1=1 msg3=0 client_rx=1 | 1 | 0 | 0 | n/a | counted FAIL (msg2 not received) |

| EH2-E1 | 2026-12-12 21:44 CE | FAIL/LOW (beacons=165 ap=111) | PCI reset+PS off | 0/0 | eapol_posts=0 client_rx=0 | 0 | 0 | 0 | n/a | EH2 FAIL oracle captured (C1/C3/C4/C5-mac/C7/C8; C8-OAM frames=0 expected) |

| EH2-E2 | 2026-12-12 22:03 CE | PASS-FULL/HIGH (beacons=998 ap=426) | PCI reset+PS off | 4/0 | msg1=1 msg3=1 client_rx=1 | 1 | CONNECTED=1 | eapol_mon=4 msg1_131=1 | n/a | EH2 PASS oracle (state60=0x19 state68=0x34; bandctx FC=0x0201d088 10C=0x01000100 2FC=0x1 EC=0; AC0 list live; C8-OAM 0) |

| EH2-E3 | 2026-12-12 22:14 CE | PASS-STEP (beacons=184 ap=146) | PCI reset+PS off | 8/0 | msg1=1 msg3=0 client_rx=1 | 1 | 0 | 0 | n/a | EH2 PASS-STEP sample (bandctx pattern matches PASS; AC0 live; counters activity-scaled) |

| SAM-S7 | 2026-12-13 12:42 CE | PASS-FULL (beacons=1208 ap=486) | PCI reset+PS off | 4/0 | msg1=1 msg3=2 client_rx=1 | 1 | CONNECTED=1 | eapol_mon=2 msg1_131=1 | n/a | PASS-FULL sampler capture (old-format rows 43; state60 0x2c->0x3f plateau, state68 0x58->0x80, state1=0x02; advance/freeze NOT class-separating) |
