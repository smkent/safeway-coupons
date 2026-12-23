from __future__ import annotations

import json
from functools import partial
from typing import TYPE_CHECKING, Any
from unittest.mock import PropertyMock, patch
from urllib.parse import quote

import pytest

from safeway_coupons.brands import Brand
from safeway_coupons.browser import BrowserSession

if TYPE_CHECKING:
    from collections.abc import Iterator

    from patchright.sync_api import Route

    from tests.utils import CapLogHelper, MainRunner

    from .conftest import MockSite


SITE_URL = f"{Brand.Safeway.origin}/"
USERINFO_URL = f"{SITE_URL}bin/safeway/unified/userinfo"
REFRESH_URL = (
    "https://ciam.albertsons.com/api/v1/sessions/me/lifecycle/refresh"
)


@pytest.fixture(autouse=True)
def default_timeout() -> Iterator[PropertyMock]:
    with patch.object(
        BrowserSession, "timeout_ms", PropertyMock(return_value=2_000)
    ) as obj:
        yield obj


def serve_home_page(
    mock_site: MockSite,
    *,
    greeting: str = "Sign in",
    responses: dict[str, tuple[int, Any]],
) -> None:
    def _page(route: Route) -> None:
        cookies = {
            "SWY_SHARED_SESSION": {"accessToken": "pk_thunder"},
            "SWY_SHARED_SESSION_INFO": {"info": {"J4U": {"storeId": "1234"}}},
        }
        script_lines = [
            f"document.cookie = '{name}={quote(json.dumps(value))}; path=/;'"
            for name, value in cookies.items()
        ]
        script_lines += [f"fetch('{url}');" for url in responses]
        script = "\n".join(script_lines)
        body = (
            "<html><body>\n"
            '<a role="button" aria-label="Account menu" href="#">'
            f'<span class="user-greeting">{greeting}</span></a>\n'
            f"<script>\n"
            f"{script}\n"
            "</script>\n"
            "</body></html>"
        )
        return route.fulfill(
            content_type="text/html",
            body=body,
        )

    mock_site.handlers[SITE_URL] = _page

    def _json_response(route: Route, status: int, body: Any) -> None:
        return route.fulfill(
            status=status,
            json=body,
            headers={"access-control-allow-origin": "*"},
        )

    for url, (status, body) in responses.items():
        mock_site.handlers[url] = partial(
            _json_response, status=status, body=body
        )


@pytest.mark.usefixtures("accounts_toml")
@pytest.mark.parametrize(
    ("greeting", "responses"),
    [
        pytest.param("Ness", {}, id="greeting"),
        pytest.param(
            "Sign in", {USERINFO_URL: (200, {"userType": "R"})}, id="userinfo"
        ),
        pytest.param(
            "Sign in", {REFRESH_URL: (200, {"status": "ACTIVE"})}, id="refresh"
        ),
    ],
)
def test_signed_in(
    main_runner: MainRunner,
    caplog_helper: CapLogHelper,
    mock_site: MockSite,
    greeting: str,
    responses: dict[str, tuple[int, Any]],
) -> None:
    serve_home_page(mock_site, greeting=greeting, responses=responses)
    main_runner("-a", "ness", "--login-only", "--verbose")
    assert caplog_helper.records("Already signed in")
    assert not caplog_helper.match_records("differs from configured username")


@pytest.mark.usefixtures("accounts_toml")
@pytest.mark.parametrize(
    "responses",
    [
        pytest.param(
            {
                USERINFO_URL: (
                    200,
                    {"userType": "R", "email": "paula@twoson.example"},
                )
            },
            id="userinfo",
        ),
        pytest.param(
            {
                REFRESH_URL: (
                    200,
                    {"status": "ACTIVE", "login": "paula@twoson.example"},
                )
            },
            id="refresh",
        ),
    ],
)
def test_signed_in_username_mismatch(
    main_runner: MainRunner,
    caplog_helper: CapLogHelper,
    mock_site: MockSite,
    responses: dict[str, tuple[int, Any]],
) -> None:
    serve_home_page(mock_site, responses=responses)
    main_runner("-a", "ness", "--login-only", "--verbose")
    assert caplog_helper.records("Already signed in")
    assert caplog_helper.records(
        "Signed in user email paula@twoson.example"
        " differs from configured username ness@onett.example"
    )


@pytest.mark.usefixtures("accounts_toml")
@pytest.mark.parametrize(
    "responses",
    [
        pytest.param({}, id="no_responses"),
        pytest.param({USERINFO_URL: (200, {"userType": "G"})}, id="guest"),
        pytest.param({USERINFO_URL: (200, ["unexpected"])}, id="unexpected"),
        pytest.param(
            {REFRESH_URL: (404, {"errorCode": "E0000007"})}, id="no_session"
        ),
    ],
)
def test_not_signed_in(
    main_runner: MainRunner,
    caplog_helper: CapLogHelper,
    mock_site: MockSite,
    responses: dict[str, tuple[int, Any]],
) -> None:
    serve_home_page(mock_site, responses=responses)
    main_runner("-a", "ness", "--login-only", "--pretend", match=1)
    assert not caplog_helper.records("Already signed in")
    assert caplog_helper.match_records("not signed in")
