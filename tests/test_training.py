"""Training week (PLAN B1): sound only, then full cues, and who has met the sound and the pulse."""
from conftest import fresh_db, postgres  # noqa: F401
from test_engine import T0, Feed, app, login  # noqa: F401

from engine import fences, training
from engine.db import set_meta, set_ranch_clock
from opcodec import DG_CONFIG

D = 86400


def at(app, t):
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, t, paused=True, sandbox=True)
        training.advance(conn)


def collars_training(app) -> bool:
    with app.app.state.db.connection() as conn:
        return bool(fences.current_config(conn)["settings"]["training"])


def ack(feed, version, *collars):
    feed.send(*({"kind": "downlink_acked", "collar": collar, "group": DG_CONFIG, "tag": version, "status": 0}
                for collar in collars))


def test_a_training_week_sets_sound_only_then_full_cues_and_says_who_met_both(app):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0) for c in (1000, 1001, 1002)])
    at(app, T0)
    assert app.get("/api/training", headers=h).json() is None
    started = app.post("/api/training/start", headers=h)
    plan = started.json()
    assert started.status_code == 201 and plan["phase"] == 0 and plan["delivery_pending"]
    assert collars_training(app)  # requested mode, before collars confirm it

    ack(feed, plan["config_version"], 1000, 1001)
    at(app, T0 + 2 * D)  # the silent collar cannot use up the first day
    waiting = app.get("/api/training", headers=h).json()
    assert waiting["phase_end"] is None and [c["id"] for c in waiting["pending_collars"]] == [1002]
    assert collars_training(app)
    settle = T0 + 2 * D
    ack(feed, plan["config_version"], 1002)
    at(app, settle)
    feed.send(feed.status(1000, settle + 3600, audio=3), feed.status(1001, settle + 3600, audio=1))

    at(app, settle + D)
    plan = app.get("/api/training", headers=h).json()
    assert plan["phase"] == 1 and plan["delivery_pending"] and not collars_training(app)
    ack(feed, plan["config_version"], 1000, 1001, 1002)
    at(app, settle + D + 60)
    feed.send(feed.status(1000, settle + D + 600, audio=5), feed.event(1000, settle + D + 500, 3, 1))
    at(app, settle + D + 601)
    st = app.get("/api/training", headers=h).json()
    assert st["phase"] == 1 and st["total"] == 3 and not st["delivery_pending"]
    who = {c["id"]: (c["heard"], c["felt"]) for c in st["cows"]}
    assert who == {1000: (True, True), 1001: (True, False), 1002: (False, False)}
    assert (st["heard"], st["felt"]) == (2, 1)
    # 1001's one warning was during settling, so it says nothing about turning back on the sound
    # 1000's 5 warnings come in a report whose counter runs from before the switch: uncertain, not credited (Codex #75)
    got = {c["id"]: (c["cue_warnings"], c["cue_warnings_unsure"], c["pulses"]) for c in st["cows"]}
    assert got == {1000: (0, 5, 1), 1001: (0, 0, 0), 1002: (0, 0, 0)}
    feed.send(feed.status(1000, settle + D + 1200, audio=9))  # the next report lies wholly in full cues
    at(app, settle + D + 1201)
    st = app.get("/api/training", headers=h).json()
    assert {c["id"]: c["cue_warnings"] for c in st["cows"]}[1000] == 4

    at(app, settle + 3 * D + 60)
    at(app, settle + 7 * D + 60)
    st = app.get("/api/training", headers=h).json()
    assert st["state"] == "done" and st["phase"] == 3 and not collars_training(app)


def test_stopping_training_turns_full_cues_back_on(app):
    h = login(app)
    feed = Feed(app)
    feed.send(feed.status(1000, T0))
    at(app, T0)
    assert app.post("/api/training/start", headers=h).status_code == 201
    assert collars_training(app)
    assert app.post("/api/training/stop", headers=h).json()["state"] == "stopped"
    assert not collars_training(app)


