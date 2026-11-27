#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-rx-parse-host.sh - device-free host test for the g1 id13
# delivered-frame decoder (lane wifi-rx-payload2).
#
# Compiles the PORTABLE logic (src/hi5622_rx_parse_logic.c) with a strict
# C99 host compiler and runs tools/rx_parse_selftest.c.  No kernel, no device,
# no network.  Output is written under the lane's build tree, never /tmp.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
OUT=${OUT:-/home/shibbityshwab/rxpayload2/build/host}
mkdir -p "$OUT"
CC=${CC:-cc}

$CC -std=c99 -Wall -Wextra -Werror -pedantic -O2 \
    -o "$OUT/rx_parse_selftest" \
    "$LANE/src/hi5622_rx_parse_logic.c" \
    "$LANE/tools/rx_parse_selftest.c"
"$OUT/rx_parse_selftest"
