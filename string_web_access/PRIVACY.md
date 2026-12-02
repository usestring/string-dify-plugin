# Privacy policy

This policy covers the String Web Access plugin for Dify. String's handling of the requests the plugin sends is governed by String's privacy policy at https://usestring.ai/privacy. Dify's handling of workspace data is governed by Dify's own policy.

## What the plugin stores

The plugin does not collect, store or log any data of its own. It keeps no files, uses no Dify persistent storage, sets no cookies and sends nothing to analytics services.

Dify stores the String API key as a secret plugin credential. The plugin reads it only to call the String API, sends it only in the `Authorization` header to `request.usestring.ai`, and never includes it in tool output or error messages.

## What is sent to String

Every tool call is sent over HTTPS to `request.usestring.ai`, operated by Relativity Labs Inc. d/b/a String. No other service receives data from the plugin.

| Tool | Data sent | Why |
| --- | --- | --- |
| Saving the credential | The API key | Check that the key is valid, by reading the account balance. The balance is not shown. |
| Search the web | The query, and the engine, country, language, date range and result count if set | Run the search. |
| Fetch a URL | The URL, and the country code and main-content setting if set | String retrieves the page and returns it as Markdown. |
| Quote a site crawl | The start URL, page limit, depth, path prefix, spend cap and sitemap setting | Price a crawl of that site. |
| Start a quoted crawl | The job ID | Start the crawl. With a quote limit set, the plugin first reads the job's quoted cost. |
| Check a crawl and read its URLs | The job ID and the page of results wanted | Report progress and return the URLs found. |

The plugin sends no Dify user identifiers, conversation history or prompts beyond the tool inputs above. Anything a user or model puts into those inputs, such as a query or a URL, is sent as written, so do not put secrets or personal data in them.

## What String does with that data

String uses the request to serve it and to bill the organization that owns the key. Its privacy policy (last updated 13 November 2026) says String retains request URLs and returned content only as long as needed for debugging, abuse prevention and the features you use, deletes request captures kept for debugging after 30 days, and does not sell request data, share it with other customers, use it for advertising, or use it to train machine-learning models. The full policy is at https://usestring.ai/privacy.

## What Dify can still retain

Dify's chat and workflow logs may keep tool inputs and outputs under the workspace's own settings. That retention belongs to Dify, not to this plugin.

## Contact

Questions about this plugin or about data held by String: support@usestring.ai. Source code: https://github.com/usestring/string-dify-plugin.
