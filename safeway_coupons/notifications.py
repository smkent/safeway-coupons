from __future__ import annotations

import logging
import mimetypes
import os
import subprocess
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, field
from email.message import EmailMessage
from functools import cached_property
from typing import TYPE_CHECKING

from .console import log
from .models.safeway.offers import OfferType

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from .account import Account
    from .errors import Error
    from .models.safeway.offers import Offer


@dataclass
class NotificationDestination(ABC):
    dry_run: bool = field(default=True, kw_only=True)

    def send(self, notification: Notification) -> None:
        if log.isEnabledFor(logging.DEBUG):
            log.debug(">>>>>> Notification: %s", notification.title)
            log.debug("%s", notification.message)
            log.debug("<<<<<<")
        self._send(notification)

    @abstractmethod
    def _send(self, notification: Notification) -> None: ...


@dataclass
class EmailDestination(NotificationDestination):
    sendmail_path: Sequence[str] = ()

    def _send(self, notification: Notification) -> None:
        notify_email = notification.account.notify_email
        recipient = (
            notify_email.to if notify_email else None
        ) or notification.account.username
        sender = (
            notify_email.mail_from if notify_email else None
        ) or notification.account.username
        msg = EmailMessage()
        msg["To"] = recipient
        msg["From"] = sender
        msg["Subject"] = notification.title
        msg.set_content(notification.message)
        log.debug(
            ">>>>>> %s email to: %s",
            "Would send" if self.dry_run else "Sending",
            recipient,
        )
        log.debug("%s", msg.as_string().strip())
        if attachments := notification.attachments:
            log.debug(">>>>>> Attachments (%d):", len(attachments))
            log.debug("%s", os.linesep.join(f"  {a}" for a in attachments))
        log.debug("<<<<<<")
        if self.dry_run:
            return
        for attachment in notification.attachments:
            mt = mimetypes.guess_type(attachment.name)[0]
            main, sub = (
                mt.split("/", 1) if mt else ("application", "octet-stream")
            )
            msg.add_attachment(
                attachment.read_bytes(),
                filename=attachment.name,
                maintype=main,
                subtype=sub,
            )
        p = subprocess.Popen(  # noqa: S603
            [*self.sendmail_path, "-f", str(sender), "-t"],
            stdin=subprocess.PIPE,
        )
        p.communicate(bytes(msg.as_string(), "UTF-8"))


@dataclass
class Notification(ABC):
    account: Account = field(kw_only=True)
    error: Error | None = field(default=None, kw_only=True)
    attachments: Sequence[Path] = field(default_factory=list, kw_only=True)

    def __post_init__(self) -> None:
        if self.error and self.error.attachments:
            self.attachments = (
                *(self.attachments or []),
                *self.error.attachments,
            )

    @property
    @abstractmethod
    def title(self) -> str: ...

    @property
    @abstractmethod
    def message(self) -> str: ...


@dataclass
class ResultsNotification(Notification):
    offers: Sequence[Offer] = ()

    @cached_property
    def title(self) -> str:
        prefix = f"{self.account.brand.display_name} coupons:"
        if self.error:
            return f"{prefix} {self.error.__class__.__name__} error"
        return f"{prefix} {len(self.offers)} clipped"

    @cached_property
    def message(self) -> str:
        mail_message: list[str] = [
            (
                f"{self.account.brand.display_name} account:"
                f" {self.account.username}"
            )
        ]
        if self.error:
            mail_message += [
                f"Error: {self.error}",
            ]
            if self.offers:
                mail_message += ["Clipped coupons:", ""] + [
                    str(offer) for offer in self.offers
                ]
        else:
            mail_message += [
                f"Clipped {len(self.offers)} total:",
            ]
            for offer_type, offers_this_type in self.offers_by_type.items():
                mail_message.append(
                    f"    {offer_type}: {len(offers_this_type)} coupons"
                )
        return os.linesep.join(mail_message)

    @property
    def offers_by_type(self) -> dict[str, Sequence[Offer]]:
        offers_by_type = defaultdict(list)
        for offer in self.offers:
            offers_by_type[
                offer.offer_pgm.name
                if isinstance(offer.offer_pgm, OfferType)
                else offer.offer_pgm
            ].append(offer)
        return offers_by_type
