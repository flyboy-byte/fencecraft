// A small HTTP/1.1 client over BSD sockets with fixed buffers, for the engine link: one request per connection
// (Connection: close), a Content-Length or read-to-close body, no chunked replies. Used by the host harness (POSIX)
// and the Zephyr base host (CONFIG_POSIX_API: the same calls over a modem's PPP link, Wi-Fi or Ethernet). Plain HTTP:
// HTTPS needs the platform's TLS sockets. No heap.
#pragma once
#include <netdb.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "base/engine.hpp"

namespace opb {

struct HttpTarget {
  char host[64] = {0}, port[8] = {0}, prefix[64] = {0}, token[128] = {0};
};

// "http://host:port[/prefix]"
inline bool parse_http_url(const char* url, const char* token, HttpTarget& t) {
  t = HttpTarget();
  if (std::strncmp(url, "http://", 7) || !token || !*token || std::strlen(token) >= sizeof t.token) return false;
  const char* h = url + 7;
  const char* colon = std::strchr(h, ':');
  if (!colon || colon == h || size_t(colon - h) >= sizeof t.host) return false;
  std::memcpy(t.host, h, size_t(colon - h));
  const char* p = colon + 1;
  size_t pn = 0;
  while (p[pn] >= '0' && p[pn] <= '9') ++pn;
  if (!pn || pn >= sizeof t.port) return false;
  std::memcpy(t.port, p, pn);
  const char* rest = p + pn;
  if (*rest && *rest != '/') return false;
  size_t rn = std::strlen(rest);
  while (rn && rest[rn - 1] == '/') --rn;
  if (rn >= sizeof t.prefix) return false;
  std::memcpy(t.prefix, rest, rn);
  std::memcpy(t.token, token, std::strlen(token));
  return true;
}

// The Date header ("Sun, 13 Dec 2026 09:43:44 GMT") as Unix seconds; 0 if unreadable. A board's first clock.
inline uint32_t http_date(const char* v) {
  static const char kMon[] = "JanFebMarAprMayJunJulAugSepOctNovDec";
  const char* c = std::strchr(v, ',');
  if (!c) return 0;
  char mon[4] = {0};
  int d = 0, y = 0, hh = 0, mm = 0, ss = 0;
  if (std::sscanf(c + 1, " %d %3s %d %d:%d:%d", &d, mon, &y, &hh, &mm, &ss) != 6) return 0;
  const char* at = std::strstr(kMon, mon);
  if (!at || y < 2020 || y > 2100) return 0;
  int m = int(at - kMon) / 3 + 1;
  // Days from 1970-01-01 to y-m-d (Howard Hinnant's days_from_civil).
  y -= m <= 2;
  const int era = y / 400, yoe = y - era * 400;
  const int doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const int doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  const long days = long(era) * 146097 + doe - 719468;
  return uint32_t(days * 86400 + hh * 3600 + mm * 60 + ss);
}

inline bool send_all(int fd, const char* p, size_t n, size_t* bytes = nullptr) {
  while (n) {
    const ssize_t k = send(fd, p, n, 0);
    if (k <= 0) return false;
    if (bytes) *bytes += size_t(k);
    p += k;
    n -= size_t(k);
  }
  return true;
}

inline int connect_tcp(const char* host, const char* port, int timeout_s) {
  struct addrinfo hints;
  std::memset(&hints, 0, sizeof hints);
  hints.ai_family = AF_INET;
  hints.ai_socktype = SOCK_STREAM;
  struct addrinfo* res = nullptr;
  if (getaddrinfo(host, port, &hints, &res) || !res) return -1;
  int fd = socket(res->ai_family, res->ai_socktype, res->ai_protocol);
  if (fd >= 0) {
    struct timeval tv = {timeout_s, 0};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
    setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof tv);
    if (connect(fd, res->ai_addr, res->ai_addrlen)) {
      close(fd);
      fd = -1;
    }
  }
  freeaddrinfo(res);
  return fd;
}

