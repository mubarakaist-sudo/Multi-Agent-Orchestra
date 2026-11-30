"""Centralized ModelProvider factory and lifecycle manager."""
import logging
from typing import Optional

from app.core.config import settings
from app.providers.base import ModelProvider
from app.providers.gemini import GeminiProvider

logger = logging.getLogger(__name__)


class ProviderFactory:
    """
    Centralized registry managing model providers.
    Ensures singletons are reused and lifecycle hooks (startup and shutdown) are properly invoked.
    """

    def __init__(self):
        self._providers: dict[str, ModelProvider] = {}

    def get_provider(self, name: Optional[str] = None) -> ModelProvider:
        """
        Get or initialize the specified model provider (defaults to settings.DEFAULT_MODEL_PROVIDER).
        """
        provider_name = (name or settings.DEFAULT_MODEL_PROVIDER).lower()

        if provider_name not in self._providers:
            if provider_name == "gemini":
                logger.info("Instantiating GeminiProvider (model: %s)...", settings.GEMINI_MODEL)
                self._providers["gemini"] = GeminiProvider(
                    api_key=settings.GEMINI_API_KEY,
                    model_name=settings.GEMINI_MODEL,
                    timeout_seconds=settings.MODEL_TIMEOUT_SECONDS,
                )
            else:
                raise ValueError(
                    f"Unsupported model provider: '{provider_name}'. Active provider for Milestone 1 is 'gemini'."
                )

        return self._providers[provider_name]

    async def startup(self) -> None:
        """
        Initialize the active model provider on application startup.
        """
        provider = self.get_provider()
        await provider.startup()

    async def close(self) -> None:
        """
        Cleanly terminate all initialized provider clients on application shutdown.
        """
        for name, provider in list(self._providers.items()):
            logger.info("Shutting down provider: %s", name)
            await provider.close()
        self._providers.clear()


# Application-wide singleton
provider_factory = ProviderFactory()
