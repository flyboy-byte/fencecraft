"""Python codecs for the open-pasture radio payloads, fence blobs and the base-radio USB link.

Mirrors firmware/common (proto.hpp, geofence.hpp, base_radio.hpp). The simulator's end-to-end runs are the cross-check:
fences encoded here must be accepted by the C++ collars, and uplinks decoded here come from the C++ encoder.
"""
from __future__ import annotations

import math
import struct
import zlib
from dataclasses import dataclass, field

# ---- message types (protocol-spec §6) ----
MT_STATUS, MT_ACTIVITY, MT_EVENT, MT_ACK = 0x01, 0x02, 0x03, 0x04
MT_FENCE_CHUNK, MT_FENCE_COMMIT, MT_CONFIG, MT_TIME_BEACON = 0x10, 0x11, 0x12, 0x13
MT_FENCE_OFF = 0x16  # #106: drop the fence (payload u16 tag 0); the collar goes quiet

F_ACK_REQ, F_IS_ACK, F_REPEATED, F_MORE = 1, 2, 4, 8

EVENT_NAMES = {
    1: "ESCAPE", 2: "RETURN", 3: "PULSE", 4: "WARN", 5: "FAULT", 6: "LOW_BATT", 7: "COLLAR_OFF", 8: "GPS_LOST",
    9: "OUTSIDE_ON_ACTIVATION", 10: "OVERTEMP", 11: "MISFIRE", 12: "BOOT", 13: "FENCE_ACTIVE", 14: "BEHIND",
}
STATE_NAMES = {0: "IDLE", 1: "WARN", 2: "PULSING", 3: "ESCAPED", 4: "OUTSIDE_ON_ACTIVATION", 5: "SAFE"}
ACK_OK, ACK_BAD_CRC, ACK_REJECTED, ACK_MISSING_CHUNKS = 0, 1, 2, 3

CHUNK_DATA = 40
MAX_VERTS, MAX_EXCL = 64, 8
ZONE_MIN_DM, ZONE_MAX_DM = 50, 500

# Hard limits mirrored for validation on the server side (the collar enforces its own copies).
AUDIO_MIN_S, AUDIO_MAX_S, LEVEL_MAX = 5, 20, 3


@dataclass
class Status:
    time_s: int
    lat_e7: int
    lon_e7: int
    hdop_x10: int
    sats: int
    batt_pct: int
    temp_c: int
    solar_mv: int
    state: int
    zone: int
    fence_version: int
    audio_today: int
    pulse_today: int
    speed_dms: int
    evq_depth: int
    flags: int
    FMT = "<IiiBBBbHBBHBBBBH"

    @classmethod
    def decode(cls, b: bytes) -> "Status":
        if len(b) != 28:
            raise ValueError("STATUS must be 28 bytes")
        return cls(*struct.unpack(cls.FMT, b))

    def encode(self) -> bytes:
        return struct.pack(self.FMT, self.time_s, self.lat_e7, self.lon_e7, self.hdop_x10, self.sats, self.batt_pct,
                           self.temp_c, self.solar_mv, self.state, self.zone, self.fence_version, self.audio_today,
                           self.pulse_today, self.speed_dms, self.evq_depth, self.flags)


@dataclass
class Event:
    time_s: int
    code: int
    value: int
    seq: int
    lat_e7: int
    lon_e7: int
    FMT = "<IBBHii"

    @classmethod
    def decode(cls, b: bytes) -> "Event":
        if len(b) != 16:
            raise ValueError("EVENT must be 16 bytes")
        return cls(*struct.unpack(cls.FMT, b))

    @property
    def name(self) -> str:
        return EVENT_NAMES.get(self.code, f"CODE_{self.code}")


@dataclass
class Ack:
    type: int
    status: int
    id: int

    @classmethod
    def decode(cls, b: bytes) -> "Ack":
        return cls(*struct.unpack("<BBH", b))


@dataclass
class Config:
    version: int
    audio_scale_s: int = 10
    level: int = 1
    training: int = 0
    report_interval_min: int = 10
    fix_interval_min: int = 5
    ttl_q: int = 0  # 0 lasting; else quarter hours, after which the collar goes back to its stored setting

    def validate(self) -> list[str]:
        errs = []
        if not AUDIO_MIN_S <= self.audio_scale_s <= AUDIO_MAX_S:
            errs.append(f"audio_scale_s must be {AUDIO_MIN_S}-{AUDIO_MAX_S}")
        if not 0 <= self.level <= LEVEL_MAX:
            errs.append(f"level must be 0-{LEVEL_MAX}")
        if self.training not in (0, 1):
            errs.append("training must be 0 or 1")
        if not 1 <= self.report_interval_min <= 60:
            errs.append("report_interval_min must be 1-60")
        if not 1 <= self.fix_interval_min <= 30:
            errs.append("fix_interval_min must be 1-30")
        return errs

    def encode(self) -> bytes:
        return struct.pack("<HBBBBBB", self.version & 0xFFFF, self.audio_scale_s, self.level, self.training,
                           self.report_interval_min, self.fix_interval_min, self.ttl_q)


# ---- local frame (same projection as firmware LocalFrame) ----
M_PER_DEG = 6371008.8 * math.pi / 180.0


class LocalFrame:
    def __init__(self, lat0_e7: int, lon0_e7: int):
        self.lat0, self.lon0 = lat0_e7, lon0_e7
        self.k_lat = M_PER_DEG * 1e-7
        self.k_lon = M_PER_DEG * 1e-7 * math.cos(math.radians(lat0_e7 * 1e-7))

    def to_local(self, lat_e7: float, lon_e7: float) -> tuple[float, float]:
        return (lon_e7 - self.lon0) * self.k_lon, (lat_e7 - self.lat0) * self.k_lat

    def to_global(self, x: float, y: float) -> tuple[int, int]:
        return round(self.lat0 + y / self.k_lat), round(self.lon0 + x / self.k_lon)


def e7(deg: float) -> int:
    return round(deg * 1e7)


@dataclass
class FenceSpec:
    """A fence in lon/lat degrees: inclusion ring + exclusion rings. Rings are open (no repeated first vertex)."""
    version: int
    inclusion: list[tuple[float, float]]
    exclusions: list[list[tuple[float, float]]] = field(default_factory=list)
    zone_width_m: float = 15.0
    active_from: int = 0
    origin: tuple[int, int] | None = None  # (lat_e7, lon_e7); default: inclusion centroid
    outer: list[tuple[float, float]] | None = None  # a moving fence: the ring that holds a cow through the inclusion

    def frame(self) -> LocalFrame:
        if self.origin is None:
            lat = sum(p[1] for p in self.inclusion) / len(self.inclusion)
            lon = sum(p[0] for p in self.inclusion) / len(self.inclusion)
            self.origin = (e7(lat), e7(lon))
        return LocalFrame(*self.origin)

    def rings_dm(self) -> list[list[tuple[int, int]]]:
        f = self.frame()
        out = []
        for ring in [self.inclusion] + list(self.exclusions) + ([self.outer] if self.outer else []):
            pts = []
            for lon, lat in ring:
                x, y = f.to_local(lat * 1e7, lon * 1e7)
                pts.append((round(x * 10), round(y * 10)))
            out.append(pts)
        return out

    def blob(self) -> bytes:
        rings = self.rings_dm()
        if not 1 <= len(rings) <= 1 + MAX_EXCL:
            raise ValueError("1 inclusion + up to 8 exclusions")
        zdm = round(self.zone_width_m * 10)
        if not ZONE_MIN_DM <= zdm <= ZONE_MAX_DM:
            raise ValueError("zone width out of the hard limits")
        lat0, lon0 = self.origin
        b = bytearray(struct.pack("<IiiHB", self.active_from, lat0, lon0, zdm, len(rings) | (0x80 if self.outer else 0)))
        for ring in rings:
            if not 3 <= len(ring) <= MAX_VERTS:
                raise ValueError("each ring needs 3-64 vertices")
            b += struct.pack("<Bii", len(ring), ring[0][0], ring[0][1])
            for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
                dx, dy = x1 - x0, y1 - y0
                if not (-32768 <= dx <= 32767 and -32768 <= dy <= 32767):
                    raise ValueError("edge longer than 3.2 km: split it")
                b += struct.pack("<hh", dx, dy)
        return bytes(b)

    def downlink_frames(self) -> list[tuple[int, bytes]]:
        blob = self.blob()
        total = (len(blob) + CHUNK_DATA - 1) // CHUNK_DATA
        frames = []
        for i in range(total):
            data = blob[i * CHUNK_DATA:(i + 1) * CHUNK_DATA]
            frames.append((MT_FENCE_CHUNK, struct.pack("<HBB", self.version & 0xFFFF, i, total) + data))
        frames.append((MT_FENCE_COMMIT, struct.pack("<HHI", self.version & 0xFFFF, 0, zlib.crc32(blob))))
        return frames


