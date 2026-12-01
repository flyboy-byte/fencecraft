"""Saved paddocks (#90): drawn once and kept, sent only when asked, the herd moved between them."""
from __future__ import annotations

from test_herd_move import APART, COWS, NEW, OLD, box, ranch  # noqa: F401  (the hand-played herd)


def here(ranch):
    state = ranch.c.get("/api/state", headers=ranch.h).json()
    return [p["name"] for p in state["paddocks"] if p["herd_here"]]


def test_saving_a_paddock_sends_nothing(ranch):
    before = ranch.sent()
    east = ranch.post("paddocks", {"name": "East", "inclusion": NEW}, expect=201)
    assert east["size"]["area_m2"] > 0 and not east["herd_here"]
    assert ranch.sent() == before and ranch.herd_version() == 1
    assert [p["name"] for p in ranch.c.get("/api/paddocks", headers=ranch.h).json()] == ["East"]
    assert ranch.post("paddocks", {"name": "east", "inclusion": APART}, expect=422)["errors"] == [
        "there is already a paddock called east"]
    assert "too narrow" in ranch.post("paddocks", {"name": "Thin", "inclusion": box(.003, .0031)}, expect=422)[
        "errors"][0]


def test_the_herd_fence_can_be_saved_as_the_paddock_the_herd_is_in(ranch):
    assert here(ranch) == []
    ranch.post("paddocks", {"name": "Home", "inclusion": OLD, "herd_fence": True}, expect=201)
    assert here(ranch) == ["Home"]


def test_put_the_herd_in_a_paddock_at_once(ranch):
    east = ranch.post("paddocks", {"name": "East", "inclusion": NEW}, expect=201)
    warned = ranch.c.post(f"/api/paddocks/{east['id']}/send", json={}, headers=ranch.h)
    assert warned.status_code == 409 and "would be outside" in warned.json()["warnings"][0]  # the cows are west
    sent = ranch.post(f"paddocks/{east['id']}/send", {"accept_warnings": True})
    assert set(ranch.sent().values()) == {sent["version"]}
    assert here(ranch) == ["East"]


def test_move_the_herd_to_a_saved_paddock(ranch):
    ranch.post("paddocks", {"name": "Home", "inclusion": OLD, "herd_fence": True}, expect=201)
    east = ranch.post("paddocks", {"name": "East", "inclusion": NEW}, expect=201)
    home = [p for p in ranch.c.get("/api/paddocks", headers=ranch.h).json() if p["name"] == "Home"][0]
    assert "already in that paddock" in ranch.post("move", {"paddock_id": home["id"]}, expect=422)["errors"][0]
    move = ranch.post("move", {"paddock_id": east["id"], "accept_warnings": True})
    assert move["name"] == "East"
    ranch.turn(1300)
    ranch.turn()
    ranch.walk(COWS)
    for _ in range(4):
        move = ranch.turn()
    assert move["state"] == "complete"
    assert here(ranch) == ["East"]


def test_a_saved_paddock_apart_needs_a_lane(ranch):
    ranch.post("paddocks", {"name": "Home", "inclusion": OLD, "herd_fence": True}, expect=201)
    far = ranch.post("paddocks", {"name": "Far", "inclusion": APART}, expect=201)
    ask = lambda body: ranch.post("move/preview", body, expect=200)
    assert "draw a lane" in ask({"paddock_id": far["id"]})["errors"][0]
    assert ask({"paddock_id": far["id"], "lane": box(.0025, .0045, .001, .002)})["ok"]


def test_editing_or_deleting_a_paddock_leaves_the_sent_fence_alone(ranch):
    home = ranch.post("paddocks", {"name": "Home", "inclusion": OLD, "herd_fence": True}, expect=201)
    changed = ranch.post(f"paddocks/{home['id']}", {"name": "Home field", "inclusion": box(0, .0035)})
    assert changed["name"] == "Home field" and any("keeps the old shape" in w for w in changed["warnings"])
    assert ranch.herd_version() == 1 and here(ranch) == ["Home field"]
    assert ranch.c.delete(f"/api/paddocks/{home['id']}", headers=ranch.h).status_code == 204
    assert here(ranch) == [] and ranch.herd_version() == 1
