"""ctypes binding to firmware/sim (libopsim.so): the real firmware core with a simulated HAL.

Struct layouts mirror firmware/sim/opsim.h. Change both together.
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path

import numpy as np

INPUT_DT = np.dtype([
    ("lat_e7", "<i4"), ("lon_e7", "<i4"), ("hdop", "<f4"), ("sats", "u1"), ("valid", "u1"), ("moving", "u1"),
    ("reboot", "u1"), ("speed_mps", "<f4"), ("course_deg", "<f4"), ("x_m", "<f4"), ("y_m", "<f4"),
    ("solar_ma", "<f4"), ("temp_c", "<f4"), ("leak_ma", "<f4"),
], align=True)

OUTPUT_DT = np.dtype([
    ("state", "u1"), ("zone", "u1"), ("gnss_on", "u1"), ("safe", "u1"), ("buzzer_hz", "<u2"),
    ("fence_version", "<u2"), ("event_id", "<u2"), ("evq", "u1"), ("heading_out", "u1"), ("stationary", "u1"),
    ("pending", "u1"), ("stim_fault", "u1"), ("pad", "u1"),
    ("pulses", "<u4"), ("audio_cues", "<u4"), ("uplinks", "<u4"), ("stim_faults", "<u4"), ("misfires", "<u4"),
    ("topups", "<u4"), ("events_dropped", "<u4"),
    ("margin_m", "<f4"), ("out_x", "<f4"), ("out_y", "<f4"), ("soc", "<f4"), ("mah_used", "<f4"),
    ("mah_solar", "<f4"), ("vcap", "<f4"), ("withheld", "<u4", (8,)),
], align=True)


class Pulse(ctypes.Structure):
    _fields_ = [
        ("collar", ctypes.c_uint32), ("pad0", ctypes.c_uint32), ("t_ms", ctypes.c_uint64),
        ("v_before", ctypes.c_float), ("energy_j", ctypes.c_float), ("audio_ms", ctypes.c_uint32),
        ("commanded", ctypes.c_uint8), ("state", ctypes.c_uint8), ("zone", ctypes.c_uint8),
        ("pulses_in_event", ctypes.c_uint8), ("event_id", ctypes.c_uint16), ("pad1", ctypes.c_uint16),
        ("heading_out", ctypes.c_uint8), ("stationary", ctypes.c_uint8), ("homing", ctypes.c_uint8),
        ("audio_scale_s", ctypes.c_uint8),
    ]


class Stats(ctypes.Structure):
    _fields_ = [
        ("now_ms", ctypes.c_uint64),
        ("up_tx", ctypes.c_uint32), ("up_rx_ok", ctypes.c_uint32), ("up_lost_range", ctypes.c_uint32),
        ("up_lost_collision", ctypes.c_uint32), ("up_lost_base_busy", ctypes.c_uint32),
        ("down_tx", ctypes.c_uint32), ("down_rx_ok", ctypes.c_uint32), ("down_lost_range", ctypes.c_uint32),
        ("down_lost_closed", ctypes.c_uint32), ("base_rx_bad_auth", ctypes.c_uint32),
        ("base_rx_replay", ctypes.c_uint32), ("airtime_ms_up", ctypes.c_double), ("airtime_ms_down", ctypes.c_double),
        ("down_lost_collision", ctypes.c_uint32), ("down_lost_busy", ctypes.c_uint32),
    ]

    def as_dict(self) -> dict:
        return {name: getattr(self, name) for name, _ in self._fields_}


class Battery(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in ("soc", "mah_used", "mah_solar", "stim_j", "soc_origin")]


assert INPUT_DT.itemsize == 44 and OUTPUT_DT.itemsize == 104, (INPUT_DT.itemsize, OUTPUT_DT.itemsize)
assert ctypes.sizeof(Pulse) == 40 and ctypes.sizeof(Stats) == 80


def find_lib() -> str:
    env = os.environ.get("OPSIM_LIB")
    if env:
        return env
    root = Path(__file__).resolve().parents[2]
    for p in [root / "firmware/build/sim/libopsim.so", Path("/usr/local/lib/libopsim.so")]:
        if p.exists():
            return str(p)
    raise FileNotFoundError("libopsim.so not found: build firmware (cmake -S firmware -B firmware/build) or set OPSIM_LIB")


_lib = None


def lib():
    global _lib
    if _lib is None:
        L = ctypes.CDLL(find_lib())
        vp, u8p = ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint8)
        L.opsim_create.restype = vp
        L.opsim_create.argtypes = [ctypes.c_uint32, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_uint16, u8p]
        L.opsim_destroy.argtypes = [vp]
        L.opsim_base_reboot.argtypes = [vp]
        L.opsim_airtime_ms.restype = ctypes.c_uint32
        L.opsim_airtime_ms.argtypes = [ctypes.c_uint32] * 3
        L.opsim_set_param.restype = ctypes.c_int
        L.opsim_set_param.argtypes = [vp, ctypes.c_char_p, ctypes.c_double]
        L.opsim_collar_init.argtypes = [vp, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint8, ctypes.c_uint32]
        L.opsim_nv_export.restype = ctypes.c_uint32
        L.opsim_nv_export.argtypes = [vp, ctypes.c_uint32, u8p, ctypes.c_uint32]
        L.opsim_nv_import.argtypes = [vp, ctypes.c_uint32, u8p, ctypes.c_uint32]
        for name in ("opsim_battery_export", "opsim_battery_import"):
            fn = getattr(L, name)
            fn.restype = ctypes.c_int
            fn.argtypes = [vp, ctypes.c_uint32, ctypes.POINTER(Battery)]
        L.opsim_inject.argtypes = [vp, ctypes.c_uint32, ctypes.c_int]
        L.opsim_collar_kill.argtypes = [vp, ctypes.c_uint32]
        L.opsim_step.argtypes = [vp, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
        L.opsim_pop_pulse.restype = ctypes.c_int
        L.opsim_pop_pulse.argtypes = [vp, ctypes.POINTER(Pulse)]
        L.opsim_usb_read.restype = ctypes.c_uint32
        L.opsim_usb_read.argtypes = [vp, u8p, ctypes.c_uint32]
        L.opsim_usb_write.argtypes = [vp, u8p, ctypes.c_uint32]
        L.opsim_stats.argtypes = [vp, ctypes.POINTER(Stats)]
        L.opsim_now_ms.restype = ctypes.c_uint64
        L.opsim_now_ms.argtypes = [vp]
        _lib = L
    return _lib


class NativeSim:
    def __init__(self, n: int, seed: int, t0_unix: int, net: int, ranch_key: bytes):
        self.n = n
        self.L = lib()
        key = (ctypes.c_uint8 * 16)(*ranch_key)
        self.h = self.L.opsim_create(n, seed, t0_unix, net, key)
        self.inp = np.zeros(n, dtype=INPUT_DT)
        self.out = np.zeros(n, dtype=OUTPUT_DT)
        self._buf = (ctypes.c_uint8 * 65536)()

    def close(self):
        if self.h:
            self.L.opsim_destroy(self.h)
            self.h = None

    def base_reboot(self):
        self.L.opsim_base_reboot(self.h)

    def set_param(self, name: str, value: float):
        if not self.L.opsim_set_param(self.h, name.encode(), float(value)):
            raise KeyError(f"unknown sim parameter {name}")

    def collar_init(self, idx: int, collar_id: int, species: int, cap_nf: int):
        self.L.opsim_collar_init(self.h, idx, collar_id, species, cap_nf)

    def collar_kill(self, idx: int):
        """The collar at idx dies: it never wakes or sends again. `collar_init` on idx fits a spare in its place."""
        self.L.opsim_collar_kill(self.h, idx)

    def nv_export(self, idx: int) -> bytes:
        n = self.L.opsim_nv_export(self.h, idx, self._buf, len(self._buf))
        return bytes(self._buf[:n])

    def nv_import(self, idx: int, data: bytes):
        """Flash contents for a collar, given before collar_init."""
        if data:
            self.L.opsim_nv_import(self.h, idx, (ctypes.c_uint8 * len(data)).from_buffer_copy(data), len(data))

    def inject(self, idx: int, kind: int):
        self.L.opsim_inject(self.h, idx, kind)

    def battery_export(self, idx: int) -> list[float]:
        b = Battery()
        if not self.L.opsim_battery_export(self.h, idx, ctypes.byref(b)):
            raise ValueError(f"no battery for collar {idx}")
        return [getattr(b, name) for name, _ in b._fields_]

    def battery_import(self, idx: int, values):
        if len(values) != 5:
            raise ValueError("battery checkpoint needs five values")
        b = Battery(*values)
        if not self.L.opsim_battery_import(self.h, idx, ctypes.byref(b)):
            raise ValueError(f"invalid battery checkpoint for collar {idx}")

    def step(self, dt_ms: int):
        self.L.opsim_step(self.h, dt_ms, self.inp.ctypes.data, self.out.ctypes.data)
        self.inp["reboot"] = 0

    def pulses(self) -> list[Pulse]:
        res = []
        p = Pulse()
        while self.L.opsim_pop_pulse(self.h, ctypes.byref(p)):
            q = Pulse()
            ctypes.pointer(q)[0] = p
            res.append(q)
        return res

    def usb_read(self) -> bytes:
        out = bytearray()
        while True:
            n = self.L.opsim_usb_read(self.h, self._buf, len(self._buf))
            if not n:
                return bytes(out)
            out += bytes(self._buf[:n])

    def usb_write(self, data: bytes):
        if data:
            arr = (ctypes.c_uint8 * len(data)).from_buffer_copy(data)
            self.L.opsim_usb_write(self.h, arr, len(data))

    def stats(self) -> dict:
        s = Stats()
        self.L.opsim_stats(self.h, ctypes.byref(s))
        return s.as_dict()

    def now_ms(self) -> int:
        return self.L.opsim_now_ms(self.h)
