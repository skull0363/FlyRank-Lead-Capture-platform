import logging
import smtplib
from email.message import EmailMessage
from typing import Protocol

log = logging.getLogger(__name__)


class Notifier(Protocol):
    def send_confirmation(self, to: str, widget_title: str) -> None:  # raises on failure
        ...


class LogNotifier:
    """Writes the email to the log instead of sending it. The default for local runs."""

    def __init__(self, force_failure: bool = False):
        self.force_failure = force_failure

    def send_confirmation(self, to: str, widget_title: str) -> None:
        if self.force_failure:
            raise RuntimeError("FORCE_EMAIL_FAILURE is set")
        log.info("confirmation email to %s for %r", to, widget_title)


class SmtpNotifier:
    """Sends real email, e.g. to Mailpit on localhost:1025 during development."""

    def __init__(self, host: str, port: int, sender: str, force_failure: bool = False):
        self.host, self.port, self.sender = host, port, sender
        self.force_failure = force_failure

    def send_confirmation(self, to: str, widget_title: str) -> None:
        if self.force_failure:
            raise RuntimeError("FORCE_EMAIL_FAILURE is set")
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = to
        message["Subject"] = f"Thanks for signing up: {widget_title}"
        message.set_content("We received your details and will be in touch soon.")
        with smtplib.SMTP(self.host, self.port, timeout=10) as smtp:
            smtp.send_message(message)


def build_notifier(settings) -> Notifier:
    if settings.notifier == "smtp":
        return SmtpNotifier(settings.smtp_host, settings.smtp_port, settings.mail_from,
                            settings.force_email_failure)
    return LogNotifier(settings.force_email_failure)
