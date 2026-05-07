import asyncio
import logging
from typing import Any

import httpx

from bot.config import Settings
from bot.conversation import Message

logger = logging.getLogger(__name__)


class DeepSeekClientError(Exception):
    """Raised when DeepSeek cannot return a usable answer."""


class DeepSeekClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = httpx.AsyncClient(
            base_url=settings.deepseek_base_url,
            timeout=settings.request_timeout_seconds,
            headers={
                "Authorization": f"Bearer {settings.deepseek_api_key}",
                "Content-Type": "application/json",
            },
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def answer(self, messages: list[Message]) -> str:
        payload: dict[str, Any] = {
            "model": self._settings.deepseek_model,
            "messages": messages,
            "temperature": 0.4,
            "stream": False,
        }

        for attempt in range(2):
            try:
                response = await self._client.post("/chat/completions", json=payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"].strip()
                if not content:
                    raise DeepSeekClientError("DeepSeek returned an empty response")
                return content
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                logger.warning("DeepSeek network error on attempt %s: %s", attempt + 1, exc)
                if attempt == 0:
                    await asyncio.sleep(1)
                    continue
                raise DeepSeekClientError("DeepSeek request failed due to network error") from exc
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                logger.warning("DeepSeek HTTP error %s: %s", status_code, exc.response.text)
                if status_code in {429, 500, 502, 503, 504} and attempt == 0:
                    await asyncio.sleep(1)
                    continue
                raise DeepSeekClientError(f"DeepSeek API returned HTTP {status_code}") from exc
            except (KeyError, IndexError, ValueError) as exc:
                logger.exception("Unexpected DeepSeek response format")
                raise DeepSeekClientError("DeepSeek returned an unexpected response format") from exc

        raise DeepSeekClientError("DeepSeek request failed")
