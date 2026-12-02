import json
import httpx
import pytest
import yaml
from dify_plugin.entities.tool import ToolInvokeMessage, ToolProviderConfiguration
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from conftest import PLUGIN_DIR, TEST_KEY
from provider.string_web_access import StringWebAccessProvider
from tools.client import StringAPIError, check_url
from tools.fetch import FetchTool
from tools.search import SearchTool
from tools.sitemap_quote import SitemapQuoteTool
from tools.sitemap_start import SitemapStartTool
from tools.sitemap_status import SitemapStatusTool

CREDENTIALS = {"api_key": TEST_KEY}
JOB = "6f1c9f0a-1111-4222-8333-444455556666"


def run(tool_class, **params):
    return list(tool_class.from_credentials(CREDENTIALS).invoke(params))


def texts(messages):
    return [m.message.text for m in messages if m.type == ToolInvokeMessage.MessageType.TEXT]


def jsons(messages):
    return [m.message.json_object for m in messages if m.type == ToolInvokeMessage.MessageType.JSON]


# Configuration


def test_provider_yaml_loads_with_every_tool(monkeypatch):
    provider = yaml.safe_load((PLUGIN_DIR / "provider/string_web_access.yaml").read_text())
    for path in provider["tools"]:
        tool = yaml.safe_load((PLUGIN_DIR / path).read_text())
        assert (PLUGIN_DIR / tool["extra"]["python"]["source"]).is_file()
        assert tool["identity"]["author"] == "usestring"
    # The runtime resolves tool paths from the plugin directory, as here.
    monkeypatch.chdir(PLUGIN_DIR)
    config = ToolProviderConfiguration(**provider)
    assert [t.identity.name for t in config.tools] == [
        "search", "fetch", "sitemap_quote", "sitemap_start", "sitemap_status",
    ]


def test_manifest_versions_agree():
    manifest = yaml.safe_load((PLUGIN_DIR / "manifest.yaml").read_text())
    pyproject = (PLUGIN_DIR / "pyproject.toml").read_text()
    assert f'version = "{manifest["version"]}"' in pyproject
    assert f'string-dify-plugin/{manifest["version"]}' in (PLUGIN_DIR / "tools/client.py").read_text()
    assert manifest["network"]["domains"] == ["request.usestring.ai"]


def test_public_copy_has_no_em_dash():
    for path in PLUGIN_DIR.rglob("*"):
        if path.suffix in {".md", ".yaml", ".py"}:
            assert "—" not in path.read_text(), path


# Credential validation


def test_valid_key_reads_balance(api):
    api.add(200, {"currency": "USD", "balance": 0, "remaining": 0})
    StringWebAccessProvider().validate_credentials(CREDENTIALS)
    request = api.requests[0]
    assert request.method == "GET"
    assert str(request.url) == "https://request.usestring.ai/v1/account/balance"
    assert request.headers["authorization"] == f"Bearer {TEST_KEY}"


def test_rejected_key_fails_without_echoing_it(api):
    api.add(401, {"error": f"Invalid API key {TEST_KEY}"})
    with pytest.raises(ToolProviderCredentialValidationError) as raised:
        StringWebAccessProvider().validate_credentials(CREDENTIALS)
    assert "HTTP 401" in str(raised.value)
    assert TEST_KEY not in str(raised.value)


def test_empty_key_fails_before_any_request(api):
    with pytest.raises(ToolProviderCredentialValidationError):
        StringWebAccessProvider().validate_credentials({"api_key": "  "})
    assert api.requests == []


# Search


def test_search_sends_only_set_fields_and_returns_text_and_json(api):
    api.add(200, {"results": [{"position": 1, "title": "A", "url": "https://a.example"}], "zeroResults": False})
    messages = run(SearchTool, query="dify plugins", engine="google", country="gb", date_range="week", max_results=5)
    assert api.body() == {
        "query": "dify plugins", "engine": "google", "country": "GB", "dateRange": "week", "searchCount": 5,
    }
    assert json.loads(texts(messages)[0]) == jsons(messages)[0]
    assert jsons(messages)[0]["results"][0]["url"] == "https://a.example"


