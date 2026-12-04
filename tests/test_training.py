"""Training week (PLAN B1): sound only, then full cues, and who has met the sound and the pulse."""
from conftest import fresh_db, postgres  # noqa: F401
from test_engine import T0, Feed, app, login  # noqa: F401

from engine import fences, training
from engine.db import set_ranch_clock

D = 86400


def at(app, t):
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, t, paused=True, sandbox=True)
        training.advance(conn)


def collars_training(app) -> bool:
    with app.app.state.db.connection() as conn:
        return bool(fences.current_config(conn)["settings"]["training"])


def test_a_training_week_sets_sound_only_then_full_cues_and_says_who_met_both(app):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0) for c in (1000, 1001, 1002)])
    at(app, T0)
    assert app.get("/api/training", headers=h).json() is None
    started = app.post("/api/training/start", headers=h)
    assert started.status_code == 201 and started.json()["phase"] == 0
    assert collars_training(app)  # settle: the tone, never a pulse

    # Day 1: two hear the sound (audio today counts warnings); nobody can be pulsed.
    feed.send(feed.status(1000, T0 + 3600, audio=3), feed.status(1001, T0 + 3600, audio=1))
    at(app, T0 + D + 60)  # exposure: full cues
    assert not collars_training(app)
    feed.send(feed.status(1000, T0 + D + 600, audio=5), feed.event(1000, T0 + D + 500, 3, 1))  # 1000 felt a pulse
    st = app.get("/api/training", headers=h).json()
    assert st["phase"] == 1 and st["total"] == 3
    who = {c["id"]: (c["heard"], c["felt"]) for c in st["cows"]}
    assert who == {1000: (True, True), 1001: (True, False), 1002: (False, False)}
    assert (st["heard"], st["felt"]) == (2, 1)

    at(app, T0 + 7 * D + 60)  # the week is over
    st = app.get("/api/training", headers=h).json()
    assert st["state"] == "done" and st["phase"] == 3 and not collars_training(app)


def test_stopping_training_turns_full_cues_back_on(app):
    h = login(app)
    at(app, T0)
    app.post("/api/training/start", headers=h)
    assert collars_training(app)
    assert app.post("/api/training/stop", headers=h).json()["state"] == "stopped"
    assert not collars_training(app)
