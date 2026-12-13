// fcbase: the standalone base's code on a Linux host, for development without hardware. The flash is a file (same
// NOR rules as a chip), the radio is a TCP port speaking the base radio's USB stream (the simulator's --base-port, or
// any op::BaseRadio), and the engine is plain HTTP. On a board these three become the chip's flash, a UART or the
// radio itself, and the modem's HTTP client; Store, Agent and EngineSync stay as they are.
//
//   fcbase --flash runs/base.img --radio tcp://127.0.0.1:7700 --engine http://127.0.0.1:8800     (OP_AGENT_TOKEN set)
//   fcbase --sizes      RAM the portable parts take on this host
#include <arpa/inet.h>
#include <fcntl.h>
#include <netdb.h>
#include <poll.h>
#include <signal.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#include "base/agent.hpp"
#include "base/engine.hpp"
#include "base/store.hpp"

using namespace opb;

namespace {

volatile sig_atomic_t g_stop = 0;

uint64_t now_ms() {
  using namespace std::chrono;
  return uint64_t(duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count());
}

// NOR flash in a file: program ANDs, erase writes 0xFF, sync is fdatasync.
class FileFlash : public Flash {
 public:
  bool open(const char* path, uint32_t sectors) {
    n_ = sectors;
    fd_ = ::open(path, O_RDWR | O_CREAT, 0600);
    if (fd_ < 0) return false;
    struct stat st;
    if (fstat(fd_, &st) || uint64_t(st.st_size) != uint64_t(ss_) * n_) {
      if (st.st_size != 0) {
        std::fprintf(stderr, "%s is %lld bytes, not %u: wrong --flash-mb?\n", path, (long long)st.st_size, ss_ * n_);
        return false;
      }
      std::vector<uint8_t> ff(ss_, 0xFF);
      for (uint32_t i = 0; i < n_; ++i)
        if (pwrite(fd_, ff.data(), ss_, off_t(i) * ss_) != ssize_t(ss_)) return false;
      fdatasync(fd_);
    }
    return true;
  }
  uint32_t sector_size() const override { return ss_; }
  uint32_t sector_count() const override { return n_; }
  bool read(uint32_t addr, void* out, size_t n) override { return pread(fd_, out, n, addr) == ssize_t(n); }
  bool program(uint32_t addr, const void* data, size_t n) override {
    std::vector<uint8_t> cur(n);
    if (pread(fd_, cur.data(), n, addr) != ssize_t(n)) return false;
    const auto* p = static_cast<const uint8_t*>(data);
    for (size_t i = 0; i < n; ++i) cur[i] &= p[i];
    return pwrite(fd_, cur.data(), n, addr) == ssize_t(n);
  }
  bool erase(uint32_t sector) override {
    std::vector<uint8_t> ff(ss_, 0xFF);
    return pwrite(fd_, ff.data(), ss_, off_t(sector) * ss_) == ssize_t(ss_);
  }
  bool sync() override { return fdatasync(fd_) == 0; }

 private:
  int fd_ = -1;
  uint32_t ss_ = 4096, n_ = 0;
};

bool split_url(const std::string& url, const char* scheme, std::string& host, std::string& port, std::string& path) {
  const std::string s = scheme;
  if (url.compare(0, s.size(), s)) return false;
  std::string rest = url.substr(s.size());
  const size_t slash = rest.find('/');
  path = slash == std::string::npos ? "" : rest.substr(slash);
  if (!path.empty() && path.back() == '/') path.pop_back();
  rest = rest.substr(0, slash);
  const size_t colon = rest.rfind(':');
  if (colon == std::string::npos) return false;
  host = rest.substr(0, colon);
  port = rest.substr(colon + 1);
  return !host.empty() && !port.empty();
}

int connect_tcp(const std::string& host, const std::string& port, int timeout_s) {
  addrinfo hints{}, *res = nullptr;
  hints.ai_socktype = SOCK_STREAM;
  if (getaddrinfo(host.c_str(), port.c_str(), &hints, &res)) return -1;
  int fd = -1;
  for (addrinfo* a = res; a && fd < 0; a = a->ai_next) {
    fd = socket(a->ai_family, a->ai_socktype, a->ai_protocol);
    if (fd < 0) continue;
    timeval tv{timeout_s, 0};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
    setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof tv);
    if (connect(fd, a->ai_addr, a->ai_addrlen)) {
      close(fd);
      fd = -1;
    }
  }
  freeaddrinfo(res);
  return fd;
}

bool send_all(int fd, const char* p, size_t n) {
  while (n) {
    const ssize_t k = send(fd, p, n, MSG_NOSIGNAL);
    if (k <= 0) return false;
    p += k;
    n -= size_t(k);
  }
  return true;
}

