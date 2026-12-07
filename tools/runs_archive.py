#!/usr/bin/env python3
"""Turn everything in runs/ into one long-term archive you can go back to. Read-only on runs/ (except runs/archive/).

    python tools/runs_archive.py                 # build runs/archive/
    python tools/runs_archive.py --no-bundle     # database and data card only

Writes runs/archive/:
  fencecraft-runs.sqlite   one database: every campaign (run folder), every simulator run, every trial result, the
                           lab's jobs and paired levels, report texts (full-text searchable), and a manifest of files
  evidence.tar.gz          every small result file (json, csv, md, txt, logs under the size cap), paths as in runs/,
                           so the numbers can be re-read if runs/ is cleaned; no binaries, toolchains or screenshots
  README.md                the data card: what is in it, what to trust, example queries
  SHA256                   checksums of the two files above

What each folder was for and whether it still counts comes from tools/runs_catalog.toml (hand-written; edit it).
Commit per campaign is approximate (the repo's HEAD at the folder's last change); sim runs also carry the hash of the
firmware library copied into their folder, which names the exact build.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import pathlib
import sqlite3
import subprocess
import sys
import tarfile
import tomllib

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO_B = str(ROOT).encode()
HOME_B = str(pathlib.Path.home()).encode()
TEXT_EXT = {".json", ".jsonl", ".csv", ".md", ".txt", ".log", ".toml"}  # results only: no code copies
BUNDLE_MAX = 2 * 1024 * 1024        # per file, into evidence.tar.gz
REPORT_MAX = 300 * 1024             # per file, into the reports table
HASH_MAX = 20 * 1024 * 1024         # files hashed in the manifest
SKIP_WALK = {"zephyr", "opencollar-de11033", "openpasture-v0.2.2", "openpasture-bin", "archive"}   # others' code, binaries and a server's database: no file walk
ERAS = [  # dates that change what a number means
    ("before-cow-change", "2000-01-01", "cow model before walls C2 and missed-beep C3 (2026-12-02): cow-behaviour numbers superseded"),
    ("cow-model-2026-12-02", "2026-12-02", "cow model with C2/C3; gnss_mode 0 in the simulated ranches"),
    ("gnss1-ranches", "2026-12-04", "gnss_mode 1 on in the simulated ranches (firmware default stays 0, Q13)"),
    ("lab", "2026-12-06", "the test lab era (runs/lab)"),
]
SIM_ARGS = ["cows", "days", "seed", "plan", "motion", "cow_response", "weather", "zone_w", "audio_scale", "level", "speed"]
SIM_RESULT = ["sim_h", "containment", "escapes", "pulses", "audio_cues", "violations", "soc_min", "soc_mean",
              "stim_faults", "misfires", "events_dropped", "on_latest", "safe"]


def era_of(day: str) -> str:
    e = ERAS[0][0]
    for name, start, _ in ERAS:
        if day >= start:
            e = name
    return e


def sha(path: pathlib.Path, limit=HASH_MAX) -> str | None:
    try:
        if path.stat().st_size > limit:
            return None
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def commit_before(when: float) -> str | None:
    iso = dt.datetime.fromtimestamp(when).isoformat()
    r = subprocess.run(["git", "-C", str(ROOT), "rev-list", "-1", f"--before={iso}", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip()[:10] or None


def flatten(obj, prefix="", depth=0, out=None):
    """Numeric leaves of a JSON value, keys joined with '.', down to 3 levels; lists of dicts by index."""
    out = {} if out is None else out
    if isinstance(obj, bool):
        out[prefix] = float(obj)
    elif isinstance(obj, (int, float)):
        out[prefix] = float(obj)
    elif depth < 3 and isinstance(obj, dict):
        for k, v in obj.items():
            flatten(v, f"{prefix}.{k}" if prefix else str(k), depth + 1, out)
    elif depth < 3 and isinstance(obj, list) and len(obj) <= 200:
        for i, v in enumerate(obj):
            if isinstance(v, (dict, int, float)):
                flatten(v, f"{prefix}[{i}]", depth + 1, out)
    return out


SCHEMA = """
CREATE TABLE eras(name TEXT PRIMARY KEY, starts TEXT, note TEXT);
CREATE TABLE campaigns(name TEXT PRIMARY KEY, kind TEXT, status TEXT, question TEXT, verdict TEXT, trust TEXT,
  docs TEXT, first_day TEXT, last_day TEXT, era TEXT, approx_commit TEXT, size_mb REAL, n_files INTEGER,
  n_sim_runs INTEGER, n_results INTEGER, n_reports INTEGER, catalogued INTEGER);
