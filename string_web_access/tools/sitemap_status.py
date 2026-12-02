import json
import time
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
    optional_int,
    request,
)

TERMINAL_STATUSES = {"completed", "failed", "canceled", "token_cap_exceeded"}
POLL_INTERVAL = 5.0


class SitemapStatusTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        job_id = check_job_id(tool_parameters.get("job_id"))
        api_key = api_key_from(self.runtime.credentials)
        wait_seconds = optional_int(tool_parameters.get("wait_seconds"), "wait_seconds", 0, 120)
        limit = optional_int(tool_parameters.get("limit"), "limit", 1, 5000)
        offset = optional_int(tool_parameters.get("offset"), "offset", 0, 100_000_000)
        deadline = time.monotonic() + (30 if wait_seconds is None else wait_seconds)

        while True:
            try:
                job = json_object(
                    request("GET", f"/sitemap/{job_id}", api_key, timeout=JOB_TIMEOUT)
                )
            except StringAPIError as exc:
                # The API reports an interrupted start as a 409, but it is a job state with a
                # documented repair rather than a failure of this check.
                if exc.status == 409 and isinstance(exc.body, dict) and exc.body.get("status") == "partial_state":
                    yield from self._result(
                        {
                            "jobId": job_id,
                            "status": "partial_state",
                            "next": "The start was interrupted. Call the start tool again with this jobId.",
                        }
                    )
                    return
                raise
            # A finished job can inline its whole URL list here; the paged read below is the
            # only place URLs come from, so one call never returns more than `limit` of them.
            job.pop("urls", None)
            status = job.get("status")
            if status in TERMINAL_STATUSES:
                break
            if status != "running" or time.monotonic() + POLL_INTERVAL > deadline:
                yield from self._result(job)
                return
            time.sleep(POLL_INTERVAL)

        params = {"limit": 100 if limit is None else limit, "offset": offset or 0}
        try:
            page = json_object(
                request(
                    "GET", f"/sitemap/{job_id}/urls", api_key, params=params, timeout=JOB_TIMEOUT
                )
            )
        except StringAPIError as exc:
            # A finished status with no URLs would read as a crawl that found nothing.
            raise StringAPIError(
                f"Crawl {job_id} is {status}, but its URLs could not be read: {exc} "
                "Check the job again."
            ) from None
        yield from self._result({**job, "total": page.get("total"), "urls": page.get("urls") or []})

    def _result(self, body: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        yield self.create_text_message(json.dumps(body, ensure_ascii=False))
        yield self.create_json_message(body)
