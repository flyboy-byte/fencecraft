#!/usr/bin/env bash
# Build the collar firmware for the real board (Seeed Wio Tracker L1, Zephyr; #51, #101, ROADMAP Phase 2).
#   tools/build_collar.sh            # sets up Zephyr the first time (~2 GB in runs/zephyr, git-ignored), then builds
#   tools/build_collar.sh base       # the base radio on a second L1 instead (firmware/base_l1)
#   FC_LORA_SF=8 tools/build_collar.sh   # another LoRa setting (also FC_LORA_BW_KHZ); collar and base must match
#   FC_PULSE_BOARD=y tools/build_collar.sh   # the collar drives pulse board v1 (bench only; pads INFERRED, overlay)
#   FC_AGENT_UART=y tools/build_collar.sh base   # base radio for a two-chip base: agent link on the Grove UART
#   FC_BOARD=heltec_mesh_node_t096 tools/build_collar.sh base   # the base radio on a Heltec T096 (firmware/boards)
# Output: runs/zephyr/build-collar/zephyr/zephyr.uf2 (double-tap reset on the board, copy it to the USB drive).
# Needs: python3, cmake, ninja, dtc and the GNU Arm compiler (arm-none-eabi-gcc); the Zephyr SDK isn't needed.
set -euo pipefail
cd "$(dirname "$0")/.."
APP=collar; [ "${1:-}" = base ] && APP=base_l1
BOARD=${FC_BOARD:-wio_tracker_l1}
OUT=build-$APP; [ "$BOARD" = wio_tracker_l1 ] || OUT=build-$APP-$BOARD
[ "$BOARD" = wio_tracker_l1 ] || [ "$APP" = base_l1 ] || { echo "collar: only the Wio Tracker L1"; exit 2; }
ZEPHYR_REF=v4.5.0            # the first release with the Wio Tracker L1 board file
top=runs/zephyr
if [ ! -d "$top/zephyr/.git" ]; then
  mkdir -p "$top"
  python3 -m venv "$top/.venv"
  "$top/.venv/bin/pip" -q install west
  (cd "$top" && .venv/bin/west init -m https://github.com/zephyrproject-rtos/zephyr --mr "$ZEPHYR_REF" .)
fi
git -C "$top/zephyr" checkout -q "$ZEPHYR_REF"
(cd "$top" && .venv/bin/west update -n hal_nordic cmsis_6 cmsis loramac-node >/dev/null)
"$top/.venv/bin/pip" -q install -r "$top/zephyr/scripts/requirements-base.txt"
export ZEPHYR_TOOLCHAIN_VARIANT=gnuarmemb GNUARMEMB_TOOLCHAIN_PATH=${GNUARMEMB_TOOLCHAIN_PATH:-/usr}
export ZEPHYR_BASE="$PWD/$top/zephyr" PATH="$PWD/$top/.venv/bin:$PATH"
(cd "$top" && west build -p auto -b "$BOARD" ../../firmware/$APP -d $OUT -- \
    -DCONFIG_FC_LORA_SF=${FC_LORA_SF:-9} -DCONFIG_FC_LORA_BW_KHZ=${FC_LORA_BW_KHZ:-500} \
    $([ "$APP" = collar ] && echo "-DCONFIG_FC_PULSE_BOARD=${FC_PULSE_BOARD:-n}") \
    $([ "$APP" = base_l1 ] && [ "${FC_AGENT_UART:-n}" = y ] && echo "-DEXTRA_DTC_OVERLAY_FILE=$PWD/../../firmware/base_l1/boards/agent_uart.overlay") \
  ) > "$top/$OUT.log" 2>&1 \
  || { tail -30 "$top/$OUT.log"; exit 1; }
if grep -E "firmware/(collar|base_l1|common)/[^ ]*:[0-9]+:[0-9]+: (warning|error)" "$top/$OUT.log"; then
  echo "$APP: warnings in our code"; exit 1
fi
grep -E "^ *(FLASH|RAM):" "$top/$OUT.log" | tail -2
echo "$APP: built $top/$OUT/zephyr/zephyr.uf2"
