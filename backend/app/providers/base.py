"""Base provider contracts, abstractions, and standardized schemas."""
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class MessageRole(str, Enum):
    """Supported chat message roles."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class ChatMessage(BaseModel):
    """Standardized chat message payload."""

    role: MessageRole
    content: str = Field(..., min_length=1, max_length=10000, description="Message content")


class GenerateOptions(BaseModel):
    """Inference configuration options with strict bounds."""

    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Sampling temperature")
    max_output_tokens: int = Field(
        default=1024, ge=1, le=8192, description="Upper bound on generated tokens"
    )
    top_p: Optional[float] = Field(
        default=None, ge=0.0, le=1.0, description="Nucleus sampling probability"
    )


class ModelResponse(BaseModel):
    """Standardized model response structure."""

    content: str
    provider: str
    model: str
    usage: Optional[dict[str, int]] = None
    finish_reason: Optional[str] = None
    latency_ms: int


class ProviderHealthStatus(BaseModel):
    """Zero-quota health and readiness report for a provider."""

    provider: str
    is_ready: bool
    configured_model: str
    mode: str = "configuration_only"
    details: str


class ProviderError(Exception):
    """Application-level exception representing a safe, mapped provider error."""

    def __init__(self, status_code: int, safe_message: str, internal_detail: Optional[str] = None):
        super().__init__(safe_message)
        self.status_code = status_code
        self.safe_message = safe_message
        self.internal_detail = internal_detail


class ModelProvider(ABC):
    """Abstract base class for all AI inference model providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Identifying name of the provider (e.g. 'gemini', 'ollama')."""
        pass

    @abstractmethod
    async def startup(self) -> None:
        """Initialize and warm up underlying client resources."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Cleanly terminate and close client transports upon shutdown."""
        pass

    @abstractmethod
    async def generate(
        self,
        messages: list[ChatMessage],
        options: Optional[GenerateOptions] = None,
    ) -> ModelResponse:
        """
        Execute an inference request and return a standardized ModelResponse.
        Raises ProviderError on failure.
        """
        pass

    @abstractmethod
    async def health_check(self) -> ProviderHealthStatus:
        """
        Evaluate provider readiness without consuming paid/quota generation requests.
        """
        pass

    @abstractmethod
    async def test_connection(self) -> dict[str, Any]:
        """
        Opt-in live network connectivity test against the upstream model service.
        """
        pass
