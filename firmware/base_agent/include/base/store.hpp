// What a standalone base keeps in flash: the outbox of radio messages waiting for the engine, the radio's counters,
// and the downlinks the engine wants delivered. The embedded counterpart of base/agent/store.py, same rules:
//   - a message is confirmed (and an event ACKed to its collar) only after push() and sync() both returned true;
//   - sequence numbers are never reused, so the engine can drop repeats (it keeps the last one per store id);
//   - when full, the oldest routine messages go first (reports, base status); collar events and fence
//     acknowledgements are never dropped: with no room for one, push() fails and the collar keeps it (O9).
//
// Layout on the flash, from sector 0: two checkpoint slots, then two rings of sectors, each an append-only log.
//   keep ring:    collar events, fence acknowledgements, and the store's own small records (counters, upload progress)
//   routine ring: collar reports, base status
// Every record carries one global sequence number. A checkpoint is a snapshot of everything in RAM (counters,
// downlinks) up to a sequence number; after a restart the newest good checkpoint is loaded and the records after it
// replayed. A ring sector is erased only when every record in it is uploaded (or dropped) and covered by a checkpoint.
// No heap: every table is a fixed array. Sizes on the host: sizeof(Store), printed by `fcbase --sizes`.
#pragma once
#include <cstddef>
#include <cstdint>

#include "base/flash.hpp"

namespace opb {

struct StoreLayout {
  uint32_t ckpt_sectors = 8;      // per slot; two slots
  uint32_t keep_sectors = 64;
  uint32_t routine_sectors = 128;
  uint32_t total() const { return 2 * ckpt_sectors + keep_sectors + routine_sectors; }
};

struct DownlinkItem {  // one group the engine wants a collar to hold
  uint32_t collar = 0, tag = 0, attempt = 0;
  uint16_t blob = 0;  // index into the blob table
  uint8_t group = 0;
  uint8_t flags = 0;  // DL_ACKED, DL_FULL
};
constexpr uint8_t DL_ACKED = 1, DL_FULL = 2;

struct Blob {  // one downlink content (frames), shared by every collar that gets it
  uint32_t off = 0, crc = 0;
  uint16_t len = 0;
};

#ifndef OPB_MAX_COLLARS
#define OPB_MAX_COLLARS 512
#endif
#ifndef OPB_MAX_RING_SECTORS
#define OPB_MAX_RING_SECTORS 512
#endif
#ifndef OPB_BLOB_ARENA
#define OPB_BLOB_ARENA (24 * 1024)
#endif

class Store {
 public:
  // RAM is mostly these tables (the downlink state twice: current and staging). A build can set them smaller for a
  // small chip (OPB_MAX_COLLARS, OPB_MAX_RING_SECTORS, OPB_BLOB_ARENA); a store written by a build with larger limits
  // may not load in one with smaller ones, so they are fixed per product, not changed in the field.
  static constexpr int kMaxCollars = OPB_MAX_COLLARS;          // 512 as op::BaseRadio
  static constexpr int kMaxRingSectors = OPB_MAX_RING_SECTORS;  // per ring
  static constexpr int kMaxItems = 2 * kMaxCollars;            // a fence and a config per collar
  static constexpr int kMaxBlobs = 64;
  static constexpr uint32_t kBlobArena = OPB_BLOB_ARENA;
  static constexpr uint32_t kMaxRecord = 128;  // a USB message from the radio is at most 66 bytes

  enum Meta : uint8_t { META_BASE_FC = 1, META_RESERVED = 2, META_DROPPED = 3 };  // base fc comes from base status

  // Bytes one checkpoint slot needs (the layout's ckpt_sectors must cover it).
  static uint32_t checkpoint_bytes();
  // Opens the store, formatting the flash if it holds none. new_id (16 bytes, random) names a freshly formatted store.
  bool open(Flash& f, const StoreLayout& layout, const uint8_t new_id[16]);
  bool ok() const { return ok_; }

