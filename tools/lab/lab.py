#!/usr/bin/env python3
"""The Fencecraft lab: a long-running test supervisor. Leave it running for days; it needs nobody.

    tools/lab/lab.sh setup                   # once, on any computer: venv, firmware, OpenCollar core
    tools/lab/lab.sh run                     # supervise forever (restarts itself); UI at http://127.0.0.1:8765
    tools/lab/lab.sh install-service         # systemd user service: starts at login, restarts on crash or hang
    python tools/lab/lab.py status           # one screen; exit 1 if the lab is dead, stale, paused or alarmed
    python tools/lab/lab.py doctor           # prerequisites, disk, memory, what is disabled and why
    python tools/lab/lab.py report           # the tables: what each setting did (also report.md, rewritten every 10 min)
    python tools/lab/lab.py pause|resume|stop|workers N
    python tools/lab/lab.py add sim '{"cows":100,"days":7}'      # a job of your own, ahead of the random ones
    python tools/lab/lab.py repro JOB_ID     # the exact command line for one job, to rerun by hand
    (all take --out DIR; the default is runs/lab)

What it does, and why you can trust the numbers:
- Pins one commit: the code under test is a git worktree at `<out>/code/<commit>`, so edits to the checkout (yours,
  Claude's, Codex's) never leak into a run. A restart keeps the same pin; `run --repin` takes the checkout's HEAD.
- Every job's settings are a pure function of (kind, number), so a lost job is re-made identically and a surprising
  one is reproduced by hand. Kinds: sim (the whole ranch simulator, any flags), compare (our firmware against
  OpenCollar's core on one world), engine (radio, base, engine and database, with disruptions), and regression
  checks on a schedule (firmware tests, firmware under ASan/UBSan, native tests, the OpenCollar replay).
- A canary (fixed settings) runs at the start and every 40 jobs; the same code must give the same numbers to the last
  digit. If it doesn't, the lab raises an alarm and marks jobs started during it suspect.
- Every result is validated (length, NaN, ranges, missing fields); the failing ones are "invalid" and stay out of the
  tables. Crashes keep their command, log and spec. Nothing is thrown away unless it is a clean, unflagged result.
- Guards: memory per job and for the machine, free disk (pauses, then kills, then resumes by itself), lab folder size,
  battery, suspend (wall-clock jumps), poison jobs (a job that has killed the lab 3 times is skipped and recorded).
Files in <out>: jobs.jsonl (one line per finished job), status.json, report.md, lab.log, fault.log, jobs/<id>/,
state.json, active.json, queue/ (your hand-added jobs), PAUSE and STOP (touch to use).
"""
from __future__ import annotations

import argparse
import faulthandler
import http.server
import json
import logging
import logging.handlers
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
from collections import defaultdict, deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import kinds as K  # noqa: E402

PAGE = os.sysconf("SC_PAGE_SIZE")
log = logging.getLogger("lab")
CONC = {"engine": 1, "fw": 1, "fwasan": 1, "native": 1, "peer": 1, "canary": 1}  # at most this many at once
CANARY_EVERY = 40
PAIR_COLS = ("containment", "escapes_per_cow_day", "pulses_per_cow_day", "audio_cues_per_cow_day", "mah_used_per_cow_day", "soc_min", "violations_n")
PAIR_PRIORITY = {"sigma_m": 3, "gnss_mode": 3, "batt_mah": 3, "zone_w": 2, "level": 2, "report_min": 2, "i_gnss": 2, "sf": 1.5,
                 "tx_dbm_collar": 1, "pl_exp": 1, "biomass0": 2, "cow_assoc_mean": 2, "cow_weak_share": 1.5, "cattle": 1.5, "audio_scale": 1.5, "plan": 1, "motion": 1, "response": 1, "drop_every_h": 1, "bad_factor": 1}
GB = 1 << 30


def now() -> float:
    return time.time()


def iso(t: float | None = None) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t or now()))


def atomic(path: Path, text: str):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def sh(*cmd, cwd=None, env=None, timeout=1200) -> subprocess.CompletedProcess:
    return subprocess.run(list(cmd), cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)


def sd_notify(msg: str):
    addr = os.environ.get("NOTIFY_SOCKET")
    if not addr:
        return
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        s.connect("\0" + addr[1:] if addr.startswith("@") else addr)
        s.send(msg.encode())
        s.close()
    except OSError:
        pass


# ---------------------------------------------------------------------------------------------- machine state
def meminfo() -> dict:
    d = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        k, v = line.split(":", 1)
        d[k] = int(v.split()[0]) * 1024
    return d


def battery() -> tuple[str, int] | None:
    for p in sorted(Path("/sys/class/power_supply").glob("BAT*")):
        try:
            return (p / "status").read_text().strip(), int((p / "capacity").read_text())
        except (OSError, ValueError):
            pass
    return None


def sessions_rss() -> dict[int, int]:
    """Resident bytes per session id (every job is its own session, so this is the whole job tree's memory)."""
    out: dict[int, int] = defaultdict(int)
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            f = (p / "stat").read_text().rsplit(")", 1)[1].split()
            out[int(f[3])] += int(f[21]) * PAGE
        except (OSError, IndexError, ValueError):
            continue
    return out


def dir_size(path: Path) -> int:
    total = 0
    for dp, _, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(dp, f)).st_size
            except OSError:
                pass
    return total


# ---------------------------------------------------------------------------------------------- the lab
class Job:
    def __init__(self, id, kind, spec, seq, attempt):
        self.id, self.kind, self.spec, self.seq, self.attempt = id, kind, spec, seq, attempt
        self.proc: subprocess.Popen | None = None
        self.t0 = now()
        self.rss_max = 0
        self.rss = 0
        self.killed = ""
        self.canary_ok = True
        self.interrupted = False  # ended by our own shutdown: not a result, runs again at the next start
        self.docker_before: set = set()