// HTTP/1.1, one connection per request, on its own thread so the radio is served meanwhile (as a modem's AT
// commands or an RTOS task would be on a board). Plain HTTP only: a board's modem or TLS stack does HTTPS.
class PosixHttp : public Transport {
 public:
  PosixHttp(std::string host, std::string port, std::string prefix, std::string token)
      : host_(std::move(host)), port_(std::move(port)), prefix_(std::move(prefix)), token_(std::move(token)) {}
  ~PosixHttp() override {
    if (th_.joinable()) th_.join();
  }
  bool start(const char* method, const char* path, const char* inm, const char* body, size_t n, char* resp,
             size_t max) override {
    if (th_.joinable()) return false;
    state_ = BUSY;
    th_ = std::thread([=, m = std::string(method), p = std::string(path), e = std::string(inm ? inm : "")] {
      Response r;
      const bool ok = request(m.c_str(), p.c_str(), inm ? e.c_str() : nullptr, body, n, resp, max, r);
      result_ = r;
      state_ = ok ? DONE : FAILED;
    });
    return true;
  }
  Poll poll(Response& out) override {
    const Poll p = state_;
    if (p == BUSY) return BUSY;
    th_.join();
    out = result_;
    return p;
  }

 private:
  bool request(const char* method, const char* path, const char* inm, const char* body, size_t n, char* resp,
               size_t max, Response& out) {
    const int fd = connect_tcp(host_, port_, 10);
    if (fd < 0) return false;
    std::string h = std::string(method) + " " + prefix_ + path + " HTTP/1.1\r\nHost: " + host_ + ":" + port_ +
                    "\r\nAuthorization: Bearer " + token_ + "\r\nAccept: application/json\r\nConnection: close\r\n";
    if (inm) h += std::string("If-None-Match: ") + inm + "\r\n";
    if (body) h += "Content-Type: application/json\r\nContent-Length: " + std::to_string(n) + "\r\n";
    h += "\r\n";
    std::string got;
    bool ok = send_all(fd, h.data(), h.size()) && (!body || send_all(fd, body, n));
    char buf[8192];
    while (ok) {
      const ssize_t k = recv(fd, buf, sizeof buf, 0);
      if (k < 0) ok = false;
      if (k <= 0) break;
      got.append(buf, size_t(k));
    }
    close(fd);
    const size_t end = got.find("\r\n\r\n");
    if (!ok || end == std::string::npos || got.compare(0, 9, "HTTP/1.1 ")) return false;
    out.status = std::atoi(got.c_str() + 9);
    std::string head = got.substr(0, end), payload = got.substr(end + 4);
    for (auto& c : head) c = char(std::tolower(c));
    out.etag[0] = 0;
    if (size_t e = head.find("\r\netag: "); e != std::string::npos) {
      const size_t s = e + 8, eol = head.find("\r\n", s);
      std::snprintf(out.etag, sizeof out.etag, "%s", got.substr(s, eol - s).c_str());  // original case
    }
    if (head.find("transfer-encoding: chunked") != std::string::npos) {
      std::string plain;
      for (size_t at = 0;;) {
        const size_t eol = payload.find("\r\n", at);
        if (eol == std::string::npos) return false;
        const size_t len = std::strtoul(payload.c_str() + at, nullptr, 16);
        if (!len) break;
        plain.append(payload, eol + 2, len);
        at = eol + 2 + len + 2;
      }
      payload.swap(plain);
    }
    out.len = payload.size() < max ? payload.size() : max;
    std::memcpy(resp, payload.data(), out.len);
    if (payload.size() >= max) out.len = max;  // too big: EngineSync rejects it
    return true;
  }

  std::string host_, port_, prefix_, token_;
  std::thread th_;
  std::atomic<Poll> state_{DONE};
  Response result_;
};

// The radio's byte stream over TCP (the simulator's --base-port). On a board: a UART, or op::BaseRadio itself.
class TcpRadio : public RadioLink {
 public:
  int fd = -1;
  void write(const uint8_t* b, size_t n) override {
    if (fd >= 0 && !send_all(fd, reinterpret_cast<const char*>(b), n)) drop();
  }
  void drop() {
    if (fd >= 0) close(fd);
    fd = -1;
  }
};

void sizes() {
  std::printf("RAM on this host (64-bit; a 32-bit MCU is about the same, the tables are fixed arrays):\n");
  std::printf("  Store       %7zu bytes  (outbox index, counters, downlink state + its staging copy)\n", sizeof(Store));
  std::printf("  Agent       %7zu bytes\n", sizeof(Agent));
  std::printf("  EngineSync  %7zu bytes  + the two HTTP buffers the platform gives it\n", sizeof(EngineSync));
  std::printf("  BaseRadio   %7zu bytes  (only on a single-chip base: radio and agent together)\n", sizeof(op::BaseRadio));
}

}  // namespace

