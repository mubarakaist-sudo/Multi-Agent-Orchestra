"""API route endpoints for model provider health and prompt generation."""
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse

from app.api.deps import get_current_user

from app.providers.base import (
    ChatMessage,
    GenerateOptions,
    MessageRole,
    ProviderError,
    ProviderHealthStatus,
)
from app.providers.factory import provider_factory
from app.schemas.prompt import PromptRequest, PromptResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Model Provider"])


@router.get(
    "/provider/health",
    response_model=ProviderHealthStatus,
    summary="Zero-Quota Provider Readiness Probe",
)
async def provider_health():
    """
    Evaluates provider configuration and client readiness.
    Consumes zero quota: Does not execute upstream generation requests.
    """
    provider = provider_factory.get_provider()
    return await provider.health_check()


@router.post(
    "/provider/test",
    summary="Opt-In Live Connection Test",
)
async def provider_test_connection(current_user: dict = Depends(get_current_user)):
    """
    Opt-in explicit network test verifying live connectivity and API key validity.
    Queries upstream model metadata.
    """
    provider = provider_factory.get_provider()
    try:
        return await provider.test_connection()
    except ProviderError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"connected": False, "error": exc.safe_message},
        )
    except Exception as exc:
        logger.error("Unexpected error during connection test: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"connected": False, "error": "Failed to connect to model provider."},
        )


@router.post(
    "/generate",
    response_model=PromptResponse,
    summary="Generate Model Completion",
)
async def generate_completion(request: PromptRequest, current_user: dict = Depends(get_current_user)):
    """
    Generates a completion from the configured model provider.
    Separates system instructions from user dialogue and applies bounds and timeout guards.
    """
    provider = provider_factory.get_provider()

    # Structure messages
    messages: list[ChatMessage] = []
    if request.system_instruction and request.system_instruction.strip():
        messages.append(
            ChatMessage(
                role=MessageRole.SYSTEM,
                content=request.system_instruction.strip(),
            )
        )

    messages.append(
        ChatMessage(
            role=MessageRole.USER,
            content=request.prompt.strip(),
        )
    )

    options = GenerateOptions(
        temperature=request.temperature,
        max_output_tokens=request.max_output_tokens,
        top_p=request.top_p,
    )

    try:
        response = await provider.generate(messages=messages, options=options)
        return PromptResponse(
            content=response.content,
            provider=response.provider,
            model=response.model,
            usage=response.usage,
            finish_reason=response.finish_reason,
            latency_ms=response.latency_ms,
        )
    except ProviderError as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.safe_message},
        )
    except Exception as exc:
        logger.error("Unhandled error in /generate endpoint: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"error": "An unexpected server error occurred while processing the prompt."},
        )
