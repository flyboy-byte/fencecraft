#include <algorithm>
#include <cstdio>
#include <cstring>
#include <ctime>

#include "base/agent.hpp"
#include "base/contact.hpp"
#include "base/store.hpp"
#include "bootloader_random.h"
#include "cJSON.h"
#include "driver/uart.h"
#include "driver/usb_serial_jtag.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_partition.h"
#include "esp_random.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "uplink.hpp"

namespace {

constexpr char kTag[] = "fencecraft";
constexpr uart_port_t kRadio = UART_NUM_2;
constexpr int kRadioTx = 42, kRadioRx = 41;
constexpr size_t kSector = 4096;
constexpr size_t kProvisionMax = 1024;
fc::Settings g_settings;

bool text(cJSON* doc, const char* key, char* out, size_t size) {
  auto* field = cJSON_GetObjectItemCaseSensitive(doc, key);
  if (!field) return true;
  if (!cJSON_IsString(field) || std::strlen(field->valuestring) >= size) return false;
  for (auto* p = field->valuestring; *p; ++p)
    if (static_cast<unsigned char>(*p) < 32 || *p == 127) return false;
  std::strcpy(out, field->valuestring);
  return true;
}

bool decode(const char* line, fc::Settings& settings) {
  cJSON* doc = cJSON_ParseWithOpts(line, nullptr, 1);
  if (!cJSON_IsObject(doc)) {
    cJSON_Delete(doc);
    return false;
  }
  char mode[10] = "auto";
  const auto* ota_cellular = cJSON_GetObjectItemCaseSensitive(doc, "ota_cellular");
  const bool fields = text(doc, "engine", settings.engine, sizeof settings.engine) &&
      text(doc, "token", settings.token, sizeof settings.token) &&
      text(doc, "apn", settings.apn, sizeof settings.apn) &&
      text(doc, "ssid", settings.ssid, sizeof settings.ssid) &&
      text(doc, "wifi_password", settings.wifi_password, sizeof settings.wifi_password) &&
      text(doc, "ota_url", settings.ota_url, sizeof settings.ota_url) &&
      text(doc, "mode", mode, sizeof mode) && (!ota_cellular || cJSON_IsBool(ota_cellular));
  settings.ota_cellular = cJSON_IsTrue(ota_cellular);
  cJSON_Delete(doc);
  if (!fields || !fc::https_url(settings.engine) || std::strlen(settings.token) < 8 ||
      (settings.ota_url[0] && !fc::https_url(settings.ota_url))) return false;
  if (!std::strcmp(mode, "wifi")) settings.mode = fc::Settings::WiFi;
  else if (!std::strcmp(mode, "cellular")) settings.mode = fc::Settings::Cellular;
  else if (std::strcmp(mode, "auto")) return false;
  // The APN becomes an AT command argument. Only allow DNS label characters.
  if (std::strspn(settings.apn, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-") !=
      std::strlen(settings.apn)) return false;
  return (settings.mode != fc::Settings::WiFi && settings.apn[0]) ||
         (settings.mode != fc::Settings::Cellular && settings.ssid[0]);
}

bool load_settings() {
  nvs_handle_t nvs;
  if (nvs_open("fc", NVS_READONLY, &nvs) != ESP_OK) return false;
  char json[kProvisionMax];
  size_t size = sizeof json;
  const bool loaded = nvs_get_str(nvs, "settings", json, &size) == ESP_OK && decode(json, g_settings);
  nvs_close(nvs);
  return loaded;
}

// Physical USB only, with no input echo or credential logging.
void provision(void*) {
  usb_serial_jtag_driver_config_t usb{.tx_buffer_size = 256, .rx_buffer_size = 2048};
  if (usb_serial_jtag_driver_install(&usb) != ESP_OK) {
    ESP_LOGE(kTag, "USB provisioning unavailable");
    vTaskDelete(nullptr);
    return;
  }
  char line[kProvisionMax];
  size_t len = 0;
  bool overflow = false;
  for (;;) {
    char b;
    if (usb_serial_jtag_read_bytes(&b, 1, pdMS_TO_TICKS(250)) != 1) continue;
    if (b == '\r') continue;
    if (b != '\n') {
      if (len < sizeof line - 1 && b != 0) line[len++] = b;
      else overflow = true;
      continue;
    }
    line[len] = 0;
    fc::Settings proposed;
    if (!overflow && decode(line, proposed)) {
      nvs_handle_t nvs;
      if (nvs_open("fc", NVS_READWRITE, &nvs) == ESP_OK) {
        const bool saved = nvs_set_str(nvs, "settings", line) == ESP_OK && nvs_commit(nvs) == ESP_OK;
        nvs_close(nvs);
        if (saved) {
          std::puts("Settings saved. Restarting.");
          vTaskDelay(pdMS_TO_TICKS(250));
          esp_restart();
        }
      }
    }
    std::puts("Settings rejected or could not be saved.");
    len = 0;
    overflow = false;
  }
}

class Partition final : public opb::Flash {
 public:
  bool open() {
    p_ = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, esp_partition_subtype_t(0x40), "fc_store");
    return p_ && !p_->encrypted;
  }
  uint32_t sector_size() const override { return kSector; }
  uint32_t sector_count() const override { return p_->size / kSector; }
  bool read(uint32_t at, void* out, size_t n) override { return esp_partition_read(p_, at, out, n) == ESP_OK; }
  bool program(uint32_t at, const void* data, size_t n) override {
    return esp_partition_write(p_, at, data, n) == ESP_OK;
  }
  bool erase(uint32_t first) override {
    return esp_partition_erase_range(p_, first * kSector, kSector) == ESP_OK;
  }

 private:
  const esp_partition_t* p_ = nullptr;
};

class Radio final : public opb::RadioLink {
 public:
  bool open() {
    uart_config_t config{};
    config.baud_rate = 115200;
    config.data_bits = UART_DATA_8_BITS;
    config.parity = UART_PARITY_DISABLE;
    config.stop_bits = UART_STOP_BITS_1;
    config.flow_ctrl = UART_HW_FLOWCTRL_DISABLE;
    config.source_clk = UART_SCLK_DEFAULT;
    return uart_param_config(kRadio, &config) == ESP_OK &&
           uart_set_pin(kRadio, kRadioTx, kRadioRx, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE) == ESP_OK &&
           uart_driver_install(kRadio, 4096, 4096, 0, nullptr, 0) == ESP_OK;
  }
  void write(const uint8_t* bytes, size_t n) override { uart_write_bytes(kRadio, bytes, n); }
};

uint32_t utc() {
  const auto now = std::time(nullptr);
  return now >= 1704067200 ? uint32_t(now) : 0;
}

// A base at a remote site must not sit stopped until someone visits. USB provisioning keeps working during the wait,
// and a new OTA image that fails here is rolled back by the bootloader on the restart.
void restart_soon(const char* why) {
  ESP_LOGE(kTag, "%s. Restarting in 30 s.", why);
  vTaskDelay(pdMS_TO_TICKS(30'000));
  esp_restart();
}

}  // namespace

extern "C" void app_main() {
  if (nvs_flash_init() != ESP_OK) {
    ESP_LOGE(kTag, "NVS could not be opened");
    return;
  }
  if (xTaskCreate(provision, "fc_usb", 5120, nullptr, 3, nullptr) != pdPASS) {
    ESP_LOGE(kTag, "USB provisioning task unavailable");
    return;
  }
  if (!load_settings()) {
    std::puts("Send one settings JSON line over the ESP32 USB-C port.");
    return;
  }
  static Partition flash;
  static Radio radio;
  static opb::Store store;
  if (!flash.open() || !radio.open()) {
    restart_soon("Flash or radio UART unavailable");
    return;
  }

  opb::StoreLayout layout;
  layout.ckpt_sectors = (opb::Store::checkpoint_bytes() + kSector - 1) / kSector;
  layout.keep_sectors = 64;
  layout.routine_sectors = 256;
  uint8_t id[16];
  bootloader_random_enable();
  esp_fill_random(id, sizeof id);
  bootloader_random_disable();
  if (!store.open(flash, layout, id)) {
    restart_soon("Outbox could not be opened");
    return;
  }
  if (!fc::start_network(g_settings)) ESP_LOGE(kTag, "Uplink initialization failed. UART logging remains available.");
  static fc::Https transport;
  if (!transport.open(g_settings)) {
    restart_soon("HTTPS task unavailable");
    return;
  }
  static opb::Agent agent(store, radio);
  static char request[24 * 1024], response[32 * 1024];
  static opb::EngineSync sync(store, agent, transport, request, sizeof request, response, sizeof response);
  agent.radio_connected(utc());
  sync.set_radio_connected(true);
  fc::start_updates(g_settings);
  std::printf("Fencecraft base store RAM %u B, HTTP buffers %u B, UART2 %d/%d\n",
              unsigned(sizeof store), unsigned(sizeof request + sizeof response), kRadioTx, kRadioRx);
  const uint32_t initial_seq = store.next_seq();
  bool radio_heard = false, radio_up = true;
  opb::ContactWatch contact;
  constexpr auto internal_ram = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
  uint64_t last_log = 0;
  ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));  // a hung main loop restarts the board (sdkconfig: 60 s, panic)
  for (;;) {
    esp_task_wdt_reset();
    const uint64_t now = esp_timer_get_time() / 1000;
    const uint64_t next = sync.step(now);
    agent.poll(now, utc());
    if (const bool up = agent.check_radio(now); up != radio_up) {
      radio_up = up;
      ESP_LOGW(kTag, "%s", up ? "Radio is back" : "Radio not answering: check its cable and power");
      if (up) agent.radio_connected(utc());  // downlinks sent meanwhile were lost
      sync.set_radio_connected(up);          // the engine's "can't reach its radio" alert
      sync.kick(now);
    }
    switch (contact.step(now, sync.stats().last_answer_ms, fc::cellular_up())) {
      case opb::ContactWatch::RESET_MODEM: fc::reset_modem(); break;
      case opb::ContactWatch::RESTART:
        ESP_LOGE(kTag, "No engine contact for 6 hours. Restarting; the outbox is in flash.");
        esp_restart();
      case opb::ContactWatch::NONE: break;
    }
    fc::check_update_boot(sync.stats().ready_for_update(now, radio_heard && radio_up), now);
    const auto wait = std::clamp<uint64_t>(next > now ? next - now : 1, 1, 30);
    uint8_t buf[512];
    const int n = uart_read_bytes(kRadio, buf, sizeof buf, std::max<TickType_t>(1, pdMS_TO_TICKS(wait)));
    if (n > 0) {
      agent.radio_bytes(buf, n, utc());
      size_t radio_status_len;
      agent.base_status(radio_status_len);
      if (!radio_heard && (radio_status_len || store.next_seq() != initial_seq)) {
        radio_heard = true;
        // If the radio booted later than the host, the initial restore may have missed its UART.
        agent.radio_connected(utc());
      }
    }
    if (now - last_log >= 60'000) {
      last_log = now;
      const auto& link = sync.stats();
      std::printf("Engine: upload %s HTTP %d, downlinks %s HTTP %d, rejected states %u, radio %s\n",
                  link.upload_ok ? "ok" : "waiting", link.upload_http,
                  link.downlink_ok ? "ok" : "waiting", link.downlink_http, unsigned(link.rejected_states),
                  !radio_heard ? "unconfirmed" : radio_up ? "up" : "quiet");
      std::printf("Fencecraft: backlog %u dropped %u uploads %u polls %u internal heap min %u largest %u\n",
                  unsigned(store.backlog()), unsigned(store.dropped()),
                  unsigned(sync.stats().uploads), unsigned(sync.stats().polls),
                  unsigned(heap_caps_get_minimum_free_size(internal_ram)),
                  unsigned(heap_caps_get_largest_free_block(internal_ram)));
      for (const bool wifi : {true, false}) {
        const auto& usage = wifi ? transport.wifi_usage() : transport.cellular_usage();
        std::printf("%s HTTPS requests %u body TX attempted %llu RX %llu\n", wifi ? "Wi-Fi" : "LTE",
                    unsigned(usage.requests), static_cast<unsigned long long>(usage.attempt_body_bytes),
                    static_cast<unsigned long long>(usage.response_body_bytes));
      }
    }
  }
}
