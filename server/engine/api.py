"""The HTTP API: the ranch app, the base agent, and the background jobs."""
from __future__ import annotations

import asyncio
import contextlib
import csv
import hashlib
import hmac
import io
import json
import logging
import math
import time
from collections import defaultdict
from threading import BoundedSemaphore, Lock

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from opcodec import Config

from . import members
from . import alerts, chute, fences, groups, herd, importer, swap, learning, marks, moves, paddocks, planner, research, rotation, sandbox, strips, training, webpush
from .config import Settings
from .db import VISITOR_FENCED, Database, RanchMissing, SandboxDatabase, get_meta, ranch_now, set_meta
from .exports import CSV_SLOTS, RanchCSV, csv_cell
from .ingest import ingest, when
from .limits import WindowLimit
from .public import Visitors

log = logging.getLogger("engine")
COOKIE = "op_session"
# Alerts that nothing in the data can close: acknowledging one closes it.
MANUAL_CLEAR = ("stim_fault", "misfire", "collar_off")
TILES = "https://tile.openstreetmap.org https://basemap.nationalmap.gov"
CSP = (f"default-src 'self'; img-src 'self' data: blob: {TILES}; "
       f"connect-src 'self' {TILES}; worker-src 'self' blob:; child-src blob:; "
       "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


class Login(BaseModel):
    username: str = Field(default="", max_length=40)
    password: str = Field(max_length=200)


class AgentItem(BaseModel):
    seq: int
    msg: dict


class AgentBatch(BaseModel):
    store_id: str = Field(max_length=64)
    stats: dict = {}
    items: list[AgentItem] = Field(default=[], max_length=2000)
    early: list[AgentItem] = Field(default=[], max_length=200)  # events from behind a backlog (Codex #95)


class FenceIn(BaseModel):
    inclusion: list = Field(max_length=200)
    exclusions: list[list] = Field(default=[], max_length=20)
    zone_width_m: float = 15.0
    active_from: int | None = None   # ranch time; or use delay_s
    delay_s: int = Field(default=0, ge=0, le=30 * 86400)
    name: str = Field(default="", max_length=80)
    accept_warnings: bool = False


class FeedbackIn(BaseModel):
    runs: str = Field(default="", max_length=500)
    tried: str = Field(default="", max_length=500)
    wants: str = Field(default="", max_length=2000)
    pay: str = Field(default="", max_length=200)
    contact: str = Field(default="", max_length=200)


class ConfigIn(BaseModel):
    audio_scale_s: int
    level: int
    training: bool
    report_interval_min: int
    fix_interval_min: int


class SpareIn(BaseModel):
    spare_id: int


class CollarIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=40)
    retired: bool | None = None
    retired_reason: str | None = Field(default=None, pattern="^(sold|died|culled|moved_off|collar)$")  # #141
    retired_on: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    # The animal record (A11). Empty string clears a field.
    tag: str | None = Field(default=None, max_length=20)
    animal_class: str | None = Field(default=None, pattern="^(|cow|heifer|steer|bull|calf|ewe|ram|lamb|other)$")
    born: str | None = Field(default=None, pattern=r"^(|\d{4}-\d{2}-\d{2})$")
    notes: str | None = Field(default=None, max_length=500)
    off_fence: bool | None = None  # #106: trailer, barn, vet; false puts her back on
    spare: bool | None = None  # audit #123 F1: a blank collar on the shelf; true takes it off fence, false puts it on


HISTORY_POINTS = 1000   # positions per animal in one playback
HISTORY_FENCES = 200
HISTORY_SEED_S = 2 * 3600  # how far back to look for where an animal was when a playback stretch begins
MAX_PULSES = 5000
SESSION_EPOCH_KEY = "session_epoch"
GAP_REPORTS = 3  # Codex #74: a track breaks after a report with no fix, or this many report intervals with no report


def gap_s(conn) -> int:
    """Silence that breaks a track: GAP_REPORTS of the longest report interval this ranch has ever used (Codex #77: with
    today's interval, the same finished day split differently after the interval changed). Stable when the interval
    goes down; a longer one later joins old gaps up to its own length."""
    row = conn.execute("SELECT max((settings->>'report_interval_min')::int) AS m FROM config").fetchone()
    # A ranch starts on the collar's built-in interval before any config is sent; that counts as used too.
    return GAP_REPORTS * 60 * max(int(row["m"] or 0), Config(1).report_interval_min)


