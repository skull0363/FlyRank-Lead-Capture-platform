from datetime import date, datetime

from pydantic import BaseModel


class SubmissionOut(BaseModel):
    """An allow-list: only these fields ever leave the server."""

    id: str
    widget_id: str
    widget_title: str
    widget_deleted: bool
    data: dict[str, str]
    country: str | None
    city: str | None
    geo_source: str | None
    origin: str | None
    is_spam: bool
    spam_reason: str | None
    created_at: datetime


class SubmissionPage(BaseModel):
    items: list[SubmissionOut]
    next_cursor: str | None


class DailyCount(BaseModel):
    date: date
    leads: int


class WidgetCount(BaseModel):
    widget_id: str
    title: str
    leads: int


class CountryCount(BaseModel):
    country: str
    leads: int


class StatsOut(BaseModel):
    days: int
    leads: int
    spam_blocked: int
    failed_notifications: int
    daily: list[DailyCount]
    by_widget: list[WidgetCount]
    by_country: list[CountryCount]