def decode_fence_blob(version: int, blob: bytes) -> FenceSpec:
    """The reverse of FenceSpec.blob(): rings come back as lon/lat, rounded as the collar sees them. A malformed blob
    raises ValueError, as the other decoders do (O65: a blob with no rings raised a bare IndexError)."""
    try:
        return _decode_fence_blob(version, blob)
    except struct.error as e:
        raise ValueError(f"fence blob too short: {e}") from None


def _decode_fence_blob(version: int, blob: bytes) -> FenceSpec:
    active_from, lat0, lon0, zdm, nrings = struct.unpack_from("<IiiHB", blob, 0)
    has_outer, nrings = bool(nrings & 0x80), nrings & 0x7F
    if nrings < (2 if has_outer else 1):
        raise ValueError("fence blob has no rings")
    frame, o, rings = LocalFrame(lat0, lon0), 15, []
    for _ in range(nrings):
        n, x, y = struct.unpack_from("<Bii", blob, o)
        o += 9
        pts = [(x, y)]
        for _ in range(n - 1):
            dx, dy = struct.unpack_from("<hh", blob, o)
            o += 4
            x, y = x + dx, y + dy
            pts.append((x, y))
        rings.append([(b / 1e7, a / 1e7) for a, b in (frame.to_global(px / 10, py / 10) for px, py in pts)])
    if o != len(blob):
        raise ValueError("fence blob length does not match its rings")
    outer = rings.pop() if has_outer else None
    return FenceSpec(version, rings[0], rings[1:], zdm / 10, active_from, origin=(lat0, lon0), outer=outer)


# ---- USB link to the base radio (COBS + CRC16) ----
USB_UPLINK, USB_BASE_STATUS, USB_DOWNLINK_ACKED = 0x01, 0x02, 0x03
USB_DOWNLINK, USB_CLEAR, USB_SET_TIME, USB_EVENT_STORED, USB_RESTORE = 0x10, 0x11, 0x12, 0x13, 0x14
USB_PONG, USB_PING = 0x04, 0x15  # only a host on a UART pings (firmware/base_agent)
DL_STATUS_FULL = 0xFF
DG_FENCE, DG_CONFIG, DG_OTHER = 0, 1, 2


def crc16(data: bytes, crc: int = 0xFFFF) -> int:
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def cobs_encode(data: bytes) -> bytes:
    out = bytearray(b"\x00")
    code_pos, code = 0, 1
    for byte in data:
        if byte == 0:
            out[code_pos] = code
            code_pos, code = len(out), 1
            out.append(0)
        else:
            out.append(byte)
            code += 1
            if code == 0xFF:
                out[code_pos] = code
                code_pos, code = len(out), 1
                out.append(0)
    out[code_pos] = code
    return bytes(out)


