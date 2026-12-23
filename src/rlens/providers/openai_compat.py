"""OpenAI uyumlu sohbet uç noktaları için ortak adaptör.

Groq ve NVIDIA NIM aynı `/chat/completions` sözleşmesini konuşur; fark yalnızca
adres, anahtar değişkeni ve çıktı sınırı alanının adıdır. Alt sınıflar bunları
sınıf özniteliği olarak verir; istek, yeniden deneme ve kesilme mantığı tek
yerdedir.

Model adı koda gömülmez — sağlayıcıların model kataloğu sık değişir ve gömülü
bir ad, paket eskidiğinde sessizce kırılır.
"""

from __future__ import annotations

import time

from rlens.config import ProviderConfig
from rlens.providers.base import (
    ProviderBadResponse,
    ProviderEmptyReply,
    ProviderTruncated,
    endpoint,
    header_secrets,
    post_with_retry,
    require_api_key,
    require_model,
    scrub,
    url_secrets,
)


class OpenAICompatibleProvider:
    name: str
    #: Kullanıcıya görünen ad (hata mesajları).
    label: str
    default_base_url: str
    api_key_variable: str
    #: Çıktı sınırının istek alanı; sağlayıcıya göre değişir.
    max_tokens_field: str = "max_tokens"

    def check(self, config: ProviderConfig) -> None:
        """Çağrıdan önce model, adres ve anahtarı denetler; komut iş yapmadan durur."""
        require_model(config, self.label)
        self.base_url(config)
        self.api_key(config)

    def base_url(self, config: ProviderConfig) -> str:
        return config.base_url or self.default_base_url

    def api_key(self, config: ProviderConfig) -> str | None:
        """Anahtar; `None` dönerse istek `Authorization` başlığı olmadan gider."""
        return require_api_key(self.api_key_variable, self.label)

    def generate(
        self,
        system: str,
        user: str,
        config: ProviderConfig,
        temperature: float = 0.2,
        *,
        sleep=time.sleep,
    ) -> str:
        model = require_model(config, self.label)
        base_url = self.base_url(config)
        key = self.api_key(config)
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"

        payload = {
            "model": model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if config.max_output_tokens:
            payload[self.max_tokens_field] = config.max_output_tokens
        data = post_with_retry(
            endpoint(base_url, "/chat/completions"),
            payload,
            headers,
            config,
            sleep=sleep,
        )

        try:
            choice = data["choices"][0]
            content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderBadResponse(
                f"{self.label} answered, but not in the chat-completions format (no "
                "`choices[0].message.content`). Check that `provider.base_url` points at an "
                "OpenAI-compatible API."
            ) from exc
        if choice.get("finish_reason") == "length":
            raise ProviderTruncated(
                f"{self.label} stopped the reply at the model's output limit "
                "(finish_reason: length). Raise `provider.max_output_tokens` in rlens.yaml.",
                partial=content or "",
            )
        if not isinstance(content, str) or not content.strip():
            # NVIDIA bir yanıtta `content: null` döndürdü (2026-11-11); boş değer
            # `advise`'da TypeError ile çöküyordu. "" ve yalnızca boşluk da aynı
            # durumdur: okunacak metin yok. Yanıtın şekli hataya yazılır.
            message = choice.get("message") or {}
            shape = (
                f"finish_reason: {choice.get('finish_reason')}; "
                f"message fields: {', '.join(sorted(message)) or 'none'}; "
                f"usage: {data.get('usage')}"
            )
            secrets = [*header_secrets(headers), *url_secrets(base_url)]
            raise ProviderEmptyReply(
                f"{self.label} returned an empty reply ({scrub(shape, secrets)}). There "
                "is nothing to read and nothing was cached: run again, or try another model."
            )
        return content
