#!/usr/bin/env bash
set -euo pipefail

# Helper script to check dependencies and set up voxivoid/a6000-qemu + fwtool.py
# locally without touching any real camera hardware.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENDOR_DIR="${VENDOR_DIR:-${REPO_ROOT}/vendor}"
EMU_DIR="${EMU_DIR:-${VENDOR_DIR}/a6000-qemu}"
FWTOOL_DIR="${FWTOOL_DIR:-${VENDOR_DIR}/fwtool.py}"
FW_EXE="${FW_EXE:-${REPO_ROOT}/firmware/Update_ILCE6000V321.exe}"
NAND_DUMP="${NAND_DUMP:-}"

MODE="check"
DO_CLONE=0
DO_BUILD=0
DO_INSTALL_DEPS=0
DO_PROVISION=0

usage() {
  cat <<'EOF'
Usage: scripts/setup_env.sh [options]

Options:
  --check           Check required host tools and input files (default)
  --install-deps    Install Ubuntu/WSL2 build dependencies via apt-get
  --clone           Clone voxivoid/a6000-qemu and ma1co/fwtool.py into vendor/
  --build-qemu      Run a6000-qemu setup-qemu.sh and build qemu-system-arm
  --provision FILE  Provision an emulated NAND from your own read-only dump
  -h, --help        Show this help message

Environment variables:
  VENDOR_DIR   Base directory for external repos (default: ./vendor)
  EMU_DIR      Path to a6000-qemu checkout (default: ./vendor/a6000-qemu)
  FWTOOL_DIR   Path to fwtool.py checkout (default: ./vendor/fwtool.py)
  FW_EXE       Path to Sony Update_ILCE6000V321.exe (default: ./firmware/Update_ILCE6000V321.exe)

Safety note:
  Never pass /dev/nflasha directly to any write command. Use a read-only copy
  saved under ./dumps/.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) MODE="check"; shift ;;
    --install-deps) DO_INSTALL_DEPS=1; shift ;;
    --clone) DO_CLONE=1; shift ;;
    --build-qemu) DO_BUILD=1; shift ;;
    --provision)
      [[ $# -ge 2 ]] || { echo "Error: --provision requires a dump file path" >&2; exit 2; }
      DO_PROVISION=1
      NAND_DUMP="$2"
      shift 2
      ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

check_cmd() {
  local cmd="$1"
  if command -v "$cmd" >/dev/null 2>&1; then
    printf '  [OK]      %s (%s)\n' "$cmd" "$(command -v "$cmd")"
  else
    printf '  [MISSING] %s\n' "$cmd"
  fi
}

check_file() {
  local label="$1"
  local path="$2"
  if [[ -f "$path" ]]; then
    local size
    size=$(wc -c < "$path" | tr -d ' ')
    printf '  [OK]      %s (%s, %s bytes)\n' "$label" "$path" "$size"
  else
    printf '  [MISSING] %s (%s)\n' "$label" "$path"
  fi
}

print_status() {
  echo "== Host toolchain =="
  for c in git python3 ninja pkg-config gcc arm-none-eabi-gcc; do
    check_cmd "$c"
  done

  echo
  echo "== External repositories =="
  if [[ -d "${EMU_DIR}/.git" ]]; then
    printf '  [OK]      a6000-qemu (%s)\n' "$EMU_DIR"
  else
    printf '  [MISSING] a6000-qemu (%s)\n' "$EMU_DIR"
  fi
  if [[ -d "${FWTOOL_DIR}/.git" ]]; then
    printf '  [OK]      fwtool.py (%s)\n' "$FWTOOL_DIR"
  else
    printf '  [MISSING] fwtool.py (%s)\n' "$FWTOOL_DIR"
  fi

  echo
  echo "== Required user-supplied inputs =="
  check_file "Official 3.21 updater" "$FW_EXE"
  if [[ -n "$NAND_DUMP" ]]; then
    check_file "Camera NAND dump" "$NAND_DUMP"
  elif compgen -G "${REPO_ROOT}/dumps/*.bin" >/dev/null 2>&1 || compgen -G "${REPO_ROOT}/dumps/*/*.bin" >/dev/null 2>&1; then
    echo "  [OK]      Found dump file(s) under ${REPO_ROOT}/dumps/"
  else
    echo "  [MISSING] Camera NAND dump (place your own read-only dump under ${REPO_ROOT}/dumps/)"
  fi
}

if [[ "$DO_INSTALL_DEPS" -eq 1 ]]; then
  echo "== Installing Ubuntu/WSL2 build dependencies =="
  sudo apt-get update
  sudo apt-get install -y \
    git ninja-build pkg-config libglib2.0-dev libpixman-1-dev \
    libsdl2-dev libgtk-3-dev libslirp-dev flex bison \
    python3-venv python3-tomli gcc-arm-none-eabi
fi

if [[ "$DO_CLONE" -eq 1 ]]; then
  mkdir -p "$VENDOR_DIR"
  if [[ ! -d "${EMU_DIR}/.git" ]]; then
    echo "== Cloning voxivoid/a6000-qemu =="
    git clone https://github.com/voxivoid/a6000-qemu.git "$EMU_DIR"
  else
    echo "== a6000-qemu already exists at ${EMU_DIR} =="
  fi
  if [[ ! -d "${FWTOOL_DIR}/.git" ]]; then
    echo "== Cloning ma1co/fwtool.py =="
    git clone https://github.com/ma1co/fwtool.py.git "$FWTOOL_DIR"
    python3 -m venv "${FWTOOL_DIR}/.venv"
    "${FWTOOL_DIR}/.venv/bin/pip" install pycryptodomex pyyaml
  else
    echo "== fwtool.py already exists at ${FWTOOL_DIR} =="
  fi
fi

if [[ "$DO_BUILD" -eq 1 ]]; then
  [[ -d "$EMU_DIR" ]] || { echo "Error: a6000-qemu not found at ${EMU_DIR}. Run with --clone first." >&2; exit 1; }
  echo "== Setting up and building QEMU (sony-a6000) =="
  (cd "$EMU_DIR" && ./setup-qemu.sh)
  mkdir -p "${EMU_DIR}/qemu/build"
  (
    cd "${EMU_DIR}/qemu/build"
    ../configure --target-list=arm-softmmu --enable-gtk --enable-sdl --enable-slirp
    ninja qemu-system-arm
  )
fi

if [[ "$DO_PROVISION" -eq 1 ]]; then
  [[ -f "$NAND_DUMP" ]] || { echo "Error: NAND dump not found: ${NAND_DUMP}" >&2; exit 1; }
  [[ -d "$EMU_DIR" ]] || { echo "Error: a6000-qemu not found at ${EMU_DIR}. Run with --clone first." >&2; exit 1; }
  echo "== Provisioning emulated NAND from read-only dump =="
  (cd "$EMU_DIR" && ./provision.sh "$NAND_DUMP")
fi

if [[ "$MODE" == "check" && "$DO_INSTALL_DEPS" -eq 0 && "$DO_CLONE" -eq 0 && "$DO_BUILD" -eq 0 && "$DO_PROVISION" -eq 0 ]]; then
  print_status
fi
