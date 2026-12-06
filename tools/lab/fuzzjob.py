"""One `fuzz` job: random and mutated bytes into the radio/serial codecs (tools/opcodec) that the base agent and engine
trust. A decoder may refuse bad input with ValueError or struct.error; anything else (IndexError, a hang, a round trip that
changes the bytes) is a finding. Prints one JSON line with the counts."""
import json
import random
import struct
import sys
import time
from pathlib import Path

spec = json.loads(Path(sys.argv[1]).read_text())
rng = random.Random(spec["seed"])
import opcodec as oc  # noqa: E402

ALLOWED = (ValueError, struct.error)
seen: dict = {}
unexpected = slow = rt_fail = calls = 0
examples = []


def blob(maxlen=300):
    return bytes(rng.randrange(256) for _ in range(rng.randrange(0, maxlen)))


def mutate(b: bytes) -> bytes:
    b = bytearray(b)
    for _ in range(rng.randrange(1, 4)):
        if b and rng.random() < 0.6:
            b[rng.randrange(len(b))] = rng.randrange(256)
        elif rng.random() < 0.5 and b:
            del b[rng.randrange(len(b)):]
        else:
            b += bytes(rng.randrange(256) for _ in range(rng.randrange(1, 20)))
    return bytes(b)


def run(name, fn, *args):
    global unexpected, slow, calls
    calls += 1
    t = time.perf_counter()
    try:
        fn(*args)
    except ALLOWED as e:
        seen[type(e).__name__] = seen.get(type(e).__name__, 0) + 1
    except Exception as e:  # noqa: BLE001
        unexpected += 1
        seen[type(e).__name__] = seen.get(type(e).__name__, 0) + 1
        if len(examples) < 8:
            examples.append(f"{name}: {type(e).__name__}: {e} on {args[-1][:24].hex() if args else ''}")
    if time.perf_counter() - t > 0.5:
        slow += 1


valid = [oc.cobs_encode(blob(60)) for _ in range(50)]
for _ in range(spec["iterations"]):
    k = rng.randrange(5)
    if k == 0:
        run("cobs_decode", oc.cobs_decode, blob() if rng.random() < .5 else mutate(rng.choice(valid)))
    elif k == 1:
        run("decode_payload", oc.decode_payload, rng.randrange(256), blob(80))
    elif k == 2:
        run("decode_fence_blob", oc.decode_fence_blob, rng.randrange(256), blob(400))
    elif k == 3:
        d = blob(120)
        calls += 1
        try:
            if oc.cobs_decode(oc.cobs_encode(d)) != d:
                rt_fail += 1
                examples.append(f"cobs roundtrip changed {d[:16].hex()}")
        except Exception as e:  # noqa: BLE001
            rt_fail += 1
            examples.append(f"cobs roundtrip raised {type(e).__name__}: {e}")
    else:
        d = blob(100)
        calls += 1
        if oc.crc16(d) != oc.crc16(d) or not 0 <= oc.crc16(d) <= 0xFFFF:
            rt_fail += 1
print(json.dumps({"fuzz_ok": True, "calls": calls, "exceptions": seen, "unexpected": unexpected, "slow": slow,
                  "roundtrip_fail": rt_fail, "examples": examples}))
