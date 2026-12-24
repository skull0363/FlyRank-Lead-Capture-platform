"""Demo data: one tenant, two widgets, about 200 leads over 30 days.

Run with `python -m scripts.seed` (or `docker compose run --rm api python -m scripts.seed`).
Idempotent: if the demo tenant exists, it only rewrites customer_site/index.html.
"""

import random
from datetime import timedelta
from pathlib import Path

from app.clock import utcnow
from app.config import get_settings
from app.db import get_sessionmaker
from app.models import Submission, Tenant, Widget
from app.repositories import tenants as tenant_repo
from app.services.bundle import embed_snippet
from app.services.passwords import hash_password
from app.services.widgets import new_public_key

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-password-123"  # demo only: printed below and documented in the README
CUSTOMER_SITE = Path(__file__).resolve().parent.parent / "customer_site"
COUNTRIES = ["United Kingdom", "United States", "Germany", "India", "Brazil", None]
FIRST_NAMES = ["Ada", "Grace", "Alan", "Katherine", "Linus", "Margaret", "Tim", "Radia"]


def make_widgets(tenant: Tenant) -> list[Widget]:
    # 5500 is allowed; 5501 deliberately is not, for the "wrong website" demo.
    common = {"tenant_id": tenant.id, "version": 1, "allowed_origins": ["http://localhost:5500"]}
    newsletter = Widget(
        **common, public_key=new_public_key(), type="signup", title="Join the Acme newsletter",
        description="Weekly specials, no spam.", button_text="Sign me up",
        display_options={"theme": "light", "success_message": "You're on the list!"},
        fields=[{"name": "name", "label": "Your name", "type": "text", "required": False},
                {"name": "email", "label": "Email", "type": "email", "required": True}])
    cake = Widget(
        **common, public_key=new_public_key(), type="cta", title="Order a custom cake",
        description=None, button_text="Send request",
        display_options={"theme": "dark", "success_message": "Thanks! We'll reply within a day."},
        fields=[{"name": "email", "label": "Email", "type": "email", "required": True},
                {"name": "details", "label": "What would you like?", "type": "textarea", "required": True}])
    return [newsletter, cake]


def make_leads(tenant: Tenant, widgets: list[Widget], rng: random.Random) -> list[Submission]:
    now = utcnow()
    leads = []
    for i in range(200):
        widget = rng.choice(widgets)
        name = rng.choice(FIRST_NAMES)
        data = {"email": f"{name.lower()}.{i}@example.com"}
        if widget.type == "signup":
            data["name"] = name
        else:
            data["details"] = "A three-tier chocolate cake"
        spam = rng.random() < 0.06
        leads.append(Submission(
            tenant_id=tenant.id, widget_id=widget.id, data=data,
            country=None if spam else rng.choice(COUNTRIES),
            geo_source=None if spam else "ipapi_co", origin="http://localhost:5500",
            is_spam=spam, spam_reason=rng.choice(["honeypot", "too_fast"]) if spam else None,
            created_at=now - timedelta(days=rng.uniform(0, 29.9)),
            confirmation_sent_at=None if spam else now))
    return leads


def write_customer_page(widget: Widget) -> Path:
    template = (CUSTOMER_SITE / "index.template.html").read_text()
    page = CUSTOMER_SITE / "index.html"
    snippet = embed_snippet(get_settings().public_base_url, widget.public_key)
    page.write_text(template.replace("{{SNIPPET}}", snippet))
    return page


def main() -> None:
    with get_sessionmaker()() as session:
        tenant = tenant_repo.get_by_email(session, DEMO_EMAIL)
        if tenant is None:
            tenant = Tenant(name="Acme Bakery", email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
            session.add(tenant)
            session.flush()
            widgets = make_widgets(tenant)
            session.add_all(widgets)
            session.flush()
            session.add_all(make_leads(tenant, widgets, random.Random(42)))  # fixed seed: same data each run
            session.commit()
            print("Created the demo tenant, 2 widgets and 200 leads.")
        else:
            print("Demo tenant already exists; nothing new created.")
        newsletter = (session.query(Widget)
                      .filter_by(tenant_id=tenant.id, type="signup", deleted_at=None).first())
        if newsletter:
            print(f"Wrote {write_customer_page(newsletter)}")
    print(f"Log in at {get_settings().public_base_url}/app/ with {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
