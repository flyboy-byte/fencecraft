// Audit finding 14: fences made by the server (tests/test_fence_fixtures.py) read the same on the collar.
#include <cmath>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "op/geofence.hpp"
#include "test.hpp"

using namespace op;

TEST(fence_fixtures_from_the_server_read_the_same_on_the_collar) {
  std::ifstream in(OP_FIXTURES_DIR "/fences.txt");
  CHECK(in.good());
  static Fence f;
  int fences = 0, points = 0;
  std::string line;
  while (std::getline(in, line)) {
    std::istringstream s(line);
    std::string kind;
    s >> kind;
    if (kind == "fence") {
      std::string name, hex;
      int version = 0, zone = 0, polys = 0;
      s >> name >> version >> zone >> polys >> hex;
      std::vector<uint8_t> blob;
      for (size_t i = 0; i + 1 < hex.size(); i += 2) blob.push_back(uint8_t(std::stoi(hex.substr(i, 2), nullptr, 16)));
      CHECK(blob.size() <= kMaxFenceBlob);
      f = Fence();
      CHECK(fence_decode(blob.data(), blob.size(), uint16_t(version), f));
      CHECK_EQ(int(f.zone_width_dm), zone);
      CHECK_EQ(int(f.n_polys), polys);
      CHECK_EQ(f.active_from, 1780000000u);
      ++fences;
    } else if (kind == "pt") {
      long long lat = 0, lon = 0;
      double want = 0;
      s >> lat >> lon >> want;
      const FenceEval e = fence_evaluate(f, f.frame.to_local(int32_t(lat), int32_t(lon)));
      CHECK(e.ok);
      CHECK_NEAR(e.margin_m, want, 0.1);  // 10 cm: far below GPS error
      ++points;
    }
  }
  CHECK_EQ(fences, 5);
  CHECK_EQ(points, 300);
}
