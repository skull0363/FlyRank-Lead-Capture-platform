from tests.conftest import DEFAULT_FIELDS, SHOP


def test_loader_is_short_cached_and_points_at_the_hashed_bundle(app, client):
    r = client.get("/v1/loader.js")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/javascript")
    assert r.headers["cache-control"] == "public, max-age=300"
    bundle_url = f"http://localhost:8000/v1/widget.{app.state.bundle.hash}.js"
    assert f'"{bundle_url}"' in r.text  # inserted with json.dumps: a quoted JS string
    assert "data-widget-key" in r.text


def test_current_bundle_is_cached_forever_and_old_hashes_are_gone(app, client):
    r = client.get(f"/v1/widget.{app.state.bundle.hash}.js")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert b"__leadCaptureQueue" in r.content
    assert client.get("/v1/widget.000000000000.js").status_code == 404


def test_bundle_hash_follows_the_content(tmp_path):
    from app.services.bundle import WidgetBundle

    source = tmp_path / "widget.js"
    source.write_text("console.log(1)")
    first = WidgetBundle.load(source).hash
    source.write_text("console.log(2)")
    assert WidgetBundle.load(source).hash != first


def test_config_etag_revalidation(client, owner, widget):
    url = f"/v1/w/{widget['public_key']}/config"
    r = client.get(url, headers={"Origin": SHOP})
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=60"
    etag = r.headers["etag"]
    assert r.json()["fields"][1]["label"] == "Email"
    assert "public_key" not in r.json() and "allowed_origins" not in r.json()

    same = client.get(url, headers={"If-None-Match": etag})
    assert same.status_code == 304 and same.content == b""

    client.put(
        f"/widgets/{widget['id']}",
        headers=owner,
        json={"type": "signup", "title": "Changed", "fields": DEFAULT_FIELDS, "allowed_origins": [SHOP]},
    )
    changed = client.get(url, headers={"If-None-Match": etag})
    assert changed.status_code == 200 and changed.headers["etag"] != etag
