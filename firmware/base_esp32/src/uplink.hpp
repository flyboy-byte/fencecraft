#pragma once

#include "base/engine.hpp"

namespace fc {

struct Settings {
  char engine[192]{};
  char token[128]{};
  char apn[64]{};
  char ssid[33]{};
  char wifi_password[65]{};
  char ota_url[256]{};
  enum Mode : uint8_t { Auto, WiFi, Cellular } mode = Auto;
  bool ota_cellular = false;
};

bool https_url(const char* url);
bool start_network(const Settings& settings);
bool cellular_up();
void reset_modem();  // LTE says connected but nothing gets through: hard reset and attach again
void start_updates(const Settings& settings);
void check_update_boot(bool healthy, uint64_t now_ms);

class Https final : public opb::Transport {
 public:
  bool open(const Settings& settings);
  bool start(const char* method, const char* path, const char* inm, const char* body, size_t n,
             char* response, size_t capacity) override;
  Poll poll(Response& response) override;

  struct Usage {
    uint64_t attempt_body_bytes = 0, response_body_bytes = 0;
    uint32_t requests = 0;
  };
  const Usage& wifi_usage() const { return wifi_usage_; }
  const Usage& cellular_usage() const { return cellular_usage_; }

 private:
  struct State;
  State* state_ = nullptr;
  Usage wifi_usage_, cellular_usage_;
};

}  // namespace fc
