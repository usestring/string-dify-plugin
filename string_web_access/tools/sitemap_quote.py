import json
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.client import (
    JOB_TIMEOUT,
    StringAPIError,
    api_key_from,
    check_url,
    json_object,
    optional_float,
    optional_int,
    request,
)


class SitemapQuoteTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        payload: dict[str, Any] = {"url": check_url(tool_parameters.get("url"))}
        max_pages = optional_int(tool_parameters.get("max_pages"), "max_pages", 1, 10_000)
        if max_pages is not None:
            payload["maxPages"] = max_pages
        max_depth = optional_int(tool_parameters.get("max_depth"), "max_depth", 1, 100)
        if max_depth is not None:
            payload["maxDepth"] = max_depth
        path_prefix = str(tool_parameters.get("path_prefix") or "").strip()
        if path_prefix:
            if not path_prefix.startswith("/") or len(path_prefix) > 1024:
                raise StringAPIError("path_prefix must be a path that starts with /, such as /docs.")
            payload["pathPrefix"] = path_prefix
        budget_usd = optional_float(tool_parameters.get("budget_usd"), "budget_usd", 0.0001)
        if budget_usd is not None:
            payload["budgetUsd"] = budget_usd
        if tool_parameters.get("use_sitemap"):
            payload["useSitemap"] = True

        body = json_object(
            request(
                "POST",
                "/sitemap",
                api_key_from(self.runtime.credentials),
                json=payload,
                timeout=JOB_TIMEOUT,
            )
        )
        yield self.create_text_message(json.dumps(body, ensure_ascii=False))
        yield self.create_json_message(body)
