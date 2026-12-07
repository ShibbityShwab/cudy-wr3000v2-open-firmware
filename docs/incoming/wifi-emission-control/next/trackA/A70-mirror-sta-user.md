# A70 - class-5 mirror uses the STA firmware user (HW-encrypted protected data)

STATUS: host-only, not fired. Minimal default-off change: the mirror now selects the STA fw user id (peer_user) for protected unicast frames when data_tx_user=1 && data_tx_ccmp=0 && peer_bound, so the SMAC/firmware encrypts the plaintext Protected-bit MPDU with the user key context. No new params (110); firmware untouched; data_tx_ccmp=0/data_tx_user=0 wire bytes unchanged.

## Consumer chain (decode)
The class-5/mgmt direct carrier has no implicit per-(user,TID) ring: the firmware consumer writes req+0x92 = ctl[9..10]&0xfff; the data-subtype-0 branch (FUN_000A7234 -> FUN_000bcc58) looks that user up and fills [+1]=user+0x310 key index, [+2]=user+0x311 cipher, packed into desc+0xC2 bits4-6. With p.user_id=0 the lookup fails (id >= count -> 0) so cipher=key=0 and the MAC never puts the Protected frame on air. In the A69 fire the STA user is already bound (peer_user=1 bound=1; user_ca=0x001270a0 uid=1).

## Change
- hi5622_data_tx.c: struct field eapol_mirror_user; capture in hdtx_send after eapol_mirror_protected: peer_user only when (hi5622_data_tx_user && d->peer_bound && eapol_mirror_protected && !is_multicast_ether_addr(mpdu+4)), else 0. Workfn p.user_id = (hi5622_data_tx_ccmp == 0) ? eapol_mirror_user : 0. Witness: hdtx_mirror.last_user, getter user out-arg.
- h2d_send.c: extern + direct-eapol row now prints user=%u (0 = 0x0FFF no-user value).
- No CCMP bytes added; Protected bit kept in the existing hdtx_mpdu_fc; frame bytes for dtu=0/ccm=1 unchanged.

## Default-off proof
user=0 when data_tx_user=0 (term false), data_tx_ccmp=1 (p.user_id forced 0), unbound peer, or multicast DA; identical bytes/row otherwise. Build gate: params 110 unchanged; two clean builds identical.

## Expected fire evidence (round337)
A70 AP row: direct-eapol ... prot>=1 user=1 ccmp=0 last_len=116 (plaintext); A70 MON: protected-to-client frame with CCMP ExtIV at hdr+24 and on-air len = plaintext+16 (ICMP 132, ARP 76) proving hardware insertion; client ping replies; sta-ops wire data_eth last_et 0x0800/0x0806.

## Residual risks
User-id 0x0FFF fallback silently drops protected frames if peer_bind timing is wrong; the firmware key context must be the PTK indexed by that user (rekey/user changes need rebind); data_tx_ccmp=1 keeps the A69 SW path; class-5 bound len+16 headroom; H2d/mgmt parity gates unchanged.
