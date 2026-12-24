MIN_HUMAN_MS = 1_500


def spam_reason(hp: str | None, elapsed_ms: int | None) -> str | None:
    """Return why a submission looks automated, or None if it looks human."""
    if hp:
        return "honeypot"
    if elapsed_ms is not None and elapsed_ms < MIN_HUMAN_MS:
        return "too_fast"
    return None
