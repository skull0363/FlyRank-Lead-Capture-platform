from datetime import timedelta

from app.clock import utcnow
from app.models import Submission
from tests.conftest import submit


def add_rows(db, widget_id, tenant_id, n, *, start=None, step=timedelta(minutes=1), **fields):
    start = start or utcnow() - timedelta(days=1)
    for i in range(n):
        db.add(
            Submission(
                tenant_id=tenant_id,
                widget_id=widget_id,
                data={"email": f"u{i}@example.com"},
                created_at=start + i * step,
                **fields,
            )
        )
    db.commit()


def tenant_of(client, owner):
    return client.get("/auth/me", headers=owner).json()["id"]


def test_keyset_pagination_is_complete_and_stable(client, owner, widget, db):
    add_rows(db, widget["id"], tenant_of(client, owner), 120)
    seen, sizes, cursor = [], [], None
    while True:
        url = "/dashboard/submissions?limit=50" + (f"&cursor={cursor}" if cursor else "")
        page = client.get(url, headers=owner).json()
        sizes.append(len(page["items"]))
        seen += [i["id"] for i in page["items"]]
        if len(sizes) == 1:  # a new lead arrives while the owner reads page 1
            submit(client, widget["public_key"])
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert sizes == [50, 50, 20]
    assert len(seen) == len(set(seen)) == 120


def test_pages_are_newest_first(client, owner, widget, db):
    add_rows(db, widget["id"], tenant_of(client, owner), 3)
    items = client.get("/dashboard/submissions", headers=owner).json()["items"]
    stamps = [i["created_at"] for i in items]
    assert stamps == sorted(stamps, reverse=True)


def test_bad_cursor_and_bad_limit(client, owner):
    r = client.get("/dashboard/submissions?cursor=garbage!!", headers=owner)
    assert (r.status_code, r.json()["error"]["code"]) == (400, "invalid_cursor")
    assert client.get("/dashboard/submissions?limit=101", headers=owner).status_code == 422
    assert client.get("/dashboard/submissions?limit=0", headers=owner).status_code == 422


def test_responses_are_an_allow_list(client, owner, widget):
    submit(client, widget["public_key"])
    [item] = client.get("/dashboard/submissions", headers=owner).json()["items"]
    assert set(item) == {
        "id",
        "widget_id",
        "widget_title",
        "widget_deleted",
        "data",
        "country",
        "city",
        "geo_source",
        "origin",
        "is_spam",
        "spam_reason",
        "created_at",
    }


def test_stats_fill_empty_days_and_split_spam(client, owner, widget, db):
    tid = tenant_of(client, owner)
    today = utcnow().replace(hour=12, minute=0, second=0, microsecond=0)
    add_rows(db, widget["id"], tid, 2, start=today - timedelta(days=2))
    add_rows(db, widget["id"], tid, 1, start=today, country="Portugal")
    add_rows(db, widget["id"], tid, 1, start=today, is_spam=True, spam_reason="honeypot")
    stats = client.get("/dashboard/stats?days=3", headers=owner).json()
    assert [d["leads"] for d in stats["daily"]] == [2, 0, 1]  # the empty middle day is present
    assert (stats["leads"], stats["spam_blocked"]) == (3, 1)
    assert stats["by_widget"] == [{"widget_id": widget["id"], "title": widget["title"], "leads": 3}]
    assert {c["country"]: c["leads"] for c in stats["by_country"]} == {"Unknown": 2, "Portugal": 1}


def test_stats_days_bounds(client, owner):
    assert client.get("/dashboard/stats?days=0", headers=owner).status_code == 422
    assert client.get("/dashboard/stats?days=366", headers=owner).status_code == 422
