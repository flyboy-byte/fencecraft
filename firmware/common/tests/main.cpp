#include "test.hpp"
int main(int argc, char** argv) {
  int run = 0;
  for (auto& c : t::cases()) {
    if (argc > 1 && std::string(c.name).find(argv[1]) == std::string::npos) continue;
    int before = t::failures();
    c.fn();
    ++run;
    std::printf("%s %s\n", t::failures() == before ? "ok  " : "FAIL", c.name);
  }
  std::printf("%d tests, %d failed checks\n", run, t::failures());
  return t::failures() ? 1 : 0;
}
