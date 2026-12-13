// NOR flash in RAM, for the tests (it can cut power mid-write). Not for a board: it uses the heap.
#pragma once
#include <cstddef>
#include <cstdint>
#include <vector>

#include "base/flash.hpp"

namespace opb {

// NOR flash in RAM for tests and the host harness. Power can be cut after a number of program/erase operations: the
// cut one is torn (a random part of it lands) and every later one fails until power_on().
class RamFlash : public Flash {
 public:
  RamFlash(uint32_t sector_size, uint32_t sectors);
  uint32_t sector_size() const override { return ss_; }
  uint32_t sector_count() const override { return n_; }
  bool read(uint32_t addr, void* out, size_t n) override;
  bool program(uint32_t addr, const void* data, size_t n) override;
  bool erase(uint32_t sector) override;
  bool sync() override { return !dead_; }

  void cut_power_after(long ops, uint32_t seed);  // ops < 0: never
  void power_on() { dead_ = false; cut_at_ = -1; }
  bool dead() const { return dead_; }
  long ops() const { return ops_; }
  uint32_t erases(uint32_t sector) const { return erases_[sector]; }
  uint32_t max_erases() const;
  uint32_t set_bit_attempts() const { return set_bits_; }  // programs that tried to turn a 0 back into a 1 (a bug)
  std::vector<uint8_t> mem;

 private:
  bool tick();  // false: this op is the torn one or the device is dead
  uint32_t rand();
  uint32_t ss_, n_;
  std::vector<uint32_t> erases_;
  long ops_ = 0, cut_at_ = -1;
  bool dead_ = false;
  uint32_t seed_ = 1, set_bits_ = 0;
};

}  // namespace opb