class Lab:
    def __init__(self, a):
        self.a = a
        self.out = Path(a.out).resolve()
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "jobs").mkdir(exist_ok=True)
        (self.out / "queue").mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.done: list[dict] = []
        self.running: dict[str, Job] = {}
        self.stop = False
        self.t_start = now()
        self.errors: deque = deque(maxlen=30)
        self.disabled: dict[str, str] = {}
        self.hold = ""
        self.snapshot = "{}"
        self.token = secrets.token_hex(8)
        wf = self.out / "workers.txt"  # the UI's last setting survives restarts and reboots
        self.workers = a.workers if a.workers is not None else (int(wf.read_text()) if wf.exists() and wf.read_text().strip().isdigit()
                                                                 else min(8, max(1, (os.cpu_count() or 2) * 2 // 3)))
        self.canary = {"ok": True, "mismatches": 0, "checked": 0, "last": None}
        self.last_seq_by_kind: dict[str, int] = {}
        self.next_n: dict[str, int] = defaultdict(int)
        self.seq = 0
        self.pending: deque = deque()  # specs waiting: re-runs first, then hand-added jobs
        self.last_clock = now()
        self.port = None
        self.errs_minute: deque = deque()
        self.code: Path = ROOT
        self.commit = ""
        self.pid_file = self.out / "lab.pid"
        self.docker_keep: set = set()  # containers that existed when the lab started: not ours to remove

    # ----- startup
    def start(self):
        self.setup_logging()
        faulthandler.enable(open(self.out / "fault.log", "a"))
        self.take_pid()
        self.load()
        self.pin_code()
        self.check_prereqs()
        kp = self.out / "docker-keep.json"  # what existed before the lab's first start; fixed from then on, so our own leaks are never "kept"
        if kp.exists():
            self.docker_keep = set(json.loads(kp.read_text()))
        else:
            self.docker_keep = {n for n in self.docker_names() if not n.startswith("op-soak-")}
            atomic(kp, json.dumps(sorted(self.docker_keep)))
        self.recover()
        self.serve()
        self.keep_awake()
        sd_notify("READY=1")
        log.info("lab started: pid %s, commit %s, code %s, out %s, workers %s, ui http://127.0.0.1:%s", os.getpid(),
                 self.commit, self.code, self.out, self.workers, self.port)

    def keep_awake(self):
        """Hold a sleep/idle inhibitor for as long as this process lives (the helper exits when we do). Checked every
        minute and taken again if it is gone (after a reboot the service can start before the login session is ready)."""
        p = getattr(self, "awake", None)
        if p is not None and p.poll() is None:
            return
        if p is not None:
            err = (self.out / "inhibit.err").read_text(errors="replace")[-200:].strip() if (self.out / "inhibit.err").exists() else ""
            if not getattr(self, "awake_warned", False):
                self.error(f"sleep inhibitor ended ({p.returncode}): {err or 'no message'}; retrying every minute")
                self.awake_warned = True
        if shutil.which("systemd-inhibit") and shutil.which("tail"):
            try:
                self.awake = subprocess.Popen(["systemd-inhibit", "--what=sleep:idle", "--who=Fencecraft lab", "--why=long test run",
                                               "tail", f"--pid={os.getpid()}", "-f", "/dev/null"], stdout=subprocess.DEVNULL,
                                              stderr=open(self.out / "inhibit.err", "w"), start_new_session=True)
            except OSError as e:
                self.error(f"could not hold a sleep inhibitor: {e}")

    def setup_logging(self):
        fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        h = logging.handlers.RotatingFileHandler(self.out / "lab.log", maxBytes=5_000_000, backupCount=10)
        h.setFormatter(fmt)
        s = logging.StreamHandler()
        s.setFormatter(fmt)
        logging.basicConfig(level=logging.INFO, handlers=[h, s])

    def take_pid(self):
        if self.pid_file.exists():
            try:
                old = int(self.pid_file.read_text())
                if old != os.getpid() and Path(f"/proc/{old}").exists() and "lab.py" in Path(f"/proc/{old}/cmdline").read_text():
                    sys.exit(f"a lab is already running here (pid {old}); `lab.py stop` it first")
            except (OSError, ValueError):
                pass
        self.pid_file.write_text(str(os.getpid()))

    def load(self):
        p = self.out / "jobs.jsonl"
        if p.exists():
            for line in p.read_text().splitlines():
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    log.warning("skipping a damaged line in jobs.jsonl")  # a crash mid-write; the rest is intact
                    continue
                self.done.append(r)
                self.seq = max(self.seq, r.get("seq", 0))
                if r["kind"] != "canary" and r.get("n", 0) < 10**6:
                    self.next_n[r["kind"]] = max(self.next_n[r["kind"]], r["n"] + 1)
                self.last_seq_by_kind[r["kind"]] = max(self.last_seq_by_kind.get(r["kind"], 0), r.get("seq", 0))
                if r["kind"] == "canary":
                    self.canary["checked"] += 1
                    if r.get("canary") == "mismatch":
                        self.canary["mismatches"] += 1
            last = [r for r in self.done if r["kind"] == "canary"]
            if last:
                self.canary["ok"] = last[-1].get("canary") != "mismatch"
                self.canary["last"] = last[-1]["id"]
        log.info("loaded %d finished jobs", len(self.done))

    def pin_code(self):
        a = self.a
        st = self.out / "state.json"
        state = json.loads(st.read_text()) if st.exists() else {}
        if a.code:
            self.code = Path(a.code).resolve()
            self.commit = "dir-" + self.code.name
        else:
            head = sh("git", "rev-parse", "HEAD", cwd=ROOT).stdout.strip()
            want = a.pin or (head if a.repin or not state.get("commit") else state["commit"])
            full = sh("git", "rev-parse", want, cwd=ROOT).stdout.strip()
            if not full:
                sys.exit(f"can't find commit {want} here (git fetch?)")
            self.commit = full[:10]
            self.code = self.out / "code" / self.commit
            if not self.code.exists():
                r = sh("git", "worktree", "add", "--detach", str(self.code), full, cwd=ROOT)
                if r.returncode:
                    sys.exit("git worktree add failed: " + r.stderr)
            if head[:10] != self.commit:
                log.warning("pinned %s; the checkout is at %s (that is intended unless you wanted --repin)", self.commit, head[:10])
        atomic(st, json.dumps({"commit": self.commit, "code": str(self.code), "pinned_at": iso()}))
        self.build_firmware()

    def build_firmware(self):
        for cmd in (["cmake", "-S", "firmware", "-B", "firmware/build", "-G", "Ninja"], ["ninja", "-C", "firmware/build"]):
            r = sh(*cmd, cwd=self.code, timeout=1800)
            if r.returncode:
                sys.exit(f"firmware build failed in {self.code}:\n{(r.stdout + r.stderr)[-1500:]}")
        if not (self.code / "firmware/build/sim/libopsim.so").exists():
            sys.exit("firmware build produced no libopsim.so")

    def env(self) -> dict:
        e = dict(os.environ)
        c = self.code
        e.update(PYTHONPATH=os.pathsep.join(str(c / d) for d in ("sim", "server", "tools", "base", ".")),
                 OPSIM_LIB=str(c / "firmware/build/sim/libopsim.so"), LAB_CODE=str(c), PYTHONUNBUFFERED="1",
                 OPENCOLLAR_SRC=str(ROOT / "runs/opencollar-de11033"))
        return e

    def check_prereqs(self):
        self.disabled.clear()
        r = sh(sys.executable, "-c", "from opsim import opencollar, native; print(native.__file__)", cwd=self.code, env=self.env())
        if r.returncode:
            sys.exit("the simulator doesn't import in the pinned code (is this the repo's .venv python?):\n" + r.stderr[-800:])
        if str(self.code) not in r.stdout:
            sys.exit(f"the pinned code is not what python imports ({r.stdout.strip()}): the pin would be meaningless")
        r = sh(sys.executable, "-c", "from opsim import opencollar; print(opencollar.build())", cwd=self.code, env=self.env(), timeout=300)
        if r.returncode:
            self.disabled["opencollar"] = "OpenCollar core unavailable: " + (r.stderr.strip().splitlines() or ["?"])[-1][:200]
        if sh("docker", "info").returncode if shutil.which("docker") else 1:
            self.disabled["docker"] = "docker not available (engine jobs need it)"
        if not (self.code / "tools/soak.py").exists():
            self.disabled["docker"] = "no tools/soak.py in this commit"
        for kname, k in K.KINDS.items():
            miss = [self.disabled[n] for n in k.needs if n in self.disabled]
            if miss:
                self.disabled[kname] = "; ".join(miss)
        for w in self.disabled.items():
            log.warning("disabled: %s -> %s", *w)

    def recover(self):
        """Jobs that were running when the last lab died: run again (same spec), unless they keep killing it."""
        p = self.out / "active.json"
        if not p.exists():
            return
        try:
            active = json.loads(p.read_text())
        except json.JSONDecodeError:
            active = []
        finished = {r["id"] for r in self.done}
        for a in active:
            if a["id"] in finished:
                continue
            a["attempt"] = a.get("attempt", 1) + 1
            if a["attempt"] > 3:
                self.record(Job(a["id"], a["kind"], a["spec"], a["seq"], a["attempt"]), "poison", {}, [], [
                    "this job was running each of the last 3 times the lab died: skipped (out of memory? check lab.log)"])
                log.error("poison job %s skipped", a["id"])
                continue
            self.pending.append(a)
            log.warning("re-running %s (attempt %d): it was running when the lab stopped", a["id"], a["attempt"])
        if any(a["kind"] in self.DOCKER_KINDS for a in active) and shutil.which("docker"):
            self.docker_sweep(set())

    # ----- picking jobs
    def pick(self):
        """-> (kind, spec) for the next job, or None."""
        with self.lock:
            if self.pending:
                return self.pending.popleft()
            for f in sorted((self.out / "queue").glob("*.json")):
                try:
                    q = json.loads(f.read_text())
                    n = 10**6 + int(f.stem.split("-")[0]) if f.stem.split("-")[0].isdigit() else 10**6 + int(now())
                    spec = K.make_spec(q["kind"], n, **q.get("set", {}))
                    f.rename(f.with_suffix(".taken"))
                    return {"kind": q["kind"], "spec": spec, "attempt": 1}
                except Exception as e:
                    f.rename(f.with_suffix(".bad"))
                    self.error(f"bad queue file {f.name}: {e}")
            run_kinds = {j.kind for j in self.running.values()}
            if "canary" not in run_kinds and self.seq - self.last_seq_by_kind.get("canary", -CANARY_EVERY) >= CANARY_EVERY \
                    and self.last_seq_by_kind.get("canary", 0) <= self.seq:
                if self.a.kinds is None or "sim" in self.a.kinds:
                    return {"kind": "canary", "spec": dict(K.CANARY), "attempt": 1}
            for name, k in K.KINDS.items():
                if k.every and name not in self.disabled and name not in run_kinds and self._want(name) and \
                        self.seq - self.last_seq_by_kind.get(name, -k.every) >= k.every:
                    return {"kind": name, "spec": K.make_spec(name, self.next_n[name]), "attempt": 1}
            import random
            rng = random.Random(f"pick-{self.seq}")
            opts = [(k.weight, n) for n, k in K.KINDS.items() if k.weight and n not in self.disabled and self._want(n)
                    and sum(1 for j in self.running.values() if j.kind == n) < CONC.get(n, 99)]
            if not opts:
                return None
            name = rng.choices([n for _, n in opts], [w for w, _ in opts])[0]
            if name == "pair":  # the axis with the fewest pairs for its priority: decision axes first, then the rest, evenly
                have = defaultdict(int)
                for r in self.done:
                    if r["kind"] == "pair" and r["status"] == "ok":
                        have[r["factors"].get("axis")] += 1
                for j in self.running.values():
                    if j.kind == "pair":
                        have[j.spec.get("axis")] += 1
                axis = min(K.PAIR_AXES, key=lambda a: ((have[a] + 1) / PAIR_PRIORITY.get(a, 1), a))
                return {"kind": name, "spec": K.make_spec(name, self.next_n[name], axis=axis), "attempt": 1}
            return {"kind": name, "spec": K.make_spec(name, self.next_n[name]), "attempt": 1}

    def _want(self, name: str) -> bool:
        return self.a.kinds is None or name in self.a.kinds

    def slots_used(self) -> int:
        return sum(1 if j.kind == "canary" else K.KINDS[j.kind].slots for j in self.running.values())

    def launch(self, item: dict):
        kind, spec = item["kind"], item["spec"]
        k = K.KINDS["sim" if kind == "canary" else kind]
        with self.lock:
            if "id" in item:
                id, seq = item["id"], item["seq"]
            else:
                self.seq += 1
                seq = self.seq
                id = f"{seq:06d}-{kind}-{spec['n']}"
                if kind != "canary" and spec["n"] < 10**6:
                    self.next_n[kind] = spec["n"] + 1
                self.last_seq_by_kind[kind] = seq
        d = self.out / "jobs" / id
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        (d / "spec.json").write_text(json.dumps(spec, indent=1))
        j = Job(id, kind, spec, seq, item.get("attempt", 1))
        j.canary_ok = self.canary["ok"]
        cmd = k.cmd(d, spec, sys.executable)
        (d / "cmd.txt").write_text(" ".join(map(str, cmd)) + f"\n# cwd {self.code}\n# PYTHONPATH {self.env()['PYTHONPATH']}\n")
        if kind == "engine":
            j.docker_before = self.docker_names()
        try:
            j.proc = subprocess.Popen(cmd, cwd=self.code, env=self.env(), stdout=open(d / "log.txt", "w"), stderr=subprocess.STDOUT,
                                      start_new_session=True, preexec_fn=lambda: os.nice(10))
        except OSError as e:
            self.record(j, "failed", {}, [], [f"could not start: {e}"])
            return
        with self.lock:
            self.running[id] = j
        self.write_active()
        log.info("start %s (%s)", id, ", ".join(f"{a}={b}" for a, b in list(spec.get("factors", {}).items())[:6]))

    def write_active(self):
        with self.lock:
            atomic(self.out / "active.json", json.dumps([{"id": j.id, "kind": j.kind, "spec": j.spec, "seq": j.seq, "attempt": j.attempt}
                                                          for j in self.running.values()]))

    # ----- finishing
    def poll(self):
        rss = sessions_rss()
        mem = meminfo()
        avail = mem["MemAvailable"]
        for j in list(self.running.values()):
            j.rss = rss.get(j.proc.pid, 0)
            j.rss_max = max(j.rss_max, j.rss)
            k = K.KINDS["sim" if j.kind == "canary" else j.kind]
            rc = j.proc.poll()
            if rc is None:
                if now() - j.t0 > k.timeout and not j.killed:
                    self.kill(j, f"timeout after {k.timeout}s")
                elif j.rss > k.rss_gb * GB and not j.killed:
                    self.kill(j, f"over its memory limit ({j.rss / GB:.1f} > {k.rss_gb} GB)")
                continue
            self.finish(j, rc)
        if avail < self.a.mem_kill_gb * GB and self.running:
            big = max(self.running.values(), key=lambda j: j.rss)
            if not big.killed:
                self.kill(big, f"machine low on memory ({avail / GB:.1f} GB available): killed the biggest job")

    def kill(self, j: Job, why: str):
        j.killed = why
        log.warning("kill %s: %s", j.id, why)
        try:
            os.killpg(j.proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def finish(self, j: Job, rc: int):
        d = self.out / "jobs" / j.id
        kname = "sim" if j.kind == "canary" else j.kind
        k = K.KINDS[kname]
        with self.lock:
            self.running.pop(j.id, None)
        try:
            os.killpg(j.proc.pid, signal.SIGKILL)  # anything the job left behind
        except ProcessLookupError:
            pass
        if j.interrupted:
            self.write_active()
            log.info("interrupted by shutdown, will run again: %s", j.id)
            return  # stays in active.json
        if j.kind in self.DOCKER_KINDS:
            self.docker_sweep(set())
        if j.killed:
            res = {"status": "failed", "metrics": {}, "flags": [], "why": [j.killed]}
        else:
            try:
                res = k.judge(d, j.spec, rc)
            except Exception as e:
                res = {"status": "invalid", "metrics": {}, "flags": [], "why": [f"judge raised {type(e).__name__}: {e}"]}
        if j.kind == "canary":
            res = self.judge_canary(res)
        try:
            k.clean(d)
        except Exception as e:
            self.error(f"clean {j.id}: {e}")
        self.record(j, res["status"], res["metrics"], res["flags"], res["why"], rc, res.get("known"))
        self.write_active()

    def judge_canary(self, res: dict) -> dict:
        g = self.out / f"golden-{self.commit}.json"
        m = {k: v for k, v in res["metrics"].items() if k not in ("wall_s", "cow_days")}
        res["canary"] = "n/a"
        if res["status"] != "ok":
            res["flags"].append("canary failed to run")
            self.canary["ok"] = False
            return res
        if not g.exists():
            atomic(g, json.dumps(m, sort_keys=True))
            res["canary"] = "golden"
            self.canary["ok"] = True
        else:
            gold = json.loads(g.read_text())
            diff = {k: (gold.get(k), m.get(k)) for k in set(gold) | set(m) if gold.get(k) != m.get(k)}
            if diff:
                res["canary"] = "mismatch"
                res["flags"].append("CANARY MISMATCH: same code, same settings, different numbers: " + json.dumps(diff)[:300])
                self.canary["ok"] = False
                self.canary["mismatches"] += 1
            else:
                res["canary"] = "ok"
                self.canary["ok"] = True
        self.canary["checked"] += 1
        return res

    def record(self, j: Job, status: str, metrics: dict, flags: list, why: list, rc=None, known=None):
        d = self.out / "jobs" / j.id
        tail = ""
        if status != "ok" or flags:
            try:
                tail = (d / "log.txt").read_text(errors="replace")[-2500:]
            except OSError:
                pass
        r = {"id": j.id, "seq": j.seq, "kind": j.kind, "n": j.spec.get("n", 0), "status": status, "t_start": j.t0, "t_end": now(),
             "wall_s": round(now() - j.t0, 1), "rss_max_mb": round(j.rss_max / 1e6), "attempt": j.attempt, "rc": rc,
             "commit": self.commit, "canary_ok_at_start": j.canary_ok, "factors": j.spec.get("factors", {}),
             "cows": j.spec.get("cows"), "days": j.spec.get("days"), "seconds": j.spec.get("seconds"),
             "metrics": metrics, "flags": flags, "known": known or [], "why": why, "tail": tail}
        if "canary" in metrics:
            r["canary"] = metrics.pop("canary")
        with self.lock:
            self.done.append(r)
            with open(self.out / "jobs.jsonl", "a") as f:
                f.write(json.dumps(r, default=str) + "\n")
                f.flush()
                os.fsync(f.fileno())
        bad = status != "ok" or flags
        log.info("done %s: %s%s", j.id, status, f" FLAGS {flags}" if flags else (f" {why}" if why else ""))
        if not bad and d.exists():
            # clean and ordinary: the record has it all. Keep the spec and a log tail.
            for p in d.iterdir():
                if p.name not in ("spec.json", "cmd.txt", "log.txt"):
                    shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
            lg = d / "log.txt"
            if lg.exists() and lg.stat().st_size > 20000:
                lg.write_text(lg.read_text(errors="replace")[-20000:])

    # ----- docker
    DOCKER_KINDS = ("engine", "pytest", "herdmove")
    DOCKER_PREFIXES = ("op-soak-", "openpasture-test-")

    def docker_names(self) -> set:
        if not shutil.which("docker"):
            return set()
        out: set = set()
        for pre in self.DOCKER_PREFIXES:
            r = sh("docker", "ps", "-a", "--filter", f"name={pre}", "--format", "{{.Names}}")
            if r.returncode == 0:
                out |= set(r.stdout.split())
        return out

    def docker_sweep(self, keep: set):
        """Remove test containers left by jobs that were killed or interrupted: only when no docker-using job is running."""
        if any(j.kind in self.DOCKER_KINDS for j in self.running.values()):
            return
        for n in self.docker_names() - keep - self.docker_keep:
            sh("docker", "rm", "-f", "-v", n)
            log.info("removed leftover container %s", n)

    # ----- guards
    def guards(self) -> str:
        """Why no new job may start now ('' = fine). Also kills jobs when the disk is nearly full."""
        a = self.a
        if now() - self.last_clock > 90:  # the machine slept or we were stopped: timeouts are monotonic, so note it
            log.warning("clock jumped %.0fs (suspend?)", now() - self.last_clock)
            self.error(f"clock jump of {now() - self.last_clock:.0f}s (the machine slept?)")
        self.last_clock = now()
        free = shutil.disk_usage(self.out).free / GB
        if free < a.disk_kill_gb:
            for j in list(self.running.values()):
                self.kill(j, f"disk nearly full ({free:.1f} GB free)")
            self.prune(force=True)
            return f"disk nearly full ({free:.1f} GB free): jobs killed, waiting"
        if free < a.disk_hold_gb:
            self.prune(force=True)
            return f"low disk ({free:.1f} GB free, resumes at {a.disk_hold_gb})"
        avail = meminfo()["MemAvailable"] / GB
        if avail < a.mem_start_gb:
            return f"low memory ({avail:.1f} GB available)"
        b = battery()
        if b and b[0] == "Discharging" and b[1] < a.battery_min:
            return f"on battery at {b[1]}%"
        if (self.out / "PAUSE").exists():
            return "paused (PAUSE file)"
        if os.getloadavg()[0] > os.cpu_count() * 1.25:
            return f"machine busy (load {os.getloadavg()[0]:.1f})"
        return ""

    def prune(self, force=False):
        """Keep the lab folder under its cap: drop the oldest clean jobs' folders first (their records stay)."""
        size = dir_size(self.out / "jobs") / GB
        if size < self.a.max_gb and not force:
            return
        kept = {r["id"]: (r["status"] != "ok" or bool(r["flags"])) for r in self.done}
        dirs = sorted((self.out / "jobs").iterdir(), key=lambda p: p.stat().st_mtime)
        for tier in (False, True):  # clean first, then flagged
            for p in dirs:
                if p.name in self.running or kept.get(p.name, True) != tier or not p.exists():
                    continue
                if tier:
                    for big in p.rglob("*"):
                        if big.is_file() and big.stat().st_size > 1_000_000:
                            big.unlink()
                else:
                    shutil.rmtree(p, ignore_errors=True)
                if dir_size(self.out / "jobs") / GB < self.a.max_gb * 0.8 and not force:
                    return
            if not force and dir_size(self.out / "jobs") / GB < self.a.max_gb * 0.8:
                return

    # ----- status
    def error(self, msg: str):
        self.errors.append(f"{iso()} {msg}")
        log.error(msg)

    def counts(self) -> dict:
        c: dict = defaultdict(lambda: defaultdict(int))
        for r in self.done:
            c[r["kind"]][r["status"]] += 1
            if r["flags"]:
                c[r["kind"]]["flagged"] += 1
        return {k: dict(v) for k, v in c.items()}

    def snap(self) -> dict:
        t = now()
        with self.lock:
            done = list(self.done)
            running = [{"id": j.id, "kind": j.kind, "age_s": round(t - j.t0), "rss_mb": round(j.rss / 1e6), "rss_max_mb": round(j.rss_max / 1e6),
                        "factors": {k: v for k, v in list(j.spec.get("factors", {}).items())[:8]}, "cows": j.spec.get("cows"),
                        "days": j.spec.get("days"), "seconds": j.spec.get("seconds")} for j in self.running.values()]
        hour = [r for r in done if t - r["t_end"] < 3600]
        day = [r for r in done if t - r["t_end"] < 86400]
        mem = meminfo()
        du = shutil.disk_usage(self.out)
        b = battery()
        state = "stopping" if self.stop else (f"holding: {self.hold}" if self.hold else "running")
        alarms = []
        if not self.canary["ok"]:
            alarms.append("canary mismatch: results since the last good canary are suspect")
        crashes = [r for r in done[-50:] if r["status"] in ("failed", "poison")]
        if len(crashes) >= 15:
            alarms.append(f"{len(crashes)} of the last 50 jobs crashed")
        if self.hold and "low disk" in self.hold or self.hold.startswith("disk"):
            alarms.append(self.hold)
        if not self.running and not self.hold and not self.stop and self.pick_possible():
            pass
        return {"now": t, "now_iso": iso(t), "state": state, "pid": os.getpid(), "started": iso(self.t_start), "uptime_h": round((t - self.t_start) / 3600, 2),
                "commit": self.commit, "code": str(self.code), "out": str(self.out), "ui": f"http://127.0.0.1:{self.port}",
                "workers": self.workers, "slots_used": self.slots_used(), "running": running, "counts": self.counts(),
                "finished": len(done), "per_hour": len(hour), "per_24h": len(day),
                "flagged_24h": sum(1 for r in day if r["flags"]), "failed_24h": sum(1 for r in day if r["status"] in ("failed", "poison")),
                "invalid_24h": sum(1 for r in day if r["status"] == "invalid"),
                "resources": {"disk_free_gb": round(du.free / GB, 1), "lab_gb": round(dir_size(self.out) / GB, 2),
                              "mem_avail_gb": round(mem["MemAvailable"] / GB, 1), "mem_total_gb": round(mem["MemTotal"] / GB, 1),
                              "load1": round(os.getloadavg()[0], 1), "cpus": os.cpu_count(), "battery": b},
                "canary": self.canary, "alarms": alarms, "disabled": self.disabled, "errors": list(self.errors)[-10:],
                "recent_flags": [{"id": r["id"], "flags": r["flags"] or r["why"], "status": r["status"]} for r in done if r["flags"] or r["status"] != "ok"][-12:],
                "token_hint": "POSTs need the token shown in the page"}

    def pick_possible(self):
        return True

    # ----- report
    def report(self) -> dict:
        with self.lock:
            done = list(self.done)
        good = [r for r in done if r["status"] == "ok" and r["kind"] in ("sim", "compare", "engine", "herdmove", "pair") and r["canary_ok_at_start"]]
        out: dict = {"jobs": {k: sum(1 for r in done if r["kind"] == k) for k in {r["kind"] for r in done}}}
        out["suspect_jobs"] = sum(1 for r in done if not r["canary_ok_at_start"] and r["kind"] in ("sim", "compare", "engine"))
        sims = [r for r in good if r["kind"] == "sim"]
        tables = {}
        for fac in sorted({k for r in sims for k in r["factors"]}):
            g: dict = defaultdict(list)
            for r in sims:
                if fac in r["factors"]:
                    g[str(r["factors"][fac])].append(r)
            rows = []
            for val, rs in sorted(g.items(), key=lambda x: x[0]):
                cd = sum(r["metrics"]["cow_days"] for r in rs)
                rows.append({"value": val, "jobs": len(rs), "cow_days": round(cd, 1),
                             "containment": round(sum(r["metrics"]["containment"] * r["metrics"]["cow_days"] for r in rs) / cd, 5),
                             "escapes_per_cow_day": round(sum(r["metrics"]["escapes"] for r in rs) / cd, 4),
                             "pulses_per_cow_day": round(sum(r["metrics"]["pulses"] for r in rs) / cd, 4),
                             "audio_per_cow_day": round(sum(r["metrics"]["audio_cues"] for r in rs) / cd, 3),
                             "soc_min": round(min(r["metrics"].get("soc_min", 1) for r in rs), 3),
                             "violations": sum(r["metrics"].get("violations_n", 0) for r in rs),
                             "flagged": sum(1 for r in rs if r["flags"])})
            if rows:
                tables[fac] = rows
        out["sim_by_factor"] = tables
        comps = [r for r in good if r["kind"] == "compare"]
        ct = {}
        for fac in ("cattle", "zone_w", "fence_move", "gps_gaps", "reboots", "paddock_w"):
            g = defaultdict(list)
            for r in comps:
                g[str(r["factors"].get(fac))].append(r)
            rows = []
            for val, rs in sorted(g.items()):
                row = {"value": val, "jobs": len(rs)}
                for side in ("fencecraft", "opencollar"):
                    have = [r for r in rs if f"{side}_inside" in r["metrics"]]
                    if have:
                        cs = sum(r["cows"] * r["seconds"] for r in have)
                        row[side] = {"n": len(have), "inside": round(sum(r["metrics"][f"{side}_inside"] * r["cows"] * r["seconds"] for r in have) / cs, 5),
                                     "escapes_per_cow_hour": round(sum(r["metrics"][f"{side}_escape_events"] for r in have) / (cs / 3600), 4),
                                     "audio_cow_s_per_cow_hour": round(sum(r["metrics"][f"{side}_audio_cow_s"] for r in have) / (cs / 3600), 2),
                                     "pulses_per_cow_hour": round(sum(r["metrics"][f"{side}_pulses"] for r in have) / (cs / 3600), 4)}
                rows.append(row)
            if rows:
                ct[fac] = rows
        out["compare_by_factor"] = ct
        pair = [r for r in comps if "fencecraft_inside" in r["metrics"] and "opencollar_inside" in r["metrics"]]
        if pair:
            out["compare_paired"] = {"n": len(pair),
                                     "inside_diff_fencecraft_minus_opencollar_mean": round(sum(r["metrics"]["fencecraft_inside"] - r["metrics"]["opencollar_inside"] for r in pair) / len(pair), 5),
                                     "fencecraft_more_inside": sum(1 for r in pair if r["metrics"]["fencecraft_inside"] > r["metrics"]["opencollar_inside"]),
                                     "opencollar_more_inside": sum(1 for r in pair if r["metrics"]["fencecraft_inside"] < r["metrics"]["opencollar_inside"]),
                                     "pulses_total": {"fencecraft": sum(r["metrics"]["fencecraft_pulses"] for r in pair), "opencollar": sum(r["metrics"]["opencollar_pulses"] for r in pair)},
                                     "one_side_failed": sum(1 for r in comps if r["flags"] and any("failed" in f for f in r["flags"]))}
        out["pair_effects"] = self.pair_effects([r for r in good if r["kind"] == "pair"])
        sig: dict = defaultdict(list)
        for r in done:
            if r["status"] in ("failed", "invalid", "poison") or r["flags"]:
                key = (r["flags"] or r["why"] or [r["status"]])[0][:90]
                sig[f"{r['kind']}: {key}"].append(r["id"])
        out["findings"] = [{"what": k, "count": len(v), "examples": v[:3]} for k, v in sorted(sig.items(), key=lambda x: -len(x[1]))][:40]
        out["canary"] = self.canary
        return out

    @staticmethod
    def pair_effects(pairs: list) -> dict:
        """Same herd and seed, one setting changed: the paired difference of each level from the first (baseline) level."""
        import math
        out: dict = {}
        by_axis: dict = defaultdict(list)
        for r in pairs:
            by_axis[r["factors"]["axis"]].append(r)
        for axis, rs in sorted(by_axis.items()):
            lvls = [k.split("@", 1)[1] for k in rs[0]["metrics"] if k.startswith("containment@")]
            base = lvls[0]
            res = {"baseline": base, "n": len(rs), "levels": {}, "baseline_mean": {}}
            for m in PAIR_COLS:
                v = [r["metrics"].get(f"{m}@{base}") for r in rs if r["metrics"].get(f"{m}@{base}") is not None]
                if v:
                    res["baseline_mean"][m] = round(sum(v) / len(v), 4)
            for lv in lvls[1:]:
                row = {}
                for m in PAIR_COLS:
                    d = [r["metrics"][f"{m}@{lv}"] - r["metrics"][f"{m}@{base}"] for r in rs
                         if f"{m}@{lv}" in r["metrics"] and f"{m}@{base}" in r["metrics"]]
                    if len(d) >= 2:
                        mean = sum(d) / len(d)
                        sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (len(d) - 1))
                        row[m] = {"mean": round(mean, 4), "se": round(sd / math.sqrt(len(d)), 4), "n": len(d),
                                  "lower": sum(1 for x in d if x < 0), "higher": sum(1 for x in d if x > 0)}
                res["levels"][lv] = row
            out[axis] = res
        return out

    def write_dataset(self):
        """One row per finished job, flat: factors.* and metrics.* columns. For any analysis or model to load directly.
        Data dictionary: tools/lab/DATA.md."""
        import csv
        with self.lock:
            done = list(self.done)
        rows = []
        for r in done:
            row = {"id": r["id"], "seq": r["seq"], "kind": r["kind"], "status": r["status"], "commit": r["commit"],
                   "t_end": iso(r["t_end"]), "wall_s": r["wall_s"], "rss_max_mb": r["rss_max_mb"], "cows": r.get("cows"),
                   "days": r.get("days"), "canary_ok_at_start": r["canary_ok_at_start"], "flag_count": len(r["flags"]), "known_issue": " | ".join(r.get("known", []))[:200],
                   "flags": " | ".join(r["flags"])[:300], "why": " | ".join(r["why"])[:300]}
            row.update({f"factor.{k}": v for k, v in r["factors"].items()})
            row.update({f"metric.{k}": v for k, v in r["metrics"].items() if isinstance(v, (int, float, str))})
            rows.append(row)
        cols = list(dict.fromkeys(k for row in rows for k in row))
        tmp = self.out / "dataset.csv.tmp"
        with open(tmp, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        os.replace(tmp, self.out / "dataset.csv")

    def report_md(self) -> str:
        r = self.report()
        L = [f"# Lab report {iso()}", "", f"Commit {self.commit}. Jobs: {r['jobs']}. Suspect (started while the canary was bad): {r['suspect_jobs']}.",
             f"Canary: {self.canary}", ""]
        if r["findings"]:
            L += ["## Findings (flags, invalid runs, crashes), most common first", ""]
            L += [f"- {f['count']}x {f['what']}  e.g. {', '.join(f['examples'])}" for f in r["findings"]] + [""]
        if r.get("pair_effects"):
            L += ["## Paired effects: same herd, seed and ranch, one setting changed (decision-grade; difference from the first level)", "",
                  "Each cell: mean difference ± standard error (n pairs; how many pairs went lower / higher). A difference smaller than 2 standard errors is not distinguishable from luck.", ""]
            for axis, e in r["pair_effects"].items():
                L += [f"### {axis} (baseline {e['baseline']}, {e['n']} pairs; baseline means {e['baseline_mean']})", "",
                      "| level | containment | escapes/cow-day | pulses/cow-day | audio/cow-day | mAh used/cow-day | min soc | violations |", "|---|---|---|---|---|---|---|---|"]
                for lv, row in e["levels"].items():
                    cells = [f"{row[m]['mean']:+} ± {row[m]['se']} ({row[m]['n']}; {row[m]['lower']}↓ {row[m]['higher']}↑)" if m in row else "-"
                             for m in PAIR_COLS]
                    L.append(f"| {lv} | " + " | ".join(cells) + " |")
                L.append("")
        if r.get("compare_paired"):
            L += ["## Fencecraft against OpenCollar's core, same world, paired", "", "```", json.dumps(r["compare_paired"], indent=1), "```", ""]
        for fac, rows in r["compare_by_factor"].items():
            L += [f"### compare by {fac}", "", "| value | jobs | side | inside | escapes/cow-h | audio cow-s/cow-h | pulses/cow-h |", "|---|---|---|---|---|---|---|"]
            for row in rows:
                for side in ("fencecraft", "opencollar"):
                    s = row.get(side)
                    if s:
                        L.append(f"| {row['value']} | {s['n']} | {side} | {s['inside']} | {s['escapes_per_cow_hour']} | {s['audio_cow_s_per_cow_hour']} | {s['pulses_per_cow_hour']} |")
            L.append("")
        for fac, rows in r["sim_by_factor"].items():
            L += [f"### sim by {fac}", "", "| value | jobs | cow-days | containment | escapes/cow-day | pulses/cow-day | audio/cow-day | min soc | violations | flagged |", "|---|---|---|---|---|---|---|---|---|---|"]
            L += [f"| {x['value']} | {x['jobs']} | {x['cow_days']} | {x['containment']} | {x['escapes_per_cow_day']} | {x['pulses_per_cow_day']} | {x['audio_per_cow_day']} | {x['soc_min']} | {x['violations']} | {x['flagged']} |" for x in rows] + [""]
        return "\n".join(L) + "\n"

    # ----- http
    def serve(self):
        lab = self
        page = (HERE / "ui.html").read_text()

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, body, ctype="application/json", code=200):
                b = body.encode() if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Type", ctype + "; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                try:
                    u = urllib.parse.urlparse(self.path)
                    q = urllib.parse.parse_qs(u.query)
                    if u.path == "/":
                        self.send(page.replace("__TOKEN__", lab.token), "text/html")
                    elif u.path == "/api/status":
                        self.send(lab.snapshot)
                    elif u.path == "/api/report":
                        self.send(json.dumps(lab.report()))
                    elif u.path == "/api/jobs":
                        with lab.lock:
                            rs = list(lab.done)
                        for key in ("kind", "status"):
                            if key in q:
                                rs = [r for r in rs if r[key] == q[key][0]]
                        if "flagged" in q:
                            rs = [r for r in rs if r["flags"] or r["status"] != "ok"]
                        lim = int(q.get("limit", ["100"])[0])
                        self.send(json.dumps([{k: v for k, v in r.items() if k != "tail"} for r in rs[-lim:][::-1]]))
                    elif u.path.startswith("/api/job/"):
                        jid = u.path.rsplit("/", 1)[1]
                        rec = next((r for r in lab.done if r["id"] == jid), None)
                        d = lab.out / "jobs" / jid
                        logt = (d / "log.txt").read_text(errors="replace")[-6000:] if (d / "log.txt").exists() else ""
                        cmd = (d / "cmd.txt").read_text() if (d / "cmd.txt").exists() else ""
                        self.send(json.dumps({"record": rec, "log_tail": logt, "cmd": cmd}))
                    elif u.path == "/report.md":
                        self.send(lab.report_md(), "text/markdown")
                    else:
                        self.send("not found", "text/plain", 404)
                except Exception as e:
                    lab.error(f"http GET {self.path}: {e}")
                    self.send(json.dumps({"error": str(e)}), code=500)

            def do_POST(self):
                try:
                    u = urllib.parse.urlparse(self.path)
                    q = urllib.parse.parse_qs(u.query)
                    if q.get("token", [""])[0] != lab.token:
                        return self.send('{"error":"bad token"}', code=403)
                    if u.path == "/api/pause":
                        (lab.out / "PAUSE").touch()
                    elif u.path == "/api/resume":
                        (lab.out / "PAUSE").unlink(missing_ok=True)
                    elif u.path == "/api/workers":
                        lab.workers = max(0, min(int(q["n"][0]), (os.cpu_count() or 4)))
                        atomic(lab.out / "workers.txt", str(lab.workers))
                    elif u.path == "/api/stop":
                        (lab.out / "STOP").touch()
                    else:
                        return self.send('{"error":"unknown"}', code=404)
                    self.send('{"ok":true}')
                except Exception as e:
                    self.send(json.dumps({"error": str(e)}), code=500)

        for port in range(self.a.port, self.a.port + 20):
            try:
                srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
                break
            except OSError:
                continue
        else:
            log.error("no free port for the UI; carrying on without it")
            return
        self.port = port
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        atomic(self.out / "ui.url", f"http://127.0.0.1:{port}\n")

    # ----- main loop
    def tick(self):
        self.poll()
        if (self.out / "STOP").exists():
            self.stop = True
        if self.stop:
            return
        self.hold = self.guards()
        if self.a.until and now() > self.a.until:
            log.info("--until reached")
            self.stop = True
            return
        while not self.hold and len(self.running) < 99:
            if self.slots_used() >= self.workers:
                break
            item = self.pick()
            if item is None:
                break
            k = K.KINDS["sim" if item["kind"] == "canary" else item["kind"]]
            if self.slots_used() + (1 if item["kind"] == "canary" else k.slots) > max(self.workers, 1) and self.slots_used():
                if "id" in item or "attempt" in item:
                    self.pending.appendleft(item)
                break
            self.launch(item)

    def loop(self):
        last_report = last_prune = last_snap = 0
        while True:
            t = now()
            try:
                self.tick()
                if t - last_snap > 2:
                    self.snapshot = json.dumps(self.snap(), default=str)
                    atomic(self.out / "status.json", self.snapshot)
                    last_snap = t
                if t - last_report > 600:
                    atomic(self.out / "report.md", self.report_md())
                    self.write_dataset()
                    last_report = t
                if t - getattr(self, "last_awake", 0) > 60:
                    self.keep_awake()
                    self.last_awake = t
                if t - last_prune > 300:
                    self.prune()
                    last_prune = t
                sd_notify("WATCHDOG=1")
            except Exception:
                tb = traceback.format_exc()
                self.error("loop error: " + tb.strip().splitlines()[-1])
                log.error(tb)
                self.errs_minute.append(t)
                while self.errs_minute and t - self.errs_minute[0] > 60:
                    self.errs_minute.popleft()
                if len(self.errs_minute) > 40:
                    log.error("too many internal errors: exiting so the service manager restarts the lab clean")
                    self.shutdown()
                    sys.exit(70)
            if self.stop and not self.running:
                break
            if self.stop and self.running and not getattr(self, "_stopping", False):
                self._stopping = True
                log.info("stopping: ending %d running jobs (they run again at the next start)", len(self.running))
                for j in self.running.values():
                    j.interrupted = True
                    try:
                        os.killpg(j.proc.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                self._stop_t = t
            if self.stop and self.running and t - getattr(self, "_stop_t", t) > 20:
                for j in self.running.values():
                    try:
                        os.killpg(j.proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
            time.sleep(1.0)
        self.shutdown()

    def shutdown(self):
        self.snapshot = json.dumps({**json.loads(self.snapshot or "{}"), "state": "stopped"})
        atomic(self.out / "status.json", self.snapshot)
        atomic(self.out / "report.md", self.report_md())
        self.write_dataset()
        (self.out / "STOP").unlink(missing_ok=True)
        self.pid_file.unlink(missing_ok=True)
        log.info("lab stopped")


# ---------------------------------------------------------------------------------------------- commands
def cmd_run(a):
    if a.kinds:
        a.kinds = set(a.kinds.split(","))
    a.until = (now() + a.hours * 3600) if a.hours else None
    lab = Lab(a)
    lab.start()
    signal.signal(signal.SIGTERM, lambda *_: setattr(lab, "stop", True))
    signal.signal(signal.SIGINT, lambda *_: setattr(lab, "stop", True))
    lab.loop()
    return 0


def read_status(out: Path):
    p = out / "status.json"
    if not p.exists():
        return None
    return json.loads(p.read_text())


def cmd_status(a):
    out = Path(a.out)
    s = read_status(out)
    if not s:
        print("no lab here (no status.json)")
        return 1
    age = now() - s["now"]
    alive = False
    try:
        pid = int((out / "lab.pid").read_text())
        alive = Path(f"/proc/{pid}").exists()
    except (OSError, ValueError):
        pass
    problems = []
    if not alive:
        problems.append("NOT RUNNING")
    if age > 30 and alive:
        problems.append(f"STALE (status {age:.0f}s old)")
    if s["state"].startswith("holding") or s["state"] == "stopping":
        problems.append(s["state"].upper())
    problems += [x.upper() for x in s["alarms"]]
    if (out / "PAUSE").exists():
        problems.append("PAUSED")
    r = s["resources"]
    print(f"{'OK' if not problems else 'PROBLEM: ' + '; '.join(problems)}")
    print(f"state {s['state']} | up {s['uptime_h']} h | commit {s['commit']} | ui {s['ui']}")
    print(f"jobs finished {s['finished']} | last hour {s['per_hour']} | 24h {s['per_24h']} (flagged {s['flagged_24h']}, failed {s['failed_24h']}, invalid {s['invalid_24h']})")
    print(f"running {len(s['running'])} jobs, {s['slots_used']}/{s['workers']} slots: " + ", ".join(f"{j['id']} {j['age_s'] // 60}m {j['rss_mb']}MB" for j in s["running"]))
    print(f"disk free {r['disk_free_gb']} GB (lab {r['lab_gb']} GB) | mem free {r['mem_avail_gb']}/{r['mem_total_gb']} GB | load {r['load1']}/{r['cpus']} | battery {r['battery']}")
    print(f"canary {s['canary']}")
    for k, v in s["disabled"].items():
        print(f"disabled {k}: {v}")
    for f in s["recent_flags"][-5:]:
        print(f"recent {f['status']} {f['id']}: {f['flags'][:1]}")
    for e in s["errors"][-3:]:
        print("internal error:", e)
    return 1 if problems else 0


def cmd_doctor(a):
    ok = True
    def line(good, msg):
        nonlocal ok
        ok &= good
        print(("ok   " if good else "FAIL ") + msg)
    line(sys.version_info >= (3, 10), f"python {sys.version.split()[0]} ({sys.executable})")
    line((ROOT / ".venv/bin/python").exists() or "VIRTUAL_ENV" in os.environ, "a .venv (or active virtualenv)")
    line(shutil.which("git") is not None, "git")
    line(shutil.which("cmake") and shutil.which("ninja"), "cmake and ninja")
    line((ROOT / "firmware/build/sim/libopsim.so").exists(), "firmware simulator built in this checkout (the lab builds its own pinned copy)")
    line((ROOT / "runs/opencollar-de11033/.git").exists(), "OpenCollar checkout (python -m opsim.opencollar --clone); compare jobs are off without it")
    line(bool(shutil.which("docker")) and sh("docker", "info").returncode == 0, "docker running (engine jobs are off without it)")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    du = shutil.disk_usage(out)
    line(du.free / GB > 30, f"disk free {du.free / GB:.0f} GB where {out} is")
    line(meminfo()["MemAvailable"] / GB > 4, f"memory available {meminfo()['MemAvailable'] / GB:.1f} GB")
    print(f"cpus {os.cpu_count()}, default workers {min(6, max(1, (os.cpu_count() or 2) // 2))}")
    b = battery()
    print(f"battery {b}" if b else "no battery (desktop/server)")
    print(f"systemd user service: {'installed' if (Path.home() / '.config/systemd/user/fencecraft-lab.service').exists() else 'not installed (lab.sh install-service)'}")
    return 0 if ok else 1


def cmd_report(a):
    out = Path(a.out)
    s = read_status(out)
    p = out / "report.md"
    if s and p.exists():
        print(p.read_text())
        return 0
    lab = Lab(a)
    lab.load()
    print(lab.report_md())
    return 0


def cmd_signal(a):
    out = Path(a.out)
    if a.cmd == "pause":
        (out / "PAUSE").touch()
    elif a.cmd == "resume":
        (out / "PAUSE").unlink(missing_ok=True)
    elif a.cmd == "stop":
        (out / "STOP").touch()
    print(f"{a.cmd}: done (the lab notices within a few seconds)")
    return 0


def cmd_workers(a):
    print("use the UI (workers +/-) or restart with --workers N; a live change by file isn't supported")
    return 1


def cmd_add(a):
    q = Path(a.out) / "queue"
    q.mkdir(parents=True, exist_ok=True)
    n = len(list(q.glob("*")))
    k = a.kind
    if k not in K.KINDS:
        sys.exit(f"kind must be one of {', '.join(K.KINDS)}")
    (q / f"{n + 1:04d}-{k}.json").write_text(json.dumps({"kind": k, "set": json.loads(a.settings)}))
    print("queued; it runs next")
    return 0


def cmd_repro(a):
    d = Path(a.out) / "jobs" / a.id
    if not (d / "cmd.txt").exists():
        sys.exit("that job's folder is gone (pruned or never kept); its spec is in jobs.jsonl and kinds.make_spec rebuilds it")
    print((d / "cmd.txt").read_text())
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "runs/lab"))
    sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("run", help="supervise (default)")
    r.add_argument("--workers", type=int, help="job slots (default: the last number set in the UI, else two thirds of the cores, at most 8)")
    r.add_argument("--port", type=int, default=8765)
    r.add_argument("--kinds", help="only these kinds, comma separated (sim,compare,engine)")
    r.add_argument("--hours", type=float, help="stop after this long (default: never)")
    r.add_argument("--pin", help="a commit to test (default: the one pinned before, else HEAD)")
    r.add_argument("--repin", action="store_true", help="take the checkout's HEAD instead of the earlier pin")
    r.add_argument("--code", help="use this directory as the code, unpinned (testing the lab itself)")
    r.add_argument("--max-gb", type=float, default=25, help="cap for the jobs folder")
    r.add_argument("--disk-hold-gb", type=float, default=25, help="no new jobs below this much free disk")
    r.add_argument("--disk-kill-gb", type=float, default=10, help="kill jobs below this much free disk")
    r.add_argument("--mem-start-gb", type=float, default=3.0)
    r.add_argument("--mem-kill-gb", type=float, default=1.0)
    r.add_argument("--battery-min", type=int, default=25)
    r.set_defaults(func=cmd_run)
    for n, f in (("status", cmd_status), ("doctor", cmd_doctor), ("report", cmd_report), ("pause", cmd_signal),
                 ("resume", cmd_signal), ("stop", cmd_signal)):
        sub.add_parser(n).set_defaults(func=f)
    ad = sub.add_parser("add")
    ad.add_argument("kind")
    ad.add_argument("settings", nargs="?", default="{}")
    ad.set_defaults(func=cmd_add)
    rp = sub.add_parser("repro")
    rp.add_argument("id")
    rp.set_defaults(func=cmd_repro)
    a = ap.parse_args()
    if not a.cmd:
        a = ap.parse_args(["--out", a.out, "run"])
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
