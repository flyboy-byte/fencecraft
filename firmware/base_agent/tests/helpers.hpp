// Shared pieces for the standalone-base tests: radio messages, an in-process radio, a fake engine.
#pragma once
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>

#include "base/agent.hpp"
#include "base/engine.hpp"
#include "base/ram_flash.hpp"
#include "base/store.hpp"
#include "op/base_radio.hpp"
#include "op/bytes.hpp"
#include "op/crypto.hpp"
#include "op/proto.hpp"

namespace th {

using Bytes = std::vector<uint8_t>;

// A USB_UPLINK message as op::BaseRadio forwards it.
inline Bytes uplink(uint32_t collar, uint8_t type, uint32_t fc, uint32_t rx_time, const Bytes& payload,
                    uint8_t flags = 0) {
  Bytes m(20 + payload.size());
  m[0] = op::USB_UPLINK;
  op::put_u32(&m[1], rx_time);
  op::put_u32(&m[5], collar);
  m[9] = type;
  m[10] = flags;
  op::put_u32(&m[11], fc);
  op::put_i16(&m[15], -97);
  m[17] = uint8_t(int8_t(-10));
  m[18] = 0;
  m[19] = uint8_t(payload.size());
  if (!payload.empty()) std::memcpy(&m[20], payload.data(), payload.size());
  return m;
}
inline Bytes status_msg(uint32_t collar, uint32_t fc, uint32_t t) { return uplink(collar, op::MT_STATUS, fc, t, Bytes(28, 0x11)); }
inline Bytes event_payload(uint16_t seq, uint32_t t) {
  op::Event e;
  e.time_s = t;
  e.code = 1;
  e.seq = seq;
  Bytes p(op::Event::kLen);
  e.encode(p.data());
  return p;
}
inline Bytes event_msg(uint32_t collar, uint32_t fc, uint16_t seq, uint32_t t) {
  return uplink(collar, op::MT_EVENT, fc, t, event_payload(seq, t), op::F_ACK_REQ);
}
inline Bytes base_status(uint32_t fc) {
  Bytes m(29, 0);
  m[0] = op::USB_BASE_STATUS;
  op::put_u32(&m[25], fc);
  return m;
}
inline Bytes downlink_acked(uint32_t collar, uint8_t group, uint16_t tag, uint8_t status) {
  Bytes m(9);
  m[0] = op::USB_DOWNLINK_ACKED;
  op::put_u32(&m[1], collar);
  m[5] = group;
  op::put_u16(&m[6], tag);
  m[8] = status;
  return m;
}
inline Bytes frame(const Bytes& msg) {  // COBS + CRC16 + 0, as on the USB link
  Bytes out(msg.size() + msg.size() / 254 + 8);
  out.resize(op::usb_encode(msg.data(), msg.size(), out.data()));
  return out;
}
inline Bytes cat(std::initializer_list<Bytes> parts) {
  Bytes out;
  for (auto& p : parts) out.insert(out.end(), p.begin(), p.end());
  return out;
}
inline std::vector<Bytes> deframe(const Bytes& wire) {
  op::UsbDeframer d;
  std::vector<Bytes> out;
  for (uint8_t b : wire)
    if (d.feed(b)) out.emplace_back(d.data(), d.data() + d.len());
  return out;
}

// What the agent sent to its radio.
struct RecordingRadio : opb::RadioLink {
  Bytes wire;
  void write(const uint8_t* b, size_t n) override { wire.insert(wire.end(), b, b + n); }
  std::vector<Bytes> take() {
    auto m = deframe(wire);
    wire.clear();
    return m;
  }
};

// op::BaseRadio in the same process: what a single-chip base would run.
struct LocalRadio : opb::RadioLink {
  op::BaseRadio* base;
  void write(const uint8_t* b, size_t n) override { base->usb_feed(b, n); }
};

// The engine's side of POST /api/agent/ingest and GET /api/agent/downlinks, with the same per-store bookkeeping as
// server/engine/ingest.py: a store id and the last sequence applied.
struct FakeEngine : opb::Transport {
  enum Mode { UP, DOWN, LOSE_REPLY };
  Mode mode = UP;
  int lose_next = 0;  // replies to drop after applying (a lost acknowledgement)
  std::string store_id;
  uint32_t last_seq = 0;
  std::map<uint32_t, std::string> applied;  // seq -> msg JSON
  std::map<uint32_t, int> times;            // seq -> how often applied (must stay 1)
  std::vector<std::string> bodies;
  std::string downlinks = "{\"blobs\":{},\"items\":[],\"type\":\"downlinks\"}";
  std::string etag = "\"0\"";
  int gets = 0, not_modified = 0;

  static uint32_t num_after(const std::string& s, size_t at) { return uint32_t(std::strtoul(s.c_str() + at, nullptr, 10)); }

  // Answers at once: start() does the work, poll() hands over the result.
  bool ok_ = false;
  Response last_;
  bool start(const char* method, const char* path, const char* inm, const char* body, size_t n, char* resp,
             size_t max) override {
    last_ = Response();
    ok_ = request(method, path, inm, body, n, resp, max, last_);
    return true;
  }
  Poll poll(Response& out) override {
    out = last_;
    return ok_ ? DONE : FAILED;
  }
  bool request(const char* method, const char* path, const char* inm, const char* body, size_t n, char* resp,
               size_t max, Response& out) {
    if (mode == DOWN) return false;
    std::string reply;
    if (!std::strcmp(method, "GET")) {
      ++gets;
      if (inm && etag == inm) {
        ++not_modified;
        out.status = 304;
        out.len = 0;
        std::snprintf(out.etag, sizeof out.etag, "%s", etag.c_str());
        return true;
      }
      reply = downlinks;
      std::snprintf(out.etag, sizeof out.etag, "%s", etag.c_str());
    } else {
      std::string b(body, n);
      bodies.push_back(b);
      const size_t sid = b.find("\"store_id\":\"") + 12;
      const std::string id = b.substr(sid, 32);
      uint32_t done = id == store_id ? last_seq : 0;
      // The items array holds no other brackets: messages have none.
      const size_t a = b.find("\"items\":[") + 9, e = b.find(']', a);
      const std::string items = b.substr(a, e - a);
      for (size_t at = items.find("{\"seq\":"); at != std::string::npos;) {
        const size_t next = items.find("{\"seq\":", at + 1);
        const uint32_t seq = num_after(items, at + 7);
        if (seq > done) {
          const size_t m = items.find("\"msg\":", at) + 6;
          applied[seq] = items.substr(m, (next == std::string::npos ? items.size() : next) - m);
          ++times[seq];
        }
        done = seq > done ? seq : done;
        at = next;
      }
      store_id = id;
      last_seq = done;
      reply = "{\"acked\":" + std::to_string(done) + "}";
      if (lose_next > 0) {
        --lose_next;
        return false;  // applied, but the reply never arrived
      }
    }
    out.status = 200;
    out.len = reply.size() < max ? reply.size() : max;
    std::memcpy(resp, reply.data(), out.len);
    return true;
  }
};

}  // namespace th
