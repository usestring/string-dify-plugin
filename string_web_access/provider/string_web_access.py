from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from tools.client import JOB_TIMEOUT, StringAPIError, api_key_from, request


class StringWebAccessProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        # Reading the balance is free and answers even when the balance is empty, so a valid
        # key always passes and saving it costs nothing. The balance itself is not returned.
        try:
            request("GET", "/account/balance", api_key_from(credentials), timeout=JOB_TIMEOUT)
        except StringAPIError as exc:
            raise ToolProviderCredentialValidationError(str(exc)) from None
        except Exception:
            raise ToolProviderCredentialValidationError(
                "Could not check the String API key. Try again in a moment."
            ) from None