def test_search_keeps_result_page_surfaces(api):
    api.add(200, {"results": [], "zeroResults": False, "entity": {"title": "String"}, "places": []})
    output = jsons(run(SearchTool, query="string web access"))[0]
    assert output["entity"] == {"title": "String"}
    assert "places" not in output


def test_search_with_nothing_found_says_so(api):
    api.add(200, {"results": [], "zeroResults": True})
    messages = run(SearchTool, query="zzzz")
    assert texts(messages)[0].startswith("No results found for 'zzzz'")
    assert jsons(messages) == []


def test_search_refuses_date_range_off_google(api):
    with pytest.raises(StringAPIError, match="Google engine only"):
        run(SearchTool, query="news", engine="brave", date_range="day")
    assert api.requests == []


@pytest.mark.parametrize("value", [0, 51, 2.5, "many"])
def test_search_refuses_out_of_range_result_counts(api, value):
    with pytest.raises(StringAPIError, match="max_results"):
        run(SearchTool, query="q", max_results=value)


# Fetch


def test_fetch_asks_for_markdown(api):
    api.add(200, text="# Example Domain\n\nBody", headers={"x-status-code": "200"})
    messages = run(FetchTool, url="https://example.com", main_content_only=True, country_code="de")
    assert api.body() == {"url": "https://example.com", "format": "markdown", "mainContentOnly": True, "countryCode": "DE"}
    assert texts(messages) == ["# Example Domain\n\nBody"]


def test_fetch_flags_a_site_error_page(api):
    api.add(200, text="Not here", headers={"x-status-code": "404"})
    text = texts(run(FetchTool, url="https://example.com/missing"))[0]
    assert text.startswith("The site answered HTTP 404")
    assert text.endswith("Not here")


def test_fetch_truncates_with_a_note(api):
    api.add(200, text="abcdefghij")
    text = texts(run(FetchTool, url="https://example.com", max_characters=4))[0]
    assert text == "abcd\n\n[Cut to 4 of 10 characters.]"


def test_fetch_error_carries_api_explanation(api):
    api.add(402, {"error": "insufficient_funds", "message": "Balance too low"})
    with pytest.raises(StringAPIError) as raised:
        run(FetchTool, url="https://example.com")
    message = str(raised.value)
    assert "HTTP 402" in message and "Balance too low" in message and "Usage & Plans" in message


def test_fetch_timeout_is_reported(api):
    api.fail(httpx.ReadTimeout("slow"))
    with pytest.raises(StringAPIError, match="did not answer within 240 seconds"):
        run(FetchTool, url="https://example.com")


@pytest.mark.parametrize(
    "url",
    [
        "example.com",
        "ftp://example.com/file",
        "file:///etc/passwd",
        "https://user:pass@example.com/",
        "http://localhost:8080/",
        "http://api.localhost/",
        "http://printer.local/",
        "http://127.0.0.1/",
        "http://10.0.0.5/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[fd00::1]/",
        "https://" + "a" * 5000 + ".com",
    ],
)
def test_fetch_refuses_local_and_malformed_urls(api, url):
    with pytest.raises(StringAPIError):
        run(FetchTool, url=url)
    assert api.requests == []


@pytest.mark.parametrize("url", ["https://example.com/a?b=c", "http://93.184.215.14/", "https://[2606:4700::1111]/"])
def test_check_url_accepts_public_urls(url):
    assert check_url(url) == url


# Sitemap


def test_quote_sends_crawl_settings(api):
    api.add(201, {"jobId": JOB, "status": "awaiting_approval", "estimatedCostUsd": "0.05", "estimatedPages": 500})
    messages = run(
        SitemapQuoteTool, url="https://example.com", max_pages=500, max_depth=3,
        path_prefix="/docs", budget_usd=0.1, use_sitemap=True,
    )
    assert str(api.requests[0].url) == "https://request.usestring.ai/v1/sitemap"
    assert api.body() == {
        "url": "https://example.com", "maxPages": 500, "maxDepth": 3,
        "pathPrefix": "/docs", "budgetUsd": 0.1, "useSitemap": True,
    }
    assert jsons(messages)[0]["jobId"] == JOB


