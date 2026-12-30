"""OpenAI-compatible LLM provider implementation."""
import httpx
import json
from typing import AsyncIterator, List, Dict, Any, Optional

from app.config import settings
from app.services.llm.base import LLMProvider


class OpenAICompatibleProvider(LLMProvider):
    """LLM provider using OpenAI-compatible chat completions API."""

    def __init__(self):
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key
        self.model = settings.llm_model
        self.timeout = 60.0

        if not self.base_url or not self.api_key:
            raise ValueError("LLM_BASE_URL and LLM_API_KEY must be configured")

    def _get_headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> AsyncIterator[str]:
        """Stream chat completion tokens."""
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._get_headers(),
                json=payload,
            ) as response:
                if response.status_code != 200:
                    error_text = await response.aread()
                    raise Exception(f"LLM API error ({response.status_code}): {error_text.decode()}")

                async for line in response.aiter_lines():
                    line = line.strip()
                    if not line:
                        continue

                    if line.startswith("data: "):
                        data = line[6:]
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content")
                            if content:
                                yield content
                        except json.JSONDecodeError:
                            continue

    async def complete(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 2048,
    ) -> str:
        """Get complete chat completion (non-streaming)."""
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._get_headers(),
                json=payload,
            )

            if response.status_code != 200:
                raise Exception(f"LLM API error ({response.status_code}): {response.text}")

            data = response.json()
            return data["choices"][0]["message"]["content"]


# Create provider instance (will be initialized on first use)
llm_provider: Optional[OpenAICompatibleProvider] = None


def get_llm_provider() -> OpenAICompatibleProvider:
    """Get or create LLM provider instance."""
    global llm_provider
    if llm_provider is None:
        llm_provider = OpenAICompatibleProvider()
    return llm_provider