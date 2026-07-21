"""
Ollama LLM Provider — calls Ollama REST API (http://ollama:11434)
Supports llama3, mistral, qwen, deepseek-r1, etc.
"""
import json
import logging
from typing import AsyncGenerator, Optional

import httpx

from .base_provider import BaseLLMProvider, LLMMessage, LLMResponse

logger = logging.getLogger(__name__)


class OllamaProvider(BaseLLMProvider):
    """LLM provider backed by Ollama running locally."""

    def __init__(
        self,
        model: str = "llama3",
        base_url: str = "http://ollama:11434",
        temperature: float = 0.7,
        max_tokens: int = 2048,
        timeout: int = 120,
    ):
        super().__init__(model=model, temperature=temperature, max_tokens=max_tokens)
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _build_payload(
        self,
        messages: list[LLMMessage],
        temperature: Optional[float],
        max_tokens: Optional[int],
        stream: bool = False,
    ) -> dict:
        return {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": stream,
            "options": {
                "temperature": temperature or self.temperature,
                "num_predict": max_tokens or self.max_tokens,
            },
        }

    async def complete(
        self,
        messages: list[LLMMessage],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> LLMResponse:
        payload = self._build_payload(messages, temperature, max_tokens, stream=False)
        url = f"{self.base_url}/api/chat"

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Ollama HTTP error: {e.response.status_code} — {e.response.text}")
                raise
            except httpx.RequestError as e:
                logger.error(f"Ollama connection error: {e}")
                raise

        message = data.get("message", {})
        prompt_tokens = data.get("prompt_eval_count", 0)
        completion_tokens = data.get("eval_count", 0)

        # [Fix 2 Diagnostic] Log the raw model response length before returning.
        # If this is 0, Ollama itself returned an empty completion (check for
        # GPU-OOM, context-length-exceeded, or model errors in Ollama server logs).
        _raw_content = message.get("content", "")
        logger.info(
            f"[Ollama] response content_len={len(_raw_content)} "
            f"done_reason={data.get('done_reason', 'unknown')}"
        )

        return LLMResponse(
            content=_raw_content,
            model=self.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            finish_reason=data.get("done_reason", "stop"),
        )

    async def stream(
        self,
        messages: list[LLMMessage],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        payload = self._build_payload(messages, temperature, max_tokens, stream=True)
        url = f"{self.base_url}/api/chat"

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream("POST", url, json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                        token = chunk.get("message", {}).get("content", "")
                        if token:
                            yield token
                        if chunk.get("done"):
                            break
                    except json.JSONDecodeError:
                        logger.warning(f"Unparseable Ollama chunk: {line}")
                        continue
