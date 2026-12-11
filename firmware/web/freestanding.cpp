// The few libc / C++ runtime pieces the wasm build needs (no libc there). Only build.sh compiles this file.
#include <cstddef>

// ---- freestanding runtime (no libc in this build) ----
extern "C" {
void* memcpy(void* d, const void* s, size_t n) { return __builtin_memcpy(d, s, n); }
void* memmove(void* d, const void* s, size_t n) {
  unsigned char* dd = (unsigned char*)d;
  const unsigned char* ss = (const unsigned char*)s;
  if (dd < ss) for (size_t i = 0; i < n; ++i) dd[i] = ss[i];
  else for (size_t i = n; i-- > 0;) dd[i] = ss[i];
  return d;
}
void* memset(void* d, int c, size_t n) {
  unsigned char* p = (unsigned char*)d;
  for (size_t i = 0; i < n; ++i) p[i] = (unsigned char)c;
  return d;
}
int memcmp(const void* a, const void* b, size_t n) {
  const unsigned char *x = (const unsigned char*)a, *y = (const unsigned char*)b;
  for (size_t i = 0; i < n; ++i) if (x[i] != y[i]) return x[i] < y[i] ? -1 : 1;
  return 0;
}
void __cxa_pure_virtual() { __builtin_trap(); }
int __cxa_atexit(void (*)(void*), void*, void*) { return 0; }
void* __dso_handle = nullptr;
}
void operator delete(void*) noexcept {}
void operator delete(void*, size_t) noexcept {}

