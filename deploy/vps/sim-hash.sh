#!/bin/sh
# One hash of everything the running simulator was started from. install.sh restarts the sim only when it changes, so
# anything the sim loads or its unit sets must be listed here.
# usage: sim-hash.sh <code dir>
set -eu
cd "$1"
find sim/opsim sim/ranches firmware/common firmware/sim firmware/CMakeLists.txt tools/opcodec pyproject.toml \
    deploy/vps/open-pasture-sim.service -type f -not -name '*.pyc' | LC_ALL=C sort | xargs sha1sum | sha1sum
