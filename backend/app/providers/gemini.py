"""Google Gemini model provider implementation using google-genai SDK."""
import asyncio
import logging
import time
from typing import Any, Optional

from google import genai
from google.genai import errors, types

from app.providers.base import (
    ChatMessage,
    GenerateOptions,
    MessageRole,
    ModelProvider,
    ModelResponse,
    ProviderError,
    ProviderHealthStatus,
)

logger = logging.getLogger(__name__)


class GeminiProvider(ModelProvider):
    """
    Concrete ModelProvider using Google's official google-genai SDK.
    Reuses a single persistent asynchronous client instance throughout the application lifespan.
    """

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-2.5-flash",
        timeout_seconds: int = 30,
    ):
        self._api_key = api_key.strip() if api_key else ""
        self._model_name = model_name.strip() if model_name else "gemini-2.5-flash"
        self._timeout_seconds = timeout_seconds
        # SDK types.HttpOptions expects timeout in milliseconds
        self._timeout_ms = timeout_seconds * 1000
        self._client: Optional[genai.Client] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    @property
    def provider_name(self) -> str:
        return "gemini"

    async def startup(self) -> None:
        """
        Initialize or rebind the asynchronous GenAI client for the active event loop.
        Never logs API keys or secrets.
        """
        # Preserve injected test doubles (e.g. MagicMock in unit tests)
        if self._client is not None and not isinstance(self._client, genai.Client):
            return

        try:
            running_loop = asyncio.get_running_loop()
        except RuntimeError:
            running_loop = None

        # Reuse existing client if it is already bound to the active, open event loop
        if (
            self._client is not None
            and self._loop is not None
            and not self._loop.is_closed()
            and (running_loop is None or self._loop is running_loop)
        ):
            return

        # Drop stale client across closed/changed loops; only aclose() if bound to current open loop or no loop
        if self._client is not None:
            if self._loop is None or (not self._loop.is_closed() and self._loop is running_loop):
                try:
                    if hasattr(self._client, "aio") and hasattr(self._client.aio, "aclose"):
                        await self._client.aio.aclose()
                except Exception as exc:
                    logger.warning("Notice while resetting stale Gemini client: %s", type(exc).__name__)
            self._client = None
            self._loop = None

        logger.info(
            "Initializing Gemini client (model: %s, timeout: %ss)...",
            self._model_name,
            self._timeout_seconds,
        )
        # genai.Client accepts api_key and http_options
        self._client = genai.Client(
            api_key=self._api_key or "placeholder_key",
            http_options=types.HttpOptions(timeout=float(self._timeout_ms)),
        )
        self._loop = running_loop
        logger.info("Gemini client initialized.")

    async def close(self) -> None:
        """
        Cleanly terminate the asynchronous transport and connection pool during shutdown.
        """
        if self._client:
            logger.info("Closing Gemini client transport...")
            try:
                try:
                    running_loop = asyncio.get_running_loop()
                except RuntimeError:
                    running_loop = None
                if self._loop is None or (
                    not self._loop.is_closed()
                    and (running_loop is None or self._loop is running_loop)
                ):
                    if hasattr(self._client, "aio") and hasattr(self._client.aio, "aclose"):
                        await self._client.aio.aclose()
                    elif hasattr(self._client, "close"):
                        self._client.close()
            except Exception as exc:
                logger.warning("Notice during Gemini client transport shutdown: %s", type(exc).__name__)
            finally:
                self._client = None
                self._loop = None
                logger.info("Gemini client closed.")

    def _prepare_request_payload(
        self,
        messages: list[ChatMessage],
        options: Optional[GenerateOptions] = None,
    ) -> tuple[list[types.Content], types.GenerateContentConfig]:
        """
        Separates SYSTEM messages from conversational dialogue.
        SYSTEM messages are placed into GenerateContentConfig.system_instruction.
        USER and ASSISTANT messages are converted to types.Content with roles 'user' and 'model'.
        """
        system_instruction_parts: list[str] = []
        dialogue_contents: list[types.Content] = []

        for msg in messages:
            content_text = msg.content.strip()
            if not content_text:
                continue

            if msg.role == MessageRole.SYSTEM:
                system_instruction_parts.append(content_text)
            elif msg.role == MessageRole.USER:
                dialogue_contents.append(
                    types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=content_text)],
                    )
                )
            elif msg.role == MessageRole.ASSISTANT:
                dialogue_contents.append(
                    types.Content(
                        role="model",
                        parts=[types.Part.from_text(text=content_text)],
                    )
                )

        if not dialogue_contents:
            raise ProviderError(
                status_code=400,
                safe_message="Prompt content is empty. At least one non-empty user message is required.",
            )

        opts = options or GenerateOptions()
        system_instruction = (
            "\n\n".join(system_instruction_parts) if system_instruction_parts else None
        )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=opts.temperature,
            max_output_tokens=opts.max_output_tokens,
            top_p=opts.top_p,
            http_options=types.HttpOptions(timeout=float(self._timeout_ms)),
        )

        return dialogue_contents, config

    async def generate(
        self,
        messages: list[ChatMessage],
        options: Optional[GenerateOptions] = None,
    ) -> ModelResponse:
        """
        Executes asynchronous generation using Gemini.
        Applies input formatting, timeout bounds, and sanitized error mapping.
        """
        await self.startup()

        if not self._api_key or self._api_key.lower() == "your_gemini_api_key_here":
            raise ProviderError(
                status_code=502,
                safe_message="Gemini API key is not configured on the server. Please set GEMINI_API_KEY in backend/.env.",
            )

        contents, config = self._prepare_request_payload(messages, options)
        start_time = time.perf_counter()

        max_attempts = 3
        for attempt in range(1, max_attempts + 1):
            try:
                # Wrap asynchronous SDK call with asyncio.wait_for for cancellation safety
                response = await asyncio.wait_for(
                    self._client.aio.models.generate_content(
                        model=self._model_name,
                        contents=contents,
                        config=config,
                    ),
                    timeout=float(self._timeout_seconds),
                )
                latency_ms = int((time.perf_counter() - start_time) * 1000)

                # Extract response text
                generated_text = ""
                if response.text:
                    generated_text = response.text
                elif response.candidates and response.candidates[0].content:
                    parts = response.candidates[0].content.parts or []
                    generated_text = "".join(p.text for p in parts if getattr(p, "text", None))

                # Extract token usage metadata if available
                usage_metadata = None
                if getattr(response, "usage_metadata", None):
                    usage = response.usage_metadata
                    usage_metadata = {
                        "prompt_tokens": getattr(usage, "prompt_token_count", 0) or 0,
                        "candidate_tokens": getattr(usage, "candidates_token_count", 0) or 0,
                        "total_tokens": getattr(usage, "total_token_count", 0) or 0,
                    }

                finish_reason = None
                if response.candidates and response.candidates[0].finish_reason:
                    finish_reason = str(response.candidates[0].finish_reason)

                return ModelResponse(
                    content=generated_text,
                    provider=self.provider_name,
                    model=self._model_name,
                    usage=usage_metadata,
                    finish_reason=finish_reason,
                    latency_ms=latency_ms,
                )

            except asyncio.TimeoutError:
                logger.error("Gemini model generation timed out after %s seconds.", self._timeout_seconds)
                raise ProviderError(
                    status_code=504,
                    safe_message=f"Model generation request timed out after {self._timeout_seconds} seconds.",
                )

            except errors.APIError as exc:
                # Sanitized error logging: Never log request bodies, auth tokens, or keys
                status_code = getattr(exc, "code", None) or 500
                err_message = str(exc)
                logger.error("Gemini APIError encountered [HTTP %s]: %s", status_code, type(exc).__name__)

                if status_code in (500, 502, 503) and attempt < max_attempts:
                    backoff = float(attempt)
                    logger.warning(
                        "Transient Gemini HTTP %s on attempt %d/%d; retrying in %.1fs...",
                        status_code,
                        attempt,
                        max_attempts,
                        backoff,
                    )
                    await asyncio.sleep(backoff)
                    continue

                if status_code in (401, 403) or "API_KEY_INVALID" in err_message:
                    raise ProviderError(
                        status_code=502,
                        safe_message="Model provider authentication failed. Please verify the configured GEMINI_API_KEY.",
                    )
                elif status_code == 429 or "RESOURCE_EXHAUSTED" in err_message:
                    raise ProviderError(
                        status_code=429,
                        safe_message="Model provider rate limit or quota exceeded. Please retry in a few moments.",
                    )
                elif status_code == 400 or "INVALID_ARGUMENT" in err_message:
                    raise ProviderError(
                        status_code=400,
                        safe_message="Invalid request sent to the model provider or content was filtered.",
                    )
                elif status_code in (500, 502, 503):
                    raise ProviderError(
                        status_code=502,
                        safe_message="Upstream model service is currently unavailable. Please try again shortly.",
                    )
                else:
                    raise ProviderError(
                        status_code=502,
                        safe_message="An upstream provider error occurred while generating the model response.",
                    )

            except ProviderError:
                raise

            except Exception as exc:
                logger.error("Unexpected error in Gemini provider: %s", type(exc).__name__)
                raise ProviderError(
                    status_code=500,
                    safe_message="An unexpected server error occurred during model inference.",
                )

    async def health_check(self) -> ProviderHealthStatus:
        """
        Evaluates local configuration and client readiness.
        Zero quota consumed: Does NOT perform paid generation requests.
        """
        has_key = bool(
            self._api_key
            and self._api_key.lower() != "your_gemini_api_key_here"
            and len(self._api_key) > 5
        )

        if not has_key:
            return ProviderHealthStatus(
                provider=self.provider_name,
                is_ready=False,
                configured_model=self._model_name,
                mode="configuration_only",
                details="GEMINI_API_KEY is not configured or contains placeholder text.",
            )

        return ProviderHealthStatus(
            provider=self.provider_name,
            is_ready=True,
            configured_model=self._model_name,
            mode="configuration_only",
            details="Gemini provider configured and client ready for requests.",
        )

    async def test_connection(self) -> dict[str, Any]:
        """
        Opt-in explicit network verification test.
        Queries model metadata from the Gemini API to verify API key validity without generation cost.
        """
        await self.startup()

        if not self._api_key or self._api_key.lower() == "your_gemini_api_key_here":
            raise ProviderError(
                status_code=502,
                safe_message="Cannot test connection: GEMINI_API_KEY is not configured.",
            )

        try:
            start_time = time.perf_counter()
            model_info = await asyncio.wait_for(
                self._client.aio.models.get(model=self._model_name),
                timeout=10.0,
            )
            latency_ms = int((time.perf_counter() - start_time) * 1000)

            return {
                "connected": True,
                "provider": self.provider_name,
                "model": self._model_name,
                "display_name": getattr(model_info, "display_name", self._model_name),
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            logger.error("Gemini live connectivity test failed: %s", type(exc).__name__)
            err_str = str(exc)
            if "API_KEY_INVALID" in err_str or "403" in err_str or "401" in err_str:
                raise ProviderError(
                    status_code=502,
                    safe_message="Gemini connection failed: Invalid API key or permission denied.",
                )
            raise ProviderError(
                status_code=502,
                safe_message="Failed to connect to Gemini API. Upstream service unreachable.",
            )
