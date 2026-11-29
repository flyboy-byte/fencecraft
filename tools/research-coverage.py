"""Check a demo research archive and summarize its observed ranch hours."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def inspect(archive: Path) -> dict:
    with closing(sqlite3.connect(archive.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        with conn:
            conn.execute("BEGIN")
            if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("SQLite archive failed its integrity check")
            metadata = dict(conn.execute("SELECT key, value FROM metadata"))
            if metadata.get("format") != "1" or not metadata.get("last_success_utc"):
                raise ValueError("archive has no completed format 1 export")
            last_id = conn.execute("SELECT coalesce(max(id), 0) FROM observation").fetchone()[0]
            if int(metadata["cursor"]) != last_id:
                raise ValueError("saved cursor does not match the latest observation ID")

            sources = conn.execute("""
                WITH samples AS (
                    SELECT json_extract(payload, '$.source') AS source,
                           json_extract(payload, '$.run_key') AS run_key,
                           json_extract(payload, '$.ranch_hour') AS hour
                    FROM observation
                ), per_run AS (
                    SELECT source, count(DISTINCT hour) AS observed,
                           max(hour) - min(hour) + 1 - count(DISTINCT hour) AS missing
                    FROM samples GROUP BY source, run_key
                )
                SELECT source, count(*) AS runs, sum(observed) AS observed_hours,
                       sum(missing) AS interior_missing_hours,
                       count(*) FILTER (WHERE missing > 0) AS runs_with_gaps
                FROM per_run GROUP BY source ORDER BY source
            """).fetchall()
            usage_rows = conn.execute("SELECT count(*) FROM usage").fetchone()[0]
    return {"last_success_utc": metadata["last_success_utc"], "cursor": last_id,
            "usage_rows": usage_rows, "sources": [dict(row) for row in sources]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="SQLite archive from research-export.py")
    args = parser.parse_args()
    try:
        summary = inspect(args.archive)
    except (KeyError, OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"Research archive check failed: {error}\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
