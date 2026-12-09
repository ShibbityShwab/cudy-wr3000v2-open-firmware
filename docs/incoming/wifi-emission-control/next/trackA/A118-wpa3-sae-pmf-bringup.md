# A118 - WPA3-SAE + PMF-REQUIRED BRING-UP PACKAGE (driver patch 0087 + bench configs + expected deciders)

> **FOLLOW-UP (A118-fix, patch 0088):** the round390 WPA3 fire showed that, with this wiphy advertising
> device AP SME (ap_mlme=1), hostapd never subscribes to (Re)Association Request frames and the in-driver
> assoc path's cfg80211_new_sta() never fired (its g0-id1 0x07D2 post failed and the handler returned
> early), so the association/4-way never started.  The fix is a new **ap_mlme=2 HOST USERS-SPACE AP-SME**
> mode (wiphy without device AP SME; the AP MLME forwards every management frame, hostapd answers
> auth/assoc/probe itself, and the driver provisions the firmware per-station context on .add_station
> from cached assoc IEs).  ap_mlme=0/1 are unchanged; params stay 111.  See
> next/trackA/A118-fix-wpa3-assoc-forward.md and patch
> next/trackA/patches/0088-a118fix-wpa3-assoc-forward.patch.  Sections 1/4 (IGTK install, MFP/RSNE
> plumbing) of this report are unaffected; section 7's fire line needs AP_MLME=2 for the WPA3 wave.

STATUS: host-only driver change + bench package.  Base tree = A115-fix5 (module b023a606..., 2,228,996 B,
111 params, patches 0001-0086).  Params stay 111 (NO new module parameter).  New payload: patch 0087 over
8 driver files (SAE auth forwarding, PMF Protect-bit on robust mgmt TX, per-STA MFP mirror).  Read first:
DECISIONS D189; A116a build/audit/a116a-cipher-keytypes-decode.md sha b9c2f584; A116b
build/audit/a116b-pmf-encrypted-mgmt-decode.md sha 455e25b4; A79-smac-tx-cipher-context.md sha 59d7e191;
A27-auth-rsp-tx-decode.md sha f355a650; A115-wedge-recovery.md.  Hostapd source = the lab box build
(hostapd 2026.08.07~831364bf, full/mbedtls, binary sha256 fef44f3b...40a838e6, 1,618,388 B);
kernel = the luofu lab tree linux-6.18.60; vendor host module reference sha256 de78ec07...; firmware F1b
sha256 bac39a19... (the fired image; A116 shows its PMF/key regions are stock-identical).

## 0. Verdict (read this first)

