"""Send mail through Gmail SMTP with an app password (settings in .env)."""

from __future__ import annotations

import os
import smtplib
from collections.abc import Callable
from dataclasses import dataclass
from email.message import EmailMessage

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465  # SSL


class MailError(RuntimeError):
    pass


@dataclass(frozen=True)
class MailConfig:
    sender: str
    password: str
    recipients: tuple[str, ...]

    @classmethod
    def from_env(cls) -> MailConfig:
        from dotenv import load_dotenv

        load_dotenv()
        sender = os.environ.get("MAIL_FROM", "").strip()
        password = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
        recipients = tuple(a.strip() for a in os.environ.get("MAIL_TO", "").split(",") if a.strip())
        missing = [k for k, v in (("MAIL_FROM", sender), ("GMAIL_APP_PASSWORD", password),
                                  ("MAIL_TO", recipients)) if not v]
        if missing:
            raise MailError(f"missing in .env: {', '.join(missing)}")
        return cls(sender, password, recipients)


def send(msg: EmailMessage, config: MailConfig, *, to: tuple[str, ...] | None = None,
         smtp_factory: Callable[..., smtplib.SMTP] = smtplib.SMTP_SSL) -> None:
    """Send msg to `to` (default: the configured recipients)."""
    del msg["From"], msg["To"]
    msg["From"] = config.sender
    msg["To"] = ", ".join(to or config.recipients)
    try:
        with smtp_factory(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
            smtp.login(config.sender, config.password)
            smtp.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        raise MailError(f"sending mail failed: {exc}") from exc
