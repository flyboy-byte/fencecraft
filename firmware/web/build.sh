#!/bin/sh
# Build the collar firmware core for the web: firmware/common + wasm_collar.cpp -> app/web/walk/collar.wasm.
# Needs only clang and wasm-ld (no emscripten, no wasi sysroot): the core uses no heap and four std headers, shimmed here.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
out=${1:-$root/app/web/walk/collar.wasm}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
flags="--target=wasm32 -std=c++17 -O2 -ffreestanding -nostdlib -nostdinc++ -fno-exceptions -fno-rtti
       -fno-threadsafe-statics -fvisibility=hidden -Wall -Wno-unused-parameter -I$here/shim -I$root/firmware/common/include"
for f in "$root"/firmware/common/src/*.cpp "$here/wasm_collar.cpp" "$here/freestanding.cpp"; do
  clang++ $flags -c "$f" -o "$tmp/$(basename "$f" .cpp).o"
done
mkdir -p "$(dirname "$out")"
wasm-ld --no-entry --export-dynamic --export=__wasm_call_ctors --allow-undefined-file="$here/imports.txt" \
  --strip-all -z stack-size=65536 -o "$out" "$tmp"/*.o
echo "$out: $(wc -c < "$out") bytes"