**A driver change WAS genuinely needed, and this lane made it (patch 0087).**  The accepted line's in-driver
AP MLME answered every Authentication frame itself; a WPA3 client's SAE Authentication frames (alg 3) are
*not* open/shared, so the MLME answered them with link-AUTH status 13 and hostapd - the only component with
an SAE state machine - never saw them.  A second driver gap: hostapd (like mac80211's upper layer) hands
robust management frames to the driver **unprotected** and relies on the lower layer to set the 802.11
Protected bit; the vendor host does exactly that itself once PMF is negotiated, and our mgmt-TX path did not,
so any PMF deauth/disassoc/action would have gone out unprotected (unauthorised by any 802.11w STA).  Both
are fixed in patch 0087 with fail-closed, self-gating code: non-SAE auth and non-PMF frames keep byte-identical
wire behaviour, and no module parameter was added (111 stays; the build gate is unchanged).

Item-by-item (details in sections 1-4):

| # | item | result |
| --- | --- | --- |
| 1 | IGTK install end-to-end (keyid 4/5, BIP-CMAC-128=6 -> 0x0078 + 0x0079) | **VERIFIED COMPLETE - no driver change needed.** cfg80211 accepts idx 4/5 once AES-CMAC/BIP is advertised (it is), the add-key path already classifies suite 6 as mgmt (mask 0x3840) and the default-mgmt op latches the cipher and posts the 0x0079 mgmt body. New host KAT now pins the exact 96-B/68-B wire bodies. |
| 2 | robust mgmt TX (PMF deauth/disassoc/action protected) | **DRIVER CHANGE (0087).** Per-STA MFP mirror (STA_FLAG_MFP) + Protected-bit stamp on robust mgmt frames only; firmware/MAC must append the MMIE (on-air append remains [U] - the one unproven claim). |
| 3 | protected mgmt RX / filter | **VERIFIED - no driver change.** The AP mgmt filter bitmap 0x3c15 includes disassoc(0x0a)/deauth(0x0c)/action(0x0d); the RX parser has no Protected-bit gate (MMIE just extends frame_len within the 1612-B window); action/SA-Query frames are forwarded to cfg80211/hostapd. Deauth/disassoc are consumed by the AP MLME by design. **Explicit gap [U]:** no component in this stack validates the RX MMIE (hostapd has no BIP RX check - mac80211 does it in the reference stack; the F1b decode has no MMIE code), so unprotected/spoofed robust mgmt is not rejected. Not a bring-up blocker; must be measured before PMF can be called secure. |
| 4 | MFP IEs / RSNXE pass-through | **MFP-in-RSNE passes [V]; RSNXE does NOT.** The RSNE (with MFPR/MFPC and the SAE AKM) reaches the on-air beacon through the 0x0127 AP-config RSN slot and the probe/assoc responses when ap_mlme_assoc_fix=1 (the audited line uses it). RSNXE (extension IE 244) has no carrier: the 0x0127 body has only two IE slots (RSN + vendor WMM) and the in-driver IE filter keeps only HE ext ids. Mitigation: sae_pwe=0 (H2P) on both sides; WPA3-192 was excluded by D189 anyway. No driver change for item 4 (a firmware/RSNXE carrier would be a separate lane). |

## 1. Item 1 - IGTK install path end-to-end [V] (no change needed)

Hostapd's AP-start flow installs the PMF group management key whenever PMF is enabled
(src/ap/wpa_auth.c:6325-6338, wpa_group_config_group_keys: GTK then IGTK with KEY_FLAG_GROUP_TX_DEFAULT,
idx = group->GN_igtk = 4, cipher = conf->group_mgmt_cipher; the default is WPA_CIPHER_AES_128_CMAC -
BIP-CMAC-128, suite 0x000fac06 - src/ap/ap_config.c:104).  Wire sequence:
1. NL80211_CMD_NEW_KEY idx 4, type GROUP (no NL80211_ATTR_MAC), cipher 0x000fac06, 16-B key, 6-B IPN seq
   (driver_nl80211.c:4243-4360 builds it; the address is broadcast so the MAC attr is omitted).
2. NL80211_CMD_SET_KEY + NL80211_KEY_DEFAULT_MGMT + DEFAULT_TYPE_MULTICAST
   (driver_nl80211.c:4370-4450, wpa_alg_bip -> DEFAULT_MGMT).

Kernel acceptance [V] (linux-6.18.60):
* cfg80211_valid_key_idx() allows a group key idx up to 5 when cfg80211_igtk_cipher_supported() sees
  AES_CMAC/BIP in wiphy->cipher_suites (net/wireless/util.c:245-284).
* cfg80211_validate_key_settings(): BIP ciphers are group-only and require key_idx >= 4
  (net/wireless/util.c:328-337); the driver's wiphy advertises WLAN_CIPHER_SUITE_AES_CMAC and
  WLAN_CIPHER_SUITE_BIP_CMAC_256 (hi5622_cfg80211.c:135-149, installed at :769-770), so the gate is open.
* nl80211_set_key default-mgmt branch requires def_uni=0/def_multi=1 then calls
  rdev_set_default_mgmt_key (net/wireless/nl80211.c:5120-5142) - exactly what the mounted op implements
  (hi5622_cfg80211_ops.c:576).
* nl80211_key_allowed() only needs an operating AP (beacon_interval set); hostapd calls wpa_init_keys()
  AFTER hostapd_start_beacon() (src/ap/hostapd.c:3309-3313), i.e. after the driver's start_ap commits
  ap_started (hi5622_scan.c:6366) - the driver's key gate is therefore open at install time.

Driver mapping [V]:
* hi5622_keys_op_add (hi5622_keys.c:284-380) -> hkf_key_params_validate -> hkf_build_add_key =
  firmware g0 id1 cmd **0x0078**, body 0x44: +0x00 key_idx=4, +0x01 pairwise=0, +0x02..+0x27 unused,
  +0x28 seq(IPN), +0x38 key_len=16, +0x3c seq_len=6, +0x40 cipher u32 (0x000fac06, low byte 6).
  hkf_cipher_classify() tests the low byte against the decoded firmware masks
  DATA 0x0714 / MGMT 0x3840 / WEP 0x0022 (hi5622_key_frames.c:42-57, :69-106); suite 6 is in 0x3840 and
  the mgmt class requires idx 4..5 (hi5622_key_frames.c:86-89) - accepted.
* Success latches the mgmt cipher per idx (hi5622_keys.c:192-193, :360-363).
* hi5622_keys_op_set_default_mgmt (hi5622_keys.c:540-638) posts cmd **0x0079**, 0x28 body:
  +0x00 idx=4, +0x01 unicast=0, +0x02 multicast=1, +0x04 cipher low byte 6.  The firmware worker
  CA 0xA5C9C rejects a zero cipher with error 0x520b, so a refused/absent latch fails closed instead of
  posting a guessed byte.
* New host KAT guard (A68 block, +10 checks) builds both frames from the real builders and pins:
  0x0078 len 96, idx 4, key@+8, seq@+0x28, key_len 16 @+0x38, seq_len 6 @+0x3c, cipher 0x000fac06 @+0x40;
  idx 5 + BIP-CMAC-256 (13) accepted; a data cipher on idx 4 refused; 0x0079 len 68 with idx 4 / flag 1 /
  cipher byte 6; a data cipher in the mgmt default-key path refused (-EOPNOTSUPP).

Expected deciders (first fire): dmesg
`cfg80211: add_key posted (g0 id1 cmd 0x0078 'key_add', 96 B, ... idx=4 pairwise=0 cipher=0xfac06 class=mgmt key_len=16 seq_len=6)`
then `cfg80211: set_default_mgmt_key posted (g0 id1 cmd 0x0079 'key_default_mgmt', 68 B, ... idx=4 cipher=0x6 mgmt-class)`;
cfg80211_status keys row shows add_ok>=1 and defmgmt_ok=1 (and defmgmt_err=0).

## 2. Item 2 - robust mgmt TX: what the decode says and what the driver now does

### 2.1 Decode basis [V]
* The vendor host sets the 802.11 Protected bit itself on its PMF robust management frames.  In the
  vendor module (sha256 de78ec07...) the SA Query senders do exactly
  `frame[1] |= 0x40` when the PMF flag is set: hmac_start_sa_query 0xaa4c8 (0xa9fb0-0xa9fbc, cond r8==1)
  and hmac_send_sa_query_rsp 0xaa7a0 (0xaa864-0xaa870, cond r7==1); hmac_mgmt_send_disassoc_frame
  0x417d4 does the same for its PMF slot argument (0x41af0-0x41afc, cond == 1).  The same file records the
  802.11w host logic family (hmac_enable_pmf 0x1288, hmac_user_add_bip_key 0x8f870, ...) - A116b.
* The firmware mgmt TX descriptor builder FUN_000a7234 (Ghidra dump.c:51161-51300) consumes the frame's
  Protected bit and the per-user management-key state: it reads frame[1] bit 6, looks the user up, and
  when user+0x312 is 4/5 (the IGTK key idx written by the 0x0078/0x0079 workers) fills the descriptor
  cipher/key fields (local_e7=cipher, local_e6=key idx -> FUN_000b3018 -> FUN_000ae498 desc cipher-class
  packing; A79/A116b).  The g0 id6 handler path reaches it: robust subtypes (10/12/13) are > 5 so they take
  the CA 0x60860 fallback -> queue manager CA 0xBFE54 -> drain CA 0xB889E -> publish CA 0xB8820 ->
  submit wrapper FUN_000b8528, whose body calls FUN_000a7234 (dump.c:64023-64184, call at 64146); A27.
* Reference full-MAC behaviour: mac80211 sets the Protected bit in software on the BIP path
  (net/mac80211/wpa.c ieee80211_tx_set_protected) and relies on hardware for the MMIE; hostapd itself
  builds deauth/auth/action frames with the Protected bit clear (hostapd send_deauth
  src/ap/ieee802_11.c:6858-6876; SAE/Auth replies likewise).  So the driver (or firmware) must mark them.

### 2.2 Implementation (patch 0087)
* Per-STA MFP mirror: hsop_sta gains `int mfp` (hi5622_sta_ops_logic.h:220); hsop_flag_mfp() decodes
  NL80211_STA_FLAG_MFP from the station-parameter mask/set
  (hi5622_sta_ops.c:94-109, applied on .add_station :330-334 and .change_station :381-386).  hostapd does
  send it: WLAN_STA_MFP -> WPA_STA_MFP -> NL80211_STA_FLAG_MFP via NL80211_CMD_SET_STATION
  (src/ap/ap_drv_ops.c:33-40, :318-326; src/drivers/driver_nl80211.c:6360-6366, :7270-7320).
* Robust classification: himg_mgmt_is_robust() = management type and subtype 0x0a/0x0c/0x0d only
  (hi5622_mgmt_logic.c:324-341; declared hi5622_mgmt_logic.h:270-274).
* Protect request: struct hi5622_mgmt_tx_params (hi5622_frames_api.h:395) and struct himg_tx_params
  (hi5622_mgmt_logic.h:220-228) gain a `protect` byte; the provider bridge copies it
  (hi5622_vapscan_provider.c:605) and the portable g0 id6 builder sets wire[frame_off+1] |= 0x40 only
  when protect is set (hi5622_mgmt_logic.c:235-247), after a fail-closed check that the frame is a robust
  management frame (hi5622_mgmt_logic.c:185-191: protect on data or a non-robust subtype returns -EINVAL).
* Decision: hi5622_mgmt_op_tx computes robust and sets p.protect = robust && st && st->mfp
  (hi5622_mgmt.c:257-273); counters tx_robust/tx_protected and a status-row tail
  `| robust_tx=%u protected_tx=%u` (hi5622_mgmt.c:602, :619); the TX log line gains
  `robust=%u protected=%u mfp=%u` (hi5622_mgmt.c:296-302).
* Gating: only .mgmt_tx (hostapd-originated) and only when hostapd itself set the STA's MFP flag - i.e. a
  PMF profile.  A WPA2/non-PMF profile never sets the bit and the wire bytes are unchanged; no new module
  parameter; params stay 111.

## 3. Item 3 - protected mgmt RX / filter (verified; RX MMIE enforcement is an explicit gap)

* Firmware pass filter: the AP MLME posts g0 id1 key 0x02EA with bitmap HAP_MGMT_FILTER_BITS = 0x3c15
  (hi5622_ap_mlme.c:440, posted at AP-UP :2564-2575): bits assoc(0), reassoc(2), probe-req(4),
  disassoc(0x0a), auth(0x0b), deauth(0x0c), action(0x0d).  Protected robust subtypes are delivered.
* RX parser: himg2_rx_parse() gates on envelope/tag/total/info-len/frame window only; there is no
  Protected-bit gate - it just records out->protected = mpdu[1] & 0x40
  (hi5622_rx_parse_logic.c:75-176, :164).  A protected frame is 16 B (MMIE) longer and still valid inside
  the 24..1612-B window (hi5622_rx_parse_logic.h:78-79).
* Dispatch at ap_mlme=1 (hi5622_ap_mlme.c:2311-2343): ACTION frames are forwarded to cfg80211/hostapd
  (:2333-2337) - this is the SA Query receive path; DEAUTH/DISASSOC are consumed by the AP MLME teardown
  (:2319-2322, hap_handle_teardown :2203-2231) which removes the host station and resets the firmware
  asoc state.
* **Gap [U], recorded not papered over:** no layer in this stack validates the RX MMIE.  The F1b decode
  has no software BIP/CMAC (A116b); the vendor host module has the 802.11w state machine but the clean-room
  userspace hostapd does not implement BIP RX validation (hostapd has SA Query state and IGTK install, but
  MMIE validation is mac80211's job: net/mac80211/wpa.c ieee80211_crypto_aes_cmac_decrypt).  Consequence:
  a spoofed unprotected deauth/disassoc is still honoured by the in-driver MLME.  Closing this needs a
  kernel-side BIP rx check (new crypto) or a firmware feature; it is out of scope for the bring-up and is
  listed as a risk, not claimed as fixed.  No driver change was made for item 3.

## 4. Item 4 - MFP IEs / RSNXE (MFP bits pass; RSNXE does not)

* Beacon: cfg80211 beacon head/tail are copied verbatim into the AP-start params
  (hi5622_scan.c:3890-3903); the 0x0127 AP-config body copies the **RSN IE** to body+0x09 (64-B slot) and
  the vendor WMM IE to body+0x49 when the capability privacy bit is set (hi5622_ap_frames.c:186-201).
  hostapd puts the MFP-required bits (RSN caps MFPR/MFPC) and the SAE AKM inside that RSNE, so the on-air
  beacon advertises WPA3-SAE + PMF-required. [V]
* Probe/assoc responses (in-driver AP MLME): hap_ie_keep keeps the RSNE when ap_mlme_assoc_fix != 0
  (hi5622_ap_mlme_logic.c:400-422); the audited A33 fire line uses ap_mlme_assoc_fix=1, so the RSNE is in
  both responses too.
* RSNXE (extension element 255/ext 244) does NOT pass: the 0x0127 body has no third IE slot, and
  hap_ie_keep keeps extension elements only for HE_CAP(35)/HE_OP(36) (hi5622_ap_mlme_logic.c:414-418).
  It is not needed for H2P SAE; the bench config pins sae_pwe=0 on both sides, and WPA3-192 is excluded
  (BIP-GMAC rejected by the firmware's second group-context gate 0x2754 @0xA5B84, A116a).

## 5. The patch (0087) - files, behaviour, scope

* Files (8): hi5622_ap_mlme.c, hi5622_mgmt.c, hi5622_mgmt_logic.c, hi5622_mgmt_logic.h,
  hi5622_sta_ops.c, hi5622_sta_ops_logic.h, hi5622_frames_api.h, hi5622_vapscan_provider.c.
* Semantics: (a) Authentication frames whose algorithm is not OPEN/SHARED (SAE alg 3, FT, vendor) are
  forwarded to cfg80211/hostapd and also satisfy the in-driver pre-association ticket
  (hap_auth_add(req.sa)) so the (Re)Assoc Request that follows a successful SAE exchange is not dropped by
  the hap_auth_ok() gate; (b) robust mgmt TX to a STA whose STA_FLAG_MFP mirror is set leaves with the
  802.11 Protected bit set (MMIE is the firmware/MAC's job); everything else is byte-identical.
* On the accepted WPA2 line: a WPA2/PSK client uses open auth (still answered in-driver) and never sets
  MFP, so no wire byte changes; only new read-only decider fields/lines are added.
* No firmware/register/device write, no firewall/box change, no commit.

## 6. Bench bring-up configs (box hostapd / host supplicant)

Local gitignored templates written for this lane:
build/hostapd-fixtures/hostapd-wpa3-sae.conf and build/hostapd-fixtures/wpa-supplicant-sae.conf
(the test passphrase is the lane's throwaway lab credential; tracked text uses a placeholder only).
Exact content:

```
# box: /etc/hi5622/hostapd-wpa3-sae.conf  (hostapd full/mbedtls build)
driver=nl80211
interface=wlan0
ssid=cudy-ap-test
hw_mode=g
channel=6
beacon_int=100
dtim_period=2
max_num_sta=16
auth_algs=1
wmm_enabled=1
ignore_broadcast_ssid=0
ieee80211n=1
ht_capab=[HT20][SHORT-GI-20]
wpa=2
wpa_key_mgmt=SAE
rsn_pairwise=CCMP
wpa_passphrase=<LAB_TEST_PASSPHRASE>
wpa_group_rekey=600
ieee80211w=2
sae_pwe=0
```

```
# host client: wpa_supplicant profile (wpa_supplicant 2.12)
ctrl_interface=/var/run/wpa_supplicant
update_config=0
network={
    ssid="cudy-ap-test"
    key_mgmt=SAE
    ieee80211w=2
    sae_pwe=0
    psk="<LAB_TEST_PASSPHRASE>"
}
```

Box staging delta vs the A115 wave (host-side files only, same path style the A115 wrapper used):
copy the hostapd conf to /etc/hi5622/hostapd-wpa3-sae.conf and start
`/usr/sbin/hostapd -B -t -P /var/run/hi5622-hostapd.pid /etc/hi5622/hostapd-wpa3-sae.conf`;
the host client uses the supplicant profile above on the MT7921e/MT7922 wlan iface (reset before the fire
per RUNBOOK).

## 7. Fire line and expected first-fire reads

Fire line = the audited A33 line of round385/388/389 unchanged (fix=1 ctl=1 aid=0 dtg=1 dtr=1 nl=1
dtm=2000 gap=20 keepalive=1000/0 stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1
CLIENT_EARLY=1 D2H_KICK_S=2 AP_MLME=1 PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1
DATA_TX_CCMP=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1 DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2
AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5 stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1
wedge_recover=1); the rung's insmod line already carries the module parameters hostapd's SAE path needs
(mgmt_tx=1, mgmt_rx=1, mgmt_filter=1, wpa_keys=1, sta_ops=1, eapol_rx=1, data_tx=1 - no A118 parameter
change is needed).  ONLY these deltas: (i) the A118 module (6de1b06c...); (ii) the hostapd config above (WPA3-SAE, ieee80211w=2,
sae_pwe=0) instead of the WPA2 fixture; (iii) the SAE supplicant profile on the host client; (iv) the
wave stages the A118 report/patch/pins.  One attended cold boot, recovery armed, no firmware write, no
firewall change; the module parameters do not change (111).

Expected reads (in this order):
1. dmesg: `cfg80211: AKM suites advertised (wiphy PSK; AP PSK+SAE...)` and
   `cfg80211: DEVICE AP SME advertised (ap_mlme=1)` - the capability contract.
2. dmesg key rows on AP start: add_key idx=1 (GTK) then **add_key ... idx=4 pairwise=0 cipher=0xfac06
   class=mgmt key_len=16 seq_len=6** then **set_default_mgmt_key ... idx=4 cipher=0x6 mgmt-class** -
   the IGTK install (A118 item 1).  cfg80211_status keys row: add_ok>=2, def_ok=1, defmgmt_ok=1,
   defmgmt_err=0.
3. Client scans; beacon contains the RSNE with SAE AKM + MFPR/MFPC (A69/monitor capture or hostapd log).
4. dmesg: `ap_mlme fwd: rx_auth_fwd>=2` (SAE commit + confirm forwarded) and the client supplicant
   `SAE: ...` lines; then `ap_mlme: STA ... ASSOCIATED`, cfg80211 `sta_ops: CHANGE_STATION ... mfp=1`
   (hostapd set STA_FLAG_MFP), then hostapd `AP-STA-CONNECTED`, PTK/GTK rows:
   `cfg80211: add_key posted (... idx=0 pairwise=1 cipher=0xfac04 ...)`.
5. A33 decider: client `CTRL-EVENT-CONNECTED` and hostapd PTKINITDONE (SAE 4-way PASS).  cfg80211_status
   mgmt row shows robust_tx/protected_tx counters.
6. A69 decider: on-air encrypted mgmt/BIP frames.  Trigger with `hostapd_cli deauthenticate <client>` (or
   a client-side disconnect): the monitor capture must show a deauth (subtype 0x0c) from the AP with the
   FC Protected bit SET and **host_len+16 bytes** (the 16-B MMIE); dmesg `cfg80211: mgmt TX posted
   (subtype 0x0c ... robust=1 protected=1 mfp=1)` and protected_tx>=1.
7. Client ping/RX: the A33/A69 data-plane accept (the same healthy-boot class as TX-DATA-PLANE-PROOF;
   a wedge boot is the A115 class, unrelated to A118).

Acceptance (all required): IGTK idx4/suite6 install row + defmgmt_ok=1; SAE 4-way PASS
(CTRL-EVENT-CONNECTED); BIP frames present on air with the Protected bit and +16 B MMIE; client ping; no
new refusals in the key/mgmt rows.  Failure discrimination: (a) SAE never starts and rx_auth_fwd=0 ->
hostapd's dev-SME auth registration did not happen or the mgmt filter did not pass auth; (b) rx_auth_fwd>0
but no SAE progress -> hostapd did not process/reply (check hostapd -dd and mgmt TX rows); (c) connected
but protected deauth shows protected=1 with length == host_len (no +16) -> the MAC did **not** append the
MMIE (the [U] case below); (d) protected deauth with no air at all -> the firmware dropped the P=1 frame
(also the [U] case); (e) assoc-only failure after SAE -> try ap_mlme_assoc_fix=1 is already on; capture
the assoc response IEs.

## 8. Risks (honest list)

1. **HW BIP/MMIE append on air is unproven [U]** - this is the single claim A116b left open and patch 0087
   deliberately leaves it to the MAC: the vendor host marks the frame protected and the firmware builder
   consumes the IGTK context, but no clean-room artifact proves the MAC appends the 16-B MMIE.  The A69
   length/+16 check is the on-air discriminator.  If absent, the AP's protected deauth/SA would radiate
   P=1 without a valid MMIE and PMF STAs would drop them; the connection itself is unaffected (protected
   robust frames are only sent on disconnect/SA-Query).
2. **RX 802.11w enforcement is absent [U]** (section 3): unprotected/spoofed deauth/disassoc is honoured;
   hostapd cannot check because the MMIE check lives in mac80211 in the reference stack.  Bring-up only;
   must not be sold as a secure PMF AP until measured/closed.
3. **SAE in hostapd device-AP-SME mode is a hybrid path** - it works only because hostapd's CONFIG_SAE
   build defines NEED_AP_MLME and subscribes to all Authentication frames
   (hostapd/Makefile:336; driver_nl80211.c:3326-3345).  Verified in source and in the box hostapd binary
   (SAE/PMF strings), but this exact combination is first exercised by this fire.
4. **RSNXE absent** (section 4): bench config must use sae_pwe=0 (H2P); a H2E-only client would fail.
5. **Data-plane wedge** from the A115 lane is orthogonal: a wedge boot can still fail the ping decider even
   with A118 working; keep the A115 wedge_recover=1 line and the round385-class healthy-boot expectation.
6. **Deauth/assoc-response ordering**: ap_mlme_assoc_fix=1 is part of the audited line and puts the RSNE in
   the responses (needed here); do not drop it when adapting the wrapper.

## 9. Tests / verification pins (host-only)

* Two clean builds, byte-identical (tools/build.sh, separate OUT dirs, build1/build2 logs in
  build/audit/a118/): CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module  6de1b06c402bef5416f746fe940e3f7974b69dc6aaa56505edf31d89b16c33c2 size 2230844
  deploy   a20df192b6d9e29c2c72deb8bdbbd53ff7e42f3b10fe79158b91e08ecd77bf5b size 685080
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
* Built-module checks: himg_mgmt_is_robust symbol present; the three new log/decider strings are in the
  .ko; params 111 (no new parameter); 64 CC objects (no new file).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 block is now 49/49 (was 39/39) including the 10 new A118
  checks (IGTK/default-mgmt wire mapping, robust classification, Protected-bit stamp + fail-closed,
  source hooks); all earlier A106a..A115 guards intact.  build/audit/a118/kat-run.log, kat-a68.txt.
* Host frame/gate harness: 55/55 PASS (source and binary unchanged by this patch; rebuilt and run,
  sha256 cffd1e64c021daac5300fc045034c714c3ed8f1ca90c3a1d0f5130ef7c8620d3).
* Patch 0087: new file (base = the A115-fix5 tree state), forward/reverse byte-identical through
  git apply --check / apply / -R (applied to the clean base tree -> equals the new tree; reversed ->
  equals the base tree).  14,718 B, 329 lines, 23 hunks, 8 files.
* Live artifacts (deploy directory): /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.ko
  and .strip-debug.ko are the A118 builds above (the A115-fix5 artifacts are preserved at
  /tmp/a118/baseline-art/ for comparison).

## 10. Scope / untouched

Only the 8 driver files above (patch 0087) + the lane tooling (A68 KAT source + run-kat.sh A68 link line)
+ report/configs/evidence.  No firmware write, no register write, no device contact, no
build/linux-kbuild/waves/ change, no firewall/box change, no commit.  Params 111; every non-PMF/non-SAE
path is wire-identical to A115-fix5.

## 11. Pins

base (A115-fix5) module b023a606f5b43603943879a44dab6919552619f864a3b9cfe771f95ec716c4fa 2228996 B 111 params
base deploy        23ea9b89a0c6fae785b0cade229462fe2e507c92f75d5d27350f5ab46405c960 684232 B
new  module        6de1b06c402bef5416f746fe940e3f7974b69dc6aaa56505edf31d89b16c33c2 2230844 B 111 params
new  deploy        a20df192b6d9e29c2c72deb8bdbbd53ff7e42f3b10fe79158b91e08ecd77bf5b 685080 B
patch 0087         67c1f37991b8271ec4d77701a381ba5b7c1c4d714f702c7dd447ecb0b9b01f7b 14718 B 329 lines 23 hunks 8 files
base file hashes (old tree) / new file hashes (patched tree):
  hi5622_mgmt.c          e00b8b3c...c95c1fd -> fff46ef6...bfa2d62f
  hi5622_mgmt_logic.c    a3cd351b...e5a0771 -> 3731c020...0d0105a4
  hi5622_mgmt_logic.h    ff3291ca...f7929f9 -> 0285d454...d64d8215
  hi5622_ap_mlme.c       0340d0ab...09758fe6 -> 45c0d1dc...346b2b8c
  hi5622_sta_ops.c       d6809d23...5c09d1f1 -> 54c0195d...da522f71
  hi5622_sta_ops_logic.h 65b70824...77adcb37 -> 0979da78...a385b7
  hi5622_frames_api.h    219094c9...9c5381a -> 227aad63...77cc6fcc
  hi5622_vapscan_provider.c 1f4fe07b...fd5292ad -> f0b099e1...0201b189
KAT  28/28 blocks PASS (A68 49/49 incl. A118 guards)
host harness 55/55 PASS
REFERENCES pinned for this report: D189; A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191;
A27 sha f355a650; A115 decode sha 33d47ebd; firmware F1b sha bac39a19; vendor ko sha de78ec07;
box hostapd (full/mbedtls) sha fef44f3b 1618388 B.
