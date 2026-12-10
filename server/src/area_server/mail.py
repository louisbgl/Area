"""Outgoing email. Locally, Mailpit catches every message (web UI on port 8025)."""

import asyncio
import os
import smtplib
from email.message import EmailMessage
from typing import Annotated, Protocol

from fastapi import Depends


class Mailer(Protocol):
    async def send(self, to: str, subject: str, body: str) -> None:
        """Raises `OSError` when the message can't be handed to the mail server."""


class SmtpMailer:
    def __init__(self, host: str, port: int, sender: str) -> None:
        self.host = host
        self.port = port
        self.sender = sender

    async def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        # smtplib blocks: keep it off the event loop
        await asyncio.to_thread(self._send, message)

    def _send(self, message: EmailMessage) -> None:
        with smtplib.SMTP(self.host, self.port, timeout=10) as smtp:
            smtp.send_message(message)


def get_mailer() -> Mailer:
    return SmtpMailer(
        os.getenv("SMTP_HOST", "localhost"),
        int(os.getenv("SMTP_PORT", "1025")),
        os.getenv("MAIL_FROM", "AREA <no-reply@area.localhost>"),
    )


MailerDep = Annotated[Mailer, Depends(get_mailer)]
