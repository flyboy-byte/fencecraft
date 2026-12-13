#!/usr/bin/env bash
# Build the standalone base's host-chip firmware (firmware/base_host, Zephyr).
#   tools/build_base_host.sh            # native_sim: runs on this computer (tests/test_embedded_base.py runs it)
#   tools/build_base_host.sh rak5010    # an nRF52840 + Quectel BG95 cellular board: a build check (RAM, flash)
# Needs the Zephyr workspace that tools/build_collar.sh sets up (runs/zephyr); native_sim needs the host's gcc.
set -euo pipefail
cd "$(dirname "$0")/.."
top=runs/zephyr
[ -d "$top/zephyr/.git" ] || { echo "base_host: Zephyr not set up (run tools/build_collar.sh once)"; exit 1; }
export ZEPHYR_BASE="$PWD/$top/zephyr" PATH="$PWD/$top/.venv/bin:$PATH"
target=${1:-native_sim}
case "$target" in
  native_sim) board=native_sim/native/64; out=build-base_host-ns; export ZEPHYR_TOOLCHAIN_VARIANT=host ;;
  rak5010) board=rak5010/nrf52840; out=build-base_host-rak5010
    # The compiler tools/build_collar.sh uses: a Zephyr SDK it fetched, else the GNU Arm compiler.
    sdk=$(ls -d "$PWD/$top"/sdk/zephyr-sdk-* 2>/dev/null | tail -1 || true)
    if [ -z "${GNUARMEMB_TOOLCHAIN_PATH:-}" ] && [ -n "$sdk" ]; then
      export ZEPHYR_TOOLCHAIN_VARIANT=zephyr ZEPHYR_SDK_INSTALL_DIR="$sdk"
    else
      export ZEPHYR_TOOLCHAIN_VARIANT=gnuarmemb GNUARMEMB_TOOLCHAIN_PATH=${GNUARMEMB_TOOLCHAIN_PATH:-/usr}
    fi ;;
  *) sed -n 2,5p "$0"; exit 2 ;;
esac
# CMake keeps the compiler a build folder was made with: start that folder over when the compiler changed.
case "$ZEPHYR_TOOLCHAIN_VARIANT" in
  zephyr) cc="$ZEPHYR_SDK_INSTALL_DIR/gnu/arm-zephyr-eabi/bin/arm-zephyr-eabi-gcc" ;;
  gnuarmemb) cc="$GNUARMEMB_TOOLCHAIN_PATH/bin/arm-none-eabi-gcc" ;;
  *) cc=$(command -v gcc) ;;
esac
pristine=auto
was=$(sed -n 's/^CMAKE_C_COMPILER:[A-Z]*=//p' "$top/$out/CMakeCache.txt" 2>/dev/null)
[ -z "$was" ] || [ "$(readlink -f "$was")" = "$(readlink -f "$cc")" ] || pristine=always
(cd "$top" && west build -p $pristine -b "$board" ../../firmware/base_host -d "$out") > "$top/$out.log" 2>&1 \
  || { grep -E "error|overflowed" "$top/$out.log" | head -20; exit 1; }
if grep -E "firmware/(base_host|base_agent|common)/[^ ]*:[0-9]+:[0-9]+: (warning|error)" "$top/$out.log"; then
  echo "base_host: warnings in our code"; exit 1
fi
grep -E "^ *(FLASH|RAM):" "$top/$out.log" | tail -2 || true
echo "base_host ($target): built $top/$out"