def create_app(settings: Settings) -> FastAPI:
    from .stations import Stations, health
    settings.check()
    stations = Stations(settings.agent_token, settings.extra_bases)
    if stations.routes and settings.ranch_clock != "wall":
        raise SystemExit("Static bases require OP_RANCH_CLOCK=wall")
    secret = (settings.secret or hashlib.sha256(b"op-session:" + settings.password.encode()).hexdigest()).encode()
    state = {"rev": 0, "research_prune_at": 0.0, "sandbox_prune_at": 0.0, "epoch": 0}
    epoch_lock = Lock()
    login_attempts = WindowLimit(60)
    visitors = Visitors(settings)
    csv_slots = BoundedSemaphore(CSV_SLOTS)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = Database(settings.db)
        app.state.push_http = None  # tests put a fake push service here
        app.state.db.ensure_partitions({int(time.time())})
        with app.state.db.connection() as conn:  # O8: "log out everywhere" survives a restart
            state["epoch"] = int(get_meta(conn, SESSION_EPOCH_KEY) or 0)
        job = asyncio.create_task(jobs(app.state.db))
        try:
            yield
        finally:
            job.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await job
            app.state.db.close()

    def run_jobs(db):
        db.upgrade_behind()
        purge = time.monotonic() >= state["research_prune_at"]
        with db.connection() as conn:
            if not fences.held(conn):  # restored from a backup: nothing moves by itself until the owner sends a fence
                moves.advance(conn)
                strips.advance(conn)
                rotation.advance(conn)
                training.advance(conn)
            alerts.tick(conn, settings, time.time(), station_ids=stations.tokens if stations.routes else None,
                        routes=stations.routes)
            if settings.public:
                visitors.flush(conn)
            if purge:
                purge = research.attempt(conn, research.prune)
            if settings.demo_research and settings.public and settings.live_demo_research:
                research.attempt(conn, research.live_observe, build=settings.build_id, offline_s=settings.base_offline_s)
        if purge:
            state["research_prune_at"] = time.monotonic() + 3600
        alerts.send_pending(db, settings, push_client=app.state.push_http)
        if time.monotonic() >= state["sandbox_prune_at"]:
            sandbox.reap_expired(db)
            state["sandbox_prune_at"] = time.monotonic() + 60

    async def jobs(db):
        await asyncio.sleep(min(settings.tick_s, 5))
        while True:
            try:
                await asyncio.to_thread(run_jobs, db)
            except psycopg.OperationalError as e:  # the database went away mid-run: the next round catches up
                log.warning("alert job: %s", e)
            except Exception:
                log.exception("alert job failed")
            await asyncio.sleep(settings.tick_s)

    app = FastAPI(title="open-pasture engine", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.run_jobs = run_jobs

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(psycopg.OperationalError)
    async def db_down(_, e):  # the agent and the app retry; nothing was acknowledged
        log.warning("database: %s", e)
        return JSONResponse({"error": "database unavailable, try again"}, status_code=503)

    @app.exception_handler(fences.Invalid)
    async def invalid(_, e: fences.Invalid):
        return JSONResponse({"errors": e.errors}, status_code=422)

    @app.exception_handler(RanchMissing)
    async def missing_ranch(_, __):
        return JSONResponse({"detail": "no sandbox"}, status_code=404)

    # ---- auth ----
    # O8 (2026-12-04): a session names the ranch's session epoch; "Log out on every device" raises the epoch, so every
    # session signed before it stops working. Tokens from before this change (expires.mac) count as epoch 0.
    def sign(expires: int, epoch: int | None = None) -> str:
        epoch = state["epoch"] if epoch is None else epoch
        body = f"{expires}.{epoch}" if epoch else str(expires)
        return f"{body}.{hmac.new(secret, body.encode(), hashlib.sha256).hexdigest()}"

    def valid(token: str) -> bool:
        # Issued tokens contain decimal expiry/epoch fields and a 64-character ASCII HMAC.
        # Reject hostile headers before int() or compare_digest() can raise on their contents.
        if len(token) > 128 or not token.isascii():
            return False
        parts = token.split(".")
        if len(parts) not in (2, 3) or not all(p.isascii() and p.isdecimal() for p in parts[:-1]):
            return False
        expires, epoch = int(parts[0]), int(parts[1]) if len(parts) == 3 else 0
        return expires > time.time() and epoch == state["epoch"] and hmac.compare_digest(sign(expires, epoch), token)

    def bearer(headers) -> str:
        h = headers.get("authorization", "")
        return h[7:] if h.startswith("Bearer ") else ""

    def is_owner(request: Request) -> bool:
        token = bearer(request.headers) or request.cookies.get(COOKIE, "")
        return bool(token) and valid(token)

    def member(request: Request):
        if settings.public:
            return None
        if not hasattr(request.state, "member"):
            digest = members.token_hash(bearer(request.headers) or request.cookies.get(COOKIE, ""))
            request.state.member = members.lookup(db(request), digest) if digest else None
        return request.state.member

    def owner(request: Request):
        if member(request):
            raise HTTPException(403, "Only the ranch owner can do this")
        if not is_owner(request):
            raise HTTPException(401, "log in")

    def viewer(request: Request):
        """Private ranch members may read. Demos keep their existing visitor rules."""
        if member(request):
            return
        if settings.public and not is_owner(request):
            visitors.seen(request)
            return
        owner(request)

    def editor(request: Request):
        """Fences and names: the owner, or anyone on a public demo within the edit limit."""
        if settings.public and not is_owner(request):
            visitors.seen(request, edit=True)
            if not visitors.allow_edit(request):
                raise HTTPException(429, f"Edit limit: {settings.public_edits} changes per 10 minutes. Try again soon.")
            return
        owner(request)

    def agent(request: Request):
        name = stations.authenticate(bearer(request.headers))
        if not name:
            raise HTTPException(401, "wrong base agent token")
        return name

    def db(request: Request) -> Database:
        return request.app.state.db

    def sandbox_enabled():
        if not settings.sandbox:
            raise HTTPException(404, "sandbox unavailable")

    def ranch_db(request: Request) -> Database | SandboxDatabase:
        ranch = request.headers.get("X-Ranch", "live")
        if ranch == "live":
            return db(request)
        if ranch != "mine":
            raise HTTPException(404, "no such ranch")
        sandbox_enabled()
        mine = sandbox.resolve(db(request), request)
        if mine.schema in mine.db.behind:
            raise HTTPException(503, "your ranch is being updated: try again in a moment")
        return mine

    def ranch_viewer(request: Request, d=Depends(ranch_db)):
        if isinstance(d, Database):
            viewer(request)

    def ranch_editor(request: Request, d=Depends(ranch_db)):
        if isinstance(d, Database):
            if settings.public and settings.sandbox and not is_owner(request):
                raise HTTPException(403, "the live ranch is view only")
            editor(request)

    def ranch_hand(request: Request, d=Depends(ranch_db)):
        if isinstance(d, Database):
            account = member(request)
            if account and account["role"] == "hand":
                return
        ranch_editor(request, d)

    def ranch_owner(request: Request, d=Depends(ranch_db)):
        if isinstance(d, Database):
            owner(request)

    @app.post("/api/sandbox", status_code=201, dependencies=[Depends(sandbox_enabled)])
    def create_sandbox(body: sandbox.SandboxIn, request: Request, response: Response, d: Database = Depends(db)):
        return sandbox.create(d, request, response, body.preset,
                              opt_in=settings.demo_research and body.research_opt_in)

    @app.get("/api/sandbox", dependencies=[Depends(sandbox_enabled)])
    def get_sandbox(request: Request, response: Response, d: Database = Depends(db)):
        return sandbox.status(d, request, response)

    @app.post("/api/sandbox/clock", dependencies=[Depends(sandbox_enabled)])
    def sandbox_clock(body: sandbox.ClockIn, request: Request, d: Database = Depends(db)):
        return sandbox.change_clock(d, request, body, collect=settings.demo_research)

    @app.get("/api/sandbox/settings", dependencies=[Depends(sandbox_enabled)])
    def sandbox_settings(request: Request, d: Database = Depends(db)):
        return sandbox.settings(d, request, settings.sandbox_presets)

    @app.post("/api/sandbox/drill", dependencies=[Depends(sandbox_enabled)])
    def sandbox_drill(body: sandbox.DrillIn, request: Request, d: Database = Depends(db)):
        return sandbox.drill(d, request, body)

    @app.get("/api/sandbox/movement", dependencies=[Depends(sandbox_enabled)])
    def sandbox_movement(request: Request, d: Database = Depends(db)):
        return sandbox.movement(d, request)

    @app.post("/api/sandbox/reset", dependencies=[Depends(sandbox_enabled)])
    def reset_sandbox(body: sandbox.ResetIn, request: Request, d: Database = Depends(db)):
        return sandbox.reset(d, request, body, settings.sandbox_presets, collect=settings.demo_research)

    @app.post("/api/sandbox/resume", dependencies=[Depends(sandbox_enabled)])
    def resume_sandbox(request: Request, d: Database = Depends(db)):
        return sandbox.resume(d, request)

    @app.post("/api/sandbox/research", dependencies=[Depends(sandbox_enabled)])
    def sandbox_consent(body: sandbox.ResearchConsent, request: Request, d: Database = Depends(db)):
        if not settings.demo_research:
            raise HTTPException(404, "demo research unavailable")
        return sandbox.consent(d, request, body.research_opt_in)

    @app.delete("/api/sandbox", status_code=204, dependencies=[Depends(sandbox_enabled)])
    def delete_sandbox(request: Request, response: Response, d: Database = Depends(db)):
        sandbox.delete(d, request, response)

    @app.post("/api/login")
    def login(body: Login, request: Request, response: Response):
        if not login_attempts.take(Visitors.ip(request), 10):
            raise HTTPException(429, "too many tries: wait a minute", headers={"Retry-After": "60"})
        expires = int(time.time()) + settings.session_days * 86400
        token = None
        if body.username:
            if not settings.public:
                token = members.login(db(request), body.username, body.password, expires)
        elif hmac.compare_digest(body.password.encode(), settings.password.encode()):
            token = sign(expires)
        if not token:
            raise HTTPException(401, "wrong password")
        # SameSite=Strict keeps other sites from acting with this cookie; Secure whenever the page came over TLS.
        response.set_cookie(COOKIE, token, max_age=settings.session_days * 86400, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https")
        return {"token": token}

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        digest = members.token_hash(bearer(request.headers) or request.cookies.get(COOKIE, ""))
        if digest:
            with db(request).connection() as conn:
                conn.execute("DELETE FROM public.member_session WHERE digest=%s", (digest,))
        response.delete_cookie(COOKIE)
        return {"ok": True}

    @app.post("/api/logout/everywhere", dependencies=[Depends(owner)])
    def logout_everywhere(response: Response, d: Database = Depends(db)):
        """O8: every owner session on every device ends, this one too; the password logs in again."""
        with d.connection() as conn:
            conn.execute("DELETE FROM public.member_session")
            epoch = conn.execute(
                "INSERT INTO meta (key, value) VALUES (%s, '1'::jsonb) ON CONFLICT (key) DO UPDATE "
                "SET value=to_jsonb((meta.value::text)::bigint + 1) "
                "RETURNING (value::text)::bigint AS epoch", (SESSION_EPOCH_KEY,)).fetchone()["epoch"]
        # Publish only committed revocations. Concurrent completions must never lower the cached epoch.
        with epoch_lock:
            state["epoch"] = max(state["epoch"], epoch)
        response.delete_cookie(COOKIE)
        return {"ok": True}

    @app.get("/healthz")
    def healthz(d: Database = Depends(db)):
        with d.connection() as conn:
            conn.execute("SELECT 1")
        return {"ok": True}

    # ---- base agent ----
    @app.post("/api/agent/ingest")
    def agent_ingest(batch: AgentBatch, station: str = Depends(agent), d: Database = Depends(db)):
        if any(not stations.allows(station, i.msg) for i in batch.items + batch.early):
            raise HTTPException(403, "collar assigned to another base")
        acked = ingest(d, station, batch.store_id, batch.stats, [i.model_dump() for i in batch.items],
                       wall_clock=settings.ranch_clock == "wall", early=[i.model_dump() for i in batch.early])
        if batch.items:
            state["rev"] += 1
        return {"acked": acked}

    def downlink_state(d: Database, station: str) -> str | None:
        """What the base should be sending, or None to leave it with what it has (fences.held: after a restore)."""
        with d.connection() as conn:
            if fences.held(conn):
                return None
            return json.dumps({"type": "downlinks", **stations.downlinks(station, fences.desired_downlinks(conn))}, sort_keys=True)

    # The same state as the WebSocket, for a base that polls: a cellular modem's HTTP client can't hold a socket open,
    # and a solar base shouldn't. An unchanged state answers 304 to the ETag it already has.
    @app.get("/api/agent/downlinks")
    def agent_downlinks(request: Request, station: str = Depends(agent), d: Database = Depends(db)):
        text = downlink_state(d, station)
        if text is None:  # a polling base keeps its list on any error
            raise HTTPException(503, "restored from a backup: waiting for the owner to send the herd a fence")
        tag = '"' + hashlib.sha256(text.encode()).hexdigest()[:32] + '"'
        if request.headers.get("if-none-match") == tag:
            return Response(status_code=304, headers={"ETag": tag})
        return Response(text, media_type="application/json", headers={"ETag": tag})

    @app.websocket("/api/agent/ws")
    async def agent_ws(ws: WebSocket):
        station = stations.authenticate(bearer(ws.headers))
        if not station:
            await ws.close(code=4401)
            return
        await ws.accept()
        d = ws.app.state.db

        def current() -> str:
            return downlink_state(d, station)

        async def push():
            sent, rev, at = None, -1, 0.0
            while True:
                if state["rev"] != rev or time.monotonic() - at > 10:  # the clock alone can change the answer
                    rev, at = state["rev"], time.monotonic()
                    text = await asyncio.to_thread(current)
                    if text is not None and text != sent:
                        await ws.send_text(text)
                        sent = text
                await asyncio.sleep(1)

        sender = asyncio.create_task(push())
        receiver = asyncio.create_task(ws.receive_text())  # the agent says nothing: this ends when it leaves
        try:
            await asyncio.wait([sender, receiver], return_when=asyncio.FIRST_COMPLETED)
        finally:
            for t in (sender, receiver):
                t.cancel()
            for r in await asyncio.gather(sender, receiver, return_exceptions=True):
                if isinstance(r, Exception) and not isinstance(r, WebSocketDisconnect):
                    log.warning("downlink channel: %r", r)
            with contextlib.suppress(RuntimeError, WebSocketDisconnect):  # it may be gone already
                await ws.close()

    # ---- the ranch app ----
    app_api = [Depends(ranch_viewer)]
    edit_api = [Depends(ranch_editor)]
    hand_api = [Depends(ranch_hand)]
    owner_api = [Depends(owner)]

    def member_admin(request: Request):
        if settings.public or request.headers.get("X-Ranch", "live") != "live":
            raise HTTPException(404, "Private ranch only")
        owner(request)
        return db(request)

    @app.get("/api/members")
    def list_members(d=Depends(member_admin)):
        with d.connection() as conn:
            return conn.execute("SELECT id, username, role FROM public.ranch_member ORDER BY username").fetchall()

    @app.post("/api/members", status_code=201)
    def add_member(body: members.NewMember, d=Depends(member_admin)):
        return members.create(d, body, settings.password)

    @app.delete("/api/members/{mid}", status_code=204)
    def remove_member(mid: int, d=Depends(member_admin)):
        with d.connection() as conn:
            if not conn.execute("DELETE FROM public.ranch_member WHERE id=%s RETURNING id", (mid,)).fetchone():
                raise HTTPException(404, "No such login")
        return Response(status_code=204)

    @app.get("/api/me")
    def me(request: Request):
        identity = {"public": settings.public, "owner": is_owner(request), "edits_per_10min": settings.public_edits}
        if settings.sandbox:
            identity["sandbox"] = True
            if settings.demo_research:
                identity["demo_research"] = True
        if account := member(request):
            identity.update(account)
        return identity

    @app.get("/api/operations/sandbox", dependencies=[Depends(owner), Depends(sandbox_enabled)])
    def sandbox_operations(d: Database = Depends(db)):
        return sandbox.operations(d)

    @app.get("/api/research/observations", dependencies=owner_api)
    def observations(after: int = 0, limit: int = 1000, d: Database = Depends(db)):
        limit = min(max(limit, 1), 1000)
        with d.connection() as conn:
            rows = conn.execute("SELECT * FROM public.demo_observation WHERE id>%s ORDER BY id LIMIT %s",
                                (after, limit)).fetchall()
        return {"format": 1, "observations": rows, "next_after": rows[-1]["id"] if len(rows) == limit else None}

    @app.get("/api/research/usage", dependencies=owner_api)
    def demo_usage(d: Database = Depends(db)):
        with d.connection() as conn:
            rows = conn.execute("SELECT * FROM public.demo_usage WHERE day>=(now() AT TIME ZONE 'UTC')::date-%s ORDER BY day,preset,action",
                                (research.RETENTION_DAYS,)).fetchall()
        return {"format": 1, "usage": rows}

    @app.post("/api/feedback", dependencies=[Depends(editor)])
    def post_feedback(body: FeedbackIn, d: Database = Depends(db)):
        """The demo's feedback form. Counts as an edit, so it shares the visitor's rate limit."""
        fields = body.model_dump()
        if not any(v.strip() for v in fields.values()):
            raise HTTPException(422, "empty")
        with d.connection() as conn:
            conn.execute("INSERT INTO feedback (runs, tried, wants, pay, contact) VALUES "
                         "(%(runs)s, %(tried)s, %(wants)s, %(pay)s, %(contact)s)", fields)
        return {"ok": True}

    @app.get("/api/feedback", dependencies=owner_api)
    def get_feedback(d: Database = Depends(db)):
        with d.connection() as conn:
            rows = conn.execute("SELECT * FROM feedback ORDER BY at DESC LIMIT 500").fetchall()
        return [{**r, "at": r["at"].isoformat()} for r in rows]

    @app.get("/api/visitors", dependencies=owner_api)
    def get_visitors(d: Database = Depends(db)):
        with d.connection() as conn:
            visitors.flush(conn)
            return visitors.summary(conn)

    def fence_json(f: dict) -> dict:
        return {"version": f["version"], "name": f["name"], "zone_width_m": f["zone_width_m"], "rings": f["rings"],
                "active_from": f["active_from"], "created": f["created_ranch"], "warnings": f["warnings"],
                "herd": f["herd"], "paddock_id": f.get("paddock_id"),
                "size": fences.measure(f["rings"][0], f["rings"][1:])}

    def today(c: dict, now: int) -> dict:
        if not c["last_status"] or c["last_status"] // 86400 != now // 86400:
            c = {**c, "audio_today": 0, "pulse_today": 0}  # the counts belong to an earlier day
        return c

    COLLAR = ("id, name, retired, lat, lon, state, zone, batt, temp, solar_mv, speed, flags, last_rx, last_fix, "
              "last_status, fence_running, audio_today, pulse_today, rssi, snr, "
              "(SELECT a.version FROM collar_fence a WHERE a.collar_id=collar.id) AS own_fence, group_id, tag, fence_off_at, fence_on_at, "
              "fence_seen_at, firmware, spare, retired_reason, retired_on::text AS retired_on, "
              "(SELECT max(f.checked_at) FROM fit_check f WHERE f.collar_id=collar.id) AS fit_checked")

    @app.get("/api/state", dependencies=app_api)
    def get_state(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            now = ranch_now(conn)
            collars = [today(c, now) for c in conn.execute(f"SELECT {COLLAR} FROM collar ORDER BY id").fetchall()]
            # The last 24 h, as on each cow's own page. A collar's "today" runs from midnight UTC, 5 pm in New Mexico.
            day = when(now - 86400)
            warned = {r["collar_id"]: r["n"] for r in conn.execute(
                "SELECT collar_id, sum(warnings)::int AS n FROM report WHERE time>%s GROUP BY 1", (day,))}
            pulsed = {r["collar_id"]: r["n"] for r in conn.execute(
                "SELECT collar_id, count(*)::int AS n FROM event WHERE name='PULSE' AND time>%s GROUP BY 1", (day,))}
            learned = learning.per_collar(conn, now, when)
            for c in collars:
                c["warnings_24h"], c["pulses_24h"] = warned.get(c["id"], 0), pulsed.get(c["id"], 0)
                c["learning"] = learned.get(c["id"], {"status": "too_few", "warnings_30d": 0, "warnings_7d": 0,
                                                      "pulses_7d": 0, "answered_7d": 0, "last_pulse": None,
                                                      "last_warning_at": None})
            rows = conn.execute("SELECT id, extract(epoch FROM now() - last_seen)::int AS ago, stats FROM base_station").fetchall()
            names = ["base1"] if isinstance(d, SandboxDatabase) else stations.tokens
            bases, base = health(names, rows, settings.base_offline_s)
            running = fences.herd_fence(conn, now)
            newest = fences.herd_fence(conn)
            n_alerts = conn.execute("SELECT count(*) AS n FROM alert WHERE cleared_at IS NULL AND acked_at IS NULL"
                                    ).fetchone()["n"]
            cfg = fences.current_config(conn)
            fence = None
            if newest:
                fence = {"current": fence_json(running) if running else None,
                         "next": fence_json(newest) if not running or newest["version"] != running["version"] else None,
                         "delivery": {"version": newest["version"], **fences.delivery_counts(conn, newest["version"])},
                         "own": [{**fence_json(f), "collars": f["collars"],
                                  "delivery": fences.delivery_counts(conn, f["version"])} for f in conn.execute(
                             "SELECT f.*, array_agg(a.collar_id ORDER BY a.collar_id) AS collars FROM collar_fence a "
                             "JOIN fence f USING (version) JOIN collar c ON c.id=a.collar_id AND NOT c.retired "
                             "GROUP BY f.version ORDER BY f.seq").fetchall()]}
            marked = marks.listed(conn)
            barriers = marks.barriers(conn)
            herd_groups = groups.listed(conn)
            saved = paddocks.listed(conn, now)
            lanes = moves.listed_lanes(conn)
            move = moves.status(conn)
            strip = strips.status(conn)
            rot = rotation.status(conn)
            trained = training.status(conn)
            land = marks.land(conn)
            fit_days = chute.fit_days(conn)
            # For the setup checklist: does anything reach a phone? A private simulated ranch has no phones.
            restored = fences.held(conn)
            to_phone = None if isinstance(d, SandboxDatabase) else alerts.phones(conn, settings)
        return {"restored": restored and restored["at"], "phone_alerts": to_phone, "ranch_time": now, "collars": collars, "fence": fence, "marks": marked, "barriers": barriers, "paddocks": saved, "lanes": lanes, "move": move, "strip": strip, "rotation": rot,
                "training": trained, "groups": herd_groups, "fit_check_days": fit_days,
                "land": land, "alerts_open": n_alerts,
                "report_interval_min": cfg["settings"]["report_interval_min"] if cfg else Config(1).report_interval_min,
                "base": base, "bases": bases}

    # ---- marks: water, gates and the like. On the live ranch only the owner changes them. ----
    @app.get("/api/marks", dependencies=app_api)
    def get_marks(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return marks.listed(conn)

    @app.post("/api/marks", status_code=201, dependencies=[Depends(ranch_owner)])
    def add_mark(body: marks.MarkIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return marks.add(conn, body)

    @app.post("/api/marks/seed", dependencies=[Depends(ranch_owner)])
    def seed_marks(body: marks.SeedIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        """The simulator marks its troughs here, once per ranch."""
        with d.connection() as conn:
            return {"added": marks.seed(conn, body.water, body.land)}

    @app.delete("/api/marks/{mark_id}", status_code=204, dependencies=[Depends(ranch_owner)])
    def delete_mark(mark_id: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            marks.remove(conn, mark_id)

    @app.post("/api/barriers", status_code=201, dependencies=[Depends(ranch_owner)])
    def add_barrier(body: marks.BarrierIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return marks.change_barrier(conn, add=body)

    @app.delete("/api/barriers/{barrier_id}", dependencies=[Depends(ranch_owner)])
    def delete_barrier(barrier_id: str, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return marks.change_barrier(conn, remove=barrier_id)

    # ---- saved paddocks (engine/paddocks.py, #90). Saving one sends nothing; "send" puts the herd in it at once. ----
    @app.get("/api/paddocks", dependencies=app_api)
    def get_paddocks(archived: bool = False, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return paddocks.listed(conn, archived=archived)

    @app.post("/api/paddocks/validate", dependencies=app_api)
    def validate_paddock(body: paddocks.PaddockIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        size = fences.measure(body.inclusion, body.exclusions)
        with d.connection() as conn:
            try:
                _, warnings = paddocks.check(conn, body)
            except fences.Invalid as e:
                return {"ok": False, "errors": e.errors, "warnings": [], "size": size}
        return {"ok": True, "errors": [], "warnings": warnings, "size": size}

    @app.post("/api/lanes/validate", dependencies=app_api)
    def validate_lane(body: moves.LaneIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            try:
                _, warnings = moves.check_lane(conn, body)
            except fences.Invalid as e:
                return {"ok": False, "errors": e.errors, "warnings": []}
        return {"ok": True, "errors": [], "warnings": warnings}

    @app.post("/api/lanes", status_code=201, dependencies=edit_api)
    def add_lane(body: moves.LaneIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return moves.save_lane(conn, body)

    @app.delete("/api/lanes/{a}/{b}", dependencies=edit_api)
    def delete_lane(a: int, b: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            moves.delete_lane(conn, a, b)
        return {}

    # ---- phone alerts by web push (#141): the live ranch's owner only ----
    def live_owner(request: Request) -> Database:
        if request.headers.get("X-Ranch", "live") != "live":
            raise HTTPException(409, "phone alerts work on your own ranch, not a sandbox")
        owner(request)
        return db(request)

    @app.get("/api/push")
    def push_view(request: Request):
        d = live_owner(request)
        with d.connection() as conn:
            _, public = webpush.vapid(conn)
            return {"public_key": public, "phones": webpush.listed(conn), "ntfy": bool(settings.ntfy_url)}

    @app.post("/api/push/subscriptions", status_code=201)
    def push_subscribe(body: webpush.SubscriptionIn, request: Request):
        d = live_owner(request)
        with d.connection() as conn:
            return webpush.subscribe(conn, body)

    @app.delete("/api/push/subscriptions/{sid}", status_code=204)
    def push_unsubscribe(sid: int, request: Request):
        d = live_owner(request)
        with d.connection() as conn:
            webpush.unsubscribe(conn, sid)
        return Response(status_code=204)

    @app.post("/api/push/subscriptions/{sid}/test")
    def push_test(sid: int, request: Request):
        d = live_owner(request)
        with d.connection() as conn:
            if not conn.execute("SELECT 1 FROM push_subscription WHERE id=%s", (sid,)).fetchone():
                raise HTTPException(404, "no such phone")
        out = webpush.deliver(d, settings, {"title": "Fencecraft test", "body": "Alerts from your ranch will show like this.",
                                            "tag": "test", "url": "./#alerts"}, only=sid, http=app.state.push_http)
        if out["gone"]:
            return {"ok": False, "detail": "the push service says this phone unsubscribed: turn alerts on again"}
        return {"ok": out["sent"] == 1, "detail": "sent" if out["sent"] else (out["errors"] or ["not sent"])[0]}

    # ---- chute day records (#141) ----
    @app.get("/api/chute", dependencies=app_api)
    def chute_status(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return chute.fit_status(conn)

    @app.post("/api/chute/settings", dependencies=edit_api)
    def chute_settings(body: chute.FitDaysIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = {"fit_check_days": chute.set_fit_days(conn, body.fit_check_days)}
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/fit-checks", status_code=201, dependencies=hand_api)
    def fit_checks(body: chute.FitIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = chute.record_fit(conn, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.get("/api/collars/{cid}/fit-checks", dependencies=app_api)
    def collar_fit_checks(cid: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            collar_or_404(conn, cid)
            return chute.fit_history(conn, cid)

    @app.get("/api/paddocks/{paddock_id}/heights", dependencies=app_api)
    def paddock_heights(paddock_id: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return chute.heights(conn, paddock_id)

    @app.post("/api/paddocks/{paddock_id}/heights", status_code=201, dependencies=hand_api)
    def add_paddock_height(paddock_id: int, body: chute.HeightIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = chute.add_height(conn, paddock_id, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.delete("/api/paddocks/{paddock_id}/heights/{height_id}", status_code=204, dependencies=edit_api)
    def remove_paddock_height(paddock_id: int, height_id: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            chute.remove_height(conn, paddock_id, height_id)
        if isinstance(d, Database):
            state["rev"] += 1
        return Response(status_code=204)

    @app.post("/api/herd/import/preview", dependencies=edit_api)
    async def import_herd_preview(request: Request, d: Database | SandboxDatabase = Depends(ranch_db)):
        """A herd list (CSV) as the raw request body: each row as the change it would make. Stores nothing."""
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > herd.MAX_FILE:
                raise HTTPException(413, f"files up to {herd.MAX_FILE // (1024 * 1024)} MB")

        def read():
            with d.connection() as conn:
                return herd.preview(conn, bytes(data))
        return await run_in_threadpool(read)

    @app.post("/api/herd/import", dependencies=edit_api)
    def import_herd(body: herd.ImportIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            moves.lock(conn)  # the same boundary as a record edit
            out = herd.commit(conn, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/paddocks/import/preview", dependencies=edit_api)
    async def import_paddocks_preview(request: Request, d: Database | SandboxDatabase = Depends(ranch_db)):
        """A KML, KMZ or GeoJSON file as the raw request body: each polygon fitted and checked, nothing stored."""
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > importer.MAX_FILE:
                raise HTTPException(413, f"files up to {importer.MAX_FILE // (1024 * 1024)} MB")
        def read():
            with d.connection() as conn:
                return importer.preview(conn, bytes(data))
        return await run_in_threadpool(read)

    @app.post("/api/paddocks/import", status_code=201, dependencies=edit_api)
    def import_paddocks(body: importer.ImportIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = importer.commit(conn, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/paddocks", status_code=201, dependencies=edit_api)
    def add_paddock(body: paddocks.PaddockIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = paddocks.add(conn, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/paddocks/{paddock_id}", dependencies=edit_api)
    def change_paddock(paddock_id: int, body: paddocks.PaddockIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = paddocks.change(conn, paddock_id, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/paddock-rest", dependencies=edit_api)  # not /paddocks/rest: {paddock_id} would catch it
    def paddock_rest(body: paddocks.RestIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            paddocks.set_rest_days(conn, body.rest_ready_d)
        if isinstance(d, Database):
            state["rev"] += 1
        return {"rest_ready_d": body.rest_ready_d}

    @app.get("/api/paddocks/{paddock_id}", dependencies=app_api)
    def paddock_page(paddock_id: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return paddocks.detail(conn, paddock_id)

    @app.post("/api/paddocks/{paddock_id}/plan", dependencies=edit_api)
    def plan_pasture(paddock_id: int, body: planner.PlanIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            result = planner.plan(conn, paddock_id, body)
        if body.approve and isinstance(d, Database):
            state["rev"] += 1
        return result

    @app.post("/api/paddocks/{paddock_id}/split", dependencies=edit_api)
    def split_paddock(paddock_id: int, body: paddocks.SplitIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = paddocks.split(conn, paddock_id, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/paddocks/{paddock_id}/notes", dependencies=hand_api)
    def paddock_notes(paddock_id: int, body: paddocks.NotesIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = paddocks.set_notes(conn, paddock_id, body.notes)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.delete("/api/paddocks/{paddock_id}", status_code=204, dependencies=edit_api)
    def delete_paddock(paddock_id: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            paddocks.remove(conn, paddock_id)
        if isinstance(d, Database):
            state["rev"] += 1

    # ---- groups with their own fence (engine/groups.py, A4) ----
    @app.get("/api/groups", dependencies=app_api)
    def list_groups(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return groups.listed(conn)

    @app.post("/api/groups", status_code=201, dependencies=edit_api)
    def add_group(body: groups.GroupIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = groups.add(conn, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/groups/{group_id}", dependencies=edit_api)
    def change_group(group_id: int, body: groups.GroupIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = groups.change(conn, group_id, body)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.delete("/api/groups/{group_id}", status_code=204, dependencies=edit_api)
    def delete_group(group_id: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            groups.remove(conn, group_id)
        if isinstance(d, Database):
            state["rev"] += 1

    @app.post("/api/paddocks/{paddock_id}/send", dependencies=edit_api)
    def send_paddock(paddock_id: int, body: paddocks.SendIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            moves.lock(conn)  # every move, strip and rotation change waits for the job's step (audit 2026-12-02 #5)
            if isinstance(d, SandboxDatabase):
                sandbox.require_clock(conn, allow_empty=True)
            out = (groups.send_paddock(conn, body.group_id, paddock_id, body) if body.group_id is not None
                   else paddocks.send(conn, paddock_id, body))
            if isinstance(d, SandboxDatabase) and "version" in out:
                set_meta(conn, VISITOR_FENCED, True)  # the simulated rotation stops: it would replace this fence
            moves.advance(conn)  # a fence sent during a move ends it
        if "needs_confirmation" in out:
            return JSONResponse({"warnings": out["needs_confirmation"]}, status_code=409)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    # ---- Move herd (engine/moves.py). On the live ranch it counts as a fence change; anyone watching may look. ----
    @app.get("/api/move", dependencies=app_api)
    def get_move(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return moves.status(conn)

    @app.post("/api/move/preview", dependencies=app_api)
    def preview_move(body: moves.MoveIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        size = fences.measure(body.inclusion, body.exclusions)  # shown while drawing, sendable or not
        with d.connection() as conn:
            try:
                p = moves.prepare(conn, body)
            except fences.Invalid as e:
                return {"ok": False, "errors": e.errors, "warnings": [], "size": size}
        return {"ok": True, "errors": [], "warnings": p["warnings"], "size": size, "open": p["open"],
                "open_size": fences.measure(p["open"][0], p["open"][1:]), "preview": p["preview"], "begin": p["begin"]}

    def change_move(d: Database | SandboxDatabase, change, used: str | None = None):
        with d.connection() as conn:
            moves.lock(conn)  # every move, strip and rotation change waits for the job's step (audit 2026-12-02 #5)
            if isinstance(d, SandboxDatabase):
                sandbox.require_clock(conn, allow_empty=True)
                set_meta(conn, VISITOR_FENCED, True)  # the simulated rotation stops: it would undo the visitor's move
            out = change(conn)
            if used and settings.demo_research and isinstance(d, SandboxDatabase) and "needs_confirmation" not in out:
                research.attempt(conn, research.sandbox_usage, used)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/move", status_code=201, dependencies=hand_api)
    def new_move(body: moves.MoveIn, request: Request, d: Database | SandboxDatabase = Depends(ranch_db)):
        if isinstance(d, Database) and member(request) and (
                not body.paddock_id or body.inclusion or body.exclusions or body.zone_width_m is not None or body.lane):
            raise HTTPException(403, "A hand can move the herd between saved paddocks without drawing a lane")
        # Trials stay in the sandbox (owner, 2026-12-04, PLAN A3): v7 has not passed its gate and the move-time
        # report rate waits on battery and mesh evidence (#108).
        if not isinstance(d, SandboxDatabase) and (body.guide_version != 6 or body.report_min or body.lag_report_min):
            raise HTTPException(403, "guided move v7 and move-time report rates are trials: use them in your own sandbox")
        out = change_move(d, lambda conn: moves.start(conn, body), "herd_move_started")
        if "needs_confirmation" in out:
            return JSONResponse({"warnings": out["needs_confirmation"]}, status_code=409)
        return out

    # Training week (PLAN B1): sound-only settling, then full cues, with who has met the sound and the pulse.
    @app.get("/api/training", dependencies=app_api)
    def get_training(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return training.status(conn)

    @app.post("/api/training/start", status_code=201, dependencies=edit_api)
    def start_training(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            if isinstance(d, SandboxDatabase):
                sandbox.require_clock(conn)
            out = training.start(conn)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/training/stop", dependencies=edit_api)
    def stop_training(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            out = training.stop(conn)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.get("/api/rotation", dependencies=app_api)
    def get_rotation(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return rotation.status(conn)

    @app.post("/api/rotation", status_code=201, dependencies=edit_api)
    def new_rotation(body: rotation.RotationIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        out = change_move(d, lambda conn: rotation.start(conn, body), "rotation_started")
        if "needs_confirmation" in out:  # F12: said at save time; resend with accept_warnings
            return JSONResponse({"warnings": out["needs_confirmation"], "needs_lane": out.get("needs_lane", [])},
                                status_code=409)
        return out

    @app.post("/api/rotation/stop", dependencies=edit_api)
    def stop_rotation(d: Database | SandboxDatabase = Depends(ranch_db)):
        return change_move(d, rotation.stop) or {}

    @app.get("/api/strip", dependencies=app_api)
    def get_strip(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return strips.status(conn)

    @app.post("/api/strip", status_code=201, dependencies=edit_api)
    def new_strip(body: strips.StripIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        out = change_move(d, lambda conn: strips.start(conn, body), "strip_started")
        if "needs_confirmation" in out:
            return JSONResponse({"warnings": out["needs_confirmation"]}, status_code=409)
        return out

    @app.post("/api/strip/stop", dependencies=edit_api)
    def stop_strip(d: Database | SandboxDatabase = Depends(ranch_db)):
        return change_move(d, strips.stop) or {}

    @app.post("/api/move/close", dependencies=hand_api)
    def close_move(d: Database | SandboxDatabase = Depends(ranch_db)):
        return change_move(d, moves.close_now)

    @app.post("/api/move/cancel", dependencies=hand_api)
    def cancel_move(d: Database | SandboxDatabase = Depends(ranch_db)):
        return change_move(d, moves.cancel)

    def collar_or_404(conn, cid: int) -> dict:
        c = conn.execute(f"SELECT {COLLAR} FROM collar WHERE id=%s", (cid,)).fetchone()
        if not c:
            raise HTTPException(404, "no such collar")
        return c

    # A PULSE's value: level in the low 4 bits, what the collar's HIT sense saw in the high 4 (firmware stim.hpp
    # Delivery: none = no sense on that board, seen, not_seen). Collars before 2026-12-11 send the level alone (none).
    DELIVERY = ("CASE WHEN e.name='PULSE' THEN (ARRAY['none','seen','not_seen'])[(e.value::int >> 4) + 1] END")
    EVENT = ("e.id, extract(epoch FROM e.time)::bigint AS t, e.collar_id, c.name AS collar, e.name, "
             "CASE WHEN e.name='PULSE' THEN e.value::int & 15 ELSE e.value END AS value, " + DELIVERY + " AS delivery, "
             "ST_Y(e.geom) AS lat, ST_X(e.geom) AS lon FROM event e JOIN collar c ON c.id=e.collar_id")

    # A pulse with the fence that collar was running then: from its newest report or switch before the pulse. Where it
    # said nothing, the herd fence already sent and switched on.
    PULSES = (
        "SELECT extract(epoch FROM e.time)::bigint AS t, e.collar_id, ST_Y(e.geom) AS lat, ST_X(e.geom) AS lon, "
        "coalesce((SELECT s.v FROM ("
        "  (SELECT r.time AS at, r.fence_version AS v FROM report r WHERE r.collar_id=e.collar_id AND r.time<=e.time "
        "   AND r.fence_version>0 ORDER BY r.time DESC LIMIT 1) "
        "  UNION ALL "
        "  (SELECT a.time, (SELECT f.version FROM fence f WHERE f.version %% 256 = a.value "
        "     AND f.created_ranch<=extract(epoch FROM a.time) ORDER BY f.seq DESC LIMIT 1) "
        "   FROM event a WHERE a.collar_id=e.collar_id AND a.name='FENCE_ACTIVE' AND a.time<=e.time "
        "   ORDER BY a.time DESC LIMIT 1)) s WHERE s.v IS NOT NULL ORDER BY s.at DESC LIMIT 1), "
        " (SELECT f.version FROM fence f WHERE f.herd AND greatest(f.active_from, coalesce(f.herd_from, 0))<=extract(epoch FROM e.time) "
        "  AND f.created_ranch<=extract(epoch FROM e.time) ORDER BY f.seq DESC LIMIT 1)) AS fence "
        "FROM event e WHERE e.name='PULSE' AND e.time>%s AND (%s::bigint IS NULL OR e.collar_id=%s::bigint) "
        "ORDER BY e.time DESC LIMIT %s")

    def pulses(conn, since: int, cid: int | None = None) -> list[dict]:
        """Oldest first; the newest MAX_PULSES if there are more."""
        return conn.execute(PULSES, (when(since), cid, cid, MAX_PULSES)).fetchall()[::-1]

    @app.get("/api/collars/{cid}", dependencies=app_api)
    def get_collar(cid: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            now = ranch_now(conn)
            c = today(collar_or_404(conn, cid), now)
            events = conn.execute(f"SELECT {EVENT} WHERE e.collar_id=%s ORDER BY e.time DESC LIMIT 20",
                                  (cid,)).fetchall()
            day = conn.execute("SELECT coalesce(sum(warnings),0)::int AS warnings FROM report "
                               "WHERE collar_id=%s AND time>%s", (cid, when(now - 86400))).fetchone()
            day["pulses"] = conn.execute("SELECT count(*) AS n FROM event WHERE collar_id=%s AND name='PULSE' "
                                         "AND time>%s", (cid, when(now - 86400))).fetchone()["n"]
            rec = conn.execute("SELECT tag, class AS animal_class, born::text AS born, notes, replaces, replaced_by "
                               "FROM collar WHERE id=%s", (cid,)).fetchone()
            earlier = swap.chain(conn, cid)
        return {**c, **rec, "earlier_collars": earlier, "events": events, "last24h": day, "ranch_time": now}

    @app.get("/api/spares", dependencies=app_api)
    def list_spares(d: Database | SandboxDatabase = Depends(ranch_db)):
        """Collars heard here that carry no animal yet: what a dead collar can be swapped for."""
        with d.connection() as conn:
            return swap.spares(conn)

    @app.post("/api/collars/{cid}/replace", dependencies=edit_api)
    def replace_collar(cid: int, body: SpareIn, request: Request, d: Database | SandboxDatabase = Depends(ranch_db)):
        if isinstance(d, Database) and not is_owner(request):
            raise HTTPException(403, "Only the owner can swap a collar")
        with d.connection() as conn:
            out = swap.replace(conn, cid, body.spare_id)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.post("/api/collars/{cid}", dependencies=hand_api)
    def set_collar(cid: int, body: CollarIn, request: Request, d: Database | SandboxDatabase = Depends(ranch_db)):
        if isinstance(d, Database) and member(request) and (body.spare is not None or body.off_fence is not None):
            raise HTTPException(403, "Only the ranch owner can change fence participation")
        if body.retired is not None and isinstance(d, Database) and not is_owner(request):
            raise HTTPException(403, "Only the owner can retire a collar")
        with d.connection() as conn:
            moves.lock(conn)  # record, spare and Off fence changes share a boundary with group edits/swaps
            collar_or_404(conn, cid)
            if body.retired is False:
                replacement = conn.execute("SELECT replaced_by FROM collar WHERE id=%s", (cid,)).fetchone()["replaced_by"]
                if replacement is not None:
                    raise HTTPException(409, f"This animal moved to collar #{replacement}; open that collar's record instead")
            herd.apply_record(conn, cid, {"name": body.name, "tag": body.tag, "class": body.animal_class,
                                          "born": body.born, "notes": body.notes})
            if body.spare is not None:
                swap.mark_spare(conn, cid, body.spare)
            if body.off_fence is not None:
                if body.off_fence is False:
                    conn.execute("UPDATE collar SET spare=false WHERE id=%s", (cid,))
                fences.set_off_fence(conn, cid, body.off_fence)
            if body.retired is not None:
                herd.retire(conn, cid, body.retired, body.retired_reason, body.retired_on, ranch_now(conn))
        if isinstance(d, Database):
            state["rev"] += 1
        return {"ok": True}

    @app.get("/api/collars/{cid}/track", dependencies=app_api)
    def track(cid: int, hours: float = 24, end: int | None = None,
              d: Database | SandboxDatabase = Depends(ranch_db)):
        """Positions and pulses for `hours` ending at `end` (ranch seconds; default now)."""
        hours = min(max(hours, 0.1), 24 * 31)
        with d.connection() as conn:
            now = ranch_now(conn)
            until = min(end, now) if end is not None else now
            since = until - int(hours * 3600)
            rows = conn.execute(
                "SELECT extract(epoch FROM time)::bigint AS t, ST_Y(geom) AS lat, ST_X(geom) AS lon, state, warnings "
                "FROM report WHERE collar_id=%s AND time>%s AND time<=%s ORDER BY time",
                (cid, when(since), when(until))).fetchall()
            shocks = [p for p in pulses(conn, since, cid) if p["t"] <= until]
            gap = gap_s(conn)
        # Each point: [t, lat, lon, state, warnings, starts a new piece]. A piece breaks after a report with no fix or a
        # long silence, so the map never draws a straight walk across a gap (Codex #74).
        points, prev = [], None
        for r in rows:
            if r["lat"] is not None:
                new = prev is None or prev["lat"] is None or r["t"] - prev["t"] > gap
                points.append([r["t"], r["lat"], r["lon"], r["state"], r["warnings"], int(new and bool(points))])
            prev = r
        return {"points": points, "pulses": shocks, "gap_s": gap}

    @app.get("/api/collars/{cid}/days", dependencies=app_api)
    def collar_days(cid: int, days: int = 14, d: Database | SandboxDatabase = Depends(ranch_db)):
        """Per ranch day (same day boundary as the collar's own counts), oldest first: warnings, pulses, metres walked.
        Distance sums straight lines between consecutive fixes, so GPS jitter adds a little (about 1-2 m per report);
        across a report with no fix or a long silence nothing is counted (Codex #74), so it reads low after gaps."""
        days = min(max(days, 1), 31)
        with d.connection() as conn:
            now = ranch_now(conn)
            collar_or_404(conn, cid)
            first = (now // 86400 - days + 1) * 86400
            out = {first + i * 86400: {"t": first + i * 86400, "warnings": 0, "pulses": 0, "m": None, "fixes": 0}
                   for i in range(days)}
            for r in conn.execute(
                    "SELECT (extract(epoch FROM time)::bigint / 86400) * 86400 AS day, sum(warnings)::int AS w, "
                    "sum(step)::float AS m, count(step)::int AS steps, count(geom)::int AS fixes FROM ("
                    "  SELECT time, warnings, geom, CASE WHEN time - lag(time) OVER w <= make_interval(secs => %s) "
                    "    THEN ST_Distance(geom::geography, (lag(geom) OVER w)::geography) END AS step "
                    "  FROM report WHERE collar_id=%s AND time>=%s WINDOW w AS (ORDER BY time)) x GROUP BY 1",
                    (gap_s(conn), cid, when(first - 3600))):
                if r["day"] in out:
                    # O61 (Codex #77): no covered step that day is "not enough data", not 0 m walked
                    out[r["day"]].update(warnings=r["w"] or 0, m=round(r["m"], 1) if r["steps"] else None,
                                         fixes=r["fixes"])
            for r in conn.execute(
                    "SELECT (extract(epoch FROM time)::bigint / 86400) * 86400 AS day, count(*)::int AS n FROM event "
                    "WHERE collar_id=%s AND name='PULSE' AND time>=%s GROUP BY 1", (cid, when(first))):
                if r["day"] in out:
                    out[r["day"]]["pulses"] = r["n"]
        return {"ranch_time": now, "days": list(out.values())}

    @app.get("/api/history", dependencies=app_api)
    def history(hours: float = 24, d: Database | SandboxDatabase = Depends(ranch_db)):
        """Everything playback needs for a stretch ending now: positions, pulses and the fences in force. Long
        stretches are thinned to about HISTORY_POINTS positions per animal."""
        hours = min(max(hours, 0.1), 24 * 31)
        with d.connection() as conn:
            now = ranch_now(conn)
            since = now - int(hours * 3600)
            first = conn.execute("SELECT extract(epoch FROM min(time))::bigint AS t FROM report WHERE time>%s "
                                 "AND geom IS NOT NULL", (when(since),)).fetchone()["t"]
            # Where each animal was just before the stretch, so all of them are on the map from its first moment
            # (without it, playback opened on the one cow that happened to report first).
            seeds = conn.execute(
                "SELECT DISTINCT ON (collar_id) collar_id, extract(epoch FROM time)::bigint AS t, ST_Y(geom) AS lat, "
                "ST_X(geom) AS lon, state FROM report WHERE time<=%s AND time>%s AND geom IS NOT NULL "
                "ORDER BY collar_id, time DESC", (when(since), when(since - HISTORY_SEED_S))).fetchall()
            start = now if first is None else min(since if seeds else first, now)
            step = max(1, math.ceil((now - start) / HISTORY_POINTS))
            rows = seeds + conn.execute(
                "SELECT DISTINCT ON (collar_id, bucket) collar_id, t, lat, lon, state FROM ("
                " SELECT collar_id, extract(epoch FROM time)::bigint AS t, ST_Y(geom) AS lat, ST_X(geom) AS lon, "
                " state, floor(extract(epoch FROM time) / %s)::bigint AS bucket FROM report "
                " WHERE time>%s AND geom IS NOT NULL) r ORDER BY collar_id, bucket, t DESC",
                (step, when(since))).fetchall()
            names = {c["id"]: c["name"] for c in conn.execute("SELECT id, name FROM collar").fetchall()}
            shocks = pulses(conn, since)
            # The fence in force when the stretch starts, and every one sent since.
            before = conn.execute("SELECT *, greatest(active_from, coalesce(herd_from, 0)) AS active_from FROM fence WHERE herd AND greatest(active_from, coalesce(herd_from, 0))<=%s AND created_ranch<=%s "
                                  "ORDER BY seq DESC LIMIT 1", (start, start)).fetchone()
            after = conn.execute("SELECT *, greatest(active_from, coalesce(herd_from, 0)) AS active_from FROM fence WHERE herd AND greatest(active_from, coalesce(herd_from, 0))<=%s "
                                 "AND (greatest(active_from, coalesce(herd_from, 0))>%s OR created_ranch>%s) "
                                 "ORDER BY seq DESC LIMIT %s", (now, start, start, HISTORY_FENCES + 1)).fetchall()[::-1]
            fences_from = None  # set when changes were left out: the fences are known only from this time on
            if len(after) > HISTORY_FENCES:
                after, before = after[1:], None
                fences_from = max(after[0]["active_from"], after[0]["created_ranch"])
            fence_list = [fence_json(f) for f in ([before] if before else []) + after]
            moved = moves.history(conn, start)
        tracks = defaultdict(list)
        for r in rows:
            tracks[r["collar_id"]].append([r["t"], r["lat"], r["lon"], r["state"]])
        return {"from": start, "to": now, "step_s": step,
                "collars": [{"id": i, "name": names.get(i, f"#{i}"), "points": p} for i, p in sorted(tracks.items())],
                "pulses": shocks, "fences": fence_list, "fences_from": fences_from, "moves": moved}

    @app.get("/api/events", dependencies=app_api)
    def events(limit: int = 100, collar: int | None = None, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return conn.execute(
                f"SELECT {EVENT} WHERE (%s::bigint IS NULL OR e.collar_id=%s::bigint) ORDER BY e.time DESC LIMIT %s",
                (collar, collar, min(max(limit, 1), 1000))).fetchall()

    @app.get("/api/alerts", dependencies=app_api)
    def get_alerts(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            return conn.execute(
                "SELECT id, collar_id, type, message, raised_ranch AS t, cleared_at IS NOT NULL AS cleared, "
                "acked_at IS NOT NULL AS acked, sent_at IS NOT NULL AS sent, "
                # Where it stands for the phone (Codex #76): off (no ntfy, no web push phone), muted, sent, unsent, failed, retrying, waiting.
                "CASE WHEN NOT %s THEN 'off' WHEN muted THEN 'muted' WHEN sent_at IS NOT NULL THEN 'sent' "
                " WHEN cleared_at IS NOT NULL THEN 'unsent' "  # cleared before it went (Codex #77): never will
                " WHEN send_tries >= 20 THEN 'failed' WHEN send_tries > 0 THEN 'retrying' ELSE 'waiting' END AS phone "
                "FROM alert ORDER BY (cleared_at IS NULL AND acked_at IS NULL) DESC, raised_at DESC LIMIT 200",
                (alerts.phones(conn, settings),)).fetchall()

    @app.get("/api/alerts/settings", dependencies=app_api)
    def alert_settings(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            off = alerts.push_off(conn)
        return [{"type": k, "title": title, "pushed": k not in off, "locked": k in alerts.ALWAYS_PUSHED}
                for k, (title, _) in alerts.KINDS.items()]

    @app.post("/api/alerts/settings", dependencies=edit_api)
    def set_alert_settings(body: dict, d: Database | SandboxDatabase = Depends(ranch_db)):
        off = body.get("off")
        if not isinstance(off, list) or not all(isinstance(t, str) for t in off) or len(off) > 50:
            raise HTTPException(422, "send {\"off\": [alert types]}")
        with d.connection() as conn:
            try:
                alerts.set_push_off(conn, off)
            except ValueError as e:
                raise HTTPException(422, str(e)) from e
        return alert_settings(d)

    @app.post("/api/alerts/{aid}/ack", dependencies=hand_api)
    def ack(aid: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            if not conn.execute("UPDATE alert SET acked_at=coalesce(acked_at, now()), cleared_at=CASE WHEN type = ANY(%s) "
                                "THEN coalesce(cleared_at, now()) ELSE cleared_at END WHERE id=%s RETURNING id",
                                (list(MANUAL_CLEAR), aid)).fetchone():
                raise HTTPException(404, "no such alert")
        return {"ok": True}

    @app.get("/api/fences", dependencies=app_api)
    def list_fences(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            rows = conn.execute("SELECT * FROM fence ORDER BY seq DESC LIMIT 50").fetchall()
            newest = next((f["version"] for f in rows if f["herd"]), None)
            return [{**fence_json(f), "delivery": fences.delivery_counts(conn, f["version"])
                     if f["version"] == newest else None} for f in rows]

    @app.get("/api/fences/{version}", dependencies=app_api)
    def get_fence(version: int, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            f = conn.execute("SELECT * FROM fence WHERE version=%s", (version,)).fetchone()
            if not f:
                raise HTTPException(404, "no such fence")
            per = conn.execute(
                "SELECT c.id, c.name, c.last_rx, CASE WHEN c.fence_running=%(v)s THEN 'running' WHEN EXISTS (SELECT 1 FROM "
                "delivery d WHERE d.collar_id=c.id AND d.grp=0 AND d.version=%(v)s AND d.status=0) THEN 'stored' "
                "ELSE 'waiting' END AS status FROM " + fences.FOR_FENCE + " ORDER BY c.id", {"v": version}).fetchall()
            return {**fence_json(f), "delivery": fences.delivery_counts(conn, version), "collars": per}

    @app.post("/api/fences/validate", dependencies=app_api)
    def validate_fence(body: FenceIn, details: bool = False, d: Database | SandboxDatabase = Depends(ranch_db)):
        size = fences.measure(body.inclusion, body.exclusions)  # shown while drawing, sendable or not
        with d.connection() as conn:
            try:
                spec, warnings = fences.check(body.inclusion, body.exclusions, body.zone_width_m,
                                              fences.audio_scale(conn), positions=fences.positions(conn),
                                              waters=marks.waters(conn), land=marks.land(conn))
                now = ranch_now(conn)
                activate = body.active_from if body.active_from is not None else now + body.delay_s
                preview = fences.move_preview(conn, spec, now, activate, details=details)
            except fences.Invalid as e:
                return {"ok": False, "errors": e.errors, "warnings": [], "size": size}
        return {"ok": True, "errors": [], "warnings": warnings, "preview": preview, "size": size}

    @app.post("/api/fences", dependencies=edit_api)
    def new_fence(body: FenceIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            moves.lock(conn)  # every move, strip and rotation change waits for the job's step (audit 2026-12-02 #5)
            if isinstance(d, SandboxDatabase):
                sandbox.require_clock(conn, allow_empty=True)
            out = fences.create(conn, body.inclusion, body.exclusions, body.zone_width_m, body.active_from,
                                body.delay_s, body.name, body.accept_warnings)
            if isinstance(d, SandboxDatabase) and "version" in out:
                set_meta(conn, VISITOR_FENCED, True)  # the simulated rotation stops: it would replace this fence
            moves.advance(conn)  # a fence sent during a move ends it
            if settings.demo_research and isinstance(d, SandboxDatabase) and "version" in out:
                research.attempt(conn, research.sandbox_usage, "fence_sent")
        if "needs_confirmation" in out:
            return JSONResponse({"warnings": out["needs_confirmation"]}, status_code=409)
        if isinstance(d, Database):
            state["rev"] += 1
        return out

    @app.get("/api/config", dependencies=app_api)
    def get_config(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            cfg = fences.current_config(conn)
            if not cfg:
                c = Config(1)
                return {"version": 1, "stored": 0, "target": 0, "settings": {
                    "audio_scale_s": c.audio_scale_s, "level": c.level, "training": bool(c.training),
                    "report_interval_min": c.report_interval_min, "fix_interval_min": c.fix_interval_min}}
            n = conn.execute(
                "SELECT count(*) AS target, count(*) FILTER (WHERE EXISTS (SELECT 1 FROM delivery d WHERE "
                "d.collar_id=c.id AND d.grp=1 AND d.version=%s AND d.status=0)) AS stored FROM collar c "
                "WHERE NOT retired", (cfg["version"],)).fetchone()
            return {"version": cfg["version"], "settings": cfg["settings"], **n}

    @app.post("/api/config", dependencies=[Depends(ranch_owner)])
    def new_config(body: ConfigIn, d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            moves.lock(conn)
            if training.active(conn):
                raise HTTPException(409, "Stop the training week before changing collar settings")
            version = fences.set_config(conn, body.model_dump())
        if isinstance(d, Database):
            state["rev"] += 1
        return {"version": version}

    # ---- history ----
    @app.get("/api/stats/hourly", dependencies=app_api)
    def hourly(hours: int = 96, d: Database | SandboxDatabase = Depends(ranch_db)):
        hours = min(max(hours, 1), 24 * 31)
        with d.connection() as conn:
            now = ranch_now(conn)
            first = (now // 3600) - hours + 1
            since = when(first * 3600)
            rows = {r["h"]: r for r in conn.execute(
                "SELECT floor(extract(epoch FROM time)/3600)::bigint AS h, sum(warnings)::int AS warnings, "
                "count(DISTINCT collar_id)::int AS collars FROM report WHERE time>=%s GROUP BY 1", (since,)).fetchall()}
            ev = defaultdict(dict)
            for r in conn.execute("SELECT floor(extract(epoch FROM time)/3600)::bigint AS h, name, count(*)::int AS n "
                                  "FROM event WHERE time>=%s AND name IN ('PULSE','ESCAPE') GROUP BY 1,2", (since,)):
                ev[r["h"]][r["name"]] = r["n"]
            changes = [r["active_from"] for r in conn.execute(
                "SELECT active_from FROM fence WHERE herd AND active_from>=%s AND active_from<=%s ORDER BY seq",
                (first * 3600, now)).fetchall()]
        out = [{"t": h * 3600, "warnings": rows.get(h, {}).get("warnings", 0),
                "collars": rows.get(h, {}).get("collars", 0), "pulses": ev[h].get("PULSE", 0),
                "escapes": ev[h].get("ESCAPE", 0)} for h in range(first, now // 3600 + 1)]
        return {"hours": out, "fence_changes": changes}

    @app.get("/api/stats/animals", dependencies=app_api)
    def per_animal(hours: float = 24, d: Database | SandboxDatabase = Depends(ranch_db)):
        hours = min(max(hours, 1), 24 * 31)
        with d.connection() as conn:
            since = when(ranch_now(conn) - int(hours * 3600))
            return conn.execute(
                "WITH r AS (SELECT collar_id, warnings, batt, geom, CASE WHEN time - lag(time) OVER w "
                "  <= make_interval(secs => %(gap)s) THEN lag(geom) OVER w END AS prev FROM report WHERE time>%(since)s "
                "  WINDOW w AS (PARTITION BY collar_id ORDER BY time)), "
                "s AS (SELECT collar_id, sum(warnings)::int AS warnings, min(batt)::int AS batt_min, "
                "  coalesce(sum(ST_DistanceSphere(geom, prev)),0)::int AS distance_m "
                "  FROM r GROUP BY collar_id), "
                "e AS (SELECT collar_id, count(*) FILTER (WHERE name='PULSE')::int AS pulses, "
                "  count(*) FILTER (WHERE name='ESCAPE')::int AS escapes FROM event WHERE time>%(since)s GROUP BY 1) "
                "SELECT c.id, c.name, coalesce(s.warnings,0) AS warnings, coalesce(e.pulses,0) AS pulses, "
                " coalesce(e.escapes,0) AS escapes, s.batt_min, coalesce(s.distance_m,0) AS distance_m "
                "FROM collar c LEFT JOIN s ON s.collar_id=c.id LEFT JOIN e ON e.collar_id=c.id "
                "WHERE NOT c.retired ORDER BY pulses DESC, warnings DESC, c.id", {"since": since, "gap": gap_s(conn)}).fetchall()

    @app.get("/api/fleet/health", dependencies=app_api)  # not under /collars/: {cid} would catch it
    def collar_health(d: Database | SandboxDatabase = Depends(ranch_db)):
        """Each collar's battery trend over the last 3 ranch days (% per day, from the first and last report of the
        window, so a solar day/night swing evens out only over whole days), signal and last heard. A8 (#99)."""
        with d.connection() as conn:
            now = ranch_now(conn)
            rows = conn.execute(
                "SELECT c.id, c.name, c.batt, c.rssi, c.snr, c.last_rx, c.flags, c.last_status, "
                " (SELECT extract(epoch FROM r.time)::bigint FROM report r WHERE r.collar_id=c.id AND r.time>%(s)s "
                "  AND r.batt IS NOT NULL ORDER BY r.time LIMIT 1) AS t0, "
                " (SELECT r.batt FROM report r WHERE r.collar_id=c.id AND r.time>%(s)s AND r.batt IS NOT NULL "
                "  ORDER BY r.time LIMIT 1) AS b0 "
                "FROM collar c WHERE NOT c.retired ORDER BY c.id", {"s": when(now - 3 * 86400)}).fetchall()
            stale_after = 2 * alerts.report_interval_min(conn) * 60
        out = []
        for r in rows:
            # F18 (Codex #61 G2): the trend runs from her first to her last report, by her own report times; the
            # ranch clock running on while she is quiet would flatten it. Quiet 2+ intervals: stale_since says so.
            last = r["last_status"]
            stale = last is None or now - last > stale_after
            days = (last - r["t0"]) / 86400 if r["t0"] and last else 0
            rate = (r["batt"] - r["b0"]) / days if days >= 1 and r["batt"] is not None else None
            left = r["batt"] / -rate if rate is not None and rate < -0.05 else None
            out.append({"id": r["id"], "name": r["name"], "batt": r["batt"], "per_day": rate,
                        "days_left": left, "rssi": r["rssi"], "snr": r["snr"], "last_rx": r["last_rx"],
                        "flags": r["flags"], "stale_since": last if stale else None})
        return {"ranch_time": now, "collars": out}

    @app.get("/api/heatmap", dependencies=app_api)
    def heatmap(hours: float = 24, cell: float = 10, d: Database | SandboxDatabase = Depends(ranch_db)):
        """Where the herd has been: reports counted on a grid of `cell` metres."""
        hours, cell = min(max(hours, 1), 24 * 31), min(max(cell, 5), 200)
        with d.connection() as conn:
            since = when(ranch_now(conn) - int(hours * 3600))
            ref = conn.execute("SELECT avg(lat) AS lat FROM collar WHERE lat IS NOT NULL").fetchone()["lat"]
            if ref is None:
                return {"cells": [], "dlat": 0, "dlon": 0}
            dlat = cell / 111195.0
            dlon = dlat / max(math.cos(math.radians(ref)), 0.1)
            rows = conn.execute(
                "SELECT floor(ST_Y(geom)/%s)::bigint AS j, floor(ST_X(geom)/%s)::bigint AS i, count(*)::int AS n "
                "FROM report WHERE time>%s AND geom IS NOT NULL GROUP BY 1,2 LIMIT 20000",
                (dlat, dlon, since)).fetchall()
        return {"cells": [[r["j"] * dlat, r["i"] * dlon, r["n"]] for r in rows], "dlat": dlat, "dlon": dlon}

    # ---- export ----
    def csv_response(d: Database | SandboxDatabase, name: str, header: list[str], sql: str, days: int):
        def rows():
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(header)
            with d.connection() as conn, conn.cursor(name="export") as cur:
                since = when(ranch_now(conn) - days * 86400)
                cur.execute(sql, (since,))
                for k, r in enumerate(cur):
                    w.writerow([csv_cell(r[h]) for h in header])
                    if k % 500 == 499:
                        yield buf.getvalue()
                        buf.seek(0)
                        buf.truncate()
            yield buf.getvalue()

        return RanchCSV(name, rows(), csv_slots)

    @app.get("/api/export/reports.csv", dependencies=app_api)
    def export_reports(days: int = 7, d: Database | SandboxDatabase = Depends(ranch_db)):
        return csv_response(d, "reports.csv",
                            ["time", "collar_id", "name", "lat", "lon", "batt", "state", "fence_version", "warnings"],
                            "SELECT r.time, r.collar_id, c.name, ST_Y(r.geom) AS lat, ST_X(r.geom) AS lon, r.batt, "
                            "r.state, r.fence_version, r.warnings FROM report r JOIN collar c ON c.id=r.collar_id "
                            "WHERE r.time>%s ORDER BY r.time, r.collar_id", min(max(days, 1), 800))

    @app.get("/api/export/events.csv", dependencies=app_api)
    def export_events(days: int = 365, d: Database | SandboxDatabase = Depends(ranch_db)):
        return csv_response(d, "events.csv", ["time", "collar_id", "collar", "event", "value", "delivery", "lat", "lon"],
                            "SELECT e.time, e.collar_id, c.name AS collar, e.name AS event, "
                            "CASE WHEN e.name='PULSE' THEN e.value::int & 15 ELSE e.value END AS value, " + DELIVERY + " AS delivery, "
                            "ST_Y(e.geom) AS lat, ST_X(e.geom) AS lon FROM event e JOIN collar c ON c.id=e.collar_id "
                            "WHERE e.time>%s ORDER BY e.time", min(max(days, 1), 3650))

    @app.get("/api/export/grazing.csv", dependencies=app_api)
    def export_grazing(paddock: int | None = None, d: Database | SandboxDatabase = Depends(ranch_db)):
        """O13: every stay of the herd in each paddock, to share (paddocks.record)."""
        import csv  # noqa: PLC0415
        import io  # noqa: PLC0415
        with d.connection() as conn:
            rows = paddocks.record(conn, paddock)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(paddocks.RECORD_COLUMNS)
        w.writerows([csv_cell(value) for value in row] for row in rows)
        name = f"grazing-paddock-{paddock}.csv" if paddock else "grazing.csv"
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/export/herd.csv", dependencies=app_api)
    def export_herd(d: Database | SandboxDatabase = Depends(ranch_db)):
        """The herd list (#141): every collar, its animal record and why it left; the import reads the same columns."""
        with d.connection() as conn:
            rows = herd.herd_rows(conn)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(herd.HERD_COLUMNS)
        w.writerows([csv_cell(value) for value in row] for row in rows)
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="herd.csv"'})

    @app.get("/api/export/fences.geojson", dependencies=app_api)
    def export_fences(d: Database | SandboxDatabase = Depends(ranch_db)):
        with d.connection() as conn:
            rows = conn.execute("SELECT version, name, zone_width_m, active_from, herd, ST_AsGeoJSON(geom) AS g "
                                "FROM fence ORDER BY seq").fetchall()
        body = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": json.loads(r.pop("g")), "properties": r} for r in rows]}
        return Response(json.dumps(body), media_type="application/geo+json",
                        headers={"Content-Disposition": 'attachment; filename="fences.geojson"'})

    if settings.app_dir.is_dir():
        if settings.sandbox:
            @app.get("/mine")
            def mine():
                return FileResponse(settings.app_dir / "index.html")
        app.mount("/", StaticFiles(directory=settings.app_dir, html=True), name="app")
    return app
