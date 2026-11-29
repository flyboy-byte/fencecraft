from datetime import datetime, timezone

from engine import db


def test_partition_cache_evicts_oldest_lookup_without_removing_reports(fresh_db, monkeypatch):
    monkeypatch.setattr(db, "PARTITION_CACHE_LIMIT", 2)
    timestamps = [int(datetime(2026, month, 1, tzinfo=timezone.utc).timestamp()) for month in (1, 2, 3)]
    database = db.Database(fresh_db)
    try:
        for timestamp in (timestamps[0], timestamps[1], timestamps[0], timestamps[2]):
            database.ensure_partitions({timestamp})
        assert list(database.partitions) == [(db.LIVE_SCHEMA, 2026, 1), (db.LIVE_SCHEMA, 2026, 3)]
        database.ensure_partitions({timestamps[1]})
        assert list(database.partitions) == [(db.LIVE_SCHEMA, 2026, 3), (db.LIVE_SCHEMA, 2026, 2)]
        with database.connection() as conn:
            assert conn.execute("SELECT count(*) AS n FROM pg_inherits WHERE inhparent='report'::regclass").fetchone()["n"] == 3
    finally:
        database.close()
