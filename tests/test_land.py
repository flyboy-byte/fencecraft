"""The land past the field (Pasture.margin, 2026-11-30): a visitor drew a paddock past the 600 x 400 m field and the cows
met an invisible fence there. With a margin there is grass and room beyond the field, and the field itself is unchanged."""
import numpy as np

from opsim.cattle import Herd
from opsim.world import Pasture


def test_without_a_margin_the_field_is_all_there_is():
    p = Pasture()
    assert (p.x_min, p.x_max, p.y_min, p.y_max) == (0, 600, 0, 400) and p.grass.shape == (60, 40)
    assert p.grass_at(np.array([650.0]), np.array([200.0]))[0] == 0


def test_with_a_margin_there_is_grass_beyond_the_field_and_the_field_keeps_its_patches():
    plain, wide = Pasture(), Pasture(margin=2000)
    assert (wide.x_min, wide.y_max) == (-2000, 2400)
    assert wide.grass_at(np.array([300.0]), np.array([500.0]))[0] > 0.5  # north of the field
    xs, ys = np.array([5.0, 255.0, 595.0]), np.array([5.0, 205.0, 395.0])
    assert np.allclose(plain.quality_at(xs, ys), wide.quality_at(xs, ys))
    assert np.allclose(plain.grass_at(xs, ys), wide.grass_at(xs, ys))


def test_a_herd_can_walk_out_past_the_field_when_there_is_land_there():
    p = Pasture(margin=500)
    herd = Herd(5, p, np.random.default_rng(1), (5, 5, 595, 395))
    herd.x[:] = 300.0
    herd.y[:] = 390.0
    herd.h[:] = np.pi / 2  # north
    from opsim.cattle import movement
    from opsim.cattle.weather import Weather
    env = Weather(1, p.origin_lat, p.origin_lon).sample(1780318800)
    herd.activity[:] = 5  # walking
    herd.goal[:] = 4      # to a patch
    herd.tx[:], herd.ty[:] = 300.0, 600.0
    herd.walk_left[:] = 600.0
    for _ in range(120):
        movement.update(herd, 1.0, env)
    assert (herd.y > 400).all()


def test_grass_saved_without_a_margin_lands_on_the_same_ground():
    old = Pasture()
    old.grass[10, 20] = 0.123
    new = Pasture(margin=1000)
    new.fit_grass(old.grass)
    assert new.grass_at(np.array([105.0]), np.array([205.0]))[0] == 0.123
    back = Pasture()
    back.fit_grass(new.grass)  # and back again
    assert back.grass[10, 20] == 0.123


def test_hosted_grid_limit_includes_the_margin():
    import pytest
    from pathlib import Path
    from engine.sandbox_settings import scenario_data, validate, validate_run

    presets = Path(__file__).resolve().parents[1] / 'sim/ranches'
    for name in ('demo', 'nm-dry-cows', 'cper-yearlings', 'big-rangeland'):
        validate_run(scenario_data(presets, name, {}))
    with pytest.raises(ValueError, match='250,000'):
        validate_run({'pasture': {'width': 600, 'height': 400, 'cell': 10, 'margin': 3000}})
    with pytest.raises(ValueError, match='pasture.margin'):
        validate({'pasture': {'margin': -1}})


