-- Applied at every start; every statement is safe to repeat. Tables follow docs/data-model.md, kept to what is used.
CREATE EXTENSION IF NOT EXISTS postgis;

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
CREATE UNIQUE INDEX IF NOT EXISTS alert_open ON alert (coalesce(collar_id, 0), type) WHERE cleared_at IS NULL;
CREATE INDEX IF NOT EXISTS alert_recent ON alert (raised_at DESC);

-- Public demo only (server/engine/public.py): one row per visitor address per day, deleted after OP_VISITOR_DAYS.
CREATE TABLE IF NOT EXISTS visitor (
    ip text NOT NULL,
    day date NOT NULL,
    hits int NOT NULL DEFAULT 0,
    edits int NOT NULL DEFAULT 0,
    browser text NOT NULL DEFAULT '',
    last_seen timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (ip, day)
);

-- Public demo only: what visitors tell us (the feedback form). No IP address is stored with it.
CREATE TABLE IF NOT EXISTS feedback (
    id bigserial PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT now(),
    runs text NOT NULL DEFAULT '',     -- what they run: species, head, where
    tried text NOT NULL DEFAULT '',    -- virtual fence used or looked at
    wants text NOT NULL DEFAULT '',    -- what they'd use first, what's missing
    pay text NOT NULL DEFAULT '',      -- what they'd pay per head
    contact text NOT NULL DEFAULT ''   -- optional, only if they want an answer
);
