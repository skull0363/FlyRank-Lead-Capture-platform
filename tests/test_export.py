import csv
import io

from tests.conftest import submit


def test_csv_export_neutralises_formulas(client, owner, widget):
    submit(client, widget["public_key"], {"name": "=1+1", "email": "ada@example.com"})
    submit(client, widget["public_key"], {"name": "@SUM(A1)", "email": "bob@example.com"})
    r = client.get("/dashboard/submissions.csv", headers=owner)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"] == 'attachment; filename="leads.csv"'
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0] == ["created_at", "widget", "name", "email", "country", "city", "origin"]
    names = sorted(row[2] for row in rows[1:])
    assert names == ["'=1+1", "'@SUM(A1)"]
