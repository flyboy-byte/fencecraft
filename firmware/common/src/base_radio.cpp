#include "op/base_radio.hpp"

#include <cstring>

#include "op/bytes.hpp"

namespace op {

size_t usb_encode(const uint8_t* msg, size_t n, uint8_t* out) {
  uint8_t tmp[kUsbMaxMsg + 2];
  if (n > kUsbMaxMsg) return 0;
  std::memcpy(tmp, msg, n);
  put_u16(tmp + n, crc16(msg, n));
  size_t k = cobs_encode(tmp, n + 2, out);
  out[k++] = 0;
  return k;
}

bool UsbDeframer::feed(uint8_t b) {
  if (b != 0) {
    if (raw_n_ < sizeof raw_) raw_[raw_n_++] = b;
    else { raw_n_ = 0; ++bad_; }
    return false;
  }
  if (raw_n_ == 0) return false;
  size_t n = cobs_decode(raw_, raw_n_, msg_, sizeof msg_);
  raw_n_ = 0;
  if (n < 3 || crc16(msg_, n - 2) != get_u16(msg_ + n - 2)) {
    ++bad_;
    return false;
  }
  len_ = n - 2;
  return true;
}

void BaseRadio::init(uint16_t net, uint32_t base_id, const uint8_t ranch_key[16]) {
  net_ = net;
  id_ = base_id;
  std::memcpy(ranch_, ranch_key, 16);
}

BaseRadio::Collar* BaseRadio::find(uint32_t id, bool create) {
  uint32_t h = (id * 2654435761u) % kMaxCollars;
  for (int i = 0; i < kMaxCollars; ++i) {
    Collar& c = collars_[(h + uint32_t(i)) % kMaxCollars];
    if (c.used && c.id == id) return &c;
    if (!c.used) {
      if (!create) return nullptr;
      c.used = true;
      c.id = id;
      uint8_t k[16];
      derive_collar_key(ranch_, id, k);
      c.key.set_key(k);
      return &c;
    }
  }
  return nullptr;
}

void BaseRadio::usb_push(const uint8_t* msg, size_t n) {
  if (usb_out_n_ + n + n / 254 + 8 > sizeof usb_out_) {
    ++usb_dropped_;
    return;
  }
  usb_out_n_ += usb_encode(msg, n, usb_out_ + usb_out_n_);
}

size_t BaseRadio::usb_take(uint8_t* out, size_t max) {
  size_t n = usb_out_n_ < max ? usb_out_n_ : max;
  std::memcpy(out, usb_out_, n);
  std::memmove(usb_out_, usb_out_ + n, usb_out_n_ - n);
  usb_out_n_ -= n;
  return n;
}

void BaseRadio::emit_status() {
  uint8_t m[32];
  m[0] = USB_BASE_STATUS;
  put_u32(m + 1, time_s_);
  put_u32(m + 5, rx_ok_);
  put_u32(m + 9, rx_bad_);
  put_u32(m + 13, rx_replay_);
  put_u32(m + 17, tx_);
  put_u32(m + 21, usb_dropped_);
  usb_push(m, 25);
}

void BaseRadio::on_rx(const uint8_t* frame, size_t len, const RxMeta& meta, uint64_t now) {
  FrameHeader h;
  if (!header_read(frame, len, h) || h.net != net_ || h.dst != id_) return;
  Collar* c = find(h.src, true);
  if (!c) return;
  uint32_t fc = c->guard.candidate(h.fc_lo);
  if (!c->guard.fresh(fc)) {
    ++rx_replay_;
    return;
  }
  uint8_t pl[kMaxPayload];
  int n = frame_open(c->key, frame, len, fc, DIR_UP, pl);
  if (n < 0) {
    ++rx_bad_;
    return;
  }
  c->guard.accept(fc);
  ++rx_ok_;
  // Forward to the Pi.
  uint8_t m[24 + kMaxPayload];
  m[0] = USB_UPLINK;
  put_u32(m + 1, time_s_);
  put_u32(m + 5, h.src);
  m[9] = h.type;
  m[10] = h.flags;
  put_u32(m + 11, fc);
  put_i16(m + 15, meta.rssi_dbm);
  m[17] = uint8_t(meta.snr_db_x4);
  m[18] = 0;  // via repeater
  m[19] = uint8_t(n);
  std::memcpy(m + 20, pl, size_t(n));
  usb_push(m, 20 + size_t(n));
  // Local handling the Pi can't do in time.
  if (h.type == MT_EVENT && (h.flags & F_ACK_REQ) && n >= 8) {
    c->ack_event = true;
    c->ack_seq = get_u16(pl + 6);
  }
  if (h.type == MT_ACK) {
    Ack a;
    if (a.decode(pl, size_t(n))) {
      int g = a.type == MT_FENCE_COMMIT ? DG_FENCE : (a.type == MT_CONFIG ? DG_CONFIG : -1);
      if (g >= 0 && c->g[g].active && c->g[g].tag == a.id && (a.status == ACK_OK || g == DG_CONFIG)) {
        c->g[g].active = false;
        uint8_t r[9];
        r[0] = USB_DOWNLINK_ACKED;
        put_u32(r + 1, c->id);
        r[5] = uint8_t(g);
        put_u16(r + 6, a.id);
        r[8] = a.status;
        usb_push(r, 9);
      }
    }
  }
  // Downlink window opens 1 s after the uplink ends (protocol-spec §3).
  bool any = c->ack_event;
  for (int g = 0; g < DG_COUNT; ++g)
    if (c->g[g].active && (c->g[g].last_sent_ms == 0 || now - c->g[g].last_sent_ms > 20000)) any = true;
  if (any) {
    c->burst_at = now + 1020;
    c->burst_left = kMaxBurst;
    c->burst_group = -1;
    c->burst_idx = 0;
  }
}

bool BaseRadio::build_next(Collar& c, uint64_t now, Frame& fr, bool& more) {
  if (c.ack_event) {
    Ack a{MT_EVENT, ACK_OK, c.ack_seq};
    fr.type = MT_ACK;
    fr.len = uint8_t(a.encode(fr.p));
    c.ack_event = false;
  } else {
    // Walk groups in order, sending each frame once per burst.
    bool found = false;
    while (!found) {
      if (c.burst_group < 0) { c.burst_group = 0; c.burst_idx = 0; }
      if (c.burst_group >= DG_COUNT) return false;
      Group& g = c.g[c.burst_group];
      bool eligible = g.active && (g.last_sent_ms == 0 || now - g.last_sent_ms > 20000 || c.burst_idx > 0);
      if (eligible && c.burst_idx < g.n) {
        fr = g.f[c.burst_idx++];
        if (c.burst_idx == g.n) g.last_sent_ms = now;
        found = true;
      } else {
        ++c.burst_group;
        c.burst_idx = 0;
      }
    }
  }
  // More to come in this burst?
  more = false;
  if (c.burst_left > 1) {
    for (int gi = c.burst_group < 0 ? 0 : c.burst_group; gi < DG_COUNT && !more; ++gi) {
      Group& g = c.g[gi];
      uint8_t from = gi == c.burst_group ? c.burst_idx : 0;
      bool eligible = g.active && (gi == c.burst_group ? true : (g.last_sent_ms == 0 || now - g.last_sent_ms > 20000));
      if (eligible && from < g.n) more = true;
    }
  }
  return true;
}

bool BaseRadio::poll_tx(uint64_t now, uint8_t* out, size_t& len) {
  Collar* best = nullptr;
  for (auto& c : collars_)
    if (c.used && c.burst_at && c.burst_at <= now && (!best || c.burst_at < best->burst_at)) best = &c;
  if (!best) return false;
  Collar& c = *best;
  // Stale: the collar's window (0.5 s + extensions) is long gone.
  if (now > c.burst_at + 2000) {
    c.burst_at = 0;
    return false;
  }
  Frame fr;
  bool more = false;
  if (!build_next(c, now, fr, more)) {
    c.burst_at = 0;
    return false;
  }
  FrameHeader h;
  h.type = fr.type;
  h.flags = more ? F_MORE : 0;
  h.net = net_;
  h.src = id_;
  h.dst = c.id;
  len = frame_seal(c.key, h, fc_++, DIR_DOWN, fr.p, fr.len, out);
  ++tx_;
  if (more && c.burst_left > 1) {
    --c.burst_left;
    c.burst_at = now;  // next frame as soon as the radio is free
  } else {
    c.burst_at = 0;
  }
  return len > 0;
}

uint64_t BaseRadio::next_tx_at() const {
  uint64_t t = 0;
  for (auto& c : collars_)
    if (c.used && c.burst_at && (!t || c.burst_at < t)) t = c.burst_at;
  return t;
}

void BaseRadio::handle_usb(const uint8_t* m, size_t n) {
  if (n < 1) return;
  switch (m[0]) {
    case USB_DOWNLINK: {
      if (n < 9) return;
      uint32_t id = get_u32(m + 1);
      uint8_t gi = m[5];
      if (gi >= DG_COUNT) return;
      Collar* c = find(id, true);
      if (!c) return;
      Group& g = c->g[gi];
      g.active = false;
      g.tag = get_u16(m + 6);
      g.n = 0;
      g.last_sent_ms = 0;
      uint8_t count = m[8];
      size_t o = 9;
      for (uint8_t k = 0; k < count && g.n < kMaxGroupFrames; ++k) {
        if (o + 2 > n) return;
        uint8_t type = m[o], len = m[o + 1];
        if (len > kMaxPayload || o + 2 + len > n) return;
        Frame& f = g.f[g.n++];
        f.type = type;
        f.len = len;
        std::memcpy(f.p, m + o + 2, len);
        o += 2 + len;
      }
      g.active = g.n > 0;
      break;
    }
    case USB_CLEAR: {
      if (n < 6) return;
      Collar* c = find(get_u32(m + 1), false);
      if (c && m[5] < DG_COUNT) c->g[m[5]].active = false;
      break;
    }
    case USB_SET_TIME:
      if (n >= 5) time_s_ = get_u32(m + 1);
      break;
    default:
      break;
  }
}

void BaseRadio::usb_feed(const uint8_t* bytes, size_t n) {
  for (size_t i = 0; i < n; ++i)
    if (deframer_.feed(bytes[i])) handle_usb(deframer_.data(), deframer_.len());
}

}  // namespace op
