import json
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.client import (
    SEARCH_TIMEOUT,
    StringAPIError,
    api_key_from,
    check_country,
    check_query,
    json_object,
    optional_int,
    request,
)

ENGINES = {"google", "duckduckgo", "brave"}
DATE_RANGES = {"hour", "day", "week", "month", "year"}


class SearchTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        query = check_query(tool_parameters.get("query"))
        engine = str(tool_parameters.get("engine") or "google").strip().lower()
        if engine not in ENGINES:
            raise StringAPIError("engine must be google, duckduckgo or brave.")
        date_range = str(tool_parameters.get("date_range") or "").strip().lower() or None
        if date_range is not None and date_range not in DATE_RANGES:
            raise StringAPIError("date_range must be hour, day, week, month or year.")
        if date_range is not None and engine != "google":
            # The API rejects dateRange for other engines; say so rather than drop the filter
            # and return results the caller believes are recent.
            raise StringAPIError("date_range works with the Google engine only.")
        max_results = optional_int(tool_parameters.get("max_results"), "max_results", 1, 50)

        payload: dict[str, Any] = {"query": query, "engine": engine}
        country = check_country(tool_parameters.get("country"), "country")
        if country:
            payload["country"] = country
        language = str(tool_parameters.get("language") or "").strip()
        if language:
            payload["language"] = language
        if date_range:
            payload["dateRange"] = date_range
        if max_results is not None:
            payload["searchCount"] = max_results

        response = request(
            "POST",
            "/search",
            api_key_from(self.runtime.credentials),
            json=payload,
            timeout=SEARCH_TIMEOUT,
        )
        body = json_object(response)

        results = body.get("results") or []
        if max_results is not None:
            results = results[:max_results]
        surfaces = {k: v for k, v in body.items() if k not in ("results", "zeroResults") and v}
        if not results and not surfaces:
            yield self.create_text_message(
                f"No results found for '{query}'. The engine reported no match, so broaden "
                "the query rather than repeating it."
            )
            return

        output = {"results": results, "zeroResults": body.get("zeroResults"), **surfaces}
        # Dify shows the model one copy when the text matches the JSON, so workflows get
        # both a text and a json output without the agent reading the results twice.
        yield self.create_text_message(json.dumps(output, ensure_ascii=False))
        yield self.create_json_message(output)
