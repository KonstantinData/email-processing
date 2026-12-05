from __future__ import annotations

import smtplib
from email.message import EmailMessage

from src.config import SMTPConfig


class SmtpClient:
    def __init__(self, config: SMTPConfig) -> None:
        self.config = config

    def send_mail(self, to_addresses: list[str], subject: str, body: str) -> None:
        if not self.config.host:
            raise ValueError("SMTP_HOST fehlt.")
        if not self.config.sender:
            raise ValueError("SMTP_FROM fehlt.")

        msg = EmailMessage()
        msg["From"] = self.config.sender
        msg["To"] = ", ".join(to_addresses)
        msg["Subject"] = subject
        msg.set_content(body)

        with smtplib.SMTP(self.config.host, self.config.port, timeout=20) as smtp:
            if self.config.use_tls:
                smtp.starttls()
            if self.config.username:
                smtp.login(self.config.username, self.config.password)
            smtp.send_message(msg)

