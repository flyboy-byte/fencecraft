#include "base/agent.hpp"

#include <cstring>

#include "op/bytes.hpp"
#include "op/proto.hpp"

using op::get_u16;
using op::get_u32;
using op::put_u16;
using op::put_u32;

namespace opb {

void Agent::send(const uint8_t* msg, size_t n) {
  static uint8_t out[op::kUsbMaxMsg + op::kUsbMaxMsg / 254 + 8];
  const size_t k = op::usb_encode(msg, n, out);
  if (k) radio_.write(out, k);
}

void Agent::send_time(uint32_t utc_s) {
  if (!utc_s) return;  // no clock yet (no network time, no RTC): the radio keeps its own
  time_sent_ = utc_s;
  uint8_t m[5] = {op::USB_SET_TIME};
  put_u32(m + 1, utc_s);
  send(m, sizeof m);
}

// usb_restore() in opcodec: one message per 200 collars, each carrying the base counter and the ceiling.
void Agent::send_restore(uint32_t base_fc, bool with_collars, uint32_t ceiling) {
  static uint8_t m[6 + 200 * 8 + 4];
  const int total = with_collars ? store_.collar_count() : 0;
  int k = 0;
  do {
    const int part = total - k < 200 ? total - k : 200;
    m[0] = op::USB_RESTORE;
    put_u32(m + 1, base_fc);
    m[5] = uint8_t(part);
    for (int i = 0; i < part; ++i) {
      put_u32(m + 6 + 8 * i, store_.collar_id(k + i));
      put_u32(m + 10 + 8 * i, store_.collar_fc(k + i));
    }
    put_u32(m + 6 + 8 * part, ceiling);
    send(m, size_t(10 + 8 * part));
    k += part;
  } while (k < total);
}

void Agent::send_downlink(int i) {
  static uint8_t m[op::kUsbMaxMsg];  // longer ones are refused below
  const DownlinkItem& it = store_.item(i);
  const uint16_t len = store_.blob_len(it.blob);  // the frame count, then each frame's type, length and payload
  if (8 + size_t(len) > op::kUsbMaxMsg) return;
  m[0] = op::USB_DOWNLINK;
  put_u32(m + 1, it.collar);
  m[5] = it.group;
  put_u16(m + 6, uint16_t(it.tag));
  std::memcpy(m + 8, store_.blob_data(it.blob), len);
  send(m, 8 + size_t(len));
}

void Agent::radio_connected(uint32_t utc_s) {
  deframer_ = op::UsbDeframer();
  restore_radio(utc_s);
}

void Agent::restore_radio(uint32_t utc_s) {
  send_time(utc_s);
  // Codex audit R1 (2026-12-02), as core.py: reserve a fresh counter range on disk first, so two restarts in a row
  // can never hand the radio the same start twice; always, even on a new store.
  uint32_t start = store_.meta(Store::META_BASE_FC) + kFcMargin;
  if (store_.meta(Store::META_RESERVED) > start) start = store_.meta(Store::META_RESERVED);
  if (!store_.set_meta(Store::META_RESERVED, start + kFcRange) || !store_.sync()) return;  // nothing safe to give
  send_restore(start, true, start + kFcRange);
  for (int i = 0; i < store_.item_count(); ++i)
    if (!(store_.item(i).flags & DL_ACKED)) send_downlink(i);
}

void Agent::radio_bytes(const uint8_t* data, size_t n, uint32_t utc_s) {
  struct Confirm { uint32_t collar; uint16_t seq; };
  static Confirm confirm[64];
  int nconfirm = 0;
  bool stored = false;
  uint32_t more = 0;  // a new counter ceiling to give the radio
  bool synced = true, restarted = false;
  for (size_t i = 0; i < n; ++i) {
    if (!deframer_.feed(data[i])) continue;
    const uint8_t* m = deframer_.data();
    const size_t len = deframer_.len();
    if (!len) continue;
    heard_ = true;
    bool event = false;
    uint32_t collar = 0;
    uint16_t seq = 0;
    if (m[0] == op::USB_UPLINK && len >= 20) {
      const uint8_t type = m[9], flags = m[10], plen = m[19];
      if (type == op::MT_EVENT && (flags & op::F_ACK_REQ) && plen >= 8 && len >= 20 + size_t(plen)) {
        event = true;
        collar = get_u32(m + 5);
        seq = get_u16(m + 20 + 6);
      }
    } else if (m[0] == op::USB_BASE_STATUS && len >= 29) {
      std::memcpy(status_, m, 29);
      status_n_ = 29;
      const uint32_t fc = get_u32(m + 25);
      const uint32_t reserved = store_.meta(Store::META_RESERVED);
      // A counter below one already seen: the radio restarted on its own. Over USB the port reopening says so; over
      // a UART (two-chip base) only this does. It needs its counters and downlinks back.
      if (fc < store_.meta(Store::META_BASE_FC)) restarted = true;
      else if (reserved && fc + kFcLow >= reserved) {
        more = (reserved > fc ? reserved : fc) + kFcRange;
        if (!store_.set_meta(Store::META_RESERVED, more)) more = 0;
      }
    } else if (m[0] != op::USB_DOWNLINK_ACKED || len < 9) {
      continue;  // unknown: not kept (as core.py)
    }
    if (!store_.push(m, len)) {
      if (event) ++unconfirmed_;  // not stored: the collar keeps it and sends it again
      continue;
    }
    stored = true;
    if (event && nconfirm < 64) confirm[nconfirm++] = {collar, seq};
  }
  if (stored || more) synced = store_.sync();  // one sync per read, like core.py's one commit
  if (!synced) {
    unconfirmed_ += uint32_t(nconfirm);
    return;  // nothing is known to be durable: confirm nothing, give no counters
  }
  if (restarted) restore_radio(utc_s);
  else if (more) send_restore(0, false, more);
  // Only now is it safe to let the radio ACK the collar.
  for (int i = 0; i < nconfirm; ++i) {
    uint8_t c[7] = {op::USB_EVENT_STORED};
    put_u32(c + 1, confirm[i].collar);
    put_u16(c + 5, confirm[i].seq);
    send(c, sizeof c);
  }
  if (stored) stored_ = true;
  (void)utc_s;
}

void Agent::poll(uint64_t now_ms, uint32_t utc_s) {
  // The first clock (a board learns the time from the engine's replies), then hourly: the radio counts on its own
  // crystal between syncs (Codex #92 F1); this bounds the drift.
  if (utc_s && (!time_sent_ || utc_s >= time_sent_ + kTimeResyncS)) send_time(utc_s);
  if (now_ms >= last_retry_ms_ + kRetryFullMs) {
    last_retry_ms_ = now_ms;
    for (int i = 0; i < store_.item_count(); ++i) {
      const DownlinkItem& it = store_.item(i);
      if ((it.flags & DL_FULL) && !(it.flags & DL_ACKED)) send_downlink(i);
    }
  }
}

bool Agent::check_radio(uint64_t now_ms) {
  if (heard_) {
    heard_ = false;
    heard_ms_ = now_ms;
  }
  if (now_ms >= heard_ms_ + kPingMs && now_ms >= ping_ms_ + kPingMs) {
    ping_ms_ = now_ms;
    const uint8_t ping = op::USB_PING;
    send(&ping, 1);
  }
  return now_ms < heard_ms_ + kRadioQuietMs;
}

bool Agent::apply_downlinks() {
  // Staged items refer to staged blobs; compare each with what the store holds now (tag, frames, attempt: F4).
  struct Clear { uint32_t collar; uint8_t group; };
  static Clear clear[Store::kMaxItems];
  static bool wanted[Store::kMaxItems];
  static bool resend[Store::kMaxItems];
  int nclear = 0;
  const int n_new = store_.staged_items();
  for (int i = 0; i < store_.item_count(); ++i) wanted[i] = false;
  for (int k = 0; k < n_new; ++k) {
    DownlinkItem& it = store_.staged_item(k);
    const int old = store_.find_item(it.collar, it.group);
    resend[k] = true;
    it.flags = 0;
    if (old >= 0) {
      wanted[old] = true;
      const DownlinkItem& o = store_.item(old);
      if (o.tag == it.tag && o.attempt == it.attempt && store_.blob_len(o.blob) == store_.staged_blob_len(it.blob) &&
          !std::memcmp(store_.blob_data(o.blob), store_.staged_blob_data(it.blob), store_.blob_len(o.blob))) {
        it.flags = o.flags;  // unchanged: keep whether it was delivered
        resend[k] = false;
      }
    }
  }
  for (int i = 0; i < store_.item_count(); ++i)
    if (!wanted[i]) clear[nclear++] = {store_.item(i).collar, store_.item(i).group};
  if (!store_.commit_downlinks()) return false;
  for (int i = 0; i < nclear; ++i) {
    uint8_t m[6] = {op::USB_CLEAR};
    put_u32(m + 1, clear[i].collar);
    m[5] = clear[i].group;
    send(m, sizeof m);
  }
  for (int k = 0; k < n_new; ++k)
    if (resend[k]) send_downlink(k);
  return true;
}

uint32_t Agent::downlinks_waiting() {
  uint32_t n = 0;
  for (int i = 0; i < store_.item_count(); ++i) n += !(store_.item(i).flags & DL_ACKED);
  return n;
}

}  // namespace opb
