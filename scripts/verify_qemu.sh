#!/usr/bin/env bash
set -euo pipefail

# Headless smoke test for the locally built qemu-system-arm (sony-a6000 machine).
# Does not require Sony firmware or a camera NAND dump: uses a 64-byte dummy ARM
# loop image with -S (paused before execution) to verify machine initialization,
# 4x Cortex-A5 CPUs, QOM devices, mode-dial, and HDMI properties.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
QEMU_BIN="${QEMU_BIN:-${REPO_ROOT}/vendor/a6000-qemu/qemu/build/qemu-system-arm}"

if [[ ! -x "$QEMU_BIN" ]]; then
  echo "Error: qemu-system-arm not found at ${QEMU_BIN}" >&2
  echo "Run: ./scripts/setup_env.sh --install-deps --clone --build-qemu" >&2
  exit 1
fi

echo "== 1. QEMU version =="
"$QEMU_BIN" --version

echo
echo "== 2. Verify sony-a6000 machine registration =="
"$QEMU_BIN" -M help | grep -i "sony-a6000"

echo
echo "== 3. Headless sony-a6000 machine smoke test (Movie mode, HDMI on) =="
TMP_KERNEL="$(mktemp /tmp/a6000_dummy_kernel.XXXXXX)"
trap 'rm -f "$TMP_KERNEL"' EXIT
python3 -c "import sys; open(sys.argv[1], 'wb').write(b'\xfe\xff\xff\xea' * 16)" "$TMP_KERNEL"

OUTPUT="$(
  printf 'info status\ninfo cpus\nqom-get /machine mode-dial\nqom-get /machine hdmi\nqom-list /machine\nquit\n' \
  | timeout 20 "$QEMU_BIN" -M sony-a6000,hdmi=on,mode-dial=10 -kernel "$TMP_KERNEL" -display none -S -monitor stdio 2>&1
)"

# Strip terminal escape sequences from QEMU readline echo
CLEAN_OUT="$(printf '%s\n' "$OUTPUT" | sed -E 's/\x1B\[[0-9;?]*[ -/]*[@-~]//g')"

echo "$CLEAN_OUT" | grep -E "mode dial|VM status|CPU #|hdmi-tx|usbhdc|ar6003|fbview|cec|^\"10\"|^true"

echo "$CLEAN_OUT" | grep -q "model=cortex-a5"
echo "$CLEAN_OUT" | grep -q "hdmi-tx (child<cxd90014-hdmi>)"
echo "$CLEAN_OUT" | grep -q "usbhdc (child<cxd90014-usbhdc>)"
echo "$CLEAN_OUT" | grep -q "ar6003 (child<ar6003-sdio>)"

echo
echo "[PASS] sony-a6000 QEMU headless verification succeeded."
