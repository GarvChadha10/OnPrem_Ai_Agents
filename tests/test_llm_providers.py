"""
Unit Tests for LLM Providers (Layer 9)
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from services.llm.base_provider import LLMMessage
from services.llm.ollama_provider import OllamaProvider
from services.llm.vllm_provider import VLLMProvider
from services.llm.factory import get_llm_provider


def test_llm_message_structure():
    msg = LLMMessage(role="user", content="Hello")
    assert msg.role == "user"
    assert msg.content == "Hello"


@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
async def test_ollama_completion(mock_post):
    # Mocking Ollama API Response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "message": {"role": "assistant", "content": "Hello user"},
        "prompt_eval_count": 10,
        "eval_count": 5,
        "done_reason": "stop"
    }
    mock_post.return_value = mock_response

    provider = OllamaProvider(model="llama3", base_url="http://localhost:11434")
    messages = [LLMMessage(role="user", content="Hi")]
    
    response = await provider.complete(messages)
    
    assert response.content == "Hello user"
    assert response.prompt_tokens == 10
    assert response.completion_tokens == 5
    assert response.total_tokens == 15


@pytest.mark.asyncio
@patch("httpx.AsyncClient.post")
async def test_vllm_completion(mock_post):
    # Mocking vLLM API Response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {"role": "assistant", "content": "Welcome to enterprise platform"},
                "finish_reason": "stop"
            }
        ],
        "usage": {
            "prompt_tokens": 12,
            "completion_tokens": 8,
            "total_tokens": 20
        }
    }
    mock_post.return_value = mock_response

    provider = VLLMProvider(model="meta-llama", base_url="http://localhost:8000")
    messages = [LLMMessage(role="user", content="Hi")]
    
    response = await provider.complete(messages)
    
    assert response.content == "Welcome to enterprise platform"
    assert response.prompt_tokens == 12
    assert response.completion_tokens == 8
    assert response.total_tokens == 20


@patch.dict("os.environ", {"LLM_PROVIDER": "vllm", "VLLM_MODEL": "meta-llama"})
def test_factory_resolves_vllm():
    # Clear cache to force reload
    get_llm_provider.cache_clear()
    provider = get_llm_provider()
    assert isinstance(provider, VLLMProvider)
    assert provider.model == "meta-llama"
