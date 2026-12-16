# String Web Access for Dify

Dify tool plugin for [String Web Access](https://usestring.ai): search the web, fetch any URL and map a site as clean, LLM-ready Markdown, from Dify agents, chatflows and workflows.

The plugin itself lives in [`string_web_access/`](string_web_access/). Its [README](string_web_access/README.md) covers setup and the tools, and [PRIVACY.md](string_web_access/PRIVACY.md) lists what each tool sends to String.

## Install

From the Dify Marketplace, search for **String Web Access**. To install a build from this repository instead, download the `.difypkg` from a release and choose **Install plugin > Local package file** in Dify.

You need a String API key from https://portal.usestring.ai/api-keys?utm_source=dify.

## Develop

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r string_web_access/requirements.txt -r requirements-dev.txt
.venv/bin/python -m pytest -q tests
```

The tests answer the String API from canned responses, so they need no key and make no network calls.

To run the plugin against a Dify instance while you work on it, open **Plugins > Debug** in Dify for the host and key, then from `string_web_access/`:

```bash
INSTALL_METHOD=remote REMOTE_INSTALL_URL=<host:port> REMOTE_INSTALL_KEY=<debug key> ../.venv/bin/python -m main
```

## Package

With the [Dify plugin CLI](https://github.com/langgenius/dify-plugin-daemon/releases):

```bash
dify plugin package string_web_access -o string_web_access-$(grep -m1 '^version:' string_web_access/manifest.yaml | cut -d' ' -f2).difypkg
```

Bump `version` in `string_web_access/manifest.yaml`, `string_web_access/pyproject.toml` and the user agent in `string_web_access/tools/client.py` together; a test checks that they agree.

## Support

Email support@usestring.ai or open an issue in this repository.

## License

MIT
