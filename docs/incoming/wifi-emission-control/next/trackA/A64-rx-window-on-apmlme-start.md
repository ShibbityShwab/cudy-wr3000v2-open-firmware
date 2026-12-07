# A64 - early RX arm+drain window wired into the ap_mlme AP-UP path

STATUS: host-only, not fired. Trigger-placement-only change (+ helper diagnostics): with data_tx_notify_mode==2 the bounded early RX arm+drain window is now also (guaranteed) scheduled at the ap_mlme=1 AP-UP success point, in addition to the retained scan start_ap hook; the !rx_early_active guard keeps it single-instance. params 109, no firmware change; default ntm=1 -> byte-identical, no schedule/arm/drain.

## 1. Diagnosis
The A63 fire showed drain lines from 60.87 s but no `early rx window start` and no `early rx arm ok`: the window still began from the guarded peer-bind fallback. The actual ap_mlme=1 start chain is: cfg80211 .start_ap = hi5622_scan_op_start_ap -> c->ctx->ap_started=true (A63 scan hook) -> hi5622_ap_mlme_ap_up() -> hap.fsm_state=AP_UP / hap.up=true / mgmt-filter post -> 'ap_mlme: AP VAP ... UP'. The scan-path hook either was not in the fired module or the helper returned silently before scheduling (a silent data_tx-unavailable return was possible).

## 2. Fix
- New guaranteed call site: at the end of hi5622_ap_mlme_ap_up(), right after the AP VAP UP log, call hi5622_data_tx_rx_early_start(c). This function must succeed for the client's auth/assoc to be answered in-driver (the fire showed that working), so the hook is on the exercised ap_mlme=1 path. The A63 scan_op_start_ap hook is retained; both are guarded by d->rx_early_active (single instance).
- Helper diagnostics: if the data_tx lane is unavailable the helper now logs a ratelimited `data_tx: early rx window NOT scheduled (data_tx lane unavailable)` instead of returning silently; the already-active case logs at dev_dbg (`early rx window already active (single instance)`). The window-start log stays a plain dev_info with the exact string `data_tx: early rx window start ntm=2 (AP start -> bounded arm+drain)`.

## 3. Expected dmesg (round329 acceptance)
- AP-UP: `ap_mlme: AP VAP ... UP ...` immediately followed by `data_tx: early rx window start ntm=2 (AP start -> bounded arm+drain)` at ~45-46 s;
- `data_tx: early rx arm ok (ntm=2, before the client window)` on the first work iteration;
- `sta-ops: station added mac=<STA> t=...s (A63 timeline)`; hostapd msg1 mirrored via class-5 direct; client msg2 arrives;
- `data_tx: early rx_drain ok (drained=1, left=...)`; `sta-ops rx eth: EAPOL-Key delivered pre-auth eapol_type=3 key_info=0x010a` (then 0x030a);
- hostapd received 2/4 -> msg3 mirror -> received 4/4 -> `CTRL-EVENT-CONNECTED` (A33 connected=1 = PASS-FULL).
Failure diagnostics: if `NOT scheduled (data_tx lane unavailable)` appears, data_tx init failed/disabled; if window start appears but no arm ok, check the arm helper rc; station/timeline lines localise the race.

## 4. Risks
- Both hooks call the helper before the AP is fully beaconing; only a bounded read-only arm + drain work is started (no writes beyond the existing arm), and the arm validation is the same fail-closed one the sysfs store uses.
- If data_tx is disabled (data_tx=0) the helper warns once (ratelimited) and does nothing.
- The rung's later dp_rx_arm becomes -EALREADY after the early arm (documented).

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 8abf03c4f8e9befea8d125b86bfab249c376bdb82f1b369238d8cdeaa083bcf2 (2,111,428 B); strip-debug deploy f13e2c83410b516798bed21d9b2ba19683a6b10768b9173e5d1c8ef795929c49 (646,996 B).
- KATs 116/116 .. A63 10/10 + new A64 7/7 (call site in hi5622_ap_mlme_ap_up, scan hook retained, single-instance guard, diagnostics, no writes); host harness 55/55; A55c guard PASS.
- Patch 0050: 1,378 B, 41 lines, 2 hunks, 2 files; forward/reverse identical; git apply --check OK.

## 6. Fire plan (round329-a64)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0, EAPOL_RX=1, AP_MLME=1. One attended cold boot, no rmmod, recovery armed. Accept: `early rx window start` at AP-UP (before association), arm ok, drains deliver the client msg2 pre-auth while the station exists, full 4-way -> CTRL-EVENT-CONNECTED / connected=1.
