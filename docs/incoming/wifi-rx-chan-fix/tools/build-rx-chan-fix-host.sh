#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-rx-chan-fix-host.sh - device-free host KAT for the g1 id13
# delivered-frame decoder (lane wifi-rx-chan-fix).
#
# Compiles the PORTABLE logic (src/hi5622_rx_parse_logic.c) with a strict C99
# host compiler and runs tools/rx_chan_fix_selftest.c.  No kernel, no device,
# no network.  Output is written under the lane's build root, never /tmp.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
OUT=${OUT:-/home/shibbityshwab/rxchanfix/build/host}
mkdir -p "$OUT"
CC=${CC:-cc}

$CC -std=c99 -Wall -Wextra -Werror -pedantic -O2 \
    -o "$OUT/rx_chan_fix_selftest" \
    "$LANE/src/hi5622_rx_parse_logic.c" \
    "$LANE/tools/rx_chan_fix_selftest.c"
"$OUT/rx_chan_fix_selftest"
