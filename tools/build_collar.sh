#!/usr/bin/env bash
# Build the collar firmware for the real board (Seeed Wio Tracker L1, Zephyr; #51, #101, ROADMAP Phase 2).
#   tools/build_collar.sh            # sets up Zephyr the first time (~2 GB in runs/zephyr, git-ignored), then builds
#   tools/build_collar.sh base       # the base radio on a second L1 instead (firmware/base_l1)
#   FC_LORA_SF=8 tools/build_collar.sh   # another LoRa setting (also FC_LORA_BW_KHZ); collar and base must match
#   FC_PULSE_BOARD=y tools/build_collar.sh   # the collar drives pulse board v1 (bench only; pads INFERRED, overlay)
#   FC_AGENT_UART=y tools/build_collar.sh base   # base radio for a two-chip base: agent link on the Grove UART
#   FC_BOARD=heltec_mesh_node_t096 tools/build_collar.sh [base]   # on a Heltec T096 (firmware/boards); the collar
#                                    # there is for bench and range tests only (no buzzer, no pulse board)
# Output: runs/zephyr/build-collar/zephyr/zephyr.uf2 (double-tap reset on the board, copy it to the USB drive), and a
# labelled copy runs/images/fencecraft-<role>-<board>[-variant]-<commit>.uf2 with a .json beside it: commit, uncommitted
# changes, board, role, base link (USB or UART), radio settings and pulse support read back from the build, flash and RAM
# use, compiler, SHA-256. Each variant (pulse board, UART link, other LoRa settings) builds in its own folder, so one
# can't inherit another's settings.
# Needs: python3, cmake, ninja, dtc, curl. The compiler is the Zephyr SDK's GCC 14 (ARM only, ~100 MB, fetched once into
# runs/zephyr/sdk). Distro arm-none-eabi-gcc 13 can't build Zephyr v4.5 (no __rbit in arm_acle.h; its newlib has no
# retargetable locking). To use your own GCC >= 14 with a locking newlib instead: GNUARMEMB_TOOLCHAIN_PATH=/path.
set -euo pipefail
cd "$(dirname "$0")/.."
APP=collar; [ "${1:-}" = base ] && APP=base_l1
BOARD=${FC_BOARD:-wio_tracker_l1}
PULSE=${FC_PULSE_BOARD:-n}; UART=${FC_AGENT_UART:-n}; SF=${FC_LORA_SF:-9}; BW=${FC_LORA_BW_KHZ:-500}
[ "$APP" = collar ] || PULSE=n
[ "$APP" = base_l1 ] || UART=n
VARIANT=""
[ "$PULSE" = y ] && VARIANT="$VARIANT-pulse"
[ "$UART" = y ] && VARIANT="$VARIANT-uart"
[ "$SF/$BW" = 9/500 ] || VARIANT="$VARIANT-sf${SF}bw$BW"
OUT=build-$APP; [ "$BOARD" = wio_tracker_l1 ] || OUT=build-$APP-$BOARD
OUT=$OUT$VARIANT
case "$BOARD" in wio_tracker_l1|heltec_mesh_node_t096) ;; *) echo "$APP: no board file for $BOARD"; exit 2 ;; esac
[ "${FC_PULSE_BOARD:-n}" = n ] || [ "$BOARD" = wio_tracker_l1 ] || { echo "collar: the pulse board pads exist only on the Wio"; exit 2; }
AGENT_OVERLAY=agent_uart.overlay; [ "$BOARD" = wio_tracker_l1 ] || AGENT_OVERLAY=agent_uart_$BOARD.overlay
ZEPHYR_REF=v4.5.0            # the first release with the Wio Tracker L1 board file
top=runs/zephyr
if [ ! -d "$top/zephyr/.git" ]; then
  mkdir -p "$top"
  python3 -m venv "$top/.venv"
  "$top/.venv/bin/pip" -q install west
  (cd "$top" && .venv/bin/west init -m https://github.com/zephyrproject-rtos/zephyr --mr "$ZEPHYR_REF" .)
fi
git -C "$top/zephyr" checkout -q "$ZEPHYR_REF"
(cd "$top" && .venv/bin/west update -n hal_nordic cmsis_6 cmsis loramac-node picolibc >/dev/null)
"$top/.venv/bin/pip" -q install -r "$top/zephyr/scripts/requirements-base.txt"
if [ -n "${GNUARMEMB_TOOLCHAIN_PATH:-}" ]; then
  export ZEPHYR_TOOLCHAIN_VARIANT=gnuarmemb
else
  SDK_VER=1.0.0
  sdk="$PWD/$top/sdk/zephyr-sdk-$SDK_VER"
  if [ ! -x "$sdk/gnu/arm-zephyr-eabi/bin/arm-zephyr-eabi-gcc" ]; then
    url=https://github.com/zephyrproject-rtos/sdk-ng/releases/download/v$SDK_VER
    mkdir -p "$top/sdk/dl"
    # Checked against the release's own sha256.sum before anything is unpacked
    (cd "$top/sdk/dl" && curl -sSfLO "$url/sha256.sum" \
      && curl -sSfLO "$url/zephyr-sdk-${SDK_VER}_linux-x86_64_minimal.tar.xz" \
      && curl -sSfLO "$url/toolchain_gnu_linux-x86_64_arm-zephyr-eabi.tar.xz" \
      && grep -E " (zephyr-sdk-${SDK_VER}_linux-x86_64_minimal|toolchain_gnu_linux-x86_64_arm-zephyr-eabi)\.tar\.xz$" sha256.sum \
         | sha256sum -c --quiet -) || { echo "collar: Zephyr SDK download failed its checksum"; exit 1; }
    tar xJf "$top/sdk/dl/zephyr-sdk-${SDK_VER}_linux-x86_64_minimal.tar.xz" -C "$top/sdk"
    mkdir -p "$sdk/gnu"
    tar xJf "$top/sdk/dl/toolchain_gnu_linux-x86_64_arm-zephyr-eabi.tar.xz" -C "$sdk/gnu"
    rm -rf "$top/sdk/dl"
  fi
  export ZEPHYR_TOOLCHAIN_VARIANT=zephyr ZEPHYR_SDK_INSTALL_DIR="$sdk"
fi
export ZEPHYR_BASE="$PWD/$top/zephyr" PATH="$PWD/$top/.venv/bin:$PATH"
# CMake keeps the compiler a build folder was made with: start that folder over when the compiler changed.
if [ "$ZEPHYR_TOOLCHAIN_VARIANT" = zephyr ]; then cc="$sdk/gnu/arm-zephyr-eabi/bin/arm-zephyr-eabi-gcc"
else cc="$GNUARMEMB_TOOLCHAIN_PATH/bin/arm-none-eabi-gcc"; fi
pristine=auto
was=$(sed -n 's/^CMAKE_C_COMPILER:[A-Z]*=//p' "$top/$OUT/CMakeCache.txt" 2>/dev/null || true)  # none yet in a new build folder
[ -z "$was" ] || [ "$(readlink -f "$was")" = "$(readlink -f "$cc")" ] || pristine=always
# Absolute: from a linked runs/zephyr, ../../firmware is another checkout's source, under this one's label (2026-12-25).
src="$PWD/firmware/$APP"
was=$(sed -n 's/^APPLICATION_SOURCE_DIR:[A-Z]*=//p' "$top/$OUT/CMakeCache.txt" 2>/dev/null || true)
[ -z "$was" ] || [ "$was" = "$src" ] || pristine=always
(cd "$top" && west build -p $pristine -b "$BOARD" "$src" -d $OUT -- \
    -DCONFIG_FC_LORA_SF=$SF -DCONFIG_FC_LORA_BW_KHZ=$BW \
    $([ "$APP" = collar ] && echo "-DCONFIG_FC_PULSE_BOARD=$PULSE") \
    $([ "$UART" = y ] && echo "-DEXTRA_DTC_OVERLAY_FILE=${src%/*}/base_l1/boards/$AGENT_OVERLAY") \
  ) > "$top/$OUT.log" 2>&1 \
  || { tail -30 "$top/$OUT.log"; exit 1; }
if grep -E "firmware/(collar|base_l1|common)/[^ ]*:[0-9]+:[0-9]+: (warning|error)" "$top/$OUT.log"; then
  echo "$APP: warnings in our code"; exit 1
fi
grep -E "^ *(FLASH|RAM):" "$top/$OUT.log" | tail -2
python3 tools/image_label.py "$top/$OUT" --role "$APP" --board "$BOARD" --variant="$VARIANT" --pulse "$PULSE" --uart "$UART" \
  --sf "$SF" --bw "$BW" --compiler "$cc" --log "$top/$OUT.log" || exit 1
echo "$APP: built $top/$OUT/zephyr/zephyr.uf2"
