from __future__ import annotations

from dataclasses import dataclass

from ..config import get_settings


@dataclass(frozen=True)
class SecurityEmail:
    recipient: str
    subject: str
    reset_url: str


_fake_outbox: list[SecurityEmail] = []


def send_password_reset(recipient: str, reset_url: str) -> bool:
    mode = get_settings().security_email_delivery_mode
    if mode == "fake":
        _fake_outbox.append(SecurityEmail(recipient=recipient, subject="Reset your Digital Kids password", reset_url=reset_url))
        return True
    return False


def drain_fake_outbox() -> list[SecurityEmail]:
    messages = list(_fake_outbox)
    _fake_outbox.clear()
    return messages
