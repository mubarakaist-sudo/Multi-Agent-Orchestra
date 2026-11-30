"""Request and response schemas for prompt inference endpoints."""
from typing import Optional
from pydantic import BaseModel, Field


class PromptRequest(BaseModel):
    """Payload for submitting a prompt to the active model provider."""

    prompt: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="The primary user input prompt",
    )
    system_instruction: Optional[str] = Field(
        default=None,
        max_length=5000,
        description="Optional system instruction guiding model tone and persona",
    )
    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        description="Sampling temperature between 0.0 and 2.0",
    )
    max_output_tokens: int = Field(
        default=1024,
        ge=1,
        le=8192,
        description="Maximum tokens generated in the response",
    )
    top_p: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Nucleus sampling probability between 0.0 and 1.0",
    )


class PromptResponse(BaseModel):
    """Response returned upon successful prompt completion."""

    content: str
    provider: str
    model: str
    usage: Optional[dict[str, int]] = None
    finish_reason: Optional[str] = None
    latency_ms: int
