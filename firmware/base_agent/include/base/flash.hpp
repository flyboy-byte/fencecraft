// The storage a standalone base keeps its outbox in: raw NOR flash (an SPI chip, an ESP32 partition, the nRF52's own
// flash). Programming only clears bits; erasing sets a whole sector back to 0xFF.
#pragma once
#include <cstddef>
#include <cstdint>

namespace opb {

class Flash {
 public:
  virtual ~Flash() = default;
  virtual uint32_t sector_size() const = 0;
  virtual uint32_t sector_count() const = 0;
  virtual bool read(uint32_t addr, void* out, size_t n) = 0;
  virtual bool program(uint32_t addr, const void* data, size_t n) = 0;
  virtual bool erase(uint32_t sector) = 0;
  // Everything programmed so far survives a power cut once this returns true (a no-op on real NOR; fdatasync on a file).
  virtual bool sync() { return true; }
};

}  // namespace opb
