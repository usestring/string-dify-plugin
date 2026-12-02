import json
from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from tools.client import (
    JOB_TIMEOUT,
    StringAPIError,
    api_key_from,
    check_job_id,
    json_object,
    optional_float,
    request,
)


class SitemapStartTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        job_id = check_job_id(tool_parameters.get("job_id"))
        api_key = api_key_from(self.runtime.credentials)
        max_cost = optional_float(tool_parameters.get("max_cost_usd"), "max_cost_usd", 0.0001)
        if max_cost is not None:
            check_quote_within(job_id, api_key, max_cost)

        body = json_object(
            request("POST", f"/sitemap/{job_id}/approve", api_key, timeout=JOB_TIMEOUT)
        )
        yield self.create_text_message(json.dumps(body, ensure_ascii=False))
        yield self.create_json_message(body)


def check_quote_within(job_id: str, api_key: str, max_cost: float) -> None:
    """Refuse to start a job whose quote is above the cap a workflow builder set.

    An agent can call the start tool without a person seeing the quote, so the cap is the
    builder's standing answer to "is this cost approved?".
    """
    try:
        job = json_object(request("GET", f"/sitemap/{job_id}", api_key, timeout=JOB_TIMEOUT))
    except StringAPIError as exc:
        # partial_state is a job whose start was already approved and then interrupted;
        # starting it again only repairs it, so the cap has nothing left to decide.
        if exc.status == 409 and isinstance(exc.body, dict) and exc.body.get("status") == "partial_state":
            return
        raise
    if job.get("status") != "awaiting_approval":
        return
    estimate = job.get("estimatedCostUsd")
    try:
        cost = float(estimate)
    except (TypeError, ValueError):
        raise StringAPIError(
            "Could not read this crawl's quoted cost, so it was not started."
        ) from None
    if cost > max_cost:
        raise StringAPIError(
            f"This crawl is quoted at ${cost:g}, above the ${max_cost:g} limit set for this tool, "
            "so it was not started. Quote a smaller crawl, with fewer pages or a path prefix, "
            "or raise the limit."
        )
