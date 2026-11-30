from engine.research import settings_fingerprint


def test_settings_fingerprint_tracks_conditions_without_operational_fields():
    baseline = {"run": {"speed": 60, "seed": 3}, "pasture": {"origin": [30, -105], "width": 600},
                "cows": {"walk_mps": 0.8}}
    reordered = {"cows": {"walk_mps": 0.8}, "pasture": {"width": 600, "origin": [32, -102]},
                 "run": {"seed": 3, "speed": 15, "track_s": 0, "start": "2026-11-29"}}
    assert settings_fingerprint(baseline) == settings_fingerprint(reordered)
    reordered["cows"]["walk_mps"] = 0.9
    assert settings_fingerprint(baseline) != settings_fingerprint(reordered)
    assert baseline["run"]["speed"] == 60 and baseline["pasture"]["origin"] == [30, -105]
