"""Settings, all from the environment so the same image runs anywhere (server/docs/backend-engine.md)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Settings:
    db: str = "postgresql://op:op@127.0.0.1:5432/openpasture"
    password: str = ""           # the owner's login
    agent_token: str = ""        # the base agent's token
    secret: str = ""             # signs login tokens; defaults to one derived from the password
    app_dir: Path = Path(__file__).resolve().parents[2] / "app" / "web"
    ntfy_url: str = ""           # e.g. http://ntfy/my-ranch-topic ; empty = alerts only in the app
    ntfy_token: str = ""
    # Web push (#141): who runs this ranch server, sent to the push services with each message (VAPID "sub").
    push_contact: str = "https://github.com/flyboy-byte/fencecraft"
    session_days: int = 30
    tick_s: float = 15.0         # how often the alert rules run
    # Alert thresholds (PROPOSED, Claude: tune with real use)
    silent_min: int = 45         # a collar silent this long (at least 4 report intervals)
    base_offline_s: int = 180
    pulses_per_day: int = 5      # welfare flag
    # Ranch clock (Codex #92 F2): "wall" on a real ranch, the engine's own UTC, so an old backlog arriving after an
    # outage can't wind the clock back and hide silence; "radio" takes it from the newest message (the demo's
    # simulated ranch runs on its own clock).
    ranch_clock: str = "radio"
    # Public demo (server/engine/public.py, #59). Off on a real ranch.
    public: bool = False         # anyone may watch and edit fences and names without logging in
    sandbox_presets: Path = Path(__file__).resolve().parents[2] / "sim" / "ranches"
    demo_research: bool = False
    live_demo_research: bool = False
    build_id: str = "local"
    sandbox: bool = False        # enable browser-owned ranch API once ready to test
    public_edits: int = 20       # edits per visitor per 10 minutes
    visitor_days: int = 30       # days the visitor log is kept (PROPOSED, Claude; owner to choose)

    extra_bases: str = "[]"

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ.get
        s = cls()
        s.db = e("OP_DB", s.db)
        s.password = e("OP_PASSWORD", "")
        s.extra_bases = e("OP_EXTRA_BASES", "[]")
        s.agent_token = e("OP_AGENT_TOKEN", "")
        s.secret = e("OP_SECRET", "")
        s.app_dir = Path(e("OP_APP_DIR", str(s.app_dir)))
        s.ntfy_url = e("OP_NTFY_URL", "")
        s.ntfy_token = e("OP_NTFY_TOKEN", "")
        s.push_contact = e("OP_PUSH_CONTACT", s.push_contact)
        s.tick_s = float(e("OP_TICK_S", s.tick_s))
        s.silent_min = int(e("OP_SILENT_MIN", s.silent_min))
        s.pulses_per_day = int(e("OP_PULSES_PER_DAY", s.pulses_per_day))
        s.ranch_clock = e("OP_RANCH_CLOCK", s.ranch_clock)
        s.public = e("OP_PUBLIC", "") == "1"
        s.sandbox_presets = Path(e("OP_SANDBOX_PRESETS", str(s.sandbox_presets)))
        s.sandbox = e("OP_SANDBOX", "") == "1"
        s.demo_research = e("OP_DEMO_RESEARCH", "") == "1"
        s.live_demo_research = e("OP_LIVE_DEMO_RESEARCH", "") == "1"
        s.build_id = e("OP_BUILD_ID", "local")[:64]
        s.public_edits = int(e("OP_PUBLIC_EDITS", s.public_edits))
        s.visitor_days = int(e("OP_VISITOR_DAYS", s.visitor_days))
        return s

    def check(self):
        missing = [n for n, v in (("OP_PASSWORD", self.password), ("OP_AGENT_TOKEN", self.agent_token)) if len(v) < 8]
        if missing:
            raise SystemExit(f"set {' and '.join(missing)} (at least 8 characters)")
