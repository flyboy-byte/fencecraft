set(firmware "${CMAKE_CURRENT_LIST_DIR}/../..")
idf_component_register(
  SRCS "main.cpp" "uplink.cpp"
       "${firmware}/base_agent/src/agent.cpp" "${firmware}/base_agent/src/engine.cpp"
       "${firmware}/base_agent/src/store.cpp"
       "${firmware}/common/src/base_radio.cpp" "${firmware}/common/src/bytes.cpp"
       "${firmware}/common/src/crypto.cpp" "${firmware}/common/src/proto.cpp"
  INCLUDE_DIRS "${firmware}/base_agent/include" "${firmware}/common/include"
  REQUIRES esp_driver_gpio esp_driver_uart esp_driver_usb_serial_jtag esp_event esp_wifi esp_netif
           app_update bootloader_support esp_http_client esp_https_ota mbedtls nvs_flash esp_timer json)
target_compile_features(${COMPONENT_LIB} PRIVATE cxx_std_17)
target_compile_definitions(${COMPONENT_LIB} PRIVATE OPB_MAX_COLLARS=128 OPB_MAX_RING_SECTORS=256)