def test_training_prevents_a_config_override_and_stop_restores_the_prior_mode(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    at(app, T0)
    settings = {"audio_scale_s": 10, "level": 1, "training": True, "report_interval_min": 10,
                "fix_interval_min": 5}
    assert app.post("/api/config", headers=h, json=settings).status_code == 200
    assert app.post("/api/training/start", headers=h).status_code == 201
    assert app.post("/api/config", headers=h, json=settings | {"training": False}).status_code == 409
    assert app.post("/api/training/stop", headers=h).status_code == 200
    assert collars_training(app)


def test_a_collar_taken_off_the_fence_does_not_hold_the_week(app):
    h, feed = login(app), Feed(app)
    feed.send(*[feed.status(c, T0) for c in (1000, 1001)])
    at(app, T0)
    plan = app.post("/api/training/start", headers=h).json()
    ack(feed, plan["config_version"], 1000)
    at(app, T0 + 60)
    assert app.get("/api/training", headers=h).json()["delivery_pending"]
    with app.app.state.db.connection() as conn:
        conn.execute("UPDATE collar SET retired=true WHERE id=1001")
    at(app, T0 + 120)
    now = app.get("/api/training", headers=h).json()
    assert not now["delivery_pending"] and now["total"] == 1


def test_a_week_already_in_exposure_keeps_counting_after_the_upgrade(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    at(app, T0)
    with app.app.state.db.connection() as conn:  # a plan as the earlier code saved it
        set_meta(conn, training.KEY, {"state": "running", "started": T0, "phase": 1, "was_training": False})
    feed.send(feed.status(1000, T0 + D + 600, audio=4), feed.event(1000, T0 + D + 700, 3, 1))
    at(app, T0 + D + 800)
    [cow] = app.get("/api/training", headers=h).json()["cows"]
    assert cow["heard"] and cow["felt"]


def test_replacement_retains_training_observations_without_crediting_shelf_or_removed_collars(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(2000, T0), feed.status(3000, T0))
    app.post('/api/collars/1000', headers=h, json={'name': 'Daisy'})
    # A live exposure plan with one enrolled cow; clock and phase are fixed to isolate attribution.
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, T0 + 100, paused=True, sandbox=True)
        set_meta(conn, training.KEY, {'state': 'running', 'started': T0, 'settled_at': T0,
            'exposure_at': T0 + 100, 'phase': 1, 'phase_started': T0 + 100,
            'was_training': False, 'config_version': None, 'cohort': [{'id': 1000, 'name': 'Daisy'}]})
    feed.send(feed.status(1000, T0 + 200, audio=5), feed.status(1000, T0 + 300, audio=7),
              feed.event(1000, T0 + 250, 3, 1),
              feed.status(2000, T0 + 250, audio=9), feed.event(2000, T0 + 260, 3, 1))
    at(app, T0 + 400)
    before = app.get('/api/training', headers=h).json()['cows'][0]
    assert (before['warnings'], before['pulses'], before['cue_warnings'], before['cue_warnings_unsure']) == (7, 1, 2, 5)
    assert app.post('/api/collars/1000/replace', headers=h, json={'spare_id': 2000}).is_success
    after = app.get('/api/training', headers=h).json()['cows'][0]
    assert after['id'] == 2000 and after['heard'] and after['felt']
    assert (after['warnings'], after['pulses'], after['cue_warnings'], after['cue_warnings_unsure']) == (7, 1, 2, 5)
    # Late delivery from before the swap belongs to Daisy; activity after removal does not.
    feed.send(feed.event(1000, T0 + 350, 3, 2), feed.event(1000, T0 + 450, 3, 3),
              feed.status(1000, T0 + 500, audio=20),
              feed.status(2000, T0 + 500, audio=12), feed.status(2000, T0 + 600, audio=14),
              feed.event(2000, T0 + 550, 3, 2))
    at(app, T0 + 700)
    assert app.post('/api/collars/2000/replace', headers=h, json={'spare_id': 3000}).is_success
    final = app.get('/api/training', headers=h).json()
    assert final['total'] == final['heard'] == final['felt'] == 1
    [cow] = final['cows']
    # The spare's first post-fit interval and the removed collar's first post-removal interval both straddle a collar
    # change: retained as uncertain only (8 from collar 2000's first report, 13 from collar 1000's 300-500 s report).
    assert cow['id'] == 3000 and cow['name'] == 'Daisy'
    assert (cow['warnings'], cow['pulses'], cow['cue_warnings'], cow['cue_warnings_unsure']) == (9, 3, 4, 21)
    # Later reports from the removed collar, wholly after its removal, add nothing.
    feed.send(feed.status(1000, T0 + 800, audio=40))
    at(app, T0 + 900)
    [cow] = app.get('/api/training', headers=h).json()['cows']
    assert (cow['warnings'], cow['pulses'], cow['cue_warnings'], cow['cue_warnings_unsure']) == (9, 3, 4, 21)


def test_a_spare_enrolled_at_the_start_is_not_counted_twice_after_it_replaces_a_collar(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(2000, T0))
    app.post('/api/collars/1000', headers=h, json={'name': 'Daisy'})
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, T0 + 100, paused=True, sandbox=True)
        set_meta(conn, training.KEY, {'state': 'running', 'started': T0, 'settled_at': T0,
            'exposure_at': T0 + 100, 'phase': 1, 'phase_started': T0 + 100, 'was_training': False,
            'config_version': None, 'cohort': [{'id': 1000, 'name': 'Daisy'}, {'id': 2000, 'name': '#2000'}]})
    # Both collars began the week; #2000 (no animal record) goes to the shelf, then replaces Daisy's collar.
    assert app.post('/api/collars/2000', headers=h, json={'spare': True}).is_success
    assert app.post('/api/collars/1000/replace', headers=h, json={'spare_id': 2000}).is_success
    week = app.get('/api/training', headers=h).json()
    assert week['total'] == 1
    assert [(c['id'], c['name']) for c in week['cows']] == [(2000, 'Daisy')]
