#include "base/ram_flash.hpp"

#include <cstring>

namespace opb {

RamFlash::RamFlash(uint32_t sector_size, uint32_t sectors)
    : mem(size_t(sector_size) * sectors, 0xFF), ss_(sector_size), n_(sectors), erases_(sectors, 0) {}

uint32_t RamFlash::rand() {
  seed_ = seed_ * 1103515245u + 12345u;
  return seed_ >> 8;
}

void RamFlash::cut_power_after(long ops, uint32_t seed) {
  cut_at_ = ops < 0 ? -1 : ops_ + ops;
  seed_ = seed | 1;
}

uint32_t RamFlash::max_erases() const {
  uint32_t m = 0;
  for (uint32_t e : erases_) m = e > m ? e : m;
  return m;
}

bool RamFlash::tick() {  // the caller checked dead_ first
  ++ops_;
  if (cut_at_ >= 0 && ops_ >= cut_at_) {
    dead_ = true;
    return false;
  }
  return true;
}

bool RamFlash::read(uint32_t addr, void* out, size_t n) {
  if (dead_ || addr + n > mem.size()) return false;
  std::memcpy(out, mem.data() + addr, n);
  return true;
}

bool RamFlash::program(uint32_t addr, const void* data, size_t n) {
  if (addr + n > mem.size()) return false;
  if (dead_) return false;
  const auto* p = static_cast<const uint8_t*>(data);
  const bool whole = tick();
  // Torn: a prefix lands, and the byte after it only partly.
  size_t land = whole ? n : (n ? rand() % n : 0);
  for (size_t i = 0; i < land; ++i) {
    if (p[i] & ~mem[addr + i]) ++set_bits_;
    mem[addr + i] &= p[i];
  }
  if (!whole && land < n) mem[addr + land] &= uint8_t(p[land] | rand());
  return whole;
}

bool RamFlash::erase(uint32_t sector) {
  if (sector >= n_ || dead_) return false;
  const bool whole = tick();
  ++erases_[sector];
  uint8_t* s = mem.data() + size_t(sector) * ss_;
  if (whole) {
    std::memset(s, 0xFF, ss_);
  } else {  // a torn erase leaves anything: some bytes erased, the rest as they were
    for (uint32_t i = 0; i < ss_; ++i)
      if (rand() & 1) s[i] = 0xFF;
  }
  return whole;
}

}  // namespace opb