def test_quote_refuses_relative_path_prefix(api):
    with pytest.raises(StringAPIError, match="path_prefix"):
        run(SitemapQuoteTool, url="https://example.com", path_prefix="docs")


def test_start_approves_the_job(api):
    api.add(202, {"jobId": JOB, "status": "running"})
    messages = run(SitemapStartTool, job_id=JOB)
    assert api.requests[0].method == "POST"
    assert str(api.requests[0].url) == f"https://request.usestring.ai/v1/sitemap/{JOB}/approve"
    assert jsons(messages)[0]["status"] == "running"


def test_start_refuses_a_quote_above_the_limit(api):
    api.add(200, {"jobId": JOB, "status": "awaiting_approval", "estimatedCostUsd": "2.5000000000"})
    with pytest.raises(StringAPIError, match=r"quoted at \$2.5, above the \$1 limit"):
        run(SitemapStartTool, job_id=JOB, max_cost_usd=1)
    assert [r.method for r in api.requests] == ["GET"]


def test_start_within_the_limit_approves(api):
    api.add(200, {"jobId": JOB, "status": "awaiting_approval", "estimatedCostUsd": "0.0500000000"})
    api.add(202, {"jobId": JOB, "status": "running"})
    run(SitemapStartTool, job_id=JOB, max_cost_usd=1)
    assert [r.method for r in api.requests] == ["GET", "POST"]


def test_start_repairs_partial_state_despite_the_limit(api):
    api.add(409, {"status": "partial_state"})
    api.add(202, {"jobId": JOB, "status": "running"})
    run(SitemapStartTool, job_id=JOB, max_cost_usd=0.01)
    assert [r.method for r in api.requests] == ["GET", "POST"]


@pytest.mark.parametrize("job_id", ["", "../account/balance", "a b", "x" * 200])
def test_start_refuses_malformed_job_ids(api, job_id):
    with pytest.raises(StringAPIError, match="job_id"):
        run(SitemapStartTool, job_id=job_id)


def test_status_waits_for_a_running_job_then_reads_a_page_of_urls(api):
    api.add(200, {"jobId": JOB, "status": "running", "pending": 4, "processed": 6})
    api.add(200, {"jobId": JOB, "status": "completed", "pagesProcessed": 10, "urls": [{"url": "inline"}]})
    api.add(200, {"jobId": JOB, "total": 10, "urls": [{"url": "https://example.com/a", "statusCode": 200}]})
    output = jsons(run(SitemapStatusTool, job_id=JOB, wait_seconds=30, limit=1, offset=0))[0]
    assert output["status"] == "completed"
    assert output["total"] == 10
    assert output["urls"] == [{"url": "https://example.com/a", "statusCode": 200}]
    assert api.requests[-1].url.params["limit"] == "1"


def test_status_returns_progress_when_the_wait_runs_out(api):
    api.add(200, {"jobId": JOB, "status": "running", "pending": 40, "processed": 60})
    output = jsons(run(SitemapStatusTool, job_id=JOB, wait_seconds=0))[0]
    assert output == {"jobId": JOB, "status": "running", "pending": 40, "processed": 60}


def test_status_does_not_wait_on_an_unstarted_job(api):
    api.add(200, {"jobId": JOB, "status": "awaiting_approval", "estimatedCostUsd": "0.05"})
    assert jsons(run(SitemapStatusTool, job_id=JOB, wait_seconds=120))[0]["status"] == "awaiting_approval"


def test_status_reports_partial_state(api):
    api.add(409, {"status": "partial_state", "error": "partial_state"})
    output = jsons(run(SitemapStatusTool, job_id=JOB))[0]
    assert output["status"] == "partial_state"
    assert "start tool again" in output["next"]


def test_status_fails_loudly_when_finished_urls_cannot_be_read(api):
    api.add(200, {"jobId": JOB, "status": "completed"})
    api.add(500, {"error": "internal"})
    with pytest.raises(StringAPIError, match="is completed, but its URLs could not be read"):
        run(SitemapStatusTool, job_id=JOB)
