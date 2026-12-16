#include "uplink.hpp"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <strings.h>

#include "driver/gpio.h"
#include "esp_app_desc.h"
#include "esp_crt_bundle.h"
#include "esp_event.h"
#include "esp_http_client.h"
#include "esp_https_ota.h"
#include "esp_log.h"
struct PdpContext;  // Required by esp_modem 1.4.1 C API when included from C++.
#include "esp_modem_api.h"
#include "esp_netif.h"
#include "esp_netif_sntp.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/event_groups.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "nvs.h"

namespace fc {
namespace {

constexpr char kTag[] = "fc_uplink";
constexpr gpio_num_t kPowerKey = GPIO_NUM_18, kModemReset = GPIO_NUM_17, kModemDtr = GPIO_NUM_9;
constexpr int kModemTx = 11, kModemRx = 10;
constexpr int64_t kStuckRequestMs = 5 * 60'000;  // each socket step times out at 15 s, so this is a hang
constexpr EventBits_t kWifi = BIT0, kCell = BIT1, kWifiNoEngine = BIT2, kCellDead = BIT3;
EventGroupHandle_t g_links;


void pause_ms(unsigned ms) { vTaskDelay(pdMS_TO_TICKS(ms)); }

void ip_event(void*, esp_event_base_t, int32_t id, void*) {
  switch (id) {
    case IP_EVENT_STA_GOT_IP: xEventGroupSetBits(g_links, kWifi); break;
    case IP_EVENT_STA_LOST_IP: xEventGroupClearBits(g_links, kWifi); break;
    case IP_EVENT_PPP_GOT_IP: xEventGroupSetBits(g_links, kCell); break;
    case IP_EVENT_PPP_LOST_IP: xEventGroupClearBits(g_links, kCell); break;
    default: break;
  }
}
void wifi_disconnect(void*, esp_event_base_t, int32_t, void*) { xEventGroupClearBits(g_links, kWifi); }

bool start_wifi(const Settings& s) {
  if (!esp_netif_create_default_wifi_sta()) return false;
  wifi_init_config_t init = WIFI_INIT_CONFIG_DEFAULT();
  wifi_config_t config{};
  std::memcpy(config.sta.ssid, s.ssid, std::strlen(s.ssid));
  std::memcpy(config.sta.password, s.wifi_password, std::strlen(s.wifi_password));
  config.sta.threshold.authmode = s.wifi_password[0] ? WIFI_AUTH_WPA2_PSK : WIFI_AUTH_OPEN;
  return esp_wifi_init(&init) == ESP_OK &&
         esp_wifi_set_storage(WIFI_STORAGE_RAM) == ESP_OK &&
         esp_wifi_set_mode(WIFI_MODE_STA) == ESP_OK &&
         esp_wifi_set_config(WIFI_IF_STA, &config) == ESP_OK &&
         esp_wifi_start() == ESP_OK;
}

esp_modem_dce_t* open_modem(const Settings& s) {
  for (gpio_num_t pin : {kPowerKey, kModemReset, kModemDtr}) {
    gpio_set_level(pin, pin == kModemReset);
    if (gpio_set_direction(pin, GPIO_MODE_OUTPUT) != ESP_OK) return nullptr;
  }
  esp_netif_config_t net = ESP_NETIF_DEFAULT_PPP();
  auto* ppp = esp_netif_new(&net);
  if (!ppp) return nullptr;
  esp_modem_dte_config_t dte = ESP_MODEM_DTE_DEFAULT_CONFIG();
  dte.uart_config.port_num = UART_NUM_1;
  dte.uart_config.tx_io_num = kModemTx;
  dte.uart_config.rx_io_num = kModemRx;
  dte.uart_config.rts_io_num = -1;
  dte.uart_config.cts_io_num = -1;
  dte.uart_config.flow_control = ESP_MODEM_FLOW_CONTROL_NONE;
  dte.uart_config.baud_rate = 115200;
  esp_modem_dce_config_t dce = ESP_MODEM_DCE_DEFAULT_CONFIG(s.apn);
  // SIM7670G uses the SIMCOM PPP command family. Validate the profile over UART on the board.
  auto* modem = esp_modem_new_dev(ESP_MODEM_DCE_SIM7600, &dte, &dce, ppp);
  if (!modem) esp_netif_destroy(ppp);  // so the next try can create it again
  return modem;
}

void pulse_modem_reset() {
  gpio_set_level(kModemReset, 0);
  pause_ms(2600);
  gpio_set_level(kModemReset, 1);
}

void cellular_task(void* arg) {
  const auto& s = *static_cast<const Settings*>(arg);
  if (s.mode == Settings::Auto && s.ssid[0]) {
    // Wait for Wi-Fi at boot, and keep the modem off while Wi-Fi remains useful.
    pause_ms(20'000);
    while (xEventGroupGetBits(g_links) & kWifi) pause_ms(5000);
  }
  esp_modem_dce_t* modem;
  while (!(modem = open_modem(s))) {  // nobody is at a remote site to power-cycle it
    ESP_LOGE(kTag, "Modem driver unavailable. Trying again in 30 s.");
    pause_ms(30'000);
  }
  bool cold = true;
  for (;;) {
    if (esp_modem_sync(modem) != ESP_OK) {
      if (cold) {
        gpio_set_level(kPowerKey, 1);
        pause_ms(100);
        gpio_set_level(kPowerKey, 0);
      } else {
        pulse_modem_reset();
      }
      pause_ms(4000);
    }
    cold = false;
    if (esp_modem_sync(modem) == ESP_OK && esp_modem_set_mode(modem, ESP_MODEM_MODE_DATA) == ESP_OK) {
      if (xEventGroupWaitBits(g_links, kCell, pdFALSE, pdTRUE, pdMS_TO_TICKS(45'000)) & kCell)
        while ((xEventGroupGetBits(g_links) & (kCell | kCellDead)) == kCell) pause_ms(1000);
    }
    esp_modem_set_mode(modem, ESP_MODEM_MODE_COMMAND);
    if (xEventGroupClearBits(g_links, kCell | kCellDead) & kCellDead) {
      ESP_LOGW(kTag, "LTE connected but nothing answers. Resetting the modem.");
      pulse_modem_reset();
      pause_ms(10'000);  // it needs longer to start than to answer
    }
    pause_ms(10'000);
  }
}

void connection_task(void* arg) {
  const auto& s = *static_cast<const Settings*>(arg);
  const bool wifi = s.mode != Settings::Cellular && s.ssid[0] && start_wifi(s);
  if (s.mode != Settings::WiFi && s.apn[0] &&
      xTaskCreate(cellular_task, "fc_ppp", 5120, arg, 4, nullptr) != pdPASS)
    ESP_LOGE(kTag, "PPP retry task unavailable");

  bool clock_started = false;
  int64_t wifi_retry_at = 0, wifi_got_ip_at = 0;
  for (;;) {
    const auto bits = xEventGroupGetBits(g_links);
    const int64_t now = esp_timer_get_time() / 1000;
    if (bits & kWifi) {
      if (!wifi_got_ip_at) wifi_got_ip_at = now;
      const bool no_clock = std::time(nullptr) < 1704067200 && now - wifi_got_ip_at >= 60'000;
      if (s.mode == Settings::Auto && s.apn[0] && ((bits & kWifiNoEngine) || no_clock)) {
        ESP_LOGW(kTag, "Wi-Fi upstream unavailable. Giving LTE five minutes.");
        xEventGroupClearBits(g_links, kWifi | kWifiNoEngine);
        esp_wifi_disconnect();
        wifi_retry_at = now + 5 * 60'000;
      }
    } else {
      wifi_got_ip_at = 0;
      if (bits & kWifiNoEngine) xEventGroupClearBits(g_links, kWifiNoEngine);
      if (wifi && now >= wifi_retry_at) esp_wifi_connect();
    }
    if ((bits & (kWifi | kCell)) && !clock_started) {
      esp_sntp_config_t config = ESP_NETIF_SNTP_DEFAULT_CONFIG("pool.ntp.org");
      clock_started = esp_netif_sntp_init(&config) == ESP_OK;
    }
    pause_ms(5000);
  }
}

bool online() { return g_links && (xEventGroupGetBits(g_links) & (kWifi | kCell)); }
bool clock_valid() { return std::time(nullptr) >= 1704067200; }
bool wifi_route() {
  auto* wifi = esp_netif_get_handle_from_ifkey("WIFI_STA_DEF");
  return wifi && esp_netif_get_default_netif() == wifi;
}

bool remember_update(const char* version, bool write) {
  nvs_handle_t nvs;
  if (nvs_open("fc", NVS_READWRITE, &nvs) != ESP_OK) return false;
  char last[sizeof(esp_app_desc_t::version)]{};
  size_t len = sizeof last;
  const auto previous = nvs_get_str(nvs, "last_ota", last, &len);
  const bool available = previous == ESP_ERR_NVS_NOT_FOUND ||
      (previous == ESP_OK && std::strcmp(last, version) != 0);
  const bool ok = available && (!write || (nvs_set_str(nvs, "last_ota", version) == ESP_OK &&
                                           nvs_commit(nvs) == ESP_OK));
  nvs_close(nvs);
  return ok;
}

esp_http_client_config_t tls_config() {
  esp_http_client_config_t c{};
  c.crt_bundle_attach = esp_crt_bundle_attach;
  c.disable_auto_redirect = true;
  c.timeout_ms = 15'000;
  c.keep_alive_enable = true;
  return c;
}

void offer_update(const Settings& settings) {
  auto http = tls_config();
  http.url = settings.ota_url;
  esp_https_ota_config_t config{};
  config.http_config = &http;
  esp_https_ota_handle_t ota = nullptr;
  if (esp_https_ota_begin(&config, &ota) != ESP_OK) return;
  esp_app_desc_t candidate{};
  const auto* running = esp_app_get_description();
  if (esp_https_ota_get_img_desc(ota, &candidate) != ESP_OK ||
      std::strncmp(candidate.project_name, running->project_name, sizeof candidate.project_name) ||
      !std::strncmp(candidate.version, running->version, sizeof candidate.version) ||
      !std::memchr(candidate.version, 0, sizeof candidate.version) || !candidate.version[0] ||
      !remember_update(candidate.version, false)) {
    esp_https_ota_abort(ota);
    return;
  }
  esp_err_t result;
  do {
    // If cellular OTA is disabled, abandon a download rather than restart it on the metered link.
    if (!settings.ota_cellular && !wifi_route()) {
      esp_https_ota_abort(ota);
      return;
    }
    result = esp_https_ota_perform(ota);
    vTaskDelay(1);
  } while (result == ESP_ERR_HTTPS_OTA_IN_PROGRESS);
  if (result != ESP_OK || !esp_https_ota_is_complete_data_received(ota)) {
    esp_https_ota_abort(ota);
    return;
  }
  // Record the attempt before choosing the next boot slot. A rolled-back image will not be downloaded forever.
  if (!remember_update(candidate.version, true)) {
    esp_https_ota_abort(ota);
    return;
  }
  if (esp_https_ota_finish(ota) == ESP_OK) esp_restart();
}

[[maybe_unused]] void update_task(void* arg) {
  const auto& settings = *static_cast<const Settings*>(arg);
  for (;;) {
    // Delay the first check until the base has had a chance to verify a newly booted image.
    pause_ms(15 * 60'000);
    if (online() && clock_valid() && (settings.ota_cellular || wifi_route())) offer_update(settings);
  }
}

}  // namespace

bool https_url(const char* url) {
  return std::strncmp(url, "https://", 8) == 0 && url[8] != 0 && url[8] != '/' &&
         !std::strpbrk(url + 8, " \r\n\t?#@");
}

bool start_network(const Settings& settings) {
  g_links = xEventGroupCreate();
  if (!g_links || esp_netif_init() != ESP_OK || esp_event_loop_create_default() != ESP_OK ||
      esp_event_handler_register(IP_EVENT, ESP_EVENT_ANY_ID, ip_event, nullptr) != ESP_OK ||
      esp_event_handler_register(WIFI_EVENT, WIFI_EVENT_STA_DISCONNECTED, wifi_disconnect, nullptr) != ESP_OK)
    return false;
  return xTaskCreate(connection_task, "fc_net", 5120, const_cast<Settings*>(&settings), 4, nullptr) == pdPASS;
}

bool cellular_up() { return g_links && (xEventGroupGetBits(g_links) & kCell); }
void reset_modem() { if (g_links) xEventGroupSetBits(g_links, kCellDead); }

void start_updates(const Settings& settings) {
  if (!settings.ota_url[0]) return;
#if CONFIG_SECURE_SIGNED_ON_UPDATE
  if (xTaskCreate(update_task, "fc_ota", 9216, const_cast<Settings*>(&settings), 3, nullptr) != pdPASS)
    ESP_LOGE(kTag, "Update task unavailable");
#else
  ESP_LOGW(kTag, "OTA disabled in USB development build. Build the signed variant to enable it.");
#endif
}

void check_update_boot(bool healthy, uint64_t now_ms) {
  static bool pending = [] {
    esp_ota_img_states_t state;
    return esp_ota_get_state_partition(esp_ota_get_running_partition(), &state) == ESP_OK &&
           state == ESP_OTA_IMG_PENDING_VERIFY;
  }();
  if (!pending) return;
  if (healthy) pending = esp_ota_mark_app_valid_cancel_rollback() != ESP_OK;
  if (pending && now_ms >= 15 * 60'000) {
    pending = false;
    esp_ota_mark_app_invalid_rollback_and_reboot();
  }
}

struct Https::State {
  const Settings* settings = nullptr;
  SemaphoreHandle_t go = nullptr, done = nullptr;
  esp_http_client_handle_t client = nullptr;
  esp_netif_t* previous_route = nullptr;
  const char *method = nullptr, *path = nullptr, *inm = nullptr, *body = nullptr;
  char* in = nullptr;
  size_t n = 0, capacity = 0, received = 0;
  Response result;
  bool busy = false, ok = false, used_wifi = false;
  int64_t started_ms = 0;
  unsigned wifi_errors = 0;

  static esp_err_t event(esp_http_client_event_t* e) {
    auto& state = *static_cast<State*>(e->user_data);
    if (e->event_id == HTTP_EVENT_ON_DATA) {
      const size_t size = size_t(e->data_len);
      if (size && size <= state.capacity - std::min(state.received, state.capacity))
        std::memcpy(state.in + state.received, e->data, size);
      state.received += size;
    } else if (e->event_id == HTTP_EVENT_ON_HEADER && e->header_key && e->header_value &&
               !strcasecmp(e->header_key, "ETag") && std::strlen(e->header_value) < sizeof state.result.etag) {
      std::strcpy(state.result.etag, e->header_value);
    }
    return ESP_OK;
  }

  void request() {
    result = Response();
    received = 0;
    ok = false;
    char url[256], auth[144];
    const auto len = std::strlen(settings->engine);
    const int url_len = std::snprintf(url, sizeof url, "%.*s%s", int(len - (settings->engine[len - 1] == '/')),
                                      settings->engine, path);
    if (url_len < 0 || size_t(url_len) >= sizeof url) return;
    auto* route = esp_netif_get_default_netif();
    used_wifi = wifi_route();
    if (client && route != previous_route) esp_http_client_close(client);
    previous_route = route;
    if (!client) {
      auto conf = tls_config();
      conf.url = url;
      conf.user_data = this;
      conf.event_handler = event;
      client = esp_http_client_init(&conf);
      if (!client) return;
    }
    std::snprintf(auth, sizeof auth, "Bearer %s", settings->token);
    bool post = !std::strcmp(method, "POST");
    if (esp_http_client_set_url(client, url) != ESP_OK ||
        esp_http_client_set_method(client, post ? HTTP_METHOD_POST : HTTP_METHOD_GET) != ESP_OK ||
        esp_http_client_set_header(client, "Authorization", auth) != ESP_OK ||
        esp_http_client_set_header(client, "Content-Type", "application/json") != ESP_OK ||
        esp_http_client_set_post_field(client, body, n) != ESP_OK ||
        (inm && esp_http_client_set_header(client, "If-None-Match", inm) != ESP_OK))
      return;
    if (!inm) esp_http_client_delete_header(client, "If-None-Match");
    const esp_err_t error = esp_http_client_perform(client);
    ok = error == ESP_OK && received <= capacity;
    // A server error/status is still proof the WAN works. Rotate only on transport errors.
    if (!used_wifi || error == ESP_OK) wifi_errors = 0;
    else if (++wifi_errors >= 3) {
      xEventGroupSetBits(g_links, kWifiNoEngine);
      wifi_errors = 0;
    }
    result.status = esp_http_client_get_status_code(client);
    result.len = received;
    // The portable agent reuses this fixed buffer after poll(). Release the driver's reference to it.
    esp_http_client_set_post_field(client, nullptr, 0);
  }

  static void worker(void* arg) {
    auto& state = *static_cast<State*>(arg);
    for (;;) {
      xSemaphoreTake(state.go, portMAX_DELAY);
      state.request();
      xSemaphoreGive(state.done);
    }
  }
};

bool Https::open(const Settings& settings) {
  static State state;
  state.settings = &settings;
  state.go = xSemaphoreCreateBinary();
  state.done = xSemaphoreCreateBinary();
  if (!state.go || !state.done || xTaskCreate(State::worker, "fc_https", 10240, &state, 4, nullptr) != pdPASS)
    return false;
  state_ = &state;
  return true;
}

bool Https::start(const char* method, const char* path, const char* inm, const char* body, size_t n,
                  char* response, size_t capacity) {
  if (state_->busy || !online() || !clock_valid()) return false;
  state_->method = method;
  state_->path = path;
  state_->inm = inm;
  state_->body = body;
  state_->n = n;
  state_->in = response;
  state_->capacity = capacity;
  state_->busy = true;
  state_->started_ms = esp_timer_get_time() / 1000;
  xSemaphoreGive(state_->go);
  return true;
}

opb::Transport::Poll Https::poll(Response& response) {
  if (xSemaphoreTake(state_->done, 0) != pdTRUE) {
    if (state_->busy && esp_timer_get_time() / 1000 - state_->started_ms > kStuckRequestMs) {
      ESP_LOGE(kTag, "A request never returned. Restarting; the outbox is in flash.");
      esp_restart();
    }
    return BUSY;
  }
  state_->busy = false;
  response = state_->result;
  auto& usage = state_->used_wifi ? wifi_usage_ : cellular_usage_;
  ++usage.requests;
  usage.attempt_body_bytes += state_->n;
  usage.response_body_bytes += response.len;
  return state_->ok ? DONE : FAILED;
}

}  // namespace fc
