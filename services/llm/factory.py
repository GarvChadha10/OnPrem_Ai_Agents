"""
LLM Provider Factory — returns the correct provider based on env config.
Usage:
    from services.llm.factory import get_llm_provider
    llm = get_llm_provider()
    response = await llm.complete(messages)
"""
import os
import logging
from functools import lru_cache

from .base_provider import BaseLLMProvider
from .ollama_provider import OllamaProvider
from .vllm_provider import VLLMProvider

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_llm_provider() -> BaseLLMProvider:
    """
    Singleton factory — reads LLM_PROVIDER from env and returns
    the appropriate provider instance.
    """
    provider_name = os.getenv("LLM_PROVIDER", "ollama").lower().strip()

    if provider_name == "ollama":
        provider = OllamaProvider(
            model=os.getenv("OLLAMA_MODEL", "llama3"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://ollama:11434"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "2048")),
        )
        logger.info(f"LLM Provider: Ollama ({provider.model} @ {provider.base_url})")

    elif provider_name == "vllm":
        provider = VLLMProvider(
            model=os.getenv("VLLM_MODEL", "meta-llama/Meta-Llama-3-8B-Instruct"),
            base_url=os.getenv("VLLM_BASE_URL", "http://vllm:8000"),
            api_key=os.getenv("VLLM_API_KEY", "EMPTY"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "2048")),
        )
        logger.info(f"LLM Provider: vLLM ({provider.model} @ {provider.base_url})")

    else:
        raise ValueError(
            f"Unknown LLM_PROVIDER='{provider_name}'. "
            "Supported values: 'ollama', 'vllm'"
        )

    return provider
