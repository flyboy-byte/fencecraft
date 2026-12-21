#include "base/engine.hpp"

#include <cstdio>
#include <cstring>

#include "op/base_radio.hpp"
#include "op/bytes.hpp"
#include "op/proto.hpp"

using op::get_i16;
using op::get_u16;
using op::get_u32;

namespace opb {

// ---------------------------------------------------------------- JSON out

void JsonOut::raw(const char* s) {
  const size_t k = std::strlen(s);
  if (over || n + k >= cap) { over = true; return; }
  std::memcpy(p + n, s, k);
  n += k;
}
void JsonOut::ch(char c) {
  if (over || n + 1 >= cap) { over = true; return; }
  p[n++] = c;
}
void JsonOut::u(uint64_t v) {
  char b[24];
  std::snprintf(b, sizeof b, "%llu", static_cast<unsigned long long>(v));
  raw(b);
}
void JsonOut::i(int64_t v) {
  char b[24];
  std::snprintf(b, sizeof b, "%lld", static_cast<long long>(v));
  raw(b);
}
void JsonOut::hex(const uint8_t* b, size_t k) {
  static const char d[] = "0123456789abcdef";
  if (over || n + 2 * k >= cap) { over = true; return; }
  for (size_t i = 0; i < k; ++i) {
    p[n++] = d[b[i] >> 4];
    p[n++] = d[b[i] & 15];
  }
}
void JsonOut::key(const char* k) {
  ch('"');
  raw(k);
  raw("\":");
}

void write_msg_json(JsonOut& j, const uint8_t* m, size_t n) {
  if (n >= 20 && m[0] == op::USB_UPLINK) {
    const size_t plen = m[19] <= n - 20 ? m[19] : n - 20;
    const int snr4 = int8_t(m[17]);
    char snr[16];
    const int a = snr4 < 0 ? -snr4 : snr4;  // quarters of a dB, printed as "%.2f" would, with no float printf
    std::snprintf(snr, sizeof snr, "%s%d.%02d", snr4 < 0 ? "-" : "", a / 4, (a % 4) * 25);
    j.raw("{\"kind\":\"uplink\",\"rx_time\":");
    j.u(get_u32(m + 1));
    j.raw(",\"collar\":");
    j.u(get_u32(m + 5));
    j.raw(",\"type\":");
    j.u(m[9]);
    j.raw(",\"flags\":");
    j.u(m[10]);
    j.raw(",\"fc\":");
    j.u(get_u32(m + 11));
    j.raw(",\"rssi\":");
    j.i(get_i16(m + 15));
    j.raw(",\"snr\":");
    j.raw(snr);
    j.raw(",\"via\":");
    j.u(m[18]);
    j.raw(",\"payload\":\"");
    j.hex(m + 20, plen);
    j.raw("\"}");
  } else if (n >= 29 && m[0] == op::USB_BASE_STATUS) {
    static const char* const names[] = {"time", "rx_ok", "rx_bad_auth", "rx_replay", "tx", "usb_dropped", "fc"};
    j.raw("{\"kind\":\"base_status\"");
    for (int i = 0; i < 7; ++i) {
      j.raw(",\"");
      j.raw(names[i]);
      j.raw("\":");
      j.u(get_u32(m + 1 + 4 * i));
    }
    j.ch('}');
  } else if (n >= 9 && m[0] == op::USB_DOWNLINK_ACKED) {
    j.raw("{\"kind\":\"downlink_acked\",\"collar\":");
    j.u(get_u32(m + 1));
    j.raw(",\"group\":");
    j.u(m[5]);
    j.raw(",\"tag\":");
    j.u(get_u16(m + 6));
    j.raw(",\"status\":");
    j.u(m[8]);
    j.ch('}');
  } else {
    j.raw("{\"kind\":\"unknown\",\"type\":");
    j.u(n ? m[0] : 0);
    j.raw(",\"raw\":\"");
    j.hex(m, n);
    j.raw("\"}");
  }
}

// ---------------------------------------------------------------- JSON in (no allocation, enough for the engine's)

namespace {

struct JsonIn {
  const char* p;
  const char* e;
  bool ok = true;
  void ws() {
    while (p < e && (*p == ' ' || *p == '\n' || *p == '\r' || *p == '\t')) ++p;
  }
  bool eat(char c) {
    ws();
    if (p < e && *p == c) { ++p; return true; }
    return false;
  }
  bool fail() { return ok = false; }
  bool str(char* out, size_t max, size_t* len = nullptr) {
    ws();
    if (p >= e || *p != '"') return fail();
    ++p;
    size_t k = 0;
    while (p < e && *p != '"') {
      char c = *p++;
      if (c == '\\') {
        if (p >= e) return fail();
        const char x = *p++;
        c = x == 'n' ? '\n' : x == 't' ? '\t' : x == 'r' ? '\r' : x == 'b' ? '\b' : x == 'f' ? '\f' : x;
        if (x == 'u') {
          if (e - p < 4) return fail();
          p += 4;
          c = '?';
        }
      }
      if (out) {
        if (k + 1 >= max) return fail();
        out[k] = c;
      }
      ++k;
    }
    if (p >= e) return fail();
    ++p;
    if (out) out[k] = 0;
    if (len) *len = k;
    return true;
  }
  bool num(int64_t& v) {
    ws();
    bool neg = false;
    if (p < e && *p == '-') { neg = true; ++p; }
    if (p >= e || *p < '0' || *p > '9') return fail();
    int64_t x = 0;
    while (p < e && *p >= '0' && *p <= '9') x = x * 10 + (*p++ - '0');
    while (p < e && (*p == '.' || *p == 'e' || *p == 'E' || *p == '+' || *p == '-' || (*p >= '0' && *p <= '9'))) ++p;
    v = neg ? -x : x;
    return true;
  }
  bool skip(int depth = 0) {
    ws();
    if (p >= e || depth > 16) return fail();
    const char c = *p;
    if (c == '"') return str(nullptr, 0);
    if (c == '{' || c == '[') {
      const char close = c == '{' ? '}' : ']';
      ++p;
      if (eat(close)) return true;
      for (;;) {
        if (c == '{' && (!str(nullptr, 0) || !eat(':'))) return fail();
        if (!skip(depth + 1)) return false;
        if (eat(',')) continue;
        if (eat(close)) return true;
        return fail();
      }
    }
    const char* s = p;
    while (p < e && *p != ',' && *p != '}' && *p != ']' && *p != ' ' && *p != '\n' && *p != '\r' && *p != '\t') ++p;
    return p > s || fail();
  }
  // Leaves the cursor at the value of `key` in the top-level object.
  bool find(const char* key) {
    if (!eat('{')) return fail();
    if (eat('}')) return false;
    char k[32];
    for (;;) {
      if (!str(k, sizeof k) || !eat(':')) return fail();
      if (!std::strcmp(k, key)) return true;
      if (!skip()) return false;
      if (eat(',')) continue;
      return false;
    }
  }
};

int hexval(char c) {
  return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
}

}  // namespace

bool parse_acked(const char* text, size_t n, uint32_t& acked) {
  JsonIn j{text, text + n};
  int64_t v = 0;
  if (!j.find("acked") || !j.num(v) || v < 0) return false;
  acked = uint32_t(v);
  return true;
}

bool parse_downlinks(const char* text, size_t n, Store& store) {
  constexpr int kMaxKeys = 128;
  struct Key { char name[24]; int16_t blob; };
  static Key keys[kMaxKeys];
  static uint8_t frames[1 + op::BaseRadio::kMaxGroupFrames * (2 + op::kMaxPayload)];
  int nkeys = 0;
  store.begin_downlinks();
  auto bad = [&]() { store.abort_downlinks(); return false; };

  JsonIn j{text, text + n};
  if (j.find("blobs")) {
    if (!j.eat('{')) return bad();
    if (!j.eat('}')) {
      for (;;) {
        if (nkeys >= kMaxKeys) return bad();
        Key& k = keys[nkeys];
        if (!j.str(k.name, sizeof k.name) || !j.eat(':') || !j.eat('[')) return bad();
        size_t off = 1;
        int count = 0;
        if (!j.eat(']')) {
          for (;;) {
            int64_t type = 0;
            char hex[2 * op::kMaxPayload + 2];
            size_t hl = 0;
            if (!j.eat('[') || !j.num(type) || !j.eat(',') || !j.str(hex, sizeof hex, &hl) || !j.eat(']') || hl % 2 ||
                type < 0 || type > 255 || ++count > op::BaseRadio::kMaxGroupFrames)
              return bad();
            frames[off] = uint8_t(type);
            frames[off + 1] = uint8_t(hl / 2);
            for (size_t i = 0; i < hl / 2; ++i) {
              const int hi = hexval(hex[2 * i]), lo = hexval(hex[2 * i + 1]);
              if (hi < 0 || lo < 0) return bad();
              frames[off + 2 + i] = uint8_t(hi << 4 | lo);
            }
            off += 2 + hl / 2;
            if (j.eat(',')) continue;
            if (j.eat(']')) break;
            return bad();
          }
        }
        frames[0] = uint8_t(count);
        const int b = store.add_blob(frames, uint16_t(off));
        if (b < 0) return bad();
        k.blob = int16_t(b);
        ++nkeys;
        if (j.eat(',')) continue;
        if (j.eat('}')) break;
        return bad();
      }
    }
  } else if (!j.ok) {
    return bad();
  }

  j = JsonIn{text, text + n};
  if (j.find("items")) {
    if (!j.eat('[')) return bad();
    if (!j.eat(']')) {
      for (;;) {
        if (!j.eat('{')) return bad();
        DownlinkItem it;
        int blob = -1;
        if (!j.eat('}')) {
          for (;;) {
            char f[16];
            if (!j.str(f, sizeof f) || !j.eat(':')) return bad();
            int64_t v = 0;
            if (!std::strcmp(f, "blob")) {
              char name[24];
              if (!j.str(name, sizeof name)) return bad();
              for (int i = 0; i < nkeys && blob < 0; ++i)
                if (!std::strcmp(keys[i].name, name)) blob = keys[i].blob;
            } else if (!std::strcmp(f, "collar") || !std::strcmp(f, "group") || !std::strcmp(f, "tag") ||
                       !std::strcmp(f, "attempt")) {
              if (!j.num(v) || v < 0) return bad();
              if (f[0] == 'c') it.collar = uint32_t(v);
              else if (f[0] == 'g') it.group = uint8_t(v);
              else if (f[0] == 't') it.tag = uint32_t(v);
              else it.attempt = uint32_t(v);
            } else if (!j.skip()) {
              return bad();
            }
            if (j.eat(',')) continue;
            if (j.eat('}')) break;
            return bad();
          }
        }
        if (blob < 0 || it.group >= op::DG_COUNT) return bad();
        it.blob = uint16_t(blob);
        if (!store.add_item(it)) return bad();
        if (j.eat(',')) continue;
        if (j.eat(']')) break;
        return bad();
      }
    }
  } else if (!j.ok) {
    return bad();
  }
  return true;
}

// ---------------------------------------------------------------- the engine link

void EngineSync::write_stats(JsonOut& j) {
  const Store::Usage u = store_.usage();
  j.raw("{\"backlog\":");
  j.u(store_.backlog());
  j.raw(",\"dropped\":");
  j.u(store_.dropped());
  j.raw(",\"bad_usb_frames\":");
  j.u(agent_.bad_usb_frames());
  j.raw(",\"downlinks_waiting\":");
  j.u(agent_.downlinks_waiting());
  j.raw(",\"base_status\":");
  size_t sn = 0;
  const uint8_t* s = agent_.base_status(sn);
  if (sn) write_msg_json(j, s, sn);
  else j.raw("{}");
  j.raw(",\"radio_connected\":");
  j.raw(radio_connected_ ? "true" : "false");
  j.raw(",\"unconfirmed_events\":");
  j.u(agent_.unconfirmed_events());
  j.raw(",\"downlink_ok\":");
  j.raw(st_.downlink_ok ? "true" : "false");
  j.raw(",\"downlink_http\":");
  j.i(st_.downlink_http);
  j.raw(",\"rejected_states\":");
  j.u(st_.rejected_states);
  j.raw(",\"agent\":\"embedded\",\"store\":{\"keep_used\":");
  j.u(u.keep_used);
  j.raw(",\"keep_total\":");
  j.u(u.keep_total);
  j.raw(",\"routine_used\":");
  j.u(u.routine_used);
  j.raw(",\"routine_total\":");
  j.u(u.routine_total);
  j.raw(",\"checkpoints\":");
  j.u(u.checkpoints);
  j.raw(",\"sectors_erased\":");
  j.u(u.sectors_erased);
  j.raw("}}");
}

size_t EngineSync::build_batch(uint32_t& last, int& count, bool& full) {
  constexpr size_t kItemRoom = 420, kTail = 64;  // the largest item as JSON; the closing brackets
  // A batch cut short by the buffer leaves room for up to 50 early events, or a quarter of the buffer.
  const size_t early_room = out_size_ / 4 < 50 * kItemRoom ? out_size_ / 4 : 50 * kItemRoom;
  JsonOut j{out_, out_size_};
  j.raw("{\"store_id\":\"");
  j.hex(store_.store_id(), 16);
  j.raw("\",\"stats\":");
  write_stats(j);
  j.raw(",\"items\":[");
  count = 0;
  full = false;
  store_.peek(kBatch, [&](uint32_t seq, const uint8_t* m, size_t n) {
    if (j.left() < kItemRoom + kTail + early_room) {
      full = true;
      return false;
    }
    if (count) j.ch(',');
    j.raw("{\"seq\":");
    j.u(seq);
    j.raw(",\"msg\":");
    write_msg_json(j, m, n);
    j.ch('}');
    last = seq;
    ++count;
    return true;
  });
  if (count == kBatch) full = true;
  j.ch(']');
  if (full && count) {  // a backlog: fresh events go along now, not after it drains (Codex #95)
    j.raw(",\"early\":[");
    int e = 0;
    store_.events_after(last, 50, [&](uint32_t seq, const uint8_t* m, size_t n) {
      if (j.left() < kItemRoom + kTail) return false;
      if (e++) j.ch(',');
      j.raw("{\"seq\":");
      j.u(seq);
      j.raw(",\"msg\":");
      write_msg_json(j, m, n);
      j.ch('}');
      return true;
    });
    j.ch(']');
  }
  j.ch('}');
  return j.over ? 0 : j.n;
}

void EngineSync::begin_upload(uint64_t now) {
  kicked_ = false;  // this batch carries everything stored so far
  const size_t len = build_batch(batch_last_, batch_count_, batch_full_);
  if (len && t_.start("POST", "/api/agent/ingest", nullptr, out_, len, in_, in_size_)) pending_ = UPLOAD;
  else upload_done(false, Transport::Response(), now);
}

void EngineSync::upload_done(bool ok, const Transport::Response& r, uint64_t now) {
  uint32_t acked = 0;
  ok = ok && r.status >= 200 && r.status < 300 && parse_acked(in_, r.len, acked);
  st_.upload_http = r.status;
  st_.upload_ok = ok;
  failing_ = !ok;
  if (!ok) {
    ++st_.upload_failures;
    up_due_ = now + up_backoff_;
    up_backoff_ = up_backoff_ * 2 > kMaxBackoffMs ? kMaxBackoffMs : up_backoff_ * 2;
    return;
  }
  ++st_.uploads;
  st_.items_sent += uint32_t(batch_count_);
  st_.last_upload_ms = now;
  up_backoff_ = 1000;
  // The engine applied everything up to `acked` and keeps that per store id, so a repeat is harmless.
  if (batch_count_) store_.delete_through(acked < batch_last_ ? acked : batch_last_);
  up_due_ = batch_full_ ? now : kicked_ ? now + kBurstMs : now + kHeartbeatMs;
}

void EngineSync::begin_poll(uint64_t now) {
  ++st_.polls;
  if (t_.start("GET", "/api/agent/downlinks", etag_[0] ? etag_ : nullptr, nullptr, 0, in_, in_size_)) pending_ = DOWNLINKS;
  else poll_done(false, Transport::Response(), now);
}

void EngineSync::poll_done(bool ok, const Transport::Response& r, uint64_t now) {
  st_.downlink_http = r.status;
  st_.downlink_ok = false;
  ok = ok && (r.status == 200 || (r.status == 304 && etag_[0] && st_.downlink_updates));
  if (ok && r.status == 200) {
    if (r.len >= in_size_ || !parse_downlinks(in_, r.len, store_)) {
      ++st_.rejected_states;  // retain the last applied state and the regular poll cadence
      dl_due_ = now + kDownlinkPollMs;
      return;
    } else if (agent_.apply_downlinks()) {
      ++st_.downlink_updates;
      std::snprintf(etag_, sizeof etag_, "%s", r.etag);
    } else {
      ok = false;  // the store couldn't keep it: try again
    }
  }
  if (ok) {
    st_.downlink_ok = true;
    st_.last_downlink_ms = now;
    dl_backoff_ = 1000;
    dl_due_ = now + kDownlinkPollMs;
  } else {
    ++st_.poll_failures;
    dl_due_ = now + dl_backoff_;
    dl_backoff_ = dl_backoff_ * 2 > kMaxBackoffMs ? kMaxBackoffMs : dl_backoff_ * 2;
  }
}

uint64_t EngineSync::step(uint64_t now) {
  if (agent_.take_stored()) kick(now);
  if (pending_ == NONE) {
    if (now >= dl_due_) begin_poll(now);
    else if (now >= up_due_) begin_upload(now);
  }
  if (pending_ != NONE) {
    Transport::Response r;
    const Transport::Poll p = t_.poll(r);
    if (p == Transport::BUSY) return now + kInFlightMs;
    st_.http_tx_bytes += r.http_tx_bytes;
    st_.http_rx_bytes += r.http_rx_bytes;
    if (p == Transport::DONE) st_.last_answer_ms = now;
    const Pending was = pending_;
    pending_ = NONE;
    if (was == UPLOAD) {
      upload_done(p == Transport::DONE, r, now);
      // Both routes were unreachable. On the first valid upload, check for a fence change
      // before draining the rest of the outbox. A reachable server rejecting GETs keeps its backoff.
      if (lost_upload_ && lost_poll_ && !failing_) dl_due_ = now;
      lost_upload_ = p == Transport::FAILED;
    } else {
      lost_poll_ = p == Transport::FAILED;
      poll_done(p == Transport::DONE, r, now);
    }
  }
  return up_due_ < dl_due_ ? up_due_ : dl_due_;
}

}  // namespace opb