CREATE TABLE files(campaign TEXT, path TEXT PRIMARY KEY, size INTEGER, day TEXT, ext TEXT, sha256 TEXT, in_bundle INTEGER);
CREATE TABLE sim_runs(path TEXT PRIMARY KEY, campaign TEXT, day TEXT, era TEXT, lib_sha TEXT, lab_job TEXT, lab_use TEXT,
  cows REAL, days REAL, seed INTEGER, plan TEXT, motion TEXT, cow_response TEXT, weather TEXT, zone_w REAL,
  audio_scale REAL, level REAL, speed REAL, ranch TEXT, sets TEXT, faults TEXT,
  sim_h REAL, containment REAL, escapes REAL, pulses REAL, audio_cues REAL, violations REAL, soc_min REAL, soc_mean REAL,
  stim_faults REAL, misfires REAL, events_dropped REAL, on_latest REAL, safe REAL,
  violation_kinds TEXT, args TEXT, result TEXT);
CREATE TABLE results(id INTEGER PRIMARY KEY, campaign TEXT, path TEXT UNIQUE, day TEXT, commit_ TEXT, json TEXT);
CREATE TABLE result_values(result_id INTEGER, key TEXT, value REAL);
CREATE TABLE lab_jobs(id TEXT PRIMARY KEY, kind TEXT, status TEXT, bucket TEXT, use TEXT, commit_ TEXT, flags TEXT,
  why TEXT, factors TEXT, pair_base TEXT, metrics TEXT);
CREATE TABLE lab_pair_levels(job_id TEXT, axis TEXT, level TEXT, is_baseline INTEGER, metric TEXT, value REAL,
  use TEXT, base_biomass0 REAL, base_ranch TEXT, base_season TEXT, base_motion TEXT, base_gnss_mode REAL);
CREATE TABLE reports(campaign TEXT, path TEXT PRIMARY KEY, day TEXT, text TEXT);
CREATE VIRTUAL TABLE reports_fts USING fts5(path, text, content='reports', content_rowid='rowid');
CREATE INDEX rv_key ON result_values(key);
CREATE INDEX sr_campaign ON sim_runs(campaign);
CREATE INDEX plv_axis ON lab_pair_levels(axis, metric);
CREATE VIEW v_sim_trusted AS SELECT s.* FROM sim_runs s JOIN campaigns c ON c.name = s.campaign
  WHERE c.status = 'evidence' AND (s.lab_job IS NULL OR s.lab_use = 'yes');
CREATE VIEW v_lab_usable AS SELECT * FROM lab_jobs WHERE use = 'yes';
CREATE VIEW v_pair_diffs AS SELECT l.job_id, l.axis, l.level, l.metric, l.value - b.value AS diff, l.use,
  l.base_biomass0, l.base_ranch, l.base_season FROM lab_pair_levels l JOIN lab_pair_levels b
  ON b.job_id = l.job_id AND b.metric = l.metric AND b.is_baseline = 1 WHERE l.is_baseline = 0;
