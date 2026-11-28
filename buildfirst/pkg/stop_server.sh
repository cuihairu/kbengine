#!/bin/sh
# Stop the kbengine server cluster.
ROOT="$(cd "$(dirname "$0")" && pwd)"
export KBE_ROOT="${KBE_ROOT:-$ROOT/kbe/}"
export KBE_RES_PATH="${KBE_RES_PATH:-$KBE_ROOT/res/}"
export KBE_HYBRID_PATH="${KBE_HYBRID_PATH:-$KBE_ROOT/bin/Hybrid64/}"
cd "$KBE_HYBRID_PATH"
exec sh ./kill.sh
