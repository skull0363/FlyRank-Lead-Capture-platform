from datetime import UTC, datetime


def utcnow() -> datetime:
    """The one way this codebase asks for the current time: timezone-aware, in UTC."""
    return datetime.now(UTC)
