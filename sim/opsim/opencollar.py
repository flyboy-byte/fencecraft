"""OpenCollar's collar core as a bank of collars in our world (F14; Codex #58 gates 1-3).

The core is OpenCollar's portable C application (open-pasture/opencollar, Apache-2.0), built unchanged from a
pinned checkout that is never committed here: `OPENCOLLAR_SRC`, else `runs/opencollar-de11033`. `build()` refuses
a checkout at another commit or with local changes. Our shim, `sim/opencollar/oc_bank.c`, gives each collar its
own `struct app` and its own flash image (their host store is one global array), and hands results back as
scalars.

What it is and isn't (Codex #58): the core only, fed fixes and commands directly. Not their board image, modem,
buzzer or radio, and not our radio: our base and engine can't talk to it. Its cues are timed beeps (kind,
frequency, volume, duration); it has no pulse. Their state and version values are kept raw (a version is 32-bit),
never cast to ours.

    python -m opsim.opencollar --clone   # fetch the pinned checkout (network), then build
    python -m opsim.opencollar           # build from the checkout
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIN = "de11033d962b38f76f40183a180e974d023c3ee6"
UPSTREAM = "https://github.com/open-pasture/opencollar.git"
SHIM = ROOT / "sim" / "opencollar" / "oc_bank.c"
CORE = "protocol shape geofence cue command config slots acks provision app".split()

# Their enums, by value (firmware/src/geofence.h, cue.h, slots.h, protocol.h at the pin)
STATES = ("unknown", "inside", "warning", "outside")
CUE_KINDS = ("none", "warn", "outside")
MODES = ("audio", "track")
ACK = ("received", "applied", "rejected")
REJECT = ("none", "bad_sig", "wrong_herd", "wrong_collar", "bad_json", "too_large", "stale", "out_of_range",
          "too_few_vertices", "too_many_vertices", "too_many_holes", "self_intersecting", "rings_cross",
          "hole_outside", "holes_overlap", "zero_area", "hole_too_small", "hole_too_close", "bad_margins",
          "slots_full", "bad_config")

CAPABILITIES = frozenset({"gnss_fix", "timed_audio", "signed_commands", "flash", "power_cut"})


def source() -> Path:
    return Path(os.environ.get("OPENCOLLAR_SRC") or ROOT / "runs" / "opencollar-de11033")


def clone(dest: Path | None = None) -> Path:
    """Fetch the pinned checkout (outside git: runs/ is ignored)."""
    dest = dest or source()
    if not (dest / ".git").exists():
        subprocess.run(["git", "clone", "-q", UPSTREAM, str(dest)], check=True)
    subprocess.run(["git", "-C", str(dest), "checkout", "-q", PIN], check=True)
    return dest


def _check_pin(src: Path):
    head = subprocess.run(["git", "-C", str(src), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head != PIN:
        raise RuntimeError(f"{src} is at {head or 'no commit'}, not the pinned {PIN[:7]}")
    dirty = subprocess.run(["git", "-C", str(src), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise RuntimeError(f"{src} has local changes: the core must be unchanged\n{dirty}")


def build(src: Path | None = None, out: Path | None = None) -> Path:
    """Compile their core with our shim into one shared library. Rebuilt only when the shim is newer."""
    src = src or source()
    if not (src / "firmware" / "src" / "app.c").exists():
        raise FileNotFoundError(f"no OpenCollar checkout at {src}: python -m opsim.opencollar --clone")
    _check_pin(src)
    out = out or ROOT / "sim" / "opencollar" / "build" / "liboc_bank.so"
    if out.exists() and out.stat().st_mtime >= SHIM.stat().st_mtime:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    f = src / "firmware"
    sources = [f / "src" / f"{n}.c" for n in CORE]
    sources += [f / "third_party" / "monocypher" / n for n in ("monocypher.c", "monocypher-ed25519.c")]
    sources.append(f / "tests" / "host" / "store_ram.c")
    subprocess.run(["cc", "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-shared", "-fPIC", "-O1", "-ffp-contract=off",
                    "-Wall", "-I", str(f / "src"), "-I", str(f / "tests" / "host"),
                    "-I", str(f / "third_party" / "monocypher"), str(SHIM), *map(str, sources), "-lm",
                    "-o", str(out)], check=True)
    return out


class _FixOut(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int32) for n in (
        "fenced", "state", "degraded", "applied", "cue_active", "cue_kind", "freq_hz", "volume", "duration_ms",
        "mode", "armed", "enforcement_off", "pulse_cutoff", "escape_cycles", "outside_cues", "nearest_ring")] + [
        ("version", ctypes.c_uint32), ("applied_version", ctypes.c_uint32), ("margin_m", ctypes.c_double)]


@dataclass(frozen=True)
class Fix:
    """One sensor sample, units named (Codex #58 F5): degrees, accuracy in metres (not HDOP), GNSS UTC seconds,
    device uptime in milliseconds (reset by a reboot; never workstation time)."""
    lat_deg: float
    lon_deg: float
    accuracy_m: float
    valid: bool
    utc_s: int | None
    uptime_ms: int


@dataclass(frozen=True)
class Cue:
    """A timed actuator event, as the collar would play it: never a pulse on this core."""
    kind: str
    freq_hz: int
    volume: int
    duration_ms: int


_lib = None


def lib(path: Path | None = None):
    global _lib
    if _lib is None:
        L = ctypes.CDLL(str(path or build()))
        i64, i32p, u32p = ctypes.c_int64, ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_uint32)
        L.oc_bank_create.argtypes, L.oc_bank_create.restype = [ctypes.c_int], ctypes.c_int
        L.oc_reboot.argtypes, L.oc_reboot.restype = [ctypes.c_int, i64], ctypes.c_int
        L.oc_line.argtypes = [ctypes.c_int, ctypes.c_char_p, i64, ctypes.c_char_p, ctypes.c_int]
        L.oc_boundary.argtypes = [ctypes.c_int, ctypes.c_char_p, i64, i32p, u32p, i32p]
        L.oc_fix.argtypes = [ctypes.c_int, ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_int,
                             ctypes.c_int, i64, i64, ctypes.POINTER(_FixOut)]
        L.oc_cut_after.argtypes = [ctypes.c_int, ctypes.c_long]
        L.oc_is_off.argtypes = [ctypes.c_int]
        L.oc_store_export.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
        L.oc_store_import.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
        L.oc_sign.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p]
        _lib = L
    return _lib


_open_bank = None  # the one bank this process has open: the shim's device table is process-wide


class OpenCollarBank:
    """n OpenCollar collars, each with its own core and flash. One bank per process, enforced: the shim's devices are
    process-wide, and a second bank used to free the first one's table under it (Codex audit #68 P1). Run a second
    bank in another process (a worker) until the shim keeps state per bank."""
    capabilities = CAPABILITIES

    def __init__(self, n: int):
        global _open_bank
        if _open_bank is not None:
            raise RuntimeError("an OpenCollar bank is already open in this process: close it first, or use another "
                               "process")
        self.n, self.L, self.closed = n, lib(), False
        if self.L.oc_bank_create(n) != 0:
            raise MemoryError("no room for the collars")
        _open_bank = self
        self.uptime_ms = [0] * n
        self.last: list[dict | None] = [None] * n

    def _i(self, i: int) -> int:
        if self.closed:
            raise RuntimeError("this OpenCollar bank is closed")
        if not 0 <= i < self.n:
            raise IndexError(f"no collar {i}")
        return i

    def boot(self, i: int, uptime_ms: int = 0):
        """Power on: uptime starts again (world UTC doesn't go back)."""
        self.uptime_ms[self._i(i)] = uptime_ms
        self.L.oc_reboot(i, uptime_ms)

    def line(self, i: int, text: str) -> str | None:
        """A console line; None when the collar's power is off."""
        buf = ctypes.create_string_buffer(512)
        if self.L.oc_line(self._i(i), text.encode(), self.uptime_ms[i], buf, len(buf)) < 0:
            return None
        return buf.value.decode()

    def provision(self, i: int, collar_id: str, herd_id: str, public_key: str) -> str | None:
        payload = {"v": 1, "c": collar_id, "h": herd_id, "k": "0123456789abcdef0123456789abcdef",
                   "e": "https://collar.invalid/v1", "s": public_key}  # endpoint never contacted
        return self.line(i, "provision " + json.dumps(payload, separators=(",", ":")))

    def boundary(self, i: int, wire: str) -> dict | None:
        """A downloaded boundary command: {"code": reject code name, "ack": status, "version": raw u32}."""
        st, ver, code = ctypes.c_int32(), ctypes.c_uint32(), ctypes.c_int32()
        r = self.L.oc_boundary(self._i(i), wire.encode(), self.uptime_ms[i], ctypes.byref(st), ctypes.byref(ver),
                               ctypes.byref(code))
        if r < 0:
            return None
        return {"code": REJECT[r], "ack": ACK[st.value] if st.value >= 0 else None, "version": ver.value,
                "ack_code": REJECT[code.value] if code.value >= 0 else None}

    def fix(self, i: int, f: Fix) -> dict | None:
        """One fix through the core. Returns its raw result (None: power off). Advances that collar's uptime."""
        self.uptime_ms[self._i(i)] = f.uptime_ms
        o = _FixOut()
        if self.L.oc_fix(i, f.lat_deg, f.lon_deg, f.accuracy_m, int(f.valid), int(f.utc_s is not None),
                         int(f.utc_s or 0), f.uptime_ms, ctypes.byref(o)) < 0:
            return None
        r = {name: getattr(o, name) for name, _ in o._fields_}
        r["state_name"], r["mode_name"] = STATES[o.state], MODES[o.mode]
        r["cue"] = Cue(CUE_KINDS[o.cue_kind], o.freq_hz, o.volume, o.duration_ms) if o.cue_active else None
        self.last[i] = r
        return r

    def cut_power(self, i: int, after_bytes: int):
        """The collar's next call loses power after this many flash bytes are written."""
        self.L.oc_cut_after(self._i(i), after_bytes)

    def is_off(self, i: int) -> bool:
        return bool(self.L.oc_is_off(self._i(i)))

    def store_export(self, i: int) -> bytes:
        buf = ctypes.create_string_buffer(self.L.oc_store_size())
        n = self.L.oc_store_export(self._i(i), buf, len(buf))
        return buf.raw[:n]

    def store_import(self, i: int, data: bytes):
        if self.L.oc_store_import(self._i(i), data, len(data)) != 0:
            raise ValueError("not a flash image from this build")

    def close(self):
        global _open_bank
        if self.closed:
            return
        self.closed = True
        if _open_bank is self:
            _open_bank = None
        self.L.oc_bank_destroy()


def sign(seed_hex: str, command: dict) -> str:
    """A signed command wire for tests, made with their canonical form and Monocypher (oc_bank.c)."""
    wire = json.dumps({k: v for k, v in command.items() if k != "sig"}, separators=(",", ":"))
    sig = ctypes.create_string_buffer(64)
    code = lib().oc_sign(bytes.fromhex(seed_hex), wire.encode(), sig)
    if code != 0:
        raise ValueError(f"can't sign: {REJECT[code] if 0 < code < len(REJECT) else code}")
    return wire[:-1] + ',"sig":"' + base64.b64encode(sig.raw).decode() + '"}'


def vectors() -> dict:
    """Their published command vectors (synthetic fixture key and seed)."""
    return json.loads((source() / "protocol" / "vectors" / "commands.json").read_text())


if __name__ == "__main__":
    if "--clone" in sys.argv:
        clone()
    print(build())
