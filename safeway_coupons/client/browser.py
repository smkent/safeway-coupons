from __future__ import annotations

import itertools
import json
import re
import sys
import tempfile
import time
import urllib
import urllib.parse
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import dataclass, field
from functools import cached_property, partial
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Self

from patchright.sync_api import Error as PlaywrightError
from patchright.sync_api import TimeoutError as PlaywrightTimeoutError
from patchright.sync_api import expect
from rich.prompt import IntPrompt, Prompt
from rich.text import Text

from safeway_coupons.browser import BrowserSession
from safeway_coupons.console import log
from safeway_coupons.errors import (
    BrowserSessionError,
    MultiFactorAuthenticationRequired,
    NotSignedIn,
    PasswordAuthenticationFailure,
)
from safeway_coupons.models.safeway.auth import (
    AuthErrorResponse,
    AuthResponse,
    SessionResponse,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping

    from patchright.sync_api import Cookie, Frame, Locator, Page, Response

    from safeway_coupons.account import Account


@dataclass
class SafewayBrowserSession(BrowserSession):
    account: Account

    STATE_FILE_BASE: ClassVar[dict[str, Any]] = {"_version": 1}
    # Non-blank greeting not starting with "Sign in", ignoring leading symbols
    SIGNED_IN_GREETING = re.compile(r"^(?!\W*sign in\b)\s*\S", re.IGNORECASE)

    _signed_in: bool | None = field(default=None, kw_only=True, init=False)

    def __post_init__(self) -> None:
        super().__post_init__()

    @property
    def site_url(self) -> str:
        return f"{self.account.brand.origin}/"

    def __enter__(self) -> Self:
        @contextmanager
        def _cleanup_on_error() -> Generator[None]:
            with ExitStack() as stack:
                stack.push(self)
                yield
                stack.pop_all()

        super().__enter__()
        with _cleanup_on_error():
            self.load_site_home()
        return self

    @property
    def cookies(self) -> Mapping[str, Cookie]:
        return {c["name"]: c for c in self.page.context.cookies(self.site_url)}

    def load_site_home(self) -> None:
        self.page.goto(self.site_url)
        # Wait out any initial reloads by waiting for the account button
        self._account_button.wait_for(state="attached")
        self.page.wait_for_load_state("load")

    @cached_property
    def state_subdir(self) -> Path:
        return self.account.state_subdir / f"browser-{self.channel.lower()}"

    @property
    def state(self) -> dict[str, Any]:
        state_file = self.state_dir / "state.json"
        if not state_file.is_file():
            return self.STATE_FILE_BASE.copy()
        return json.loads(state_file.read_text())

    @state.setter
    def state(self, value: dict[str, Any]) -> None:
        new_value = self.STATE_FILE_BASE | value
        state_file = self.place_state_file("state.json")
        with tempfile.TemporaryDirectory(dir=state_file.parent) as td:
            tf = Path(td) / state_file.name
            with tf.open("w") as file:
                json.dump(new_value, fp=file, indent=4)
            tf.replace(state_file)
        log.debug("Wrote state file: %s", state_file)

    def _page_dismiss_modal(
        self, modal: Locator, name: str, pattern: re.Pattern
    ) -> None:
        log.info("Dismissing %s", name)
        self._click_to_reload(modal.get_by_role("button", name=pattern))

    def _page_log_navigation(self, frame: Frame) -> None:
        if frame == self.page.main_frame:
            log.debug("Navigated: %s", frame.url)

    def _page_handle_response(self, response: Response) -> None:
        if response.request.resource_type not in {"xhr", "fetch"}:
            return
        url = urllib.parse.urlsplit(response.url)

        # Log API responses
        if url.netloc == self.account.brand.host or re.search(
            r"albertsons|okta|ciam", url.netloc
        ):
            log.debug(
                "Response: %d %s %s%s",
                response.status,
                response.request.method,
                url.netloc,
                url.path,
            )

        # Check session responses
        if model := SessionResponse.model_from_path(url.path):
            with suppress(PlaywrightError, ValueError):
                if not response.ok or not (
                    (
                        session_data := model.model_validate(response.json())
                    ).signed_in
                ):
                    log.debug(
                        "Signed out state found in response: %s", url.path
                    )
                else:
                    log.debug("Signed in user found in response: %s", url.path)
                    if (
                        (sign_in_email := session_data.sign_in_email)
                        and sign_in_email.strip().lower()
                        != self.account.username.strip().lower()
                    ):
                        log.warning(
                            "Signed in user email %s"
                            " differs from configured username %s",
                            sign_in_email,
                            self.account.username,
                        )
                    self.signed_in = True

    @cached_property
    def page(self) -> Page:
        page = super().page
        page.on("framenavigated", self._page_log_navigation)
        page.on("response", self._page_handle_response)
        page.add_locator_handler(
            page.get_by_role("region", name="Cookie banner"),
            partial(
                self._page_dismiss_modal,
                name="cookie banner",
                pattern=re.compile(r"necessary only", re.IGNORECASE),
            ),
        )
        page.add_locator_handler(
            page.get_by_role("dialog", name="Verify 180 Days Modal"),
            partial(
                self._page_dismiss_modal,
                name="personal info confirmation modal",
                pattern=re.compile(r"^close$", re.IGNORECASE),
            ),
        )
        return page

    @property
    def signed_in(self) -> bool | None:
        if (
            self._signed_in is None
            and "SWY_SHARED_SESSION" not in self.cookies
        ):
            log.debug("No existing session cookie found")
            self._signed_in = False
        return self._signed_in

    @signed_in.setter
    def signed_in(self, value: bool | None) -> None:
        if value is True and "SWY_SHARED_SESSION" not in self.cookies:
            log.warning(
                "SWY_SHARED_SESSION cookie is missing,"
                " ignoring detected signed in session"
            )
            return
        self._signed_in = value

    def _click_to_reload(self, button: Locator) -> None:
        with (
            ExitStack() as stack,
            self.page.expect_navigation(
                wait_until="commit", timeout=self.short_timeout_ms
            ),
        ):
            button.click(no_wait_after=True)
            # Preserve click failures but prevent navigation timeouts from
            # stopping a triggering handler
            stack.enter_context(suppress(PlaywrightTimeoutError))

    @property
    def _account_button(self) -> Locator:
        return self.page.get_by_role(
            "button", name=re.compile(r"^account menu$", re.IGNORECASE)
        )

    def check_signed_in(self, *, wait: bool = False) -> bool:
        greeting = self._account_button.locator(".user-greeting")
        greeting.wait_for()
        self.page.wait_for_load_state("load")
        greeting_text = greeting.filter(has_text=self.SIGNED_IN_GREETING)
        timeout = (self.timeout_ms if wait else self.micro_timeout_ms) / 1000
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.signed_in is True:
                break
            with suppress(PlaywrightTimeoutError):
                greeting_text.wait_for(timeout=self.micro_timeout_ms)
                self.signed_in = True
                break
        return self.signed_in or False

    def open_sign_in_modal(self) -> Locator | None:
        if not (panel := self.open_sign_in_panel()):
            return None
        panel.get_by_role(
            "button", name=re.compile(r"^sign in$", re.IGNORECASE)
        ).click()
        modal = self.page.get_by_role("dialog", name="Sign in modal")
        modal.wait_for()
        log.info("Sign in modal open")
        return modal

    def open_sign_in_panel(self) -> Locator | None:
        panel = self.page.get_by_role(
            "dialog", name=re.compile("account menu", re.IGNORECASE)
        )
        signed_in_menu = self.page.locator(".myaccount-flyout-wrapper")
        # Both menus are in the page, but only the open one is visible
        open_menu = panel.or_(signed_in_menu).filter(visible=True)
        timeout_ms = self.timeout_ms * 2
        deadline = time.monotonic() + timeout_ms / 1000
        for attempt in itertools.count(1):
            # Clicking again while a menu is open would be blocked by it
            if not open_menu.count():
                self._account_button.click()
            try:
                open_menu.first.wait_for(
                    timeout=min(
                        self.short_timeout_ms * attempt, timeout_ms / 4
                    )
                )
            except PlaywrightTimeoutError:
                if time.monotonic() >= deadline:
                    break
                log.info(
                    "Sign in panel didn't open, reloading page (attempt %d)",
                    attempt + 1,
                )
                self.load_site_home()
                continue
            if signed_in_menu.is_visible():
                log.debug("Account menu shows a signed in user")
                return None
            log.debug("Sign in panel open after attempt %d", attempt)
            return panel
        msg = f"Sign in panel did not open after {attempt} attempts"
        raise RuntimeError(msg)

    def restore_saved_device_id(self) -> None:
        try:
            cookie = self.cookies["SWY_SHARED_SESSION_INFO"]
            session_info = self.cookie_to_json(cookie)
        except (KeyError, ValueError):
            return
        if not (device_id := self.state.get("device_id")):
            return
        session_info.setdefault("info", {}).setdefault("COMMON", {})[
            "deviceId"
        ] = device_id
        self.cookie_from_json(cookie, session_info)
        self.page.context.add_cookies([{**cookie}])

    def sign_in(self, *, check: bool = False) -> None:
        if self.check_signed_in(wait=False):
            log.info("Already signed in")
            return
        if check:
            raise NotSignedIn(self.account)
        self.restore_saved_device_id()
        if modal := self.open_sign_in_modal():
            if not (
                (password_field := self.account.password)
                and (password := password_field.get_secret_value())
            ):
                raise BrowserSessionError(
                    message=(
                        f"Account {self.account.name} needs to sign in,"
                        " but has no password configured"
                    )
                )
            password_button = modal.get_by_role(
                "button", name="Sign in with password"
            )
            password_button.wait_for()
            self.enter_username(modal)
            password_button.click()
            log.info("Clicked Sign in with password")
            self.submit_password(modal, password)
        if not self.check_signed_in(wait=True):
            raise RuntimeError("Sign in did not complete")
        log.info("Signed in")

    def enter_username(self, modal: Locator) -> None:
        username_input = modal.get_by_role(
            "textbox", name="Email or mobile number"
        )
        if username_input.is_enabled():
            username_input.fill(self.account.username)
            return
        prefilled_username = username_input.input_value().strip()
        if prefilled_username.lower() == self.account.username.strip().lower():
            log.info("Sign in form already has this account's sign in name")
            return
        log.error(
            "Sign in form is prefilled with an unexpected sign in name"
            " (%s). To sign in as %s, delete this account's browser profile"
            " directory and run again: %s",
            prefilled_username,
            self.account.username,
            self.configured_profile_dir,
        )
        raise BrowserSessionError(
            message=(
                "Sign in form is prefilled with an unexpected sign in name"
                f" ({prefilled_username})"
            )
        )

    def submit_password(self, modal: Locator, password: str) -> None:
        modal.get_by_role("textbox", name="Password").fill(password)
        if len(password) < 8:
            log.warning(
                "%s account password is shorter than 8 characters."
                " Sign in will likely fail.",
                self.account.description,
            )
        with self.page.expect_response(
            lambda r: urllib.parse.urlsplit(r.url).path.endswith(
                "/csms/authn/factors/password/verify"
            )
        ) as verify:
            button = modal.get_by_role(
                "button", name=re.compile(r"^sign in$", re.IGNORECASE)
            )
            with suppress(PlaywrightTimeoutError, AssertionError):
                expect(button).to_be_enabled(timeout=self.micro_timeout_ms)
            if not button.is_enabled():
                raise RuntimeError("The sign in button is disabled")
            button.click()
            log.info("Clicked Sign in")

        if not verify.value.ok:
            log.error(
                "Password sign in failed (%s)",
                self.error_message(verify.value),
            )
            raise PasswordAuthenticationFailure(self.account)

        if not self.check_mfa_required(verify.value):
            return
        log.info(
            "%s requires multi-factor authentication",
            self.account.brand.display_name,
        )
        if not self.headless:
            input(
                "Complete multi-factor authentication in the browser window,"
                " then press Enter here to continue: "
            )
            if not self.check_signed_in(wait=True):
                raise RuntimeError(
                    "Multi-factor authentication was not completed"
                )
            return
        # Check before sending a code that nobody is there to enter
        if not sys.stdin.isatty():
            raise MultiFactorAuthenticationRequired(self.account)
        self.perform_mfa(modal)

    def select_mfa_method(self, modal: Locator) -> None:
        options = [
            radio.locator("xpath=ancestor::label[1]")
            for radio in modal.get_by_role("radio").all()
        ]
        if not options:
            raise RuntimeError("No multi-factor authentication methods found")
        labels = [option.inner_text().strip() for option in options]
        log.info("Multi-factor authentication methods:")
        for number, label in enumerate(labels, 1):
            log.info("  %d. %s", number, label)
        range_str = "1" if len(options) == 1 else f"1-{len(options)}"
        prompt_str = Text.assemble(
            "Choose a multi-factor authentication method ",
            Text(f"[{range_str}]", style="yellow bold"),
            " ",
            Text("(blank to cancel)", style="yellow dim"),
        )
        if not (
            choice := IntPrompt.ask(
                prompt_str,
                choices=[str(i) for i in range(1 + len(options))],
                show_choices=False,
                show_default=False,
                default=0,
            )
        ):
            raise RuntimeError("Multi-factor authentication was cancelled")
        options[choice - 1].click()
        log.info(
            "Using multi-factor authentication method: %s", labels[choice - 1]
        )

    def perform_mfa(self, modal: Locator, attempts: int = 3) -> None:
        def _factor_action(action: str) -> Callable[[Response], bool]:
            pattern = re.compile(rf"/csms/authn/factors/[^/]+/{action}$")
            return lambda r: bool(
                pattern.search(urllib.parse.urlsplit(r.url).path)
            )

        self.select_mfa_method(modal)
        with self.page.expect_response(_factor_action("send")) as send:
            modal.get_by_role(
                "button", name=re.compile(r"^continue$", re.IGNORECASE)
            ).click()
        if not send.value.ok:
            raise RuntimeError(
                "Sending multi-factor authentication code failed"
                f" ({send.value.status})"
            )
        code_box = modal.get_by_role("textbox", name="Enter Verification Code")
        code_box.wait_for()
        tries = 0
        while tries < attempts:
            prompt_str = Text.assemble(
                "Enter the 6-digit multi-factor authentication code ",
                Text("(blank to cancel)", style="yellow dim"),
            )
            if not (
                code := Prompt.ask(prompt_str, show_default=False, default="")
            ):
                raise RuntimeError("Multi-factor authentication was cancelled")
            if not re.fullmatch(r"\d{6}", code):
                log.info("The multi-factor authentication code is 6 digits")
                continue
            tries += 1
            code_box.fill(code)
            with self.page.expect_response(_factor_action("verify")) as verify:
                modal.get_by_role(
                    "button", name=re.compile(r"^sign in$", re.IGNORECASE)
                ).click(no_wait_after=True)
            if verify.value.ok:
                log.info("Multi-factor authentication succeeded")
                return
            log.error(
                "Multi-factor authentication code not accepted (%s)",
                self.error_message(verify.value),
            )
        raise RuntimeError(
            "Multi-factor authentication code not accepted"
            f" after {attempts} attempts"
        )

    @staticmethod
    def error_message(response: Response) -> str:
        try:
            body = AuthErrorResponse.model_validate(response.json())
        except Exception:  # noqa: BLE001
            body = AuthErrorResponse()
        return next(
            (e.message for e in body.errors if e.message),
            f"HTTP {response.status}",
        )

    @staticmethod
    def check_mfa_required(response: Response) -> bool:
        try:
            body = AuthResponse.model_validate(response.json())
        except Exception:  # noqa: BLE001
            # A successful sign in can reload the page before this is read
            return False
        return body.mfa_required
