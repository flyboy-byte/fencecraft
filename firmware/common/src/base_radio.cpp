#include "op/base_radio.hpp"

#include <cstring>

#include "op/bytes.hpp"
#include "op/crypto.hpp"

namespace op {

size_t usb_encode(const uint8_t* msg, size_t n, uint8_t* out) {
  static uint8_t tmp[kUsbMaxMsg + 2];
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
      c = Collar();
      c.used = true;
      c.id = id;
      derive_collar_key(ranch_, id, c.key);
      return &c;
    }
  }
  return nullptr;
}

bool BaseRadio::usb_push(const uint8_t* msg, size_t n) {
  if (usb_out_n_ + n + n / 254 + 8 > sizeof usb_out_) {
    ++usb_dropped_;
    return false;
  }
  usb_out_n_ += usb_encode(msg, n, usb_out_ + usb_out_n_);
  return true;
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
  put_u32(m + 1, utc_now());
  put_u32(m + 5, rx_ok_);
  put_u32(m + 9, rx_bad_);
  put_u32(m + 13, rx_replay_);
  put_u32(m + 17, tx_);
  put_u32(m + 21, usb_dropped_);
  put_u32(m + 25, fc_);
  usb_push(m, 29);
}

void BaseRadio::schedule(Collar& c) {
  if (c.burst_at || !c.window_at || now_ > c.window_at + 400) return;  // nothing to add to, or the window has gone
  c.burst_at = c.window_at;
  c.burst_left = kMaxBurst;
  c.burst_group = 0;
}

