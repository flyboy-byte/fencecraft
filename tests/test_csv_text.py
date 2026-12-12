"""User text is text in every spreadsheet export, including archived grazing records."""
import csv
import io

import pytest

from engine.db import set_ranch_clock
from test_engine import T0, Feed, app, login, square  # noqa: F401


@pytest.mark.parametrize("text", ['=1+1', '+SUM(1,2)', '-1+2', '@SUM(1,2)', 'North, "old"\nfield'])
def test_grazing_export_protects_names_and_notes_without_changing_records(app, text):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0))
    pad = app.post('/api/paddocks', headers=headers,
                   json={'name': text, 'inclusion': square()}).json()['id']
    assert app.post(f'/api/paddocks/{pad}/notes', headers=headers, json={'notes': text}).is_success
    version = app.post(f'/api/paddocks/{pad}/send', headers=headers,
                       json={'accept_warnings': True}).json()['version']
    feed.send(feed.status(1000, T0 + 600, fence=version))
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, T0 + 3600, paused=True)
    assert app.delete(f'/api/paddocks/{pad}', headers=headers).status_code == 204
    expected = "'" + text if text.startswith(('=', '+', '-', '@')) else text
    for suffix in ('', f'?paddock={pad}'):
        response = app.get('/api/export/grazing.csv' + suffix, headers=headers)
        assert response.status_code == 200
        rows = list(csv.DictReader(io.StringIO(response.text)))
        assert len(rows) == 1
        assert rows[0]['paddock'] == expected and rows[0]['notes'] == expected
        assert rows[0]['animals_reporting'] == '1'
        assert float(rows[0]['acres']) > 0
    detail = app.get(f'/api/paddocks/{pad}', headers=headers).json()
    assert detail['name'] == text and detail['notes'] == text


@pytest.mark.parametrize("value", ["", "North", "2", -106.9, 0, None])
def test_csv_cell_preserves_ordinary_text_and_numeric_cells(value):
    from engine.exports import csv_cell
    assert csv_cell(value) == value


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@", "\t", "\r", "\n"])
def test_csv_cell_marks_formula_and_control_prefixes_as_text(prefix):
    from engine.exports import csv_cell
    assert csv_cell(prefix + "1+1") == "'" + prefix + "1+1"


def test_streaming_exports_keep_protecting_animal_names_and_numeric_longitudes(app):
    headers, feed = login(app), Feed(app)
    feed.send(feed.status(1000, T0), feed.event(1000, T0 + 1, 1, 1))
    assert app.post('/api/collars/1000', headers=headers, json={'name': '=1+1'}).is_success
    with app.app.state.db.connection() as conn:
        set_ranch_clock(conn, T0 + 3600, paused=True)
    for resource, field in [('reports', 'name'), ('events', 'collar')]:
        response = app.get(f'/api/export/{resource}.csv', headers=headers)
        assert response.status_code == 200
        rows = list(csv.DictReader(io.StringIO(response.text)))
        assert rows and rows[0][field] == "'=1+1"
        assert float(rows[0]['lon']) < 0  # numeric negatives must remain numeric, not apostrophe-prefixed strings
