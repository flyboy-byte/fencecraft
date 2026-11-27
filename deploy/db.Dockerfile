# Postgres with PostGIS from the official multi-arch image and Debian's package, so the same file builds for a Pi
# (arm64) and a server (amd64). docs/backend-engine.md.
FROM postgres:16
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-16-postgis-3 \
 && rm -rf /var/lib/apt/lists/*