// One blocking request. false: no complete answer (the engine may still have applied it). *date gets the engine's
// clock when the reply carries one.
inline bool http_request(const HttpTarget& t, const char* method, const char* path, const char* inm, const char* body,
                         size_t n, char* resp, size_t max, Transport::Response& out, uint32_t* date, int timeout_s) {
  out = Transport::Response();
  char head[2048];  // the request head, then the reply head (the engine sends security headers: ~1 KB)
  int hn = std::snprintf(head, sizeof head,
                         "%s %s%s HTTP/1.1\r\nHost: %s:%s\r\nAuthorization: Bearer %s\r\nAccept: application/json\r\n"
                         "Connection: close\r\n",
                         method, t.prefix, path, t.host, t.port, t.token);
  if (inm && hn > 0) hn += std::snprintf(head + hn, sizeof head - size_t(hn), "If-None-Match: %s\r\n", inm);
  if (body && hn > 0)
    hn += std::snprintf(head + hn, sizeof head - size_t(hn),
                        "Content-Type: application/json\r\nContent-Length: %u\r\n", unsigned(n));
  if (hn <= 0 || size_t(hn) + 3 > sizeof head) return false;
  hn += std::snprintf(head + hn, sizeof head - size_t(hn), "\r\n");
  const int fd = connect_tcp(t.host, t.port, timeout_s);
  if (fd < 0) return false;
  bool ok = send_all(fd, head, size_t(hn), &out.http_tx_bytes) &&
            (!body || send_all(fd, body, n, &out.http_tx_bytes));
  // The reply's head into `head`, the body straight into resp.
  size_t got = 0, body_n = 0;
  long want = -1;
  char* end = nullptr;
  while (ok && !end) {
    if (got + 1 >= sizeof head) ok = false;
    const ssize_t k = ok ? recv(fd, head + got, sizeof head - 1 - got, 0) : -1;
    if (k <= 0) ok = false;
    else {
      got += size_t(k);
      out.http_rx_bytes += size_t(k);
    }
    head[got] = 0;
    end = ok ? std::strstr(head, "\r\n\r\n") : nullptr;
  }
  if (ok) {
    const size_t hlen = size_t(end - head) + 4;
    body_n = got - hlen;
    if (body_n > max) ok = false;
    else std::memcpy(resp, head + hlen, body_n);
    *end = 0;
    for (char* p = head; *p; ++p)  // header names to lower case, up to each colon
      if (*p == '\n')
        for (char* q = p + 1; *q && *q != ':'; ++q) *q = char(*q >= 'A' && *q <= 'Z' ? *q + 32 : *q);
    if (std::strncmp(head, "HTTP/1.", 7) || std::strstr(head, "\ntransfer-encoding: chunked")) ok = false;
    out.status = ok ? std::atoi(head + 9) : 0;
    if (const char* cl = std::strstr(head, "\ncontent-length:")) want = std::atol(cl + 16);
    if (const char* e = std::strstr(head, "\netag:")) {
      e += 6;
      while (*e == ' ') ++e;
      size_t en = std::strcspn(e, "\r\n");
      if (en >= sizeof out.etag) en = sizeof out.etag - 1;
      std::memcpy(out.etag, e, en);
      out.etag[en] = 0;
    }
    if (const char* d = std::strstr(head, "\ndate:"); d && date) *date = http_date(d + 6);
    if (out.status == 304 || out.status == 204) want = 0;
  }
  while (ok && (want < 0 || long(body_n) < want)) {
    if (body_n >= max) {
      ok = false;  // too big for the buffer
      break;
    }
    const ssize_t k = recv(fd, resp + body_n, max - body_n, 0);
    if (k < 0) ok = false;
    if (k <= 0) break;
    body_n += size_t(k);
    out.http_rx_bytes += size_t(k);
  }
  close(fd);
  if (want >= 0 && long(body_n) != want) ok = false;
  out.len = body_n;
  return ok;
}

}  // namespace opb
