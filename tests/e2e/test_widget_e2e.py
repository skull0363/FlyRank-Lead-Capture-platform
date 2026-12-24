"""Real browser, real servers: the widget renders on another origin and a lead arrives.

Needs Chromium once: `playwright install chromium`. Run with `pytest -m e2e` (add --headed to watch).
"""

import os
import subprocess
import sys
import time

import httpx
import pytest

from tests.conftest import wipe_tables

pytestmark = pytest.mark.e2e

API = "http://localhost:8000"
SITE = "http://localhost:5500"
CREDS = {"email": "e2e@example.com", "password": "e2e-password-123"}


def wait_until_up(url: str, timeout: float = 15) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if httpx.get(url, timeout=1).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"{url} did not start")


@pytest.fixture(scope="module")
def servers(migrated, tmp_path_factory):
    site_dir = tmp_path_factory.mktemp("customer_site")
    env = {**os.environ, "PUBLIC_BASE_URL": API}  # DATABASE_URL already points at the test DB
    procs = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000"], env=env),
        subprocess.Popen([sys.executable, "-m", "http.server", "5500"], cwd=site_dir),
    ]
    try:
        wait_until_up(f"{API}/healthz")
        wait_until_up(f"{SITE}/")
        yield site_dir
    finally:
        for p in procs:
            p.terminate()
            p.wait(timeout=10)
        wipe_tables()


@pytest.fixture(scope="module")
def embedded(servers):
    """A tenant, a widget allowed on the customer site, and a page with its snippet."""
    with httpx.Client(base_url=API) as api:
        api.post("/auth/register", json={"name": "E2E", **CREDS}).raise_for_status()
        token = api.post("/auth/token", json=CREDS).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        widget = api.post(
            "/widgets",
            headers=headers,
            json={
                "type": "signup",
                "title": "E2E newsletter",
                "allowed_origins": [SITE],
                "display_options": {"success_message": "Welcome aboard!"},
                "fields": [{"name": "email", "label": "Email", "type": "email", "required": True}],
            },
        ).json()
    (servers / "index.html").write_text(
        f"<!doctype html><html><body><h1>Customer page</h1>{widget['snippet']}</body></html>"
    )
    return {"widget": widget, "headers": headers}


def test_widget_to_dashboard(page, embedded):
    # 1. A visitor on the customer's site: the widget renders and submits cross-origin.
    page.goto(f"{SITE}/index.html")
    page.wait_for_selector("input[name=email]")  # Playwright's CSS selectors pierce open shadow roots
    page.fill("input[name=email]", "browser@example.com")
    page.wait_for_timeout(1600)  # a human takes longer than the 1.5 s time trap
    page.click("button[type=submit]")
    page.wait_for_selector("text=Welcome aboard!")

    items = httpx.get(f"{API}/dashboard/submissions", headers=embedded["headers"]).json()["items"]
    assert [(i["data"]["email"], i["origin"], i["is_spam"]) for i in items] == [
        ("browser@example.com", SITE, False)
    ]

    # 2. The owner logs in to the dashboard and sees the lead.
    page.goto(f"{API}/app/#/login")
    page.fill("input[name=email]", CREDS["email"])
    page.fill("input[name=password]", CREDS["password"])
    page.click("button:has-text('Log in')")
    page.wait_for_selector("text=Leads (30 days)")
    page.goto(f"{API}/app/#/submissions")
    page.wait_for_selector("text=browser@example.com")
