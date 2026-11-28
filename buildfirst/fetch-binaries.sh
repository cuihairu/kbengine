#!/usr/bin/env bash
# Fetch and verify kbengine 0.1.2 prebuilt binaries for testing.
# Usage: ./fetch-binaries.sh [--repo cuihairu/kbengine] [--tag 0.1.2]
set -euo pipefail

REPO="${REPO:-cuihairu/kbengine}"
TAG="${TAG:-0.1.2}"
ASSET="kbengine-${TAG}-linux64.tar.gz"
BASE="https://github.com/${REPO}/releases/download/${TAG}"

echo "==> downloading ${ASSET} + SHA256SUMS"
curl -fL -O "${BASE}/${ASSET}"
curl -fL -O "${BASE}/SHA256SUMS"

echo "==> verifying checksum"
grep "${ASSET}" SHA256SUMS | sha256sum -c -

echo "==> extracting"
tar xzf "${ASSET}"

cat <<'EOF'

Done. To run a test server:

    export KBE_ROOT="$(pwd)/kbe/"
    export KBE_RES_PATH="$KBE_ROOT/res/"
    export KBE_HYBRID_PATH="$KBE_ROOT/bin/Hybrid64/"

    cd "$KBE_ROOT" && bash start_server.sh   # or start individual apps from bin/Hybrid64/

EOF