  // ---- outbox ----
  // Appends one radio message (a USB message from op::BaseRadio). false: not stored (full, or flash failed).
  bool push(const uint8_t* msg, size_t n);
  bool sync();  // false: what was pushed since the last sync may be lost: confirm nothing
  // Messages after the upload watermark, oldest first. fn returns false to stop. Returns how many were given.
  template <class F> int peek(int limit, F&& fn);
  // Collar events after `seq`, newest first (sent early while a backlog drains, Codex #95).
  template <class F> int events_after(uint32_t seq, int limit, F&& fn);
  bool delete_through(uint32_t seq);  // the engine has everything up to seq
  uint32_t backlog() const { return pending_; }
  uint32_t dropped() const { return dropped_; }
  uint32_t acked() const { return acked_; }
  const uint8_t* store_id() const { return id_; }

  // ---- radio counters ----
  uint32_t meta(Meta k) const;
  bool set_meta(Meta k, uint32_t v);  // durable after sync()
  int collar_count() const { return ncollars_; }
  uint32_t collar_id(int i) const { return collar_id_[i]; }
  uint32_t collar_fc(int i) const { return collar_fc_[i]; }

  // ---- downlinks ----
  int item_count() const { return nitems_; }
  DownlinkItem& item(int i) { return items_[i]; }
  const uint8_t* blob_data(uint16_t b) const { return arena_ + blobs_[b].off; }
  uint16_t blob_len(uint16_t b) const { return blobs_[b].len; }
  uint32_t blob_crc(uint16_t b) const { return blobs_[b].crc; }
  // Replace the whole downlink state (made with begin_downlinks / add_blob / add_item) and checkpoint it.
  void begin_downlinks();
  int add_blob(const uint8_t* frames, uint16_t len);  // -1: no room. Equal content is stored once
  bool add_item(const DownlinkItem& it);
  bool commit_downlinks();  // the staged state becomes the current one, item for item; false: not checkpointed
  int staged_items() const { return new_nitems_; }
  DownlinkItem& staged_item(int i) { return new_items_[i]; }
  const uint8_t* staged_blob_data(uint16_t b) const { return new_arena_ + new_blobs_[b].off; }
  uint16_t staged_blob_len(uint16_t b) const { return new_blobs_[b].len; }
  void abort_downlinks();
  int find_item(uint32_t collar, uint8_t group) const;

  bool checkpoint();  // write a snapshot now (done by itself when a ring needs room)

  struct Usage {
    uint32_t keep_used, keep_total, routine_used, routine_total, checkpoints, sectors_erased;
  };
  Usage usage() const;
  uint32_t next_seq() const { return next_seq_; }

 private:
  struct SectorInfo {
    uint32_t gen = 0, first_seq = 0, last_seq = 0, last_out_seq = 0;
    uint16_t n_out = 0;
    bool used = false;
  };
  struct Ring {
    uint8_t id = 0;
    uint32_t first = 0, n = 0;  // flash sectors
    SectorInfo s[kMaxRingSectors];
    uint16_t order[kMaxRingSectors];  // used sectors, oldest first
    uint16_t used = 0;
    uint32_t head_off = 0;  // append offset in the newest sector; 0: open a new one first
  };
  struct Rec {
    uint32_t seq;
    uint8_t type;
    uint16_t len;
    uint8_t body[kMaxRecord];
  };
  struct Cursor {  // walks one ring in sequence order
    const Ring* r = nullptr;
    int k = 0;  // position in order[]
    uint32_t off = 0;
    bool have = false;
    Rec rec;
  };
  enum RecType : uint8_t { REC_OUT = 1, REC_META = 2, REC_ACKED = 3 };

  bool format(const uint8_t new_id[16]);
  bool load_checkpoint();
  bool scan_ring(Ring& r);
  enum Put { PUT_OK, PUT_FULL, PUT_FAIL };
  Put append(Ring& r, uint8_t type, const uint8_t* body, uint16_t len);
  bool put(Ring& r, uint8_t type, const uint8_t* body, uint16_t len, bool may_drop);
  bool open_sector(Ring& r);
  bool reclaim(Ring& r);
  bool drop_oldest(Ring& r);
  bool sector_dead(const SectorInfo& s) const;
  uint32_t pending_in(const Ring& r, int k) const;
  bool read_rec(const Ring& r, int k, uint32_t off, Rec& out, uint32_t& next_off, bool& torn) const;
  void cursor_start(Cursor& c, const Ring& r, uint32_t after_seq) const;
  void cursor_next(Cursor& c) const;
  void apply(const Rec& rec);  // the effect of one record on RAM state (live, and when replaying)
  void apply_out(const uint8_t* m, size_t n);
  void saw_collar(uint32_t id, uint32_t fc);
  uint32_t sector_addr(uint32_t sector) const { return sector * ss_; }
  uint32_t slot_first(int slot) const { return uint32_t(slot) * layout_.ckpt_sectors; }

  Flash* f_ = nullptr;
  StoreLayout layout_;
  uint32_t ss_ = 0;
  bool ok_ = false;
  uint8_t id_[16] = {0};
  Ring keep_, routine_;
  uint32_t next_seq_ = 1, gen_ = 1;
  uint32_t covered_ = 0;  // every record up to here is in the newest checkpoint
  int slot_ = -1;         // slot holding the newest checkpoint
  uint32_t ckpt_gen_ = 0, checkpoints_ = 0, erased_ = 0;
  uint32_t acked_ = 0, pending_ = 0, dropped_ = 0, base_fc_ = 0, reserved_ = 0;
  int ncollars_ = 0;
  uint32_t collar_id_[kMaxCollars], collar_fc_[kMaxCollars];
  DownlinkItem items_[kMaxItems];
  int nitems_ = 0;
  Blob blobs_[kMaxBlobs];
  int nblobs_ = 0;
  uint8_t arena_[kBlobArena];
  uint32_t arena_n_ = 0;
  // Staging for a new downlink state; the current one stays usable until commit.
  DownlinkItem new_items_[kMaxItems];
  int new_nitems_ = 0;
  Blob new_blobs_[kMaxBlobs];
  int new_nblobs_ = 0;
  uint8_t new_arena_[kBlobArena];
  uint32_t new_arena_n_ = 0;
};

// ---- templates ----
template <class F> int Store::peek(int limit, F&& fn) {
  Cursor a, b;
  cursor_start(a, keep_, acked_);
  cursor_start(b, routine_, acked_);
  int given = 0;
  while (given < limit && (a.have || b.have)) {
    Cursor& c = (a.have && (!b.have || a.rec.seq < b.rec.seq)) ? a : b;
    if (c.rec.type == REC_OUT) {
      ++given;
      if (!fn(c.rec.seq, c.rec.body, size_t(c.rec.len))) break;
    }
    cursor_next(c);
  }
  return given;
}

template <class F> int Store::events_after(uint32_t seq, int limit, F&& fn) {
  // Newest first: collect the last `limit` positions, then read them back in reverse.
  constexpr int kMax = 64;
  if (limit > kMax) limit = kMax;
  if (limit <= 0) return 0;
  uint32_t seqs[kMax];
  int n = 0, start = 0;
  Cursor c;
  cursor_start(c, keep_, seq);
  while (c.have) {
    // Uplink (0x01) of type MT_EVENT (byte 9 == 3).
    if (c.rec.type == REC_OUT && c.rec.len >= 20 && c.rec.body[0] == 0x01 && c.rec.body[9] == 0x03) {
      if (n < limit) seqs[n++] = c.rec.seq;
      else { seqs[start] = c.rec.seq; start = (start + 1) % limit; }
    }
    cursor_next(c);
  }
  int given = 0;
  for (int i = n - 1; i >= 0; --i) {
    uint32_t want = seqs[(start + i) % limit];
    cursor_start(c, keep_, want - 1);
    if (c.have && c.rec.seq == want) {
      ++given;
      if (!fn(c.rec.seq, c.rec.body, size_t(c.rec.len))) break;
    }
  }
  return given;
}

}  // namespace opb