"""


def campaign_of(runs: pathlib.Path, p: pathlib.Path, dirs: set) -> str:
    rel = p.relative_to(runs)
    if len(rel.parts) > 1:
        return rel.parts[0]
    stem = p.name.rsplit(".", 1)[0]
    for d in sorted(dirs, key=len, reverse=True):  # a loose log named after a folder belongs to it
        if stem.startswith(d):
            return d
    return "_loose"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=str(ROOT / "runs"))
    ap.add_argument("--no-bundle", action="store_true")
    a = ap.parse_args()
    runs = pathlib.Path(a.runs)
    out = runs / "archive"
    out.mkdir(exist_ok=True)
    catalog = tomllib.loads((ROOT / "tools" / "runs_catalog.toml").read_text())
    db_path = out / "fencecraft-runs.sqlite"
    db_path.unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO eras VALUES (?,?,?)", ERAS)

    # the lab's sorting first, so lab sim runs carry their verdict
    if (runs / "lab" / "jobs.jsonl").exists():
        subprocess.run([sys.executable, str(ROOT / "tools" / "lab" / "triage.py"), str(runs / "lab")],
                       check=True, capture_output=True)
    lab_use = {}
    tri = runs / "lab" / "audit" / "triaged.csv"
    if tri.exists():
        for r in csv.DictReader(open(tri)):
            lab_use[r["id"]] = r["use"]
            db.execute("INSERT INTO lab_jobs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                       (r["id"], r["kind"], r["status"], r["bucket"], r["use"], r["commit"], r["flags"], r["why"],
                        r["factors"], r["pair_base"], r["metrics"]))
            if r["kind"] == "pair" and r["status"] == "ok":
                f, m = json.loads(r["factors"]), json.loads(r["metrics"])
                base = json.loads(r["pair_base"]) if r["pair_base"] else {}
                levels = [k.split("@", 1)[1] for k in m if k.startswith("containment@")]
                for k, v in m.items():
                    if "@" in k and isinstance(v, (int, float)):
                        metric, lv = k.split("@", 1)
                        db.execute("INSERT INTO lab_pair_levels VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                   (r["id"], f.get("axis"), lv, int(bool(levels) and lv == levels[0]), metric, v,
                                    r["use"], base.get("biomass0"), base.get("ranch"), base.get("season"),
                                    base.get("motion"), base.get("gnss_mode")))

    dirs = {p.name for p in runs.iterdir() if p.is_dir()}
    stats: dict = {}
    bundle = None if a.no_bundle else tarfile.open(out / "evidence.tar.gz", "w:gz")
    lib_cache: dict = {}

    def st(c):
        return stats.setdefault(c, {"files": 0, "size": 0, "first": None, "last": None, "sim": 0, "res": 0, "rep": 0})

    def touch(c, size, mtime):
        s = st(c)
        s["files"] += 1
        s["size"] += size
        s["first"] = mtime if s["first"] is None else min(s["first"], mtime)
        s["last"] = mtime if s["last"] is None else max(s["last"], mtime)

    for name in sorted(SKIP_WALK & dirs):  # inputs too big to walk: size only
        if name == "archive":
            continue
        size = int(subprocess.run(["du", "-sb", str(runs / name)], capture_output=True, text=True).stdout.split()[0])
        touch(name, size, (runs / name).stat().st_mtime)

    for dirpath, dirnames, filenames in os.walk(runs):
        d = pathlib.Path(dirpath)
        rel = d.relative_to(runs)
        if rel.parts and rel.parts[0] in SKIP_WALK:
            dirnames[:] = []
            continue
        if rel.parts[:2] == ("lab", "code") or "asan-build" in rel.parts or ".git" in rel.parts \
                or (len(rel.parts) > 1 and "AGENTS.md" in filenames):
            # copies of the repo (the lab's pinned code, deploy rehearsals) and build trees: code, not results
            size = int(subprocess.run(["du", "-sb", dirpath], capture_output=True, text=True).stdout.split()[0])
            touch(rel.parts[0], size, d.stat().st_mtime)
            dirnames[:] = []
            continue
        for fn in filenames:
            p = d / fn
            try:
                s = p.stat()
            except OSError:
                continue
            c = campaign_of(runs, p, dirs)
            relp = str(p.relative_to(runs))
            day = dt.date.fromtimestamp(s.st_mtime).isoformat()
            touch(c, s.st_size, s.st_mtime)
            ext = p.suffix.lower()
            status = catalog.get(c, {}).get("status")
            code_copy = any(x in rel.parts for x in ("full-tests", "code", "site-packages", "node_modules"))
            in_bundle = int(bundle is not None and ext in TEXT_EXT and s.st_size <= BUNDLE_MAX and status != "input"
                            and not code_copy and catalog.get(c, {}).get("bundle", True))
            db.execute("INSERT INTO files VALUES (?,?,?,?,?,?,?)",
                       (c, relp, s.st_size, day, ext, sha(p) if s.st_size <= HASH_MAX else None, in_bundle))
            if in_bundle:  # this laptop's path written as <repo>, so the bundle is portable and names no home folder
                data = p.read_bytes().replace(REPO_B, b"<repo>").replace(HOME_B, b"~")
                info = tarfile.TarInfo(relp)
                info.size, info.mtime = len(data), int(s.st_mtime)
                bundle.addfile(info, io.BytesIO(data))
            if ext in (".md", ".txt", ".log") and s.st_size <= REPORT_MAX and not code_copy:
                db.execute("INSERT INTO reports VALUES (?,?,?,?)",
                           (c, relp, day, p.read_text(errors="replace")))
                st(c)["rep"] += 1
            if fn == "summary.json":
                try:
                    j = json.loads(p.read_text())
                except ValueError:
                    continue
                if not isinstance(j, dict) or "args" not in j or "result" not in j:
                    continue
                ar, re_ = j["args"], j["result"]
                lib = d / "libopsim.so"
                lsha = None
                if lib.exists():
                    k = (lib.stat().st_size, lib.stat().st_mtime)
                    lsha = lib_cache.get(k) or lib_cache.setdefault(k, (sha(lib) or "")[:12])
                job = rel.parts[2] if rel.parts[:2] == ("lab", "jobs") and len(rel.parts) > 2 else None
                sets = ar.get("set") or []
                kinds: dict = {}
                for v in j.get("violations") or []:
                    kinds[v.get("kind")] = kinds.get(v.get("kind"), 0) + 1
                db.execute("INSERT INTO sim_runs VALUES (" + ",".join("?" * 37) + ")", (
                    relp, c, day, era_of(day), lsha, job, lab_use.get(job) if job else None,
                    *[ar.get(k) if not isinstance(ar.get(k), (list, dict)) else json.dumps(ar.get(k)) for k in SIM_ARGS],
                    json.dumps([pathlib.Path(x).stem for x in ar.get("ranch") or []]), json.dumps(sets),
                    json.dumps(ar.get("fault") or []),
                    *[re_.get(k) for k in SIM_RESULT],
                    json.dumps(kinds), json.dumps(ar), json.dumps(re_)))
                st(c)["sim"] += 1
            elif ext == ".json" and (fn.startswith(("result", "res.", "score")) or rel.parts[-1:] == ("done",)) \
                    and s.st_size <= 5 * 1024 * 1024 and not (rel.parts[:1] == ("lab",)):
                try:
                    j = json.loads(p.read_text())
                except ValueError:
                    continue
                cur = db.execute("INSERT INTO results(campaign, path, day, commit_, json) VALUES (?,?,?,?,?)",
                                 (c, relp, day, j.get("commit") if isinstance(j, dict) else None, json.dumps(j)))
                db.executemany("INSERT INTO result_values VALUES (?,?,?)",
                               [(cur.lastrowid, k, v) for k, v in flatten(j).items()])
                st(c)["res"] += 1
    if bundle is not None:
        bundle.close()
    db.execute("INSERT INTO reports_fts(reports_fts) VALUES ('rebuild')")

    # The lab deletes most finished jobs' output folders; jobs.jsonl keeps their numbers. Fill those sims in from it.
    have = {r[0] for r in db.execute("SELECT lab_job FROM sim_runs WHERE lab_job IS NOT NULL")}
    jl = runs / "lab" / "jobs.jsonl"
    for line in (jl.read_text().splitlines() if jl.exists() else []):
        r = json.loads(line)
        if r["kind"] not in ("sim", "canary") or r["id"] in have or not r.get("metrics"):
            continue
        f, m = r.get("factors") or {}, r["metrics"]
        day = dt.date.fromtimestamp(r["t_end"]).isoformat()
        sets = [f"{k}={f[k]}" for k in ("gnss_mode", "sf", "tx_dbm_collar", "pl_exp", "sigma_m", "batt_mah", "i_gnss", "biomass0")
                if k in f]
        db.execute("INSERT INTO sim_runs VALUES (" + ",".join("?" * 37) + ")", (
            f"lab/jobs/{r['id']} (from jobs.jsonl)", "lab", day, era_of(day), None, r["id"], lab_use.get(r["id"]),
            r.get("cows"), r.get("days"), None, f.get("plan"), f.get("motion"), f.get("response"), f.get("season"),
            f.get("zone_w"), f.get("audio_scale"), f.get("level"), None, json.dumps([f["ranch"]] if f.get("ranch") else []),
            json.dumps(sets), json.dumps(bool(f.get("faults"))),
            *[m.get(k) for k in SIM_RESULT], None, json.dumps(f), json.dumps(m)))
        st("lab")["sim"] += 1

    for c, s in stats.items():
        cat = catalog.get(c, {})
        first = dt.date.fromtimestamp(s["first"]).isoformat() if s["first"] else None
        last = dt.date.fromtimestamp(s["last"]).isoformat() if s["last"] else None
        db.execute("INSERT INTO campaigns VALUES (" + ",".join("?" * 17) + ")", (
            c, cat.get("kind", "unknown"), cat.get("status", "uncatalogued"), cat.get("question"), cat.get("verdict"),
            cat.get("trust"), json.dumps(cat.get("docs", [])), first, last, era_of(last) if last else None,
            commit_before(s["last"]) if s["last"] else None, round(s["size"] / 1e6, 1), s["files"], s["sim"],
            s["res"], s["rep"], int(c in catalog)))
    for table, cols in (("sim_runs", ("args", "result")), ("results", ("json",)), ("reports", ("text",)),
                        ("lab_jobs", ("flags", "why", "factors", "pair_base", "metrics"))):
        for col in cols:
            db.execute(f"UPDATE {table} SET {col} = replace({col}, ?, '<repo>')", (str(ROOT),))
            db.execute(f"UPDATE {table} SET {col} = replace({col}, ?, '~')", (str(pathlib.Path.home()),))
    db.execute("INSERT INTO reports_fts(reports_fts) VALUES ('rebuild')")
    db.commit()
    db.execute("VACUUM")
    write_card(db, out, catalog, bundle is not None)
    sums = [f"{sha(out / n, 1 << 40)}  {n}" for n in ("fencecraft-runs.sqlite", "evidence.tar.gz") if (out / n).exists()]
    (out / "SHA256").write_text("\n".join(sums) + "\n")
    print((out / "README.md").read_text().split("## Campaigns")[0])


def write_card(db, out, catalog, bundled):
    q = lambda sql: db.execute(sql).fetchall()
    n_c, = q("SELECT count(*) FROM campaigns")[0]
    by_status = q("SELECT status, count(*), sum(n_sim_runs), sum(n_results) FROM campaigns GROUP BY status ORDER BY 2 DESC")
    n_sim, = q("SELECT count(*) FROM sim_runs")[0]
    n_trust, = q("SELECT count(*) FROM v_sim_trusted")[0]
    n_res, = q("SELECT count(*) FROM results")[0]
    n_lab, = q("SELECT count(*) FROM lab_jobs")[0]
    n_rep, = q("SELECT count(*) FROM reports")[0]
    libs, = q("SELECT count(DISTINCT lib_sha) FROM sim_runs WHERE lib_sha IS NOT NULL")[0]
    unc = [r[0] for r in q("SELECT name FROM campaigns WHERE catalogued = 0 ORDER BY name")]
    size = (out / "fencecraft-runs.sqlite").stat().st_size / 1e6
    bsize = (out / "evidence.tar.gz").stat().st_size / 1e6 if bundled else 0
    L = [f"# Fencecraft run archive", "",
         f"Built {dt.datetime.now():%Y-%m-%d %H:%M} by `tools/runs_archive.py` from `runs/`. **All results are from the "
         "simulator** (real firmware, simulated cattle, land, GPS, radio and batteries), except `data` (real USDA steer "
         "collars) and `vps` (the live demo, itself simulated). Trust directions and ratios, not absolute numbers.", "",
         f"- `fencecraft-runs.sqlite` ({size:.1f} MB): {n_c} campaigns, {n_sim} simulator runs ({n_trust} trusted), "
         f"{n_res} trial/score results, {n_lab} lab jobs, {n_rep} report texts; {libs} distinct firmware builds.",
         f"- `evidence.tar.gz` ({bsize:.1f} MB): every small text result, paths as under `runs/`." if bundled else "",
         "- Rebuild any time: `python tools/runs_archive.py`. What each folder was for: `tools/runs_catalog.toml`.", "",
         "## Trust", "",
         "| status | campaigns | sim runs | results | meaning |", "|---|---|---|---|---|"]
    meaning = {"evidence": "still counts, with the campaign's `trust` note", "superseded": "code or cow model changed since; history only",
               "smoke": "a check that it runs; numbers mean nothing", "tooling": "scripts, screenshots, logs",
               "input": "data or code the runs use", "uncatalogued": "not described yet: add to tools/runs_catalog.toml"}
    for s, n, sims, res in by_status:
        L.append(f"| {s} | {n} | {sims or 0} | {res or 0} | {meaning.get(s, '')} |")
    L += ["", "Eras (a number from before a line may not mean the same after it):", ""]
    L += [f"- **{n}** from {d}: {t}" for n, d, t in q("SELECT * FROM eras")]
    L += ["", "Lab jobs: use only `use = 'yes'` (view `v_lab_usable`); buckets explained in "
          "`docs/research/lab-audit-brief-2026-12-07.md` and `tools/lab/triage.py`. Paired levels: `lab_pair_levels`, "
          "differences from the baseline in `v_pair_diffs`. Pairs with `base_biomass0` below 1 ran the broken low-grass "
          "condition (O71).", "",
          "## Example queries", "", "```sql",
          "-- what was run, and does it count",
          "SELECT name, status, last_day, question FROM campaigns ORDER BY last_day;",
          "-- trusted simulator runs by motion mode",
          "SELECT motion, count(*), avg(escapes*1.0/cows/days), avg(violations) FROM v_sim_trusted GROUP BY motion;",
          "-- a paired effect: escapes at each zone width, against the baseline",
          "SELECT level, count(*), avg(diff) FROM v_pair_diffs WHERE axis='zone_w' AND metric='escapes_per_cow_day' AND use='yes' GROUP BY level;",
          "-- every herd-move/guided-move trial that left cows loose",
          "SELECT r.campaign, r.path, v.value FROM results r JOIN result_values v ON v.result_id=r.id WHERE v.key LIKE '%loose_cows' AND v.value > 0;",
          "-- search every report and log",
          "SELECT path FROM reports_fts WHERE reports_fts MATCH 'loose AND seed';",
          "```", "", "From Python: `pandas.read_sql('SELECT * FROM v_sim_trusted', sqlite3.connect(path))`.", ""]
    if unc:
        L += [f"Uncatalogued: {', '.join(unc)}.", ""]
    L += ["## Campaigns", "", "| campaign | status | kind | last day | sim runs | results | MB | question |", "|---|---|---|---|---|---|---|---|"]
    for r in q("SELECT name, status, kind, last_day, n_sim_runs, n_results, size_mb, question FROM campaigns "
               "ORDER BY CASE status WHEN 'evidence' THEN 0 WHEN 'input' THEN 1 WHEN 'superseded' THEN 2 ELSE 3 END, last_day DESC"):
        L.append("| " + " | ".join("" if x is None else str(x) for x in r) + " |")
    (out / "README.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
