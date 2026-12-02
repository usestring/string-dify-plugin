"""Calls to the String Web Access API, shared by the provider and every tool."""

from __future__ import annotations

import ipaddress
import math
from typing import Any
from urllib.parse import urlsplit

import httpx

API_BASE_URL = "https://request.usestring.ai/v1"
USER_AGENT = "string-dify-plugin/0.0.1"

# Seconds to wait for each kind of call. A fetch of a slow page can take minutes, and String
# bills it whether or not the caller is still waiting, so a fetch gets the longest window the
# plugin runtime allows rather than a short one that throws away a page already paid for.
FETCH_TIMEOUT = 240.0
SEARCH_TIMEOUT = 120.0
JOB_TIMEOUT = 30.0
CONNECT_TIMEOUT = 10.0

MAX_URL_LENGTH = 4096
MAX_QUERY_LENGTH = 2048
ERROR_DETAIL_LIMIT = 500

_LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")


class StringAPIError(Exception):
    """A failed call, worded so it is safe to show to the user and the model.

    ``status`` and ``body`` carry the API's HTTP status and JSON error body when the API
    answered, so a caller can act on a documented state such as a 409 partial_state.
    """

    def __init__(self, message: str, status: int | None = None, body: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.body = body


def api_key_from(credentials: dict[str, Any]) -> str:
    key = str(credentials.get("api_key") or "").strip()
    if not key:
        raise StringAPIError(
            "No String API key is set for this plugin. Create one under API Keys in the "
            "String dashboard and add it in the plugin's authorization settings."
        )
    return key


def request(
    method: str,
    path: str,
    api_key: str,
    *,
    timeout: float,
    json: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> httpx.Response:
    """Send one request to the String API and return the response, or raise StringAPIError.

    The key travels only in the Authorization header, and every message raised here is
    scrubbed of it, so no error path can hand it to the model or to Dify's logs.
    """
    headers = {"Authorization": f"Bearer {api_key}", "User-Agent": USER_AGENT}
    try:
        with httpx.Client(
            timeout=httpx.Timeout(timeout, connect=CONNECT_TIMEOUT),
            follow_redirects=False,
        ) as client:
            response = client.request(
                method, f"{API_BASE_URL}{path}", headers=headers, json=json, params=params
            )
    except httpx.TimeoutException:
        raise StringAPIError(
            f"The String API did not answer within {timeout:g} seconds. Try again, "
            "or narrow the request."
        ) from None
    except httpx.HTTPError as exc:
        raise StringAPIError(
            f"Could not reach the String API ({type(exc).__name__}). Check that this Dify "
            "instance can connect to request.usestring.ai over HTTPS."
        ) from None
    if response.is_error:
        try:
            body = response.json()
        except ValueError:
            body = None
        raise StringAPIError(
            _redact(error_message(response), api_key), status=response.status_code, body=body
        )
    return response


def error_message(response: httpx.Response) -> str:
    """Turn a String API error response into a message the model can act on."""
    status = response.status_code
    parts = [f"String API returned HTTP {status}"]
    try:
        body = response.json()
    except ValueError:
        body = None

    if isinstance(body, dict):
        detail = body.get("message") or body.get("reason") or body.get("error")
        if isinstance(detail, str) and detail:
            parts.append(detail[:ERROR_DETAIL_LIMIT])
        for issue in body.get("issues") or []:
            if isinstance(issue, dict):
                parts.append(f"{issue.get('field')}: {issue.get('message')}")
        if isinstance(body.get("statusCode"), int):
            parts.append(f"the site answered HTTP {body['statusCode']}")
    elif response.text:
        parts.append(response.text[:ERROR_DETAIL_LIMIT])

    hint = {
        401: "Check the key under API Keys in the String dashboard",
        402: "The String balance cannot cover this request. Add funds under Usage & Plans in the String dashboard",
        429: "Too many requests right now. Wait before trying again",
    }.get(status)
    if hint:
        parts.append(hint)
    retry_after = response.headers.get("retry-after")
    if status in (429, 503) and retry_after:
        parts.append(f"retry after {retry_after} seconds")
    return ". ".join(part.rstrip(".") for part in parts) + "."


def _redact(message: str, api_key: str) -> str:
    return message.replace(api_key, "[redacted]") if api_key else message


def check_url(value: Any) -> str:
    """Accept a public http(s) URL and refuse anything that names a local or private host.

    String fetches the URL from its own servers, not from inside Dify, so the plugin never
    connects to the address itself. Refusing local names and private address literals here
    keeps a prompt from steering the tool at an internal address at all.
    """
    url = str(value or "").strip()
    if not url:
        raise StringAPIError("A URL is required, such as https://example.com/page.")
    if len(url) > MAX_URL_LENGTH:
        raise StringAPIError(f"The URL is longer than {MAX_URL_LENGTH} characters.")
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise StringAPIError(
            "Give a full http:// or https:// URL, such as https://example.com/page."
        )
    if parts.username is not None or parts.password is not None:
        raise StringAPIError(
            "Remove the user name and password from the URL. The plugin does not send "
            "credentials inside URLs."
        )
    host = parts.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith(_LOCAL_SUFFIXES):
        raise StringAPIError(f"{host} is a local address. Give the URL of a public site.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return url
    if not address.is_global:
        raise StringAPIError(
            f"{host} is a private, loopback or reserved address. Give the URL of a public site."
        )
    return url


def check_query(value: Any) -> str:
    query = str(value or "").strip()
    if not query:
        raise StringAPIError("A search query is required.")
    if len(query) > MAX_QUERY_LENGTH:
        raise StringAPIError(f"The query is longer than {MAX_QUERY_LENGTH} characters.")
    return query


def check_country(value: Any, field: str) -> str | None:
    code = str(value or "").strip()
    if not code:
        return None
    if len(code) != 2 or not code.isascii() or not code.isalpha():
        raise StringAPIError(
            f"{field} must be a two-letter country code (ISO 3166-1 alpha-2), such as US or GB."
        )
    return code.upper()


def check_job_id(value: Any) -> str:
    job_id = str(value or "").strip()
    if not job_id or len(job_id) > 128 or not all(c.isalnum() or c in "-_" for c in job_id):
        raise StringAPIError(
            "job_id must be the jobId that Quote a site crawl returned, such as "
            "6f1c9f0a-0000-4000-8000-000000000000."
        )
    return job_id


def optional_int(value: Any, field: str, low: int, high: int) -> int | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise StringAPIError(f"{field} must be a whole number from {low} to {high}.") from None
    if not number.is_integer() or not low <= number <= high:
        raise StringAPIError(f"{field} must be a whole number from {low} to {high}.")
    return int(number)


def optional_float(value: Any, field: str, low: float) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise StringAPIError(f"{field} must be a number of at least {low:g}.") from None
    if not math.isfinite(number) or number < low:
        raise StringAPIError(f"{field} must be a number of at least {low:g}.")
    return number


def json_object(response: httpx.Response) -> dict[str, Any]:
    """The response body as a JSON object, or a StringAPIError saying it was something else."""
    try:
        body = response.json()
    except ValueError:
        raise StringAPIError("The String API returned a response that is not JSON.") from None
    if not isinstance(body, dict):
        raise StringAPIError("The String API returned an unexpected response.")
    return body
