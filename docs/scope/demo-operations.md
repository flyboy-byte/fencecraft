# Fencecraft demo operations and research

The public ranch and browser-owned sandbox are a way to learn over time. The live demo runs a shared simulated
ranch at real time. The sandbox lets cattle operators rehearse moves, try different conditions, and inspect
delivery and behavior. Use each dataset for the question it can answer.

## Resource budget

Give the shared ranch and database priority. The sandbox worker has its own systemd unit, process limits,
and run directory. The review template starts with two awake ranches, 50 cattle per ranch, a 60× speed ceiling,
a 75% CPU quota for the whole sandbox worker, and memory high/max at 192/320 MiB. These are staging starting
points. Record actual headroom and revise the limits before publicity. [Runner](../../server/engine/sandbox_runner.py) · [Service template](../../deploy/vps/open-pasture-sandbox.service)

The worker samples its run filesystem, host memory and Linux cgroup v2 headroom. It considers the leaf cgroup and
its ancestors, including inherited soft limits and a 32 MiB reserve below each hard memory limit. On low disk, low memory, or unavailable run storage,
it stops sandbox work. It skips new checkpoints when storage is constrained and waits for sustained recovery.
The site refuses new sandbox allocation and reset while the capacity report is fresh and limited. The worker
only steps a bounded number of simulated seconds in one pass. Keep the registry count, per-address daily create
limit, reset cooldown, idle timeout, and expiry. A live ranch request still uses its own path. [Resource probe](../../server/engine/resources.py) · [Sandbox lifecycle](../../server/engine/sandbox.py)

The owner can query `GET /api/operations/sandbox` for aggregate registry counts and the last capacity report.
For an enabled sandbox service, a missing report or one older than 60 seconds warrants checking the worker.
Counts reflect recorded state and may lag after a worker failure. Compare them with the capacity timestamp.

Also monitor Postgres storage separately, connection pool waits, work volume, admitted and sleeping ranches,
runner exits, last successful sample, and live ingest and UI latency. The process-local disk check only covers
the worker's run filesystem. The engine and runner each cache at most 256 report partition checks. Old keys from expired or reset ranches
age out in least-recently-used order. Measure database and log growth, set host disk alerts, and make sure the deployment
has log rotation and a tested database restore. Keep service limits on even when the app reports headroom.

## Edge and application security

