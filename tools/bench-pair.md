# Pair the first two radios

If a board fails to start or pair, use the [first power-up fault finder](bench-faults.md).

On Linux install the project and `python -m pip install pyserial`. Build from a clean checkout (no uncommitted changes):

```sh
tools/build_collar.sh                                          # Wio collar, no pulse board
FC_BOARD=heltec_mesh_node_t096 tools/build_collar.sh base      # T096 base radio on USB
```

Each build puts a labelled copy in `runs/images/` (`fencecraft-collar-wio_tracker_l1-<commit>.uf2`,
`fencecraft-base-heltec_mesh_node_t096-<commit>.uf2`) with a `.json` beside it: radio settings and base link read
back from the build, flash and RAM use, SHA-256. A name ending `-dirty` was built with uncommitted changes: rebuild
before it goes on a board. Write the SHA-256's first 8 characters on tape on each board. Flash each UF2 manually
to the matching boot drive.
Use one trusted device at a time. The reported target identifies firmware, not the physical board.

Use a private terminal without serial logging. The USB console may echo keys. Keep the same random
16-byte ranch key in a password manager for both operations. The tool prompts for hex, sends only
the derived key to the collar and never saves either key. Use a new key for a new bench network.

```sh
mkdir -p runs/bench
python tools/bench_pair.py /dev/ttyACM0
# With the T096 connected
python tools/bench_pair.py /dev/ttyACM0 --role base --record runs/bench/base1.jsonl
# Switch to the Wio. Finish GPS current and restart tests first.
python tools/bench_pair.py /dev/ttyACM0 --role collar --collar 1001 --gps-done --record runs/bench/1001.jsonl
```

Defaults are net 4f50 and base 1. Record the build revision alongside the logs. A nonzero failed mask
needs inspection against BoardHal::Part. The tool blocks radio and flash faults on both boards, plus
GNSS and GNSS power faults on the collar. Provisioning ends access to the manual GPS bench commands.

An attempt alone means the result is unknown. Check the collar's `status` or the base's binary agent
connection after reboot before retrying. A readback verifies storage only. Confirm a report from the
expected collar in the engine and check the time of last contact before marking the pair operational.
A paired base speaks binary. Stop using this tool on it. Never reset counters to reuse an identity.
