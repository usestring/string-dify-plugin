# String Web Access

Search the web, fetch any URL and map a site as clean, LLM-ready Markdown, from Dify agents, chatflows and workflows.

- Source repository: https://github.com/usestring/string-dify-plugin
- Contact: support@usestring.ai
- API documentation: https://docs.usestring.ai

## Tools

| Tool | What comes back |
| --- | --- |
| Search the web | Ranked results as JSON (title, URL and snippet for each page), plus any knowledge panel, local listings or answer boxes the results page showed. Google, DuckDuckGo or Brave. |
| Fetch a URL | The page as Markdown. If the site answers with an error status, the output says so above the page it returned. |
| Quote a site crawl | A job ID with the estimated page count and cost for mapping the URLs on one site. Nothing is crawled or billed yet. |
| Start a quoted crawl | The job's new status. This is the step that bills the crawl. |
| Check a crawl and read its URLs | The job's progress, and once it finishes, the URLs it found with each page's status code, depth and parent page. |

## Setup

1. Sign in at https://portal.usestring.ai/api-keys?utm_source=dify and select **Generate key**. Copy the key; it is shown once.
2. In Dify, install **String Web Access** from the Marketplace.
3. Open the plugin, select **Authorize**, paste the key into **String API key** and save. Dify checks the key against String's free balance endpoint, so saving it costs nothing.

## Credentials

The plugin needs one String API key. Every call is billed to the String organization that owns the key, at the rates on https://usestring.ai/pricing. Dify stores the key as a secret, and the plugin sends it only to `request.usestring.ai`, in the `Authorization` header.

## Connection requirements

The Dify instance running the plugin must be able to reach `https://request.usestring.ai` over HTTPS (port 443). That is the only host the plugin connects to. String fetches the pages you ask for from its own servers, so the plugin never connects to the sites themselves.

## Usage

In an agent or chatflow, add the tools you want under **Tools**. The model picks the arguments: a query for search, a URL for fetch.

In a workflow, add a tool node and fill in its inputs. Settings that affect cost, such as the search engine, the maximum number of results and the largest crawl quote to start, are set by the workflow builder rather than the model.

Examples:

- Search the web, then fetch the top results to answer a question with sources.
- Fetch a product or documentation page and pass the Markdown to an LLM node.
- Map a documentation site with the crawl tools, then fetch the pages you need.

### Mapping a site

Crawls run as jobs in three steps:

1. **Quote a site crawl** with a start URL and, optionally, a page limit, a depth, a path prefix such as `/docs`, or a spend cap. It returns `jobId` and `estimatedCostUsd`. Quotes expire after an hour.
2. **Start a quoted crawl** with the `jobId`. In an agent, the tool description tells the model to ask the user to approve the quoted cost first. In a workflow, set **Largest quote to start** on this tool, and it refuses any crawl quoted above that amount.
3. **Check a crawl and read its URLs** with the `jobId`. It waits up to 30 seconds by default (up to 120) for a running crawl to finish. A finished crawl returns 100 URLs per call by default; raise `offset` to read the rest.

## Limits and input checks

- Fetch and crawl accept only `http` and `https` URLs. URLs that carry a user name or password, or that name `localhost` or a private, loopback or reserved IP address, are refused before anything is sent.
- Search returns at most 50 results per call. Each Google results page is billed as one search.
- Calls time out after 240 seconds for a fetch, 120 for a search and 30 for each crawl request. String bills a fetch even if the caller stops waiting, so the fetch timeout is long.
- Errors carry String's explanation (for example a rejected field, an empty balance or a rate limit) so the model can adjust its call. They never include the API key.

## Privacy

See [PRIVACY.md](PRIVACY.md). In short, the queries, URLs and crawl settings you send go to String to be served, and the plugin itself stores nothing.

## Support

Email support@usestring.ai, or open an issue at https://github.com/usestring/string-dify-plugin/issues.
