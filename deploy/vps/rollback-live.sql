-- Move the live ranch back to the layout engines before the sandbox use (tables in `public`).
-- The reverse of migrate_live in server/engine/db.py. Stop the engine, sim, agent and sandbox worker first.
-- Run it as a database superuser; any error leaves everything as it was:
--   sudo -u postgres psql -p <port> -d openpasture -v ON_ERROR_STOP=1 < deploy/vps/rollback-live.sql
-- Sandbox ranches and the public.sandbox*/demo_* tables stay; an older engine ignores them.
BEGIN;
SELECT pg_advisory_xact_lock(20304);  -- LOCK_ID: no engine applies a schema meanwhile
DO $$
DECLARE
    ranch text[] := ARRAY['meta','base_station','collar','report','event','fence','config','delivery','alert','mark','collar_fence','paddock','herd_group','collar_config','fit_check','paddock_height','push_subscription'];
    t record;
    used boolean;
BEGIN
    IF to_regclass('ranch_live.meta') IS NULL THEN
        RAISE EXCEPTION 'no live ranch in schema ranch_live: nothing to move back';
    END IF;
    -- Empty tables an older engine may have made are removed; a table with data stops the script.
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename = ANY (ranch) LOOP
        EXECUTE format('SELECT EXISTS (SELECT 1 FROM public.%I)', t.tablename) INTO used;
        IF used THEN
            RAISE EXCEPTION 'public.% holds data: both layouts are in use, nothing was changed', t.tablename;
        END IF;
    END LOOP;
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename = ANY (ranch) LOOP
        EXECUTE format('DROP TABLE IF EXISTS public.%I', t.tablename);
    END LOOP;
    -- Every table, the report partitions included. Their indexes and sequences go with them.
    FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'ranch_live' LOOP
        EXECUTE format('ALTER TABLE ranch_live.%I SET SCHEMA public', t.tablename);
    END LOOP;
    DROP SCHEMA ranch_live;  -- fails, and undoes all of this, if anything was left in it
END $$;
COMMIT;
