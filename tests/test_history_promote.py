"""Audit 2026-12-02 #16: playback drew a move's destination as the herd fence from when it was created (closing),
not from when the move finished and made it the herd's."""
from test_herd_move import COWS, ranch  # noqa: F401

from engine.db import get_meta


def test_playback_shows_the_destination_as_the_herd_fence_only_from_the_end_of_the_move(ranch):  # noqa: F811
    move = ranch.start()
    ranch.turn(1300)
    ranch.turn()
    ranch.walk(COWS[:9])
    for _ in range(4):
        move = ranch.turn()
    dest = move["dest"]
    assert dest and move["stage"] == "closing"
    for _ in range(3):
        move = ranch.turn()
    ranch.walk(COWS[9:])
    for _ in range(4):
        move = ranch.turn()
    with ranch.db() as conn:
        log = get_meta(conn, "herd_move")
    assert log["state"] == "complete"
    hist = ranch.c.get("/api/history?hours=24", headers=ranch.h).json()
    shown = {f["version"]: f["active_from"] for f in hist["fences"]}
    assert shown[dest] >= log["ended"] - 60
