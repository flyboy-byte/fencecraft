-- Applied at every start to the live ranch and every sandbox; every statement must be safe to repeat. A new column
-- needs its own ALTER TABLE ... ADD COLUMN IF NOT EXISTS. A new table also goes in RANCH_TABLES (db.py) and in
-- deploy/vps/rollback-live.sql. Tables follow docs/data-model.md, kept to what is used.
CREATE TABLE IF NOT EXISTS meta (key text PRIMARY KEY, value jsonb NOT NULL);

CREATE TABLE IF NOT EXISTS base_station (
  id text PRIMARY KEY,
  store_id text,               -- identifies the agent's local database; its sequence numbers belong to it
  last_seq bigint NOT NULL DEFAULT 0,
  last_seen timestamptz,
  stats jsonb NOT NULL DEFAULT '{}'
);

-- The latest known state of each collar (one animal per collar for now), so the live map is one small query.
CREATE TABLE IF NOT EXISTS collar (
  id bigint PRIMARY KEY,
  name text NOT NULL,
  retired boolean NOT NULL DEFAULT false,
  first_seen timestamptz NOT NULL DEFAULT now(),
  last_rx bigint,              -- ranch time (seconds) of the last message heard
  last_status bigint,          -- collar time of the newest STATUS applied
  last_fix bigint,             -- collar time of the last valid position
  lat double precision, lon double precision,
  batt smallint, temp smallint, solar_mv int, state smallint, zone smallint, speed real, flags int,
  fence_running int NOT NULL DEFAULT 0,
  audio_today int NOT NULL DEFAULT 0, pulse_today int NOT NULL DEFAULT 0,
  rssi smallint, snr real,
  no_fix_since bigint          -- collar time of the first report in the current run without a valid position
);

-- One row per STATUS: position, health and cue counters.
CREATE TABLE IF NOT EXISTS report (
  time timestamptz NOT NULL,   -- collar GPS time
  collar_id bigint NOT NULL,
  rx_time timestamptz NOT NULL,
  geom geometry(Point, 4326),  -- NULL when the position wasn't valid
  hdop real, sats smallint, speed real, batt smallint, solar_mv int, temp smallint, state smallint, zone smallint,
  fence_version int, flags int,
  audio_today smallint, pulse_today smallint,
  warnings smallint NOT NULL DEFAULT 0,  -- audio warnings since the collar's previous report
  evq smallint, rssi smallint, snr real, frame_counter bigint,
  PRIMARY KEY (collar_id, time)
) PARTITION BY RANGE (time);
CREATE INDEX IF NOT EXISTS report_time_brin ON report USING brin (time);

