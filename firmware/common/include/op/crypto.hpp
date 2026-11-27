// AES-128 (encrypt only) and AES-128-CCM (RFC 3610). Software reference; boards may swap in hardware AES
// behind the same functions. Tested against FIPS-197 and RFC 3610 vectors.
#pragma once
#include <cstddef>
#include <cstdint>

namespace op {

struct Aes128 {
  uint8_t rk[176];
  void set_key(const uint8_t key[16]);
  void encrypt(const uint8_t in[16], uint8_t out[16]) const;
};

// CCM with a 13-byte nonce (L = 2, so messages < 64 KiB) and tag length M in {4,6,8,...,16}.
// Encrypt: writes len bytes of ciphertext to out (may alias msg) and M bytes of tag.
void ccm_encrypt(const Aes128& aes, const uint8_t nonce[13], const uint8_t* aad, size_t aad_len,
                 const uint8_t* msg, size_t len, uint8_t* out, uint8_t* tag, size_t m);
// Decrypt and verify. Returns false (and zeroes out) if the tag does not match.
bool ccm_decrypt(const Aes128& aes, const uint8_t nonce[13], const uint8_t* aad, size_t aad_len,
                 const uint8_t* ct, size_t len, uint8_t* out, const uint8_t* tag, size_t m);

// Per-collar key: K_collar = AES-128(K_ranch, collar_id as 4 LE bytes, zero padded) (protocol-spec §5).
void derive_collar_key(const uint8_t ranch_key[16], uint32_t collar_id, uint8_t out[16]);

}  // namespace op
