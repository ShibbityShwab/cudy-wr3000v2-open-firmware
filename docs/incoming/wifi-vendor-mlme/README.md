# README — the vendor MLME/AP state machine reference (hmac_ layer, AP-UP path)

**Lane:** `wifi-vendor-mlme` (HOST-ONLY), 2026-11-28. No router contact, no network, no
build, no git; writes only under `opensource/docs/incoming/wifi-vendor-mlme/` and
`/home/shibbityshwab/vendormlme/`. No vendor bytes in tracked text — addresses, symbol
names, message ids and derived values only.

**What this lane answers**, from the pinned vendor module
`rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` (3,564,728 B, sha256
`de78ec07…c5fd9521`):

1. the **AP-UP FSM** — states, transitions, and the HCC message each transition sends;
2. the **mgmt RX dispatch for an AP** — the auth/assoc request handling (auth is answered
   in-driver; assoc is answered in-driver too);
3. the **STA admission record creation** — the add-station paths and what they write to
   the firmware;
4. the **EAPOL/4-way** path — and why there is no AP-side EAPOL MLME at all;
5. the **comparison with our clean-room driver** — the ordered gap list.

## Documents

| file | contents |
| --- | --- |
| [REPORT.md](REPORT.md) | the main reference: the answer, the method (incl. the two traps), the FSM, the mgmt dispatch, the admission record, EAPOL, the consolidated message/register list, the gap analysis, grades/limits |
| [FSM.md](FSM.md) | the FSM tables (AP 4×5, STA 16×13, decoded), transition sources, the AP lifecycle diagram with messages on the arrows, the `0x0073` header layout |
| [FUNCTION-MAP.md](FUNCTION-MAP.md) | every function on the path with module address, size and role (incl. the three symbol-less statics that are the auth handler, the assoc-response sender and the deauth filter) |
| [MESSAGE-CATALOG.md](MESSAGE-CATALOG.md) | all H2D messages (config key family and direct HCC ids), the D2H dispatch ids that matter, and the object-offset map (no MMIO register on this path) |
| [GAPS.md](GAPS.md) | vendor vs ours layer table, the ordered build list, and a **cross-lane correction**: the vendor host never emits `0x0073 {4}` for an AP VAP (AP-UP is `1`, reached via `3`) plus the one-fire discriminator |
| [evidence/](evidence/) | machine-derived data: module identity, FSM table decode, H2D key catalogue, D2H tables, call graph, function map, symbol list, reproduction commands |
| [tools/](tools/) | the lane's analysis tools (`ko_rel.py` reloc/xref census, `dumpfn.py` decompile extractor, `summ.py` per-function summary, `gen_evidence.py` regenerates `evidence/`) |

## One-paragraph summary

The vendor is a full-offload AP with the MLME in the host driver: firmware delivers an
AP's received management MPDU as HCC `g1 id 0x0d`; the driver resolves the VAP, runs a
4-state (AP) op-table FSM keyed on `vap->state` with event 0 = mgmt RX, and answers
**auth** (`hmac_encap_auth_rsp`) and **assoc** (`hmac_mgmt_encap_asoc_rsp_ap`) itself,
creating the station record on assoc (`hmac_user_add` → HCC `g0 id 7` + the per-user
config family `0x07D1..0x07D7`), while the `cfg80211` AP-side station API is a set of
`return 0` stubs. Every FSM transition posts `g0 id1 key 0x0073` (1-byte state); the AP-up
edge also posts `0x0124` (channel) and the AP-up action posts `0x0065` (vap start).
EAPOL has no MLME: it is a data frame (ethertype `0x888e`) classified in the RX path and
delivered to hostapd; the only 4-way coupling is a TX-completion "4/4 sent" flag that
gates pairwise-key installation **in STA mode**. Our clean-room stack has the transport
but none of the AP MLME; the build list in GAPS.md is ~15 functions.

## Headline findings (for the notebook index)

* **`hmac_fsm_call_func_ap` / `_sta` are 2-D op tables, not switches**; the AP table is
  4 states × 5 events in `.bss`, initialised only by `hmac_fsm_init` (`0x968a4`) [V].
* **AP-UP = state 1** (state 3 = wait-start; state 2 duplicated); the AP start path is
  `3 → 1`; the vendor host never sends state 4 for an AP VAP [V] — see `GAPS.md` §3 for
  the contradiction with `../wifi-vendor-ap` R2 / `../wifi-state4`.
* **Auth and assoc are answered in-driver**: `hmac_encap_auth_rsp` (`0xa03dc`) and
  `hmac_mgmt_encap_asoc_rsp_ap` (`0x9f148`) + `hmac_send_assoc_rsp` (symbol-less
  `0x4d11c`); the pre-association **auth node** (20-B, list at `vap+0xbd8`) is the
  admission ticket for the assoc [V].
* **`cfg80211.add_station/change_station/change_bss` are 8-byte stubs** on this module;
  the only non-RX add-station entry is the WAL private ioctl [V].
* **The station record is `g0 id 7`** (0xa8 B, user id + MAC + mode + rssi) followed by
  `0x07D2`/`0x07D1`/`0x07D3`/`0x07D4`/`0x07D5`/`0x07D7` and `g0 id 8` [V].
* **No `eapol_rx` exists**: EAPOL is data-plane; `hmac_is_eapol_key_ptk_4_4` only marks
  TX-completed 4/4 frames for the STA-mode delayed PTK install [V].
* **Three load-bearing functions have no symbol** (stripped statics, plain `bl` without
  relocation) — §1.2 of REPORT.md explains the trap [V].