def test_simulated_land_is_refreshed_and_blocks_unreachable_shapes(fresh_db):
    from fastapi.testclient import TestClient
    from engine.api import create_app
    from engine.config import Settings
    from test_engine import login

    old, new = Pasture(), Pasture(margin=2000)
    def ring(p, x0, y0, x1, y1):
        return [p.to_lonlat(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    def seed(p):
        return {'water': [p.to_lonlat(*p.water)], 'land': ring(p, p.x_min, p.y_min, p.x_max, p.y_max)}
    settings = Settings(db=fresh_db, password='ranch-password', agent_token='agent-token', tick_s=3600)
    with TestClient(create_app(settings)) as c:
        headers = login(c)
        assert c.post('/api/marks/seed', json=seed(old), headers=headers).json() == {'added': 1}
        north = {'name': 'North', 'inclusion': ring(old, 100, 450, 400, 650), 'accept_warnings': True}
        for path in ('fences/validate', 'paddocks/validate'):
            body = {k: v for k, v in north.items() if k != 'accept_warnings'}
            checked = c.post('/api/' + path, json=body, headers=headers).json()
            assert not checked['ok'] and 'simulated land boundary' in checked['errors'][0]
        assert c.post('/api/fences', json=north, headers=headers).status_code == 422
        assert c.post('/api/paddocks', json={'name': 'North', 'inclusion': north['inclusion']}, headers=headers).status_code == 422
        home = {'inclusion': ring(old, 100, 100, 400, 350), 'accept_warnings': True}
        assert c.post('/api/fences', json=home, headers=headers).status_code == 200
        # Destination is inside old land, but a lane detouring outside it cannot be used.
        destination = ring(old, 450, 100, 580, 350)
        lane = ring(old, 350, 300, 500, 500)
        body = {'inclusion': destination, 'lane': lane, 'accept_warnings': True}
        checked = c.post('/api/move/preview', json=body, headers=headers).json()
        assert not checked['ok'] and 'simulated land boundary' in checked['errors'][0]
        assert c.post('/api/move', json=body, headers=headers).status_code == 422
        assert c.post('/api/marks/seed', json=seed(new), headers=headers).json() == {'added': 0}
        assert c.get('/api/state', headers=headers).json()['land'] == [list(x) for x in seed(new)['land']]
        assert len(c.get('/api/marks', headers=headers).json()) == 1
        assert c.post('/api/fences/validate', json=north, headers=headers).json()['ok']
        assert c.post('/api/move/preview', json=body, headers=headers).json()['ok']


def test_existing_sandbox_resumes_on_larger_land_with_its_move_kept(fresh_db, tmp_path):
    from pathlib import Path
    from fastapi.testclient import TestClient
    from engine.api import create_app
    from engine.config import Settings
    from engine.resources import Capacity, ResourceBudget
    from engine.sandbox_runner import Supervisor

    presets = Path(__file__).resolve().parents[1] / 'sim/ranches'
    old_presets = tmp_path / 'old-presets'
    old_presets.mkdir()
    # Same shipped preset, before the land-margin setting was added.
    (old_presets / 'demo.toml').write_text('\n'.join(
        line for line in (presets / 'demo.toml').read_text().splitlines() if not line.startswith('margin =')))
    settings = Settings(db=fresh_db, password='ranch-password', agent_token='agent-token',
                        public=True, sandbox=True, tick_s=3600)
    mine = {'X-Ranch': 'mine'}
    work = tmp_path / 'runs'
    budget = ResourceBudget(work, probe=lambda _: Capacity(2048, 1024, None, None))
    with TestClient(create_app(settings)) as c:
        assert c.post('/api/sandbox', json={'preset': 'demo'}).status_code == 201
        boss = Supervisor(c.app.state.db, settings, old_presets, work, limit=1, budget=budget)
        try:
            boss.tick()
            session = next(iter(boss.sessions.values()))
            p = session.runner.pasture
            north = [p.to_lonlat(x,y) for x,y in ((5,395),(305,395),(305,650),(5,650))]
            # The already-running move on the old release predates land validation.
            with session.db.connection() as conn:
                from engine.db import set_meta
                set_meta(conn, 'sim_land', None)
            started = c.post('/api/move', headers=mine, json={'inclusion': north, 'accept_warnings': True})
            assert started.status_code == 201, started.text
            session.runner.pasture.grass[10,20] = .123
            positions = session.runner.herd.x.copy(), session.runner.herd.y.copy()
            move = c.get('/api/move', headers=mine).json()
        finally:
            boss.close()
        boss = Supervisor(c.app.state.db, settings, presets, work, limit=1, budget=budget)
        try:
            boss.tick()
            resumed = next(iter(boss.sessions.values())).runner
            assert resumed.pasture.margin_used == 2000
            assert resumed.pasture.grass_at(np.array([105.]),np.array([205.]))[0] == .123
            assert np.array_equal(resumed.herd.x, positions[0]) and np.array_equal(resumed.herd.y, positions[1])
            kept = c.get('/api/move', headers=mine).json()
            assert kept['open'] == move['open'] and kept['state'] == 'running'
            assert c.get('/api/state', headers=mine).json()['land'][2] == list(resumed.pasture.to_lonlat(2600,2400))
        finally:
            boss.close()
