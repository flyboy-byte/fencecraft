"""Copy demo research to a private SQLite archive through the owner API."""

import argparse
import getpass
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import httpx

FORMAT = 1
PAGE_SIZE = 500


def read_collection(client, path, name, **params):
    response = client.get(path, params=params)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get(name), list):
        raise ValueError(f"unsupported {name} export format")
    return data


def export(client, archive: Path):
    """Update observations, daily usage and the cursor in one local transaction."""
    archive.touch(mode=0o600, exist_ok=True)
    origin = str(client.base_url)
    with closing(sqlite3.connect(archive, isolation_level="IMMEDIATE")) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS observation (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS usage (day TEXT, preset TEXT, action TEXT, count INTEGER NOT NULL, "
                     "PRIMARY KEY (day, preset, action))")
        meta = dict(conn.execute("SELECT key, value FROM metadata"))
        if meta.get("origin", origin) != origin or meta.get("format", str(FORMAT)) != str(FORMAT):
            raise ValueError("this archive belongs to another origin or format")
        cursor = int(meta.get("cursor", "0"))
        copied = 0
        while True:
            data = read_collection(client, "/api/research/observations", "observations", after=cursor, limit=PAGE_SIZE)
            rows = data["observations"]
            for row in rows:
                if not isinstance(row["id"], int) or row["id"] <= cursor:
                    raise ValueError("observations arrived out of order")
                cursor = row["id"]
                conn.execute("INSERT INTO observation VALUES (?,?)", (cursor, json.dumps(row)))
                copied += 1
            if data["next_after"] is None:
                break
            if not rows or data["next_after"] != cursor:
                raise ValueError("observation page returned an invalid cursor")

        usage = read_collection(client, "/api/research/usage", "usage")["usage"]
        conn.executemany(
            "INSERT INTO usage VALUES (?,?,?,?) ON CONFLICT (day, preset, action) DO UPDATE SET count=excluded.count",
            [(row["day"], row["preset"], row["action"], row["count"]) for row in usage],
        )
        conn.executemany("INSERT OR REPLACE INTO metadata VALUES (?,?)", {
            "origin": origin, "format": str(FORMAT), "cursor": str(cursor),
            "last_success_utc": datetime.now(timezone.utc).isoformat(),
        }.items())
    return copied, len(usage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", help="HTTPS ranch origin, such as https://ranch.example.com")
    parser.add_argument("archive", type=Path, help="SQLite output file")
    args = parser.parse_args()
    origin = httpx.URL(args.origin)
    if (origin.path not in ("", "/") or origin.userinfo or origin.query or origin.fragment
            or not origin.host or (origin.scheme != "https" and
                                   (origin.scheme != "http" or origin.host not in ("localhost", "127.0.0.1", "::1")))):
        parser.error("use an HTTPS origin or localhost HTTP for testing")
    token = os.environ.get("OP_RESEARCH_TOKEN")
    try:
        with httpx.Client(base_url=origin, timeout=15, trust_env=False) as client:
            if not token:
                response = client.post("/api/login", json={"password": getpass.getpass("Ranch owner password: ")})
                response.raise_for_status()
                token = response.json()["token"]
            client.headers["Authorization"] = f"Bearer {token}"
            observations, usage = export(client, args.archive)
    except (httpx.HTTPError, ValueError, KeyError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"Research export failed: {error}\n")
    print(f"Saved {observations} new observations and refreshed {usage} daily totals.")


if __name__ == "__main__":
    main()
