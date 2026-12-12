"""Herd records (decision #141): why an animal left, and the herd list as a CSV both ways."""
from __future__ import annotations

import csv
import io

from conftest import fresh_db, postgres  # noqa: F401
from test_engine import T0, Feed, app, login  # noqa: F401


def collars(app, h):
    return {c["id"]: c for c in app.get("/api/state", headers=h).json()["collars"]}


def herd_csv(app, h):
    return list(csv.DictReader(io.StringIO(app.get("/api/export/herd.csv", headers=h).text)))


def preview(app, h, text: str | bytes):
    data = text.encode() if isinstance(text, str) else text
    return app.post("/api/herd/import/preview", content=data, headers={**h, "Content-Type": "application/octet-stream"})


def test_retiring_keeps_why_and_when_and_bringing_back_clears_it(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0))
    app.post("/api/collars/1000", headers=h, json={"name": "Daisy", "tag": "B-17"})
    r = app.post("/api/collars/1000", headers=h, json={"retired": True, "retired_reason": "sold", "retired_on": "2026-12-01"})
    assert r.status_code == 200, r.text
    c = collars(app, h)[1000]
    assert c["retired"] and c["retired_reason"] == "sold" and c["retired_on"] == "2026-12-01"
    row = next(r for r in herd_csv(app, h) if r["collar"] == "1000")
    assert (row["name"], row["status"], row["left_reason"], row["left_on"]) == ("Daisy", "retired", "sold", "2026-12-01")
    # No reason given: the collar was taken out of use, today.
    app.post("/api/collars/1001", headers=h, json={"retired": True})
    assert collars(app, h)[1001]["retired_reason"] == "collar" and collars(app, h)[1001]["retired_on"]
    assert app.post("/api/collars/1001", headers=h, json={"retired": True, "retired_reason": "lost"}).status_code == 422
    app.post("/api/collars/1000", headers=h, json={"retired": False})
    c = collars(app, h)[1000]
    assert not c["retired"] and c["retired_reason"] is None and c["retired_on"] is None


def test_a_herd_list_previews_changes_and_imports_every_row_or_none(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0), feed.status(1002, T0))
    app.post("/api/collars/1000", headers=h, json={"name": "Daisy", "tag": "B-17"})
    sheet = ("Collar #;Ear tag;Animal name;Type;DOB;Comments\n"
             "1000;B-17;;Cows;3/14/2021;\n"     # tag unchanged, name blank (kept), class and born new
             "#1001;C-2;Rosie;heifer;2023;bad foot\n"
             "1002;;;;;\n")
    p = preview(app, h, sheet).json()
    assert set(p["columns"]) == {"collar", "tag", "name", "class", "born", "notes"}
    rows = {r["collar"]: r for r in p["rows"]}
    assert rows[1000]["changes"] == {"class": ["", "cow"], "born": ["", "2021-03-14"]}
    assert rows[1001]["changes"]["name"] == ["", "Rosie"] and rows[1001]["values"]["born"] == "2023-01-01"
    assert rows[1002]["changes"] == {} and (p["changed"], p["unchanged"], p["errors"]) == (2, 1, 0)
    assert collars(app, h)[1001]["name"] == "#1001"  # a preview stores nothing
    good = [{"collar": r["collar"], **r["values"]} for r in p["rows"] if r["changes"]]
    assert app.post("/api/herd/import", headers=h, json={"rows": good}).status_code == 200
    c = collars(app, h)
    assert c[1000]["name"] == "Daisy" and c[1001]["name"] == "Rosie"
    row = next(r for r in herd_csv(app, h) if r["collar"] == "1001")
    assert (row["tag"], row["class"], row["born"], row["notes"]) == ("C-2", "heifer", "2023-01-01", "bad foot")
    # One unknown collar and nothing is written.
    r = app.post("/api/herd/import", headers=h, json={"rows": [{"collar": 1002, "name": "Bess"}, {"collar": 4040, "name": "X"}]})
    assert r.status_code == 422 and collars(app, h)[1002]["name"] == "#1002"


def test_problem_rows_are_named_and_files_without_a_collar_column_are_refused(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.status(1001, T0))
    app.post("/api/collars/1001", headers=h, json={"retired": True, "retired_reason": "died"})
    p = preview(app, h, "collar,name,born,class\n1000,Daisy,someday,cow\n1000,Dup,,\n1001,Ghost,,\n9999,Nobody,,\nabc,X,,yak\n").json()
    errors = {r["line"]: r["errors"] for r in p["rows"]}
    assert any("not a date" in e for e in errors[2])
    assert any("also on line 2" in e for e in errors[3])
    assert any("is retired" in e for e in errors[4])
    assert any("no collar #9999" in e for e in errors[5])
    assert any("not a collar number" in e for e in errors[6])
    assert p["errors"] == 5
    r = preview(app, h, "name,tag\nDaisy,B-17\n")
    assert r.status_code == 422 and "collar" in r.json()["detail"]
    # Windows-1252 from an old spreadsheet still reads.
    assert preview(app, h, "collar,name\n1000,Ña\n".encode("cp1252")).json()["rows"][0]["values"]["name"] == "Ña"


def test_a_spare_given_a_record_by_import_becomes_an_animal(app):
    h, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    app.post("/api/collars/1000", headers=h, json={"spare": True})
    p = preview(app, h, "collar,name\n1000,Bess\n").json()
    assert "shelf spare" in p["rows"][0]["notes"][0]
    app.post("/api/herd/import", headers=h, json={"rows": [{"collar": 1000, "name": "Bess"}]})
    assert not collars(app, h)[1000]["spare"]