void BaseRadio::on_rx(const uint8_t* frame, size_t len, const RxMeta& meta, uint64_t now) {
  tick(now);
  FrameHeader h;
  if (!header_read(frame, len, h) || h.net != net_ || h.dst != id_) return;
  // A slot only for a frame that authenticates: unknown sources with bad tags must not fill the table (Codex audit
  // R2, 2026-12-02). An unknown source is tried with its derived key first, then given a slot.
  Collar* c = find(h.src, false);
  uint8_t fresh_key[16];
  if (!c) derive_collar_key(ranch_, h.src, fresh_key);
  Aes128 key;
  key.set_key(c ? c->key : fresh_key);
  uint8_t pl[kMaxPayload];
  uint32_t fc = 0;
  int n = -1;
  if (c && c->guard.seen) {
    fc = c->guard.candidate(h.fc_lo);
    if (!c->guard.fresh(fc)) {
      ++rx_replay_;
      return;
    }
    n = frame_open(key, frame, len, fc, DIR_UP, pl);
  } else {
    // No state for this collar (new, or the radio restarted without a USB_RESTORE): find the high counter word.
    for (uint32_t hi = 0; hi < kResyncHi && n < 0; ++hi) {
      fc = (hi << 16) | h.fc_lo;
      n = frame_open(key, frame, len, fc, DIR_UP, pl);
    }
    if (n >= 0 && fc > 0xFFFFu) ++resyncs_;
  }
  if (n < 0) {
    ++rx_bad_;
    return;
  }
  if (!c && !(c = find(h.src, true))) return;  // authenticated: now it may have a slot (none left: dropped)
  c->guard.accept(fc);
  ++rx_ok_;
  // Forward to the Pi.
  uint8_t m[24 + kMaxPayload];
  m[0] = USB_UPLINK;
  put_u32(m + 1, utc_now());
  put_u32(m + 5, h.src);
  m[9] = h.type;
  m[10] = h.flags;
  put_u32(m + 11, fc);
  put_i16(m + 15, meta.rssi_dbm);
  m[17] = uint8_t(meta.snr_db_x4);
  m[18] = 0;  // via repeater
  m[19] = uint8_t(n);
  std::memcpy(m + 20, pl, size_t(n));
  const bool queued = usb_push(m, 20 + size_t(n));
  // The downlink window opens 1 s after the uplink ends (protocol-spec §3).
  c->window_at = now + 1020;
  c->burst_at = 0;
  // An event is ACKed only once the Pi says it's stored (USB_EVENT_STORED); until then the collar keeps it.
  if (queued && h.type == MT_EVENT && (h.flags & F_ACK_REQ) && n >= 8) {
    c->event_waiting = true;
    c->event_seq = get_u16(pl + 6);
  }
  if (h.type == MT_ACK) {
    Ack a;
    if (a.decode(pl, size_t(n))) {
      int g = (a.type == MT_FENCE_COMMIT || a.type == MT_FENCE_OFF) ? DG_FENCE : (a.type == MT_CONFIG ? DG_CONFIG : -1);
      if (g >= 0 && c->g[g].active && c->g[g].tag == a.id && (a.status == ACK_OK || g == DG_CONFIG)) {
        drop_group(c->g[g]);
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
  // A confirmation that came after the last window had closed goes out in this one.
  if (c->ack_event) schedule(*c);
  for (int g = 0; g < DG_COUNT; ++g)
    if (eligible(c->g[g], now)) schedule(*c);
}

void BaseRadio::drop_group(Group& g) {
  if (g.blob >= 0 && blobs_[g.blob].refs) --blobs_[g.blob].refs;
  g = Group();
}

// Part-way through, never sent, or sent long enough ago without an ACK.
bool BaseRadio::eligible(const Group& g, uint64_t now) {
  return g.active && (g.next > 0 || g.last_sent_ms == 0 || now - g.last_sent_ms > 20000);
}

bool BaseRadio::build_next(Collar& c, uint64_t now, Frame& fr, bool& more) {
  if (c.ack_event) {
    Ack a{MT_EVENT, ACK_OK, c.ack_seq};
    fr.type = MT_ACK;
    fr.len = uint8_t(a.encode(fr.p));
    c.ack_event = false;
  } else {
    // Walk groups in order; each frame goes out once per pass.
    while (c.burst_group < DG_COUNT && !eligible(c.g[c.burst_group], now)) ++c.burst_group;
    if (c.burst_group >= DG_COUNT) return false;
    Group& g = c.g[c.burst_group];
    const Blob& b = blobs_[g.blob];
    fr = b.f[g.next++];
    if (g.next >= b.n) {
      g.next = 0;
      g.last_sent_ms = now;
      ++c.burst_group;
    }
  }
  more = false;
  if (c.burst_left > 1)
    for (int gi = c.burst_group; gi < DG_COUNT && !more; ++gi) more = eligible(c.g[gi], now);
  return true;
}

bool BaseRadio::poll_tx(uint64_t now, uint8_t* out, size_t& len) {
  tick(now);
  Collar* best = nullptr;
  for (auto& c : collars_)
    if (c.used && c.burst_at && c.burst_at <= now && (!best || c.burst_at < best->burst_at)) best = &c;
  if (!best) return false;
  if (fc_ceil_ && fc_ >= fc_ceil_) {  // out of reserved counters: ask the Pi, send nothing meanwhile
    if (!ceil_told_) emit_status();
    ceil_told_ = true;
    for (auto& c : collars_) c.burst_at = 0;
    return false;
  }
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
  Aes128 key;
  key.set_key(c.key);
  len = frame_seal(key, h, fc_++, DIR_DOWN, fr.p, fr.len, out);
  if (fc_ % kFcReportEvery == 0) emit_status();  // the Pi keeps it, so a restart never reuses a counter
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
      drop_group(g);
      g.tag = get_u16(m + 6);
      const uint8_t count = m[8];
      if (count == 0 || count > kMaxGroupFrames) return;
      // Same content already held (the herd's fence)? Share it.
      const uint32_t crc = crc32(m + 8, n - 8);
      int slot = -1;
      for (int b = 0; b < kBlobs && slot < 0; ++b)
        if (blobs_[b].refs && blobs_[b].crc == crc && blobs_[b].n == count) slot = b;
      if (slot < 0) {
        for (int b = 0; b < kBlobs && slot < 0; ++b)
          if (!blobs_[b].refs) slot = b;
        if (slot < 0) {  // full: tell the Pi to try again later
          uint8_t r[9] = {USB_DOWNLINK_ACKED};
          put_u32(r + 1, id);
          r[5] = gi;
          put_u16(r + 6, g.tag);
          r[8] = DL_STATUS_FULL;
          usb_push(r, 9);
          return;
        }
        Blob& b = blobs_[slot];
        b.n = 0;
        b.crc = crc;
        size_t o = 9;
        for (uint8_t k = 0; k < count; ++k) {
          if (o + 2 > n) return;
          uint8_t type = m[o], len = m[o + 1];
          if (len > kMaxPayload || o + 2 + len > n) return;
          Frame& f = b.f[b.n++];
          f.type = type;
          f.len = len;
          std::memcpy(f.p, m + o + 2, len);
          o += 2 + len;
        }
      }
      ++blobs_[slot].refs;
      g.blob = int8_t(slot);
      g.active = true;
      break;
    }
    case USB_CLEAR: {
      if (n < 6) return;
      Collar* c = find(get_u32(m + 1), false);
      if (c && m[5] < DG_COUNT) drop_group(c->g[m[5]]);
      break;
    }
    case USB_SET_TIME:
      if (n >= 5) set_time(get_u32(m + 1));
      break;
    case USB_PING: {
      const uint8_t pong = USB_PONG;
      usb_push(&pong, 1);
      break;
    }
    case USB_EVENT_STORED: {
      if (n < 7) return;
      Collar* c = find(get_u32(m + 1), false);
      if (!c || !c->event_waiting || c->event_seq != get_u16(m + 5)) return;
      c->event_waiting = false;
      c->ack_event = true;
      c->ack_seq = c->event_seq;
      schedule(*c);
      break;
    }
    case USB_RESTORE: {
      if (n < 6) return;
      uint32_t fc = get_u32(m + 1);
      if (fc > fc_) fc_ = fc;
      uint8_t count = m[5];
      const size_t end = 6 + size_t(count) * 8;
      if (n >= end + 4 && get_u32(m + end) > fc_ceil_) {
        fc_ceil_ = get_u32(m + end);
        ceil_told_ = false;
      }
      for (size_t k = 0, o = 6; k < count && o + 8 <= n; ++k, o += 8) {
        Collar* c = find(get_u32(m + o), true);
        uint32_t last = get_u32(m + o + 4);
        if (c && (!c->guard.seen || last > c->guard.last)) c->guard.accept(last);
      }
      break;
    }
    default:
      break;
  }
}

void BaseRadio::usb_feed(const uint8_t* bytes, size_t n) {
  for (size_t i = 0; i < n; ++i)
    if (deframer_.feed(bytes[i])) handle_usb(deframer_.data(), deframer_.len());
}

}  // namespace op
