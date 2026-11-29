CREATE EXTENSION IF NOT EXISTS postgis WITH SCHEMA public;

-- Public demo only (server/engine/public.py): one row per visitor address per day, deleted after OP_VISITOR_DAYS.
CREATE TABLE IF NOT EXISTS public.visitor (
    ip text NOT NULL,
    day date NOT NULL,
    hits int NOT NULL DEFAULT 0,
    edits int NOT NULL DEFAULT 0,
    browser text NOT NULL DEFAULT '',
    last_seen timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (ip, day)
);

-- Public demo only: what visitors tell us (the feedback form). No IP address is stored with it.
CREATE TABLE IF NOT EXISTS public.feedback (
    id bigserial PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT now(),
    runs text NOT NULL DEFAULT '',     -- what they run: species, head, where
    tried text NOT NULL DEFAULT '',    -- virtual fence used or looked at
    wants text NOT NULL DEFAULT '',    -- what they'd use first, what's missing
    pay text NOT NULL DEFAULT '',      -- what they'd pay per head
    contact text NOT NULL DEFAULT ''   -- optional, only if they want an answer
);

CREATE TABLE IF NOT EXISTS public.sandbox (
    browser_hash bytea PRIMARY KEY,
    schema_name text UNIQUE NOT NULL,
    preset text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS public.sandbox_creation (
    ip text NOT NULL,
    day date NOT NULL,
    count integer NOT NULL,
    PRIMARY KEY (ip, day)
);

ALTER TABLE public.sandbox ADD COLUMN IF NOT EXISTS last_seen timestamptz NOT NULL DEFAULT now();
ALTER TABLE public.sandbox ADD COLUMN IF NOT EXISTS runner_state text NOT NULL DEFAULT 'awaiting_runner';
ALTER TABLE public.sandbox ADD COLUMN IF NOT EXISTS speed smallint NOT NULL DEFAULT 10;
ALTER TABLE public.sandbox ADD COLUMN IF NOT EXISTS paused boolean NOT NULL DEFAULT false;

ALTER TABLE public.sandbox ADD COLUMN IF NOT EXISTS overrides jsonb NOT NULL DEFAULT '{}';
ALTER TABLE public.sandbox ADD COLUMN IF NOT EXISTS skip_to bigint;

ALTER TABLE public.sandbox ADD COLUMN IF NOT EXISTS last_reset_at timestamptz;

CREATE TABLE IF NOT EXISTS public.sandbox_capacity (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    limited boolean NOT NULL,
    checked_at timestamptz NOT NULL DEFAULT now()
);