int main(int argc, char** argv) {
  std::string flash_path, radio_url, engine_url;
  uint32_t flash_mb = 2, status_every = 60;
  for (int i = 1; i < argc; ++i) {
    const std::string a = argv[i];
    auto val = [&]() { return i + 1 < argc ? std::string(argv[++i]) : std::string(); };
    if (a == "--flash") flash_path = val();
    else if (a == "--flash-mb") flash_mb = uint32_t(std::atoi(val().c_str()));
    else if (a == "--radio") radio_url = val();
    else if (a == "--engine") engine_url = val();
    else if (a == "--status-every") status_every = uint32_t(std::atoi(val().c_str()));
    else if (a == "--sizes") { sizes(); return 0; }
    else { std::fprintf(stderr, "unknown argument %s\n", a.c_str()); return 2; }
  }
  const char* token = std::getenv("OP_AGENT_TOKEN");
  std::string rh, rp, rpath, eh, ep, epath;
  if (flash_path.empty() || !token || !split_url(radio_url, "tcp://", rh, rp, rpath) ||
      !split_url(engine_url, "http://", eh, ep, epath)) {
    std::fprintf(stderr, "usage: OP_AGENT_TOKEN=... fcbase --flash FILE [--flash-mb 2] --radio tcp://HOST:PORT "
                         "--engine http://HOST:PORT\n");
    return 2;
  }
  setvbuf(stdout, nullptr, _IOLBF, 0);  // a log line survives a kill
  signal(SIGINT, [](int) { g_stop = 1; });
  signal(SIGTERM, [](int) { g_stop = 1; });

  // 2 MB: checkpoints 2 x 48 KB, events 128 KB, reports the rest. Sized like a small SPI NOR chip.
  FileFlash flash;
  const uint32_t sectors = flash_mb * 256;
  StoreLayout layout;
  layout.ckpt_sectors = 12;
  layout.keep_sectors = sectors / 8 < 512 ? sectors / 8 : 512;
  layout.routine_sectors = sectors - 2 * layout.ckpt_sectors - layout.keep_sectors;
  if (layout.routine_sectors > 512) layout.routine_sectors = 512;
  uint8_t new_id[16];
  {
    const int r = ::open("/dev/urandom", O_RDONLY);
    if (r < 0 || ::read(r, new_id, 16) != 16) return 1;
    close(r);
  }
  auto store = std::make_unique<Store>();
  if (!flash.open(flash_path.c_str(), sectors) || !store->open(flash, layout, new_id)) {
    std::fprintf(stderr, "fcbase: can't open the store in %s\n", flash_path.c_str());
    return 1;
  }
  TcpRadio radio;
  Agent agent(*store, radio);
  PosixHttp http(eh, ep, epath, token);
  std::vector<char> out(128 * 1024), in(256 * 1024);
  EngineSync sync(*store, agent, http, out.data(), out.size(), in.data(), in.size());
  std::printf("fcbase: store %02x%02x%02x%02x..., backlog %u, next seq %u, %d downlink items\n", store->store_id()[0],
              store->store_id()[1], store->store_id()[2], store->store_id()[3], store->backlog(), store->next_seq(),
              store->item_count());
  std::fflush(stdout);

  uint64_t radio_retry = 0, radio_delay = 500, last_status = now_ms();
  while (!g_stop) {
    const uint64_t now = now_ms();
    const uint32_t utc = uint32_t(std::time(nullptr));
    if (radio.fd < 0 && now >= radio_retry) {
      radio.fd = connect_tcp(rh, rp, 2);
      if (radio.fd >= 0) {
        std::printf("fcbase: radio connected\n");
        agent.radio_connected(utc);
        sync.set_radio_connected(true);
        sync.kick(now);
        radio_delay = 500;
      } else {
        radio_retry = now + radio_delay;
        radio_delay = radio_delay * 2 > 5000 ? 5000 : radio_delay * 2;
      }
    }
    const uint64_t next = sync.step(now);
    agent.poll(now, utc);
    int wait = next > now ? int(next - now) : 0;
    if (wait > 50) wait = 50;
    pollfd p{radio.fd, POLLIN, 0};
    if (poll(&p, radio.fd >= 0 ? 1 : 0, wait) > 0 && (p.revents & (POLLIN | POLLHUP | POLLERR))) {
      uint8_t buf[4096];
      const ssize_t k = recv(radio.fd, buf, sizeof buf, MSG_DONTWAIT);
      if (k > 0) {
        agent.radio_bytes(buf, size_t(k), uint32_t(std::time(nullptr)));
      } else if (k == 0 || (errno != EAGAIN && errno != EWOULDBLOCK)) {
        std::printf("fcbase: radio disconnected\n");
        radio.drop();
        sync.set_radio_connected(false);
        sync.kick(now);
      }
    }
    if (status_every && now - last_status >= status_every * 1000ull) {
      last_status = now;
      const auto& st = sync.stats();
      const Store::Usage u = store->usage();
      std::printf("fcbase: backlog %u, dropped %u, uploads %u (%u failed), items sent %u, downlink updates %u, "
                  "flash: events %u/%u reports %u/%u sectors, %u checkpoints\n",
                  store->backlog(), store->dropped(), st.uploads, st.upload_failures, st.items_sent,
                  st.downlink_updates, u.keep_used, u.keep_total, u.routine_used, u.routine_total, u.checkpoints);
      std::fflush(stdout);
    }
  }
  radio.drop();
  std::printf("fcbase: stopped, backlog %u\n", store->backlog());
  return 0;
}
