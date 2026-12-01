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
