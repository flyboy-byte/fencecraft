"""Every tunable number of the cow model. All are Claude's starting values (INF) unless a comment says otherwise; the
totals they add up to are checked against studies (sim/docs/cow-model.md §4). Change one with `opsim.run --cow name=value`.
"""
from __future__ import annotations

from dataclasses import dataclass, fields


@dataclass
class Params:
    # ---- eating, chewing, drinking ----
    need_frac: float = 0.022        # dry matter eaten per day, share of body mass
    intake_max_kg_h: float = 1.55   # intake per hour of grazing on tall grass, 545 kg cow
    intake_half_biomass: float = 0.25  # grass (0-1) at which intake is half of the maximum
    fill_max_kg: float = 14.0       # a full gut stops grazing
    passage_per_h: float = 0.045    # share of gut content leaving per hour
    chew_share: float = 0.8         # share of eaten grass that has to be chewed again
    chew_kg_h: float = 1.5          # chewed per hour of rumination
    water_base_l_day: float = 30.0    # water a day at 15 C and below, L
    water_per_degree_l: float = 2.0  # extra per degree C above 15
    drink_l_min: float = 10.0         # how fast she drinks, L/min
    thirst_trip_l: float = 19.0     # water owed that sends a cow to the trough  # R 2026-12-01: 19 (fit 2026-11-27 had 12, before that 20)
    water_range_m: float = 500.0    # past this from water, a thirsty-ish grazing cow drifts back  # fit 2026-11-27 (was 280.0)
    trough_places: int = 8            # cows that fit at one trough at once
    # ---- lying, heat ----
    lie_h_day: float = 10.0         # hours of lying she builds a need for
    heat_thi: float = 75.0          # temperature-humidity index (plus sun, minus wind) where heat starts to count
    # ---- choosing what to do ----
    graze_drive: float = 3.2          # weight of hunger when choosing what to do next
    chew_drive: float = 1.4           # weight of unchewed grass (rumination)
    lie_drive: float = 1.2            # weight of the need to lie down
    copy_drive: float = 2.2         # pull to do what the cows around her do  # fit 2026-11-27 (was 1.6)
    posture_inertia: float = 1.7      # how much she prefers to keep doing what she is doing
    choice_temperature: float = 0.35  # randomness of choices (higher = less predictable)
    graze_bout_min: float = 40.0      # shortest usual grazing bout, min
    lie_bout_min: float = 45.0        # shortest usual lying bout, min
    stand_bout_min: float = 12.0      # shortest usual standing bout, min
    # ---- moving ----
    station_s: float = 9.0         # mean time biting at one spot  # fit 2026-11-27 (was 12.0)
    station_sd: float = 0.4         # spread between cows in time per spot (log sd): slow and fast grazers  # fit 2026-11-27 (was 0.0)
    pace_sd: float = 0.1            # spread between cows in walking pace
    graze_base: float = 0.12        # time-of-day pull to graze: always
    graze_dawn: float = 1.5         #   after sunrise  # fit 2026-11-27 (was 1.0)
    graze_dusk: float = 1.6        #   before sunset  # fit 2026-11-27 (was 1.15)
    graze_noon: float = 0.7        #   a midday bout  # fit 2026-11-27 (was 0.35)
    graze_midnight: float = 0.0    #   a short bout after midnight  # fit 2026-11-27 (was 0.18)
    graze_afternoon: float = 0.5    #   an afternoon bout, 3 h after solar noon  # fit 2026-11-27 (was 0.0)
    starve_owed: float = 5.0        # kg behind on eating that gets a resting cow up, day or night  # fit 2026-11-27 (was 3.5)
    dawn_after_h: float = 2.5       # dawn bout centre, hours after sunrise  # fit 2026-11-27 (was 1.5)
    dusk_before_h: float = 0.5      # dusk bout centre, hours before sunset  # fit 2026-11-27 (was 1.3)
    night_graze: float = 0.2        # night pull, times the day's  # fit 2026-11-27 (was 0.6)
    night_makeup: float = 0.3       # extra night pull when behind on eating after a hot day (R, 2026-11-30; fit 2026-11-27 had 0)
    makeup_heat_load: float = 0.5   # remembered heat at which night make-up is full; below, it scales down (R, INF)
    step_mps: float = 0.4          # between spots  # fit 2026-11-27 (was 0.3)
    walk_mps: float = 0.75          # cattle walk; the owner says they don't trot
    forage_pull: float = 4.0        # how hard better grass pulls
    forage_by_intake: bool = False  # judge a patch by how fast she'd eat there (saturating), not raw grass (F8, 2026-12-04, trial)
    keep_going: float = 2.8         # how much a grazing cow keeps her direction
    wet_lie_need: float = 0.6       # share of the need to lie that builds on wet ground (REP-s: rain cuts lying)
    patch_leave: float = 0.85       # leaves when grass here falls under this share of what's around
    patch_try: float = 0.15         # chance of looking for a better patch, per feeding station on poor grass  # fit 2026-11-27 (was 0.06)
    spacing_graze_m: float = 9.0      # distance kept from neighbours while grazing, m
    spacing_rest_m: float = 4.0       # distance kept from neighbours while resting, m
    cohesion: float = 1.0             # pull back toward the herd
    lost_m: float = 60.0            # third-nearest cow further than this: cut off, goes back
    far_from_herd_m: float = 250.0  # past this she doesn't find her own way back (OWN: unless it's way out)
    follow_rate: float = 0.02       # chance per second of following a cow that set off, when half thirsty
    # ---- virtual fence ----
    assoc_mean: float = 0.9         # trained: strength of the sound-means-pulse link when she arrives
    assoc_sd: float = 0.05            # spread between cows in that link
    weak_share: float = 0.1         # slow learners
    forget_half_life_d: float = 30.0  # days for the sound-means-pulse link to halve without reminders
    motive_weight: float = 0.35     # how much wanting to cross lowers the response
    second_chance: float = 0.5      # of the first chance, later in the rising sound
    social_save: float = 0.6        # share of the remaining risk removed when a neighbour just stopped (REP direction)
    social_m: float = 15.0            # how near a neighbour must be to count, m
    memory_half_life_d: float = 2.0   # days for a remembered warning spot to fade by half
    memory_avoid: float = 2.5       # how much a remembered spot outweighs grass
    memory_radius_m: float = 20.0     # size of a remembered warning spot, m
    # ---- health ----
    lame_share: float = 0.02          # share of cows that are lame (slower)
    cycling_share: float = 0.5      # cows that come into heat every 21 days
    # ---- what the collar feels ----
    fly_per_h: float = 3.0          # head shake / fly bursts per hour on a hot day
    head_jitter_graze: float = 0.07  # m/s the antenna moves while the head works
    head_jitter_shake: float = 0.25   # m/s the antenna moves during a head shake
    lying_gps_penalty: float = 1.5    # GPS error times this while lying
    shade_gps_penalty: float = 1.4    # GPS error times this under trees

    def set(self, assignment: str):
        name, _, value = assignment.partition("=")
        types = {f.name: f.type for f in fields(self)}
        if name not in types or not value:
            raise ValueError(f"unknown cow model setting: {assignment}")
        if types[name] == "bool":
            setattr(self, name, value.lower() in ("1", "true", "yes", "on"))
        else:
            setattr(self, name, int(value) if types[name] == "int" else float(value))
