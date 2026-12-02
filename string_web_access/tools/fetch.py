from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.client import (
    FETCH_TIMEOUT,
    api_key_from,
    check_country,
    check_url,
    optional_int,
    request,
)


class FetchTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        url = check_url(tool_parameters.get("url"))
        country_code = check_country(tool_parameters.get("country_code"), "country_code")
        max_characters = optional_int(
            tool_parameters.get("max_characters"), "max_characters", 1, 10_000_000
        )

        payload: dict[str, Any] = {
            "url": url,
            "format": "markdown",
            "mainContentOnly": bool(tool_parameters.get("main_content_only")),
        }
        if country_code:
            payload["countryCode"] = country_code

        response = request(
            "POST",
            "/fetch",
            api_key_from(self.runtime.credentials),
            json=payload,
            timeout=FETCH_TIMEOUT,
        )

        content = response.text
        if max_characters is not None and len(content) > max_characters:
            content = (
                f"{content[:max_characters]}\n\n"
                f"[Cut to {max_characters} of {len(content)} characters.]"
            )
        if not content.strip():
            content = "The page came back with no readable text."

        # A site's own error page arrives as a successful fetch, with the site's status in
        # x-status-code, so flag it instead of passing the error page off as the content.
        status = response.headers.get("x-status-code", "")
        if status.isdigit() and int(status) >= 400:
            content = (
                f"The site answered HTTP {status}, so this is likely its error page rather "
                f"than the content asked for.\n\n{content}"
            )
        yield self.create_text_message(content)
