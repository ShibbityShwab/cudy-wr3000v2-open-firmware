#!/bin/sh
# TrackA-6 (agent a6-014d): build + run the host KAT for the key-0x014D
# probe builder.  Host-only; no device access; writes only to /tmp.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
cc=${CC:-gcc}
out=${1:-/tmp/a6_regwrite_kat}
"$cc" -std=c99 -Wall -Wextra -Werror -O2 \
	"$here/a6_regwrite_frame.c" "$here/a6_regwrite_kat.c" -o "$out"
"$out"