def cobs_decode(data: bytes) -> bytes:
    out = bytearray()
    i = 0
    while i < len(data):
        code = data[i]
        if code == 0:
            raise ValueError("zero in COBS data")
        i += 1
        out += data[i:i + code - 1]
        i += code - 1
        if code != 0xFF and i < len(data):
            out.append(0)
    return bytes(out)


def usb_frame(msg: bytes) -> bytes:
    return cobs_encode(msg + struct.pack("<H", crc16(msg))) + b"\x00"


class UsbDeframer:
    def __init__(self):
        self.buf = bytearray()
        self.bad = 0

    def feed(self, data: bytes) -> list[bytes]:
        msgs = []
        for byte in data:
            if byte:
                self.buf.append(byte)
                continue
            if not self.buf:
                continue
            raw, self.buf = bytes(self.buf), bytearray()
            try:
                m = cobs_decode(raw)
            except ValueError:
                self.bad += 1
                continue
            if len(m) < 3 or crc16(m[:-2]) != struct.unpack("<H", m[-2:])[0]:
                self.bad += 1
                continue
            msgs.append(m[:-2])
        return msgs


def usb_parse(m: bytes) -> dict:
    t = m[0]
    if t == USB_UPLINK:
        rx_time, collar, mtype, flags, fc, rssi, snr, via, plen = struct.unpack("<IIBBIhbBB", m[1:20])
        return {"kind": "uplink", "rx_time": rx_time, "collar": collar, "type": mtype, "flags": flags, "fc": fc,
                "rssi": rssi, "snr": snr / 4.0, "via": via, "payload": m[20:20 + plen].hex()}
    if t == USB_BASE_STATUS:
        time_s, ok, bad, replay, tx, dropped, fc = struct.unpack("<IIIIIII", m[1:29])
        return {"kind": "base_status", "time": time_s, "rx_ok": ok, "rx_bad_auth": bad, "rx_replay": replay,
                "tx": tx, "usb_dropped": dropped, "fc": fc}
    if t == USB_DOWNLINK_ACKED:
        collar, group, tag, status = struct.unpack("<IBHB", m[1:9])
        return {"kind": "downlink_acked", "collar": collar, "group": group, "tag": tag, "status": status}
    return {"kind": "unknown", "type": t, "raw": m.hex()}


def usb_downlink(collar: int, group: int, tag: int, frames: list[tuple[int, bytes]]) -> bytes:
    b = bytearray(struct.pack("<BIBHB", USB_DOWNLINK, collar, group, tag & 0xFFFF, len(frames)))
    for mtype, payload in frames:
        b += struct.pack("<BB", mtype, len(payload)) + payload
    return bytes(b)


def usb_event_stored(collar: int, seq: int) -> bytes:
    return struct.pack("<BIH", USB_EVENT_STORED, collar, seq)


def usb_restore(base_fc: int, collars: list[tuple[int, int]], ceiling: int = 0) -> list[bytes]:
    """Counters the Pi kept, for a restarted base radio. One message per 200 collars."""
    out = []
    for k in range(0, max(len(collars), 1), 200):
        part = collars[k:k + 200]
        out.append(struct.pack("<BIB", USB_RESTORE, base_fc, len(part)) +
                   b"".join(struct.pack("<II", c, fc) for c, fc in part) + struct.pack("<I", ceiling))
    return out


def usb_set_time(t: int) -> bytes:
    return struct.pack("<BI", USB_SET_TIME, t)


def decode_payload(mtype: int, payload: bytes):
    if mtype == MT_STATUS:
        return Status.decode(payload)
    if mtype == MT_EVENT:
        return Event.decode(payload)
    if mtype == MT_ACK:
        return Ack.decode(payload)
    return None
