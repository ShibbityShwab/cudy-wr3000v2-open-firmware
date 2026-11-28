# EVIDENCE - soc-port lane (claim -> artifact)

<!-- SPDX-License-Identifier: GPL-2.0-only -->

All artifacts below are host-generated and contain no vendor bytes. The scratch build trees live
under `/home/shibbityshwab/socport/` (not the repository); every file listed here is a copy of a
log or of a tree artifact produced in that scratch tree.

## 1. Patch identity

| artifact | sha256 |
| --- | --- |
| `patches/0001-dt-bindings-net-luofu-gmac-backend-phandles.patch` | `ff1bd4d187cf10738a7adb0f26a37fc9a4769a9df2dbfd5a82e71310295ced3c` |
| `patches/0002-net-luofu-gmac-backend-phandles.patch` | `e9b52caa18f67b263a8ea172064eecdd9b203aaab31f324108cc8736026e761f` |
| `patches/0003-arm-dts-luofu-gmac-backend-phandles.patch` | `00099cc444376f2579bf1dccef5687b23ad01fc8503cc8353296072c89d3a28f` |

## 2. Build gates (host-only)

| claim | artifact | key line / value |
| --- | --- | --- |
| the three changed driver files compile with `W=1` from the L0 series | `evidence/kernel-w1-objects.log` | `CC luofu-pie.o` / `luofu-switch.o` / `luofu-gmac.o`, `RC=0`; only pre-existing L0 kernel-doc `struct member ... not described` warnings in `luofu-switch.c` |
| full kernel `W=1`, verbatim `CONFIG_WERROR=y` config | `evidence/kernel-zimage.log` | `RC=2`; every error is a pristine-core `-Werror` format-family failure in `security/keys/proc.c`, `arch/arm/kernel/bios32.c`, `net/8021q/vlan.c`, `kernel/bpf/helpers.c` (the class documented in `docs/incoming/upstream-v4/VERIFY-COMPILE.md` run A); no `luofu-*` error |
| full kernel with the three documented pristine-core demotions | `evidence/kernel-zimage-runC.log` | kernel builds through to object/link stages; the remaining errors are other pristine core `-Werror` classes (`kernel/module/main.c`, `lib/lzma/LzmaEnc.c`, `fs/jffs2/file.c`) that the lab target config hits under `W=1`, again no `luofu-*` error (see REPORT section 4 note) |
| target image build (kernel + all packages + image recipe) | `evidence/image-world3.log` | `make -j16 world` `RC=0`; `openwrt-hisilicon-luofu-cudy_wr3000-v2-squashfs-sysupgrade.bin` 6,267,199 B sha256 `5f3876747d3f1bb7b1e740736ff56ddefe3d93e22aab00279b60d59fb026dec3`, container `6266880 B` sha256 `8cf921588107ade2a589a87a339950f5fda2ef88bccdaee9f0a90e7ba66b676f`; the `target/install`-only run (`evidence/image-target-install.log`) produced the identical image hash before world ran, i.e. deterministic |
| built kernel contains the new backend symbols | `System.map` of the scratch tree (`/home/shibbityshwab/socport/image-tree/build_dir/.../linux-6.18.60/System.map`) | `T luofu_pie_backend_get/armed/xmit`, `T luofu_switch_backend_get/ready/port_register`, plus `__ksymtab_*` entries; zImage 3,346,920 B sha256 `0d55736feaf19f19d941235ca2839a250d6eb59968e1790c16b12e5ae75cdc1b` |
| the three patches apply cleanly | `evidence/apply-check.log` | `0003` dry-run against the opensource repository `RC=0`; `0001` and `0002` dry-run against a pre-lane kernel tree `RC=0` (all five driver files + the binding check out) |
| board DTS with the new phandles compiles | `evidence/luofu-r116.dtb`, `evidence/dts-cpp.err`, `evidence/dts-dtc.err` | `CPP_RC=0`, `DTC_RC=0`, stderr empty; DTB 13,071 B sha256 `fe728565f61b46e94b767e83d22dedcb30ffeacb037230c859372efbd76f8d2c`; the decompiled DTB carries `hisilicon,pie = <&pie>` / `hisilicon,switch = <&lsw>` on all five `ethernet@` nodes |
| host-package rebuild inside the copied tree | `evidence/image-world.log`, `evidence/image-world-vs.log` (failed first attempts) | the reflink-copied build tree kept host pkg-config `.pc` files with the source clone's absolute prefix, so two copies of the compat `endian.h` shadowed the system header and `package/system/apk` (host) failed. The `.pc` prefixes were fixed in the scratch copy only; see `evidence/image-world3.log` for the subsequent `RC=0` world run. This is a clone-copy artifact, not a lane change. |

## 3. What is NOT claimed

- No hardware access of any kind (no SSH/UART/TFTP/flash/bench network); no boot.
- No register write, clock/reset sequence or arm-gate behaviour was changed.
- No upstream posting, no git commit, no push.
