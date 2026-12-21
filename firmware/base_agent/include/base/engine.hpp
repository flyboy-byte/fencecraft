// The base's link to the engine, the embedded counterpart of base/agent/main.py's upload loop. Same contract:
//   POST /api/agent/ingest {"store_id", "stats", "items": [{"seq", "msg"}], "early": [...]} -> {"acked": n}
// and the engine's downlink state, fetched with GET /api/agent/downlinks (the same JSON the WebSocket pushes, with an
// ETag), because a cellular modem's HTTP client and a solar budget suit a request every 15 s better than an open socket.
// Only HTTP(S) and the agent token: the transport (modem AT commands, ESP-IDF, a POSIX socket) supplies both.
#pragma once
#include <cstddef>
#include <cstdint>

#include "base/agent.hpp"
#include "base/store.hpp"

namespace opb {

class Transport {
 public:
  struct Response {
    int status = 0;
    size_t len = 0;
    char etag[80] = {0};
    // HTTP headers and body bytes accepted by or read from the socket, including partial exchanges.
    size_t http_tx_bytes = 0, http_rx_bytes = 0;
  };
  enum Poll { BUSY, DONE, FAILED };
  virtual ~Transport() = default;
  // Starts one request; the transport adds the engine's address and the agent token. It must not block for the
  // network: the radio's messages keep being stored and confirmed meanwhile (a collar's event waits about a second
  // for its ACK). Every pointer stays valid until poll() returns DONE or FAILED. false: it couldn't start (a failure).
  virtual bool start(const char* method, const char* path, const char* if_none_match, const char* body,
                     size_t body_len, char* resp, size_t resp_max) = 0;
  // BUSY while in flight. FAILED: no answer arrived, so nothing is known about whether the engine received it (the
  // next upload repeats it and the engine drops what it has).
  virtual Poll poll(Response& out) = 0;
};

// A JSON writer into a fixed buffer; overflow is sticky and checked once at the end.
struct JsonOut {
  char* p;
  size_t cap, n = 0;
  bool over = false;
  void raw(const char* s);
  void ch(char c);
  void u(uint64_t v);
  void i(int64_t v);
  void hex(const uint8_t* b, size_t n);
  void key(const char* k);  // "k":
  size_t left() const { return over ? 0 : cap - n; }
};
// One radio message as opcodec.usb_parse() writes it, so the engine can't tell this base from the Pi's.
void write_msg_json(JsonOut& j, const uint8_t* m, size_t n);
// The engine's downlink state into the store's staging area. false: unreadable or too big (nothing staged).
bool parse_downlinks(const char* text, size_t n, Store& store);
// The number after "acked" in the engine's reply.
bool parse_acked(const char* text, size_t n, uint32_t& acked);

class EngineSync {
 public:
  static constexpr int kBatch = 500;  // as main.py
  static constexpr uint64_t kHeartbeatMs = 15000, kDownlinkPollMs = 15000, kMaxBackoffMs = 30000, kBurstMs = 200,
                            kInFlightMs = 20;  // how often to check a request in flight

  EngineSync(Store& store, Agent& agent, Transport& t, char* out, size_t out_size, char* in, size_t in_size)
      : store_(store), agent_(agent), t_(t), out_(out), out_size_(out_size), in_(in), in_size_(in_size) {}

  // Starts a request if one is due, or checks the one in flight; returns when it next wants to run.
  uint64_t step(uint64_t now_ms);
  bool busy() const { return pending_ != NONE; }
  // New records: upload soon, unless the engine is failing (then the backoff stands, as main.py's sleep does).
  // Records that arrive while an upload is in flight go up right after it, not at the next heartbeat.
  void kick(uint64_t now_ms) {
    kicked_ = true;
    if (!failing_ && up_due_ > now_ms + kBurstMs) up_due_ = now_ms + kBurstMs;
  }
  void set_radio_connected(bool c) { radio_connected_ = c; }

  struct Stats {
    uint32_t uploads = 0, upload_failures = 0, items_sent = 0, polls = 0, poll_failures = 0, downlink_updates = 0,
             rejected_states = 0;
    uint64_t last_downlink_ms = 0;
    bool upload_ok = false, downlink_ok = false;
    int upload_http = 0, downlink_http = 0;
    // A successful heartbeat alone cannot validate firmware that cannot receive fences.
    bool ready_for_update(uint64_t now, bool radio_live) const {
      return radio_live && upload_ok && downlink_ok && now - last_upload_ms <= 2 * kHeartbeatMs &&
             now - last_downlink_ms <= 2 * kDownlinkPollMs;
    }
    uint64_t last_upload_ms = 0, last_answer_ms = 0;  // any HTTP answer, even an error, proves the link works
    uint64_t http_tx_bytes = 0, http_rx_bytes = 0;
  };
  const Stats& stats() const { return st_; }

 private:
  enum Pending { NONE, UPLOAD, DOWNLINKS };
  void begin_upload(uint64_t now_ms);
  void begin_poll(uint64_t now_ms);
  void upload_done(bool ok, const Transport::Response& r, uint64_t now_ms);
  void poll_done(bool ok, const Transport::Response& r, uint64_t now_ms);
  size_t build_batch(uint32_t& last_seq, int& count, bool& full);
  void write_stats(JsonOut& j);

  Store& store_;
  Agent& agent_;
  Transport& t_;
  char* out_;
  size_t out_size_;
  char* in_;
  size_t in_size_;
  uint64_t up_due_ = 0, dl_due_ = 0, up_backoff_ = 1000, dl_backoff_ = 1000;
  bool radio_connected_ = false, failing_ = false, batch_full_ = false, kicked_ = false;
  bool lost_poll_ = false, lost_upload_ = false;
  Pending pending_ = NONE;
  uint32_t batch_last_ = 0;
  int batch_count_ = 0;
  char etag_[80] = {0};
  Stats st_;
};

}  // namespace opb