- **Internet boundary.** For public promotion, use a provider with managed network and HTTP DDoS protection.
  Restrict access to the app origin to the chosen edge. A proxied DNS record alone leaves a known origin reachable.
  Check existing shared-VPS routes before changing ingress. Trust forwarded client addresses only from configured
  proxies and verify the address seen by the app in staging. [Edge DDoS documentation](https://developers.cloudflare.com/ddos-protection/) · [Origin protection](https://developers.cloudflare.com/fundamentals/security/protect-your-origin-server/)
- **Origin.** Keep the agent API on loopback. The Nginx template caps API rate and parallel connections across
  sources, adds per-address limits, limits body size, and times out slow requests. Watch the effects on phone users
  on shared networks before tuning these settings. Do not cache API responses at the edge. Keep a rollback copy
  of the prior site configuration. [Nginx template](../../deploy/vps/nginx-site.conf)
- **App.** Login attempts and anonymous edit budgets have bounded per-process storage. Visitor counting also has
  a bounded pending buffer. Saturated source limits reject new writes until slots expire. Keep these limits under
  the edge budget and watch for legitimate throttling. Requests for a sandbox use a browser capability cookie.
  Verify sandbox reset, deletion, exports, and owner-only endpoints with two browsers before every release.
  Use an independent high-entropy session secret, HTTPS, and short admin access paths. Shared accounts and roles
  need a separate design if the project moves beyond browser-owned sandboxes. [App limits](../../server/engine/limits.py) · [OWASP API resource guidance](https://api-security.owasp.org/editions/2023/en/0xa4-unrestricted-resource-consumption/)
- **Ranch downloads.** Report and event CSVs share two streaming slots per API process. Extra downloads receive
  a retry response before acquiring an export cursor. Closing or disconnecting a download releases its cursor
  and slot. The existing export date ranges and permissions apply.
- **Readiness checks.** Run load tests only on a disposable or authorized staging host. Exercise normal mobile
  polling, a two-ranch 60× soak with concurrent live ingest, slow database and low disk, and routine requests that
  exceed configured quotas. Record p95 live API latency, reconnect time, error rates, memory peak, database growth,
  and missing observations. Test recovery with one sandbox disconnected. Keep the public sandbox flag off if the
  live ranch or other VPS services regress.

Run `.venv/bin/pytest -q tests/test_demo_workload.py` after building the native simulator for a local integration
check. It starts two 60× ranches, steps them while a live report is ingested, and verifies that the live report
stays in the live ranch. Use a disposable database. The VPS soak is a separate measurement.

### Audit snapshot

The repository history credential-pattern scan returned zero matches on the development refs examined.
The dependency audit returned no known advisories for 28 installed Python runtime packages. Nginx accepted the
rendered template in a local syntax check. Scope did not include production network testing, live origin settings,
systemd activation, the installed OS image, or a complete browser dependency scan. The vendored map library
reports MapLibre GL JS 5.24.0. Check the installed dependency set, vendored assets, and service image again for
the release build. [MapLibre advisories](https://github.com/maplibre/maplibre-gl-js/security/advisories)

## PWA and Android wrapper

The PWA is the first distribution target. Keep the root launch URL and same-origin scope stable. The worker caches
the app shell. Browser refreshes are serialized. An explicit redraw requested during a fetch
gets a fresh read, and passive timer ticks share the request already in progress. A ranch API read has 12 seconds
to complete, including response parsing. The next refresh can retry a read. The deadline applies to JSON reads;
writes and file downloads follow their existing behavior. API, exports, coordinates, and fence edits stay on the
network. With a failed ranch snapshot, the open app labels the last received ranch data with its browser-local
update time. A failed secondary panel read leaves a successful ranch snapshot marked current. Opening offline
shows an unavailable state. Before sharing, check install and upgrade, offline cold start, reconnect, the back button, safe areas, and
browser-owned sandbox cookies on supported Android and iOS devices. Use the same software on desktop. [Installable PWA guidance](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable)

A Trusted Web Activity is an Android wrapper around this HTTPS app. Before building it, choose the release origin
and Android package ID. With the intended release signing identity, host valid JSON at
`/.well-known/assetlinks.json` using the Play App Signing certificate fingerprint if Play manages signing.
Package with Bubblewrap, check the relationship from an internal test track, and confirm Android back
navigation, external links, session persistence, split origins, and browser fallback. Do not add a placeholder
association or ship signing keys in Git. The Android wrapper and Play publication are scoped for review.
Generate the association file from the real package and public certificate fingerprint:

```sh
mkdir -p runs
python3 tools/twa-assetlinks.py "$ANDROID_PACKAGE" "$SIGNING_CERT_SHA256" > runs/assetlinks.json
sudo install -d -m 0755 "/var/www/fencecraft/$RELEASE_HOST"
sudo install -m 0644 runs/assetlinks.json "/var/www/fencecraft/$RELEASE_HOST/assetlinks.json"
```

The Nginx template serves that exact file from the release host. On an existing VPS, apply the location to the
HTTPS site block and validate the rendered configuration. Before testing the Android app, request
`https://$RELEASE_HOST/.well-known/assetlinks.json` and check for HTTP 200, JSON content type, and the intended
signing fingerprint. The endpoint returns 404 while the file is absent.

[Chrome TWA quick start](https://developer.chrome.com/docs/android/trusted-web-activity/quick-start) · [Android verification guidance](https://developer.android.com/training/app-links/troubleshoot)

## Data collection

Use two separately sourced datasets:

| Dataset | Contents | Answers |
| --- | --- | --- |
| Observations | One row per observed ranch hour and run. Includes wall recording time, simulated ranch time, source, build ID, preset and selected scenario settings, counts for recent reports and fixes, warnings and events, and fence delivery. A sandbox row can also include the modeled herd activity and destinations. | Whether a run had timely reports, poor fixes, late fence activation, or behavior worth checking. Model output is generated data. |
| Operator usage | Daily counts by preset and action for opted-in sandboxes. Actions include creation, reset, fast-forward, fence sends and staged move starts. | Whether visitors used the workflows. These counts do not identify distinct people or measure task success. |

Research SQL runs in a savepoint with 250 ms per lock wait and 750 ms per statement, or tighter existing
database timeouts. A timeout rolls back the optional operation and logs its SQLSTATE. Include these errors when
assessing coverage. Normal ranch queries keep the connection's previous timeouts.

Enable collection explicitly with `OP_DEMO_RESEARCH=1` in the engine and worker. Sandbox collection is opt-in,
off by default, and can be disabled in Ranch. The live-demo collector needs `OP_LIVE_DEMO_RESEARCH=1` and
`OP_PUBLIC=1` in addition to the research flag. Enable live collection only for a ranch known to be simulated.
Set `OP_BUILD_ID` to the deployed commit. New sandbox samples include the start time on the simulated clock and a
fingerprint of the merged preset and overrides. This supports grouping runs with the same configured settings.
Speed, raw track cadence, start time and map origin are excluded from the fingerprint. Compare it alongside build
and start time. Fence edits during the run are recorded separately through fence delivery snapshots. Keep questionnaires and direct rancher feedback separate.

The research tables omit IPs, browser tokens, animal names, coordinates, and free text. A run key links samples
within one run. Existing summaries age out after 90 days even if collection is disabled. Turning off sharing
stops new research collection. Operational browser ownership and short-lived IP logging remain separate.
Document third-party map tile requests and data handling in the live privacy notice.

The authorized owner can read paginated `GET /api/research/observations?after=0&limit=1000` and daily
`GET /api/research/usage`. The export command saves observations and refreshes daily totals as one local SQLite transaction. It resumes
from the last successful cursor. Run it regularly from a trusted machine and include the archive in private
backups. Use a separate archive for each deployment database and start a fresh archive if that database is
restored or recreated. Keep the prior archive for overlap checks. The operator owns access and retention for
copies beyond the service's 90-day window. The public notice should describe that retention before collection.

```sh
.venv/bin/python tools/research-export.py https://ranch.example.com runs/research.db
```

Create `runs/` before the first export if it does not exist. The command prompts for the owner password. For a scheduled run, supply a current owner bearer token through
`OP_RESEARCH_TOKEN` using the scheduler's secret store. Monitor `metadata.last_success_utc` and require successful
exports before the online data expires. Keep missing hours as missing and retain build and scenario context in analysis. The snapshot counts are trailing
windows as observed, which means delayed messages can arrive after a sample. Do not sum overlapping windows as
if they were independent. Use complete time series and repeated seeded scenarios for model calibration, and
field measurements and operator interviews for claims about real cattle.

Check a restored archive with `.venv/bin/python tools/research-coverage.py runs/research.db`. It checks SQLite,
archive format and cursor, and counts gaps between the earliest and latest observed hour of each run. Hours before
the first or after the last sample are unknown. Read the output by source, since wall-time demo runs and fast-forward
sandbox runs accumulate hours differently.

Longer-term needs include staging the scheduled export and restore drill, per-move delivery outcomes, and labeled outages
and restarts. Decide how much data to keep
only after the first longitudinal test. [Collector](../../server/engine/research.py) · [Existing live-data pipeline](../../sim/README.md)
