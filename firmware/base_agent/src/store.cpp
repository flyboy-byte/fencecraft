#include "base/store.hpp"

#include <cstring>

#include "op/bytes.hpp"

using op::crc32;
using op::get_u16;
using op::get_u32;
using op::put_u16;
using op::put_u32;

namespace opb {
namespace {

constexpr uint32_t kSectorMagic = 0x52424346;  // "FCBR"
constexpr uint32_t kCkptMagic = 0x43424346;    // "FCBC"
constexpr uint32_t kCkptVersion = 1;
constexpr uint32_t kSecHdr = 16, kRecHdr = 12, kCkptHdr = 32;
constexpr uint32_t kMaxBody = 16 + 20 + 12 + Store::kMaxCollars * 8 + Store::kMaxItems * 16 + Store::kMaxBlobs * 12 +
                              Store::kBlobArena;

}  // namespace

uint32_t Store::checkpoint_bytes() { return kCkptHdr + kMaxBody; }

namespace {

constexpr uint8_t USB_UPLINK = 0x01, USB_BASE_STATUS = 0x02, USB_DOWNLINK_ACKED = 0x03, MT_EVENT = 0x03;

uint32_t align4(uint32_t n) { return (n + 3) & ~3u; }

bool keep_class(const uint8_t* m, size_t n) {
  return (m[0] == USB_UPLINK && n >= 20 && m[9] == MT_EVENT) || m[0] == USB_DOWNLINK_ACKED;
}

// Streams a checkpoint body into flash, CRC as it goes.
struct BodyWriter {
  Flash& f;
  uint32_t addr, n = 0, crc = 0;
  uint8_t buf[256];
  uint32_t fill = 0;
  bool ok = true;
  BodyWriter(Flash& fl, uint32_t a) : f(fl), addr(a) {}
  void put(const void* p, size_t len) {
    const auto* b = static_cast<const uint8_t*>(p);
    crc = crc32(b, len, crc);
    n += uint32_t(len);
    while (len) {
      size_t k = sizeof buf - fill < len ? sizeof buf - fill : len;
      std::memcpy(buf + fill, b, k);
      fill += uint32_t(k);
      b += k;
      len -= k;
      if (fill == sizeof buf) flush();
    }
  }
  void u16(uint16_t v) { uint8_t b[2]; put_u16(b, v); put(b, 2); }
  void u32(uint32_t v) { uint8_t b[4]; put_u32(b, v); put(b, 4); }
  void flush() {
    if (fill && ok) ok = f.program(addr, buf, fill);
    addr += fill;
    fill = 0;
  }
};

// Reads a checkpoint body straight from flash, a field at a time (no RAM copy of the whole body).
struct BodyReader {
  Flash& f;
  uint32_t addr, left;
  bool ok = true;
  bool take(void* out, size_t k) {
    if (!ok || k > left || !f.read(addr, out, k)) return ok = false;
    addr += uint32_t(k);
    left -= uint32_t(k);
    return true;
  }
  uint16_t u16() { uint8_t b[2] = {0}; take(b, 2); return get_u16(b); }
  uint32_t u32() { uint8_t b[4] = {0}; take(b, 4); return get_u32(b); }
};

bool body_crc_ok(Flash& f, uint32_t addr, uint32_t len, uint32_t want) {
  uint8_t buf[256];
  uint32_t c = 0;
  for (uint32_t o = 0; o < len; o += sizeof buf) {
    const uint32_t k = len - o < sizeof buf ? len - o : uint32_t(sizeof buf);
    if (!f.read(addr + o, buf, k)) return false;
    c = crc32(buf, k, c);
  }
  return c == want;
}

}  // namespace

// ---------------------------------------------------------------- open, format, checkpoints

bool Store::open(Flash& f, const StoreLayout& layout, const uint8_t new_id[16]) {
  f_ = &f;
  layout_ = layout;
  ss_ = f.sector_size();
  ok_ = false;
  if (layout.total() > f.sector_count() || layout.keep_sectors < 2 || layout.routine_sectors < 2 ||
      layout.keep_sectors > uint32_t(kMaxRingSectors) || layout.routine_sectors > uint32_t(kMaxRingSectors) ||
      layout.ckpt_sectors * ss_ < kCkptHdr + kMaxBody || ss_ < 512)
    return false;
  keep_ = Ring();
  routine_ = Ring();
  keep_.id = 1;
  keep_.first = 2 * layout.ckpt_sectors;
  keep_.n = layout.keep_sectors;
  routine_.id = 2;
  routine_.first = keep_.first + keep_.n;
  routine_.n = layout.routine_sectors;
  ncollars_ = nitems_ = nblobs_ = 0;
  arena_n_ = 0;
  acked_ = pending_ = dropped_ = base_fc_ = reserved_ = 0;
  next_seq_ = 1;
  gen_ = 1;
  if (!load_checkpoint()) return ok_ = format(new_id);
  if (!scan_ring(keep_) || !scan_ring(routine_)) return false;
  // Replay what came after the checkpoint, in sequence order across both rings.
  Cursor a, b;
  cursor_start(a, keep_, covered_);
  cursor_start(b, routine_, covered_);
  uint32_t last = covered_;
  while (a.have || b.have) {
    Cursor& c = (a.have && (!b.have || a.rec.seq < b.rec.seq)) ? a : b;
    apply(c.rec);
    if (c.rec.seq > last) last = c.rec.seq;
    cursor_next(c);
  }
  const Ring* const rings[] = {&keep_, &routine_};
  for (const Ring* r : rings)
    for (int k = 0; k < r->used; ++k)
      if (r->s[r->order[k]].last_seq > last) last = r->s[r->order[k]].last_seq;
  if (last + 1 > next_seq_) next_seq_ = last + 1;
  pending_ = 0;
  for (const Ring* r : rings)
    for (int k = 0; k < r->used; ++k) pending_ += pending_in(*r, k);
  return ok_ = true;
}

bool Store::format(const uint8_t new_id[16]) {
  for (uint32_t s = 0; s < layout_.total(); ++s)
    if (!f_->erase(s)) return false;
  erased_ += layout_.total();
  std::memcpy(id_, new_id, 16);
  slot_ = -1;
  ckpt_gen_ = 0;
  covered_ = 0;
  return checkpoint() && f_->sync();
}

bool Store::checkpoint() {
  const int slot = slot_ == 0 ? 1 : 0;
  const uint32_t base = sector_addr(slot_first(slot));
  for (uint32_t s = 0; s < layout_.ckpt_sectors; ++s)
    if (!f_->erase(slot_first(slot) + s)) return false;
  erased_ += layout_.ckpt_sectors;
  BodyWriter w(*f_, base + kCkptHdr);
  w.put(id_, 16);
  w.u32(acked_);
  w.u32(dropped_);
  w.u32(base_fc_);
  w.u32(reserved_);
  w.u32(0);
  w.u16(uint16_t(ncollars_));
  w.u16(uint16_t(nitems_));
  w.u16(uint16_t(nblobs_));
  w.u16(0);
  w.u32(arena_n_);
  for (int i = 0; i < ncollars_; ++i) {
    w.u32(collar_id_[i]);
    w.u32(collar_fc_[i]);
  }
  for (int i = 0; i < nitems_; ++i) {
    const DownlinkItem& it = items_[i];
    w.u32(it.collar);
    w.u32(it.tag);
    w.u32(it.attempt);
    w.u16(it.blob);
    uint8_t gf[2] = {it.group, it.flags};
    w.put(gf, 2);
  }
  for (int i = 0; i < nblobs_; ++i) {
    w.u32(blobs_[i].off);
    w.u32(blobs_[i].crc);
    w.u16(blobs_[i].len);
    w.u16(0);
  }
  w.put(arena_, arena_n_);
  w.flush();
  if (!w.ok) return false;
  // The header goes last: until it is written this slot isn't a checkpoint, and the other one still is.
  const uint32_t covered = next_seq_ - 1;
  uint8_t h[kCkptHdr];
  put_u32(h, kCkptMagic);
  put_u32(h + 4, ckpt_gen_ + 1);
  put_u32(h + 8, covered);
  put_u32(h + 12, next_seq_);
  put_u32(h + 16, w.n);
  put_u32(h + 20, w.crc);
  put_u32(h + 24, kCkptVersion);
  put_u32(h + 28, crc32(h, 28));
  if (!f_->program(base, h, sizeof h) || !f_->sync()) return false;
  slot_ = slot;
  ++ckpt_gen_;
  covered_ = covered;
  ++checkpoints_;
  return true;
}

bool Store::load_checkpoint() {
  int best = -1;
  uint32_t best_gen = 0;
  uint8_t h[2][kCkptHdr];
  for (int slot = 0; slot < 2; ++slot) {
    const uint32_t base = sector_addr(slot_first(slot));
    uint8_t* hh = h[slot];
    if (!f_->read(base, hh, kCkptHdr) || get_u32(hh) != kCkptMagic || get_u32(hh + 28) != crc32(hh, 28) ||
        get_u32(hh + 24) != kCkptVersion || get_u32(hh + 16) > kMaxBody ||
        !body_crc_ok(*f_, base + kCkptHdr, get_u32(hh + 16), get_u32(hh + 20)))
      continue;
    if (best < 0 || get_u32(hh + 4) > best_gen) {
      best = slot;
      best_gen = get_u32(hh + 4);
    }
  }
  if (best < 0) return false;
  const uint8_t* hh = h[best];
  BodyReader r{*f_, sector_addr(slot_first(best)) + kCkptHdr, get_u32(hh + 16)};
  r.take(id_, 16);
  acked_ = r.u32();
  dropped_ = r.u32();
  base_fc_ = r.u32();
  reserved_ = r.u32();
  r.u32();
  ncollars_ = r.u16();
  nitems_ = r.u16();
  nblobs_ = r.u16();
  r.u16();
  arena_n_ = r.u32();
  if (!r.ok || ncollars_ > kMaxCollars || nitems_ > kMaxItems || nblobs_ > kMaxBlobs || arena_n_ > kBlobArena)
    return false;
  for (int i = 0; i < ncollars_; ++i) {
    collar_id_[i] = r.u32();
    collar_fc_[i] = r.u32();
  }
  for (int i = 0; i < nitems_; ++i) {
    DownlinkItem& it = items_[i];
    it.collar = r.u32();
    it.tag = r.u32();
    it.attempt = r.u32();
    it.blob = r.u16();
    uint8_t gf[2] = {0, 0};
    r.take(gf, 2);
    it.group = gf[0];
    it.flags = gf[1];
  }
  for (int i = 0; i < nblobs_; ++i) {
    blobs_[i].off = r.u32();
    blobs_[i].crc = r.u32();
    blobs_[i].len = r.u16();
    r.u16();
  }
  r.take(arena_, arena_n_);
  if (!r.ok) return false;
  slot_ = best;
  ckpt_gen_ = best_gen;
  covered_ = get_u32(hh + 8);
  next_seq_ = get_u32(hh + 12);
  ++checkpoints_;
  return true;
}

// ---------------------------------------------------------------- rings

bool Store::read_rec(const Ring& r, int k, uint32_t off, Rec& out, uint32_t& next_off, bool& torn) const {
  torn = false;
  if (off + kRecHdr > ss_) return false;
  const uint32_t addr = sector_addr(r.first + r.order[k]) + off;
  uint8_t h[kRecHdr];
  if (!f_->read(addr, h, kRecHdr)) return false;
  if (get_u32(h) == 0xFFFFFFFFu) return false;  // free space
  const uint16_t len = get_u16(h + 6);
  if (len > kMaxRecord || off + align4(kRecHdr + len) > ss_ || !f_->read(addr + kRecHdr, out.body, len)) {
    torn = true;
    return false;
  }
  uint32_t c = crc32(h, 8);
  c = crc32(out.body, len, c);
  if (c != get_u32(h + 8)) {
    torn = true;
    return false;
  }
  out.seq = get_u32(h);
  out.type = h[4];
  out.len = len;
  next_off = off + align4(kRecHdr + len);
  return true;
}

bool Store::scan_ring(Ring& r) {
  r.used = 0;
  r.head_off = 0;
  for (uint32_t i = 0; i < r.n; ++i) {
    r.s[i] = SectorInfo();
    uint8_t h[kSecHdr];
    if (!f_->read(sector_addr(r.first + i), h, kSecHdr)) return false;
    if (get_u32(h) != kSectorMagic || get_u32(h + 4) != r.id || get_u32(h + 12) != crc32(h, 12)) continue;
    r.s[i].used = true;
    r.s[i].gen = get_u32(h + 8);
    if (r.s[i].gen >= gen_) gen_ = r.s[i].gen + 1;
    int k = r.used++;  // insertion sort by gen: oldest first
    while (k > 0 && r.s[r.order[k - 1]].gen > r.s[i].gen) {
      r.order[k] = r.order[k - 1];
      --k;
    }
    r.order[k] = uint16_t(i);
  }
  static Rec rec;
  for (int k = 0; k < r.used; ++k) {
    SectorInfo& s = r.s[r.order[k]];
    uint32_t off = kSecHdr, next = 0;
    bool torn = false;
    while (read_rec(r, k, off, rec, next, torn)) {
      if (!s.first_seq) s.first_seq = rec.seq;
      s.last_seq = rec.seq;
      if (rec.type == REC_OUT) {
        s.last_out_seq = rec.seq;
        ++s.n_out;
      }
      off = next;
    }
    // The newest sector takes more records after the last good one, unless a torn write left anything there.
    if (k == r.used - 1) {
      r.head_off = torn ? 0 : off;
      uint8_t buf[64];
      for (uint32_t o = off; r.head_off && o < ss_; o += sizeof buf) {
        const uint32_t n = ss_ - o < sizeof buf ? ss_ - o : uint32_t(sizeof buf);
        if (!f_->read(sector_addr(r.first + r.order[k]) + o, buf, n)) return false;
        for (uint32_t j = 0; j < n; ++j)
          if (buf[j] != 0xFF) r.head_off = 0;
      }
    }
  }
  return true;
}

void Store::cursor_start(Cursor& c, const Ring& r, uint32_t after_seq) const {
  c.r = &r;
  c.have = false;
  for (c.k = 0; c.k < r.used; ++c.k) {
    const SectorInfo& s = r.s[r.order[c.k]];
    if (s.first_seq && s.last_seq > after_seq) break;
  }
  c.off = kSecHdr;
  for (;;) {
    cursor_next(c);
    if (!c.have || c.rec.seq > after_seq) return;
  }
}

void Store::cursor_next(Cursor& c) const {
  const Ring& r = *c.r;
  while (c.k < r.used) {
    uint32_t next = 0;
    bool torn = false;
    if (read_rec(r, c.k, c.off, c.rec, next, torn)) {
      c.off = next;
      c.have = true;
      return;
    }
    ++c.k;
    c.off = kSecHdr;
  }
  c.have = false;
}

bool Store::open_sector(Ring& r) {
  if (r.used >= r.n) return false;
  uint32_t i = r.used ? (r.order[r.used - 1] + 1u) % r.n : 0;
  while (r.s[i].used) i = (i + 1) % r.n;
  const uint32_t sec = r.first + i;
  // Free sectors were erased when they were reclaimed; a torn erase or a format interrupted leaves junk: erase again.
  uint8_t buf[256];
  bool blank = true;
  for (uint32_t o = 0; o < ss_ && blank; o += sizeof buf) {
    if (!f_->read(sector_addr(sec) + o, buf, sizeof buf)) return false;
    for (uint8_t b : buf) blank &= b == 0xFF;
  }
  if (!blank) {
    if (!f_->erase(sec)) return false;
    ++erased_;
  }
  uint8_t h[kSecHdr];
  put_u32(h, kSectorMagic);
  put_u32(h + 4, r.id);
  put_u32(h + 8, gen_);
  put_u32(h + 12, crc32(h, 12));
  if (!f_->program(sector_addr(sec), h, kSecHdr)) return false;
  r.s[i] = SectorInfo();
  r.s[i].used = true;
  r.s[i].gen = gen_++;
  r.order[r.used++] = uint16_t(i);
  r.head_off = kSecHdr;
  return true;
}

Store::Put Store::append(Ring& r, uint8_t type, const uint8_t* body, uint16_t len) {
  const uint32_t size = align4(kRecHdr + len);
  if (len > kMaxRecord || size > ss_ - kSecHdr) return PUT_FAIL;
  if (!r.head_off || r.head_off + size > ss_)
    if (!open_sector(r)) return r.used >= r.n ? PUT_FULL : PUT_FAIL;
  uint8_t buf[kRecHdr + kMaxRecord + 4];
  std::memset(buf, 0xFF, sizeof buf);
  const uint32_t seq = next_seq_++;
  put_u32(buf, seq);
  buf[4] = type;
  buf[5] = 0;
  put_u16(buf + 6, len);
  std::memcpy(buf + kRecHdr, body, len);
  uint32_t c = crc32(buf, 8);
  put_u32(buf + 8, crc32(body, len, c));
  SectorInfo& s = r.s[r.order[r.used - 1]];
  if (!f_->program(sector_addr(r.first + r.order[r.used - 1]) + r.head_off, buf, size)) {
    r.head_off = 0;  // maybe torn: the next record goes to a fresh sector
    return PUT_FAIL;
  }
  r.head_off += size;
  if (!s.first_seq) s.first_seq = seq;
  s.last_seq = seq;
  if (type == REC_OUT) {
    s.last_out_seq = seq;
    ++s.n_out;
  }
  Rec rec;
  rec.seq = seq;
  rec.type = type;
  rec.len = len;
  std::memcpy(rec.body, body, len);
  apply(rec);
  return PUT_OK;
}

bool Store::sector_dead(const SectorInfo& s) const {
  return (!s.n_out || s.last_out_seq <= acked_) && s.last_seq <= covered_;
}

uint32_t Store::pending_in(const Ring& r, int k) const {
  const SectorInfo& s = r.s[r.order[k]];
  if (!s.n_out || s.last_out_seq <= acked_) return 0;
  if (s.first_seq > acked_) return s.n_out;
  uint32_t n = 0, off = kSecHdr, next = 0;
  bool torn = false;
  static Rec rec;
  while (read_rec(r, k, off, rec, next, torn)) {
    if (rec.type == REC_OUT && rec.seq > acked_) ++n;
    off = next;
  }
  return n;
}

bool Store::reclaim(Ring& r) {
  while (r.used > 1 && sector_dead(r.s[r.order[0]])) {
    const uint16_t i = r.order[0];
    if (!f_->erase(r.first + i)) return false;
    ++erased_;
    r.s[i] = SectorInfo();
    for (int k = 1; k < r.used; ++k) r.order[k - 1] = r.order[k];
    --r.used;
  }
  return true;
}

bool Store::drop_oldest(Ring& r) {
  if (r.used <= 1) return false;
  const uint16_t i = r.order[0];
  if (r.s[i].last_seq > covered_ && !checkpoint()) return false;
  const uint32_t n = pending_in(r, 0);
  // Counted before the erase: a power cut in between over-reports a loss rather than hiding one.
  dropped_ += n;
  pending_ -= n;
  set_meta(META_DROPPED, dropped_);
  if (!f_->erase(r.first + i)) return false;
  ++erased_;
  r.s[i] = SectorInfo();
  for (int k = 1; k < r.used; ++k) r.order[k - 1] = r.order[k];
  --r.used;
  return true;
}

bool Store::put(Ring& r, uint8_t type, const uint8_t* body, uint16_t len, bool may_drop) {
  for (int attempt = 0; attempt < 3; ++attempt) {
    Put p = append(r, type, body, len);
    if (p == PUT_OK) return true;
    if (p == PUT_FAIL) return false;
    // Full: free what is uploaded and checkpointed; then, for routine messages only, drop the oldest.
    if (!reclaim(r)) return false;
    if (r.used < r.n) continue;
    if (r.s[r.order[0]].last_seq > covered_) {
      if (!checkpoint() || !reclaim(r)) return false;
      if (r.used < r.n) continue;
    }
    if (!may_drop || !drop_oldest(r)) return false;
  }
  return false;
}

// ---------------------------------------------------------------- records and their effects

void Store::saw_collar(uint32_t id, uint32_t fc) {
  // The newest counter wins even if it's lower: a collar that was reflashed starts again (as store.py).
  for (int i = 0; i < ncollars_; ++i)
    if (collar_id_[i] == id) {
      collar_fc_[i] = fc;
      return;
    }
  if (ncollars_ < kMaxCollars) {
    collar_id_[ncollars_] = id;
    collar_fc_[ncollars_++] = fc;
  }
}

void Store::apply_out(const uint8_t* m, size_t n) {
  if (!n) return;
  if (m[0] == USB_UPLINK && n >= 20) {
    saw_collar(get_u32(m + 5), get_u32(m + 11));
  } else if (m[0] == USB_BASE_STATUS && n >= 29) {
    const uint32_t fc = get_u32(m + 25);
    if (fc > base_fc_) base_fc_ = fc;  // a late one never lowers it
  } else if (m[0] == USB_DOWNLINK_ACKED && n >= 9) {
    const uint32_t collar = get_u32(m + 1);
    const uint8_t group = m[5], status = m[8];
    const uint16_t tag = get_u16(m + 6);
    for (int i = 0; i < nitems_; ++i) {
      DownlinkItem& it = items_[i];
      if (it.collar == collar && it.group == group && uint16_t(it.tag) == tag)
        it.flags = uint8_t((status == 0 ? DL_ACKED : 0) | (status == 0xFF ? DL_FULL : 0));
    }
  }
}

void Store::apply(const Rec& rec) {
  if (rec.type == REC_OUT) {
    apply_out(rec.body, rec.len);
  } else if (rec.type == REC_META && rec.len >= 8) {
    const uint32_t v = get_u32(rec.body + 4);
    if (rec.body[0] == META_RESERVED) reserved_ = v;
    else if (rec.body[0] == META_DROPPED) dropped_ = v;
    else if (rec.body[0] == META_BASE_FC && v > base_fc_) base_fc_ = v;
  } else if (rec.type == REC_ACKED && rec.len >= 4) {
    const uint32_t v = get_u32(rec.body);
    if (v > acked_) acked_ = v;
  }
}

bool Store::push(const uint8_t* msg, size_t n) {
  if (!ok_ || !n || n > kMaxRecord) return false;
  const bool keep = keep_class(msg, n);
  if (!put(keep ? keep_ : routine_, REC_OUT, msg, uint16_t(n), !keep)) return false;
  ++pending_;
  return true;
}

bool Store::sync() { return ok_ && f_->sync(); }

uint32_t Store::meta(Meta k) const {
  return k == META_BASE_FC ? base_fc_ : k == META_RESERVED ? reserved_ : dropped_;
}

bool Store::set_meta(Meta k, uint32_t v) {
  uint8_t b[8] = {uint8_t(k), 0, 0, 0};
  put_u32(b + 4, v);
  return put(keep_, REC_META, b, sizeof b, false);
}

bool Store::delete_through(uint32_t seq) {
  if (!ok_) return false;
  if (seq >= next_seq_) seq = next_seq_ - 1;
  if (seq <= acked_) return true;
  // Count what leaves the backlog: the records between the old and the new mark.
  uint32_t gone = 0;
  peek(1 << 30, [&](uint32_t s, const uint8_t*, size_t) {
    if (s > seq) return false;
    ++gone;
    return true;
  });
  pending_ = gone > pending_ ? 0 : pending_ - gone;
  uint8_t b[4];
  put_u32(b, seq);
  // The mark moves first, so a full ring can make room from what the engine just took (a checkpoint written on the
  // way records it too). If the record can't be written, after a restart the engine is sent those messages again and
  // drops them: it keeps the last sequence per store.
  acked_ = seq;
  const bool durable = put(keep_, REC_ACKED, b, 4, false);
  return durable && f_->sync() && reclaim(keep_) && reclaim(routine_);
}

// ---------------------------------------------------------------- downlinks

int Store::find_item(uint32_t collar, uint8_t group) const {
  for (int i = 0; i < nitems_; ++i)
    if (items_[i].collar == collar && items_[i].group == group) return i;
  return -1;
}

void Store::begin_downlinks() { new_nitems_ = new_nblobs_ = 0, new_arena_n_ = 0; }
void Store::abort_downlinks() { begin_downlinks(); }

int Store::add_blob(const uint8_t* frames, uint16_t len) {
  const uint32_t c = crc32(frames, len);
  for (int i = 0; i < new_nblobs_; ++i)
    if (new_blobs_[i].crc == c && new_blobs_[i].len == len && !std::memcmp(new_arena_ + new_blobs_[i].off, frames, len))
      return i;
  if (new_nblobs_ >= kMaxBlobs || new_arena_n_ + len > kBlobArena) return -1;
  Blob& b = new_blobs_[new_nblobs_];
  b.off = new_arena_n_;
  b.crc = c;
  b.len = len;
  std::memcpy(new_arena_ + new_arena_n_, frames, len);
  new_arena_n_ += len;
  return new_nblobs_++;
}

bool Store::add_item(const DownlinkItem& it) {
  if (new_nitems_ >= kMaxItems || it.blob >= new_nblobs_) return false;
  new_items_[new_nitems_++] = it;
  return true;
}

bool Store::commit_downlinks() {
  std::memcpy(items_, new_items_, sizeof(DownlinkItem) * size_t(new_nitems_));
  nitems_ = new_nitems_;
  std::memcpy(blobs_, new_blobs_, sizeof(Blob) * size_t(new_nblobs_));
  nblobs_ = new_nblobs_;
  std::memcpy(arena_, new_arena_, new_arena_n_);
  arena_n_ = new_arena_n_;
  begin_downlinks();
  return checkpoint();
}

Store::Usage Store::usage() const {
  return {keep_.used, keep_.n, routine_.used, routine_.n, checkpoints_, erased_};
}

}  // namespace opb
