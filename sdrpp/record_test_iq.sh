#!/usr/bin/env bash
# Quick IQ capture using rtl_sdr CLI — used for smoke-testing the integrator
# without having to click around in the SDR++ GUI.
#
# Writes raw uint8 interleaved IQ to <repo>/out/test_raw.iq
#
# Usage:
#   ./record_test_iq.sh [center_hz] [duration_s] [rate_hz]
#
# Defaults: 100 MHz (FM band), 5 seconds, 2.4 MS/s
set -euo pipefail
CENTER="${1:-100000000}"
DUR="${2:-5}"
RATE="${3:-2400000}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="$SCRIPT_DIR/../out"
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/test_raw.iq"

SAMPLES=$(( DUR * RATE ))
echo "[+] rtl_sdr: ${CENTER} Hz, ${RATE} S/s, ${DUR}s (${SAMPLES} samples) -> ${OUT}"
rtl_sdr -f "$CENTER" -s "$RATE" -n "$SAMPLES" -g 30 "$OUT"
echo "[+] wrote $(stat -c%s "$OUT") bytes to $OUT"
echo ""
echo "Run the integrator:"
echo "  python3 $SCRIPT_DIR/sdrpp_iq_integrate.py \"$OUT\" \\"
echo "      --raw-u8 --rate $RATE --center $CENTER --out rtl_test"
