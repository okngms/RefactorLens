"""Ollama adapter (lokal).

Kodun makineden hiç çıkmaması gereken durumlar için. API anahtarı istemez;
karşılığında modeli kendiniz indirip çalıştırırsınız.

Yerel modeller genellikle daha yavaştır, bu yüzden zaman aşımının bulut
sağlayıcılardaki kadar kısa tutulmaması gerekebilir.
"""

from __future__ import annotations

import time

from rlens.config import ProviderConfig
from rlens.providers.base import (
    ProviderBadResponse,
    ProviderEmptyReply,
    ProviderTruncated,
    endpoint,
    post_with_retry,
    require_model,
)

DEFAULT_BASE_URL = "http://localhost:11434"


class OllamaProvider:
    name = "ollama"

    def check(self, config: ProviderConfig) -> None:
        """Çağrıdan önce model adını denetler; Ollama anahtar istemez."""
        require_model(config, "Ollama")

    def generate(
        self,
        system: str,
        user: str,
        config: ProviderConfig,
        temperature: float = 0.2,
        *,
        sleep=time.sleep,
    ) -> str:
        model = require_model(config, "Ollama")
        base_url = config.base_url or DEFAULT_BASE_URL

        payload = {
            "model": model,
            "stream": False,
            "options": {"temperature": temperature},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if config.max_output_tokens:
            payload["options"]["num_predict"] = config.max_output_tokens
        data = post_with_retry(
            endpoint(base_url, "/api/chat"),
            payload,
            {"Content-Type": "application/json"},
            config,
            sleep=sleep,
        )

        try:
            content = data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise ProviderBadResponse(
                "Ollama answered, but with no message content. Is the model pulled "
                "(`ollama pull <model>`) and the server running?"
            ) from exc
        if data.get("done_reason") == "length":
            raise ProviderTruncated(
                "Ollama stopped the reply at the model's output limit (done_reason: length). "
                "Raise `provider.max_output_tokens` in rlens.yaml.",
                partial=content or "",
            )
        if not isinstance(content, str) or not content.strip():
            raise ProviderEmptyReply(
                "Ollama returned an empty reply. There is nothing to read and nothing was "
                "cached: run again, or try another model."
            )
        return content