-- Events are the welfare record: kept forever.
CREATE TABLE IF NOT EXISTS event (
  id bigserial PRIMARY KEY,
  time timestamptz NOT NULL,   -- collar time, or receive time if the collar had none
  rx_time timestamptz NOT NULL,
  collar_time bigint NOT NULL, -- as sent (0 = the collar didn't know the time)
  collar_id bigint NOT NULL,
  code smallint NOT NULL, name text NOT NULL, value smallint NOT NULL, seq int NOT NULL,
  geom geometry(Point, 4326)
);
CREATE INDEX IF NOT EXISTS event_dedupe ON event (collar_id, seq, code, collar_time);
CREATE INDEX IF NOT EXISTS event_time ON event (time DESC);
CREATE INDEX IF NOT EXISTS event_collar_time ON event (collar_id, time DESC);

CREATE TABLE IF NOT EXISTS fence (
  version int PRIMARY KEY,
  seq bigserial,               -- creation order (the version is 16-bit on the collar and wraps)
  name text NOT NULL DEFAULT '',
  zone_width_m real NOT NULL,
  rings jsonb NOT NULL,        -- [inclusion, exclusion...] as [lon, lat]
  geom geometry(Polygon, 4326) NOT NULL,
  active_from bigint NOT NULL, -- ranch time (seconds)
  created_at timestamptz NOT NULL DEFAULT now(),
  created_ranch bigint NOT NULL,
  frames jsonb NOT NULL,       -- the downlink frames as sent to the radio
  warnings jsonb NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS config (
  version int PRIMARY KEY,
  seq bigserial,
  settings jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- Different cows on different fences. A fence with herd false was made for some collars only; the herd fence is the
-- newest herd one. A collar with a row here holds that fence instead, until the next herd fence clears the table.
ALTER TABLE fence ADD COLUMN IF NOT EXISTS herd boolean NOT NULL DEFAULT true;
ALTER TABLE config ADD COLUMN IF NOT EXISTS private boolean NOT NULL DEFAULT false;  -- one collar's own (v7 laggers)
CREATE TABLE IF NOT EXISTS collar_config (collar_id bigint PRIMARY KEY, version int NOT NULL);

CREATE TABLE IF NOT EXISTS collar_fence (
  collar_id bigint PRIMARY KEY,
  version int NOT NULL,
  since bigint NOT NULL        -- ranch time it was given
);
CREATE INDEX IF NOT EXISTS report_collar_time ON report (collar_id, time DESC);

-- Water, gates and other places worth knowing (server/engine/marks.py). No collar sees them; the sim drinks from water marks (#98 Q1).
CREATE TABLE IF NOT EXISTS mark (
  id bigserial PRIMARY KEY,
  kind text NOT NULL CHECK (kind IN ('water', 'gate', 'other')),
  name text NOT NULL DEFAULT '',
  lat double precision NOT NULL,
  lon double precision NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- What each collar has answered about a fence or config version.
CREATE TABLE IF NOT EXISTS delivery (
  collar_id bigint NOT NULL,
  grp smallint NOT NULL,       -- 0 fence, 1 config
  version int NOT NULL,
  status smallint NOT NULL,    -- 0 = stored by the collar
  at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (collar_id, grp, version)
);

CREATE TABLE IF NOT EXISTS alert (
  id bigserial PRIMARY KEY,
  collar_id bigint,            -- NULL: about the ranch
  type text NOT NULL,
  message text NOT NULL,
  raised_ranch bigint NOT NULL,
  raised_at timestamptz NOT NULL DEFAULT now(),
  cleared_at timestamptz,
  acked_at timestamptz,
  sent_at timestamptz,
  send_tries int NOT NULL DEFAULT 0
);
-- Switched off for the phone by the owner: listed in the app, never pushed. Not the same as sent (Codex #76).
ALTER TABLE alert ADD COLUMN IF NOT EXISTS muted boolean NOT NULL DEFAULT false;
CREATE UNIQUE INDEX IF NOT EXISTS alert_open ON alert (coalesce(collar_id, 0), type) WHERE cleared_at IS NULL;
CREATE INDEX IF NOT EXISTS alert_recent ON alert (raised_at DESC);

-- Saved paddocks (server/engine/paddocks.py, decision #90): drawn once and kept; saving one sends nothing. A fence sent
-- from a paddock remembers which, so the app can say which paddock the herd is in. The fence keeps its own shape.
CREATE TABLE IF NOT EXISTS paddock (
  id bigserial PRIMARY KEY,
  name text NOT NULL,
  rings jsonb NOT NULL,        -- [outline, keep-out...] as [lon, lat]
  zone_width_m real NOT NULL,
  created_ranch bigint NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE paddock ADD COLUMN IF NOT EXISTS archived boolean NOT NULL DEFAULT false;
ALTER TABLE fence ADD COLUMN IF NOT EXISTS paddock_id bigint;
-- When a move's fence became the herd fence (it switched on earlier for the cows already across): history draws
-- it as the herd's from here (audit 2026-12-02 #16).
ALTER TABLE fence ADD COLUMN IF NOT EXISTS herd_from bigint;

-- Groups with their own fence (server/engine/groups.py, app-gaps §6, A4). A collar is in at most one group. A group's
-- fence is a per-collar fence (collar_fence) for each member; a new herd fence leaves grouped collars on theirs.
CREATE TABLE IF NOT EXISTS herd_group (
  id bigserial PRIMARY KEY,
  name text NOT NULL,
  color text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE collar ADD COLUMN IF NOT EXISTS group_id bigint;
-- Animal record (A11, 2026-12-01): what a rancher writes down about the animal wearing the collar.
ALTER TABLE collar ADD COLUMN IF NOT EXISTS tag text;          -- ear tag
ALTER TABLE collar ADD COLUMN IF NOT EXISTS class text;        -- cow, heifer, steer, bull, calf, ...
ALTER TABLE collar ADD COLUMN IF NOT EXISTS born date;
ALTER TABLE collar ADD COLUMN IF NOT EXISTS notes text;
-- Off fence (#106): trailer, barn, vet. Her collar is sent FENCE_OFF and goes quiet; fence_on_at: when she was put back.
ALTER TABLE collar ADD COLUMN IF NOT EXISTS fence_off_at bigint;
ALTER TABLE collar ADD COLUMN IF NOT EXISTS fence_on_at bigint;
-- Collar time of the newest evidence behind fence_running (a STATUS or a FENCE_ACTIVE): older evidence arriving
-- late can't roll it back (Codex #76).
ALTER TABLE collar ADD COLUMN IF NOT EXISTS fence_seen_at bigint;
-- A spare put on a cow (engine/swap.py): the old collar is replaced_by the new one, which replaces it.
-- The firmware build the collar last booted (its BOOT event's value; 0: older than the field, O33).
ALTER TABLE collar ADD COLUMN IF NOT EXISTS firmware smallint;
ALTER TABLE collar ADD COLUMN IF NOT EXISTS firmware_at bigint;
ALTER TABLE collar ADD COLUMN IF NOT EXISTS replaces bigint;
ALTER TABLE collar ADD COLUMN IF NOT EXISTS replaced_by bigint;
-- A collar on the shelf (audit #123 F1): kept off fence, so it is quiet and outside every herd count, until it is
-- put on a cow with the swap.
ALTER TABLE collar ADD COLUMN IF NOT EXISTS spare boolean NOT NULL DEFAULT false;
-- Why and when an animal left the herd (#141): sold, died, culled, moved_off, or collar (taken out of use).
ALTER TABLE collar ADD COLUMN IF NOT EXISTS retired_reason text;
ALTER TABLE collar ADD COLUMN IF NOT EXISTS retired_on date;
ALTER TABLE paddock ADD COLUMN IF NOT EXISTS notes text;  -- the paddock page (2026-12-01)

-- Chute day records (#141): collar fit checks and grass heights, dated, with a note. Records only: nothing here
-- changes a fence or a cue.
CREATE TABLE IF NOT EXISTS fit_check (
  id bigserial PRIMARY KEY,
  collar_id bigint NOT NULL,
  checked_at bigint NOT NULL,   -- ranch time
  notes text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS fit_check_collar ON fit_check (collar_id, checked_at DESC);
CREATE TABLE IF NOT EXISTS paddock_height (
  id bigserial PRIMARY KEY,
  paddock_id bigint NOT NULL,
  height_cm real NOT NULL,
  residual_cm real,             -- left after grazing, when measured
  measured_at bigint NOT NULL,  -- ranch time
  notes text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS paddock_height_paddock ON paddock_height (paddock_id, measured_at DESC);

-- Phones subscribed to web push (#141). The endpoint is the phone's push service address; the keys encrypt for it.
CREATE TABLE IF NOT EXISTS push_subscription (
  id bigserial PRIMARY KEY,
  endpoint text NOT NULL UNIQUE,
  p256dh text NOT NULL,
  auth text NOT NULL,
  label text NOT NULL DEFAULT 'A phone',
  created_at timestamptz NOT NULL DEFAULT now(),
  last_ok_at timestamptz,
  last_error text
);
