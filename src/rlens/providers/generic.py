"""Genel OpenAI uyumlu sağlayıcı: adres, model ve anahtar değişkeni config'ten.

LM Studio, vLLM, llama.cpp sunucusu, OpenRouter ya da kendi ağ geçidiniz:
`/chat/completions` konuşan her servis. İstek mantığı `openai_compat`'tadır;
burada yalnızca adresin ve anahtarın nereden geldiği değişir.

* `provider.base_url` zorunludur; varsayılan bir adres tahmin edilmez.
* `provider.api_key_env` anahtarın kendisi değil, ortam değişkeninin adıdır.
  Verilmezse istek `Authorization` başlığı olmadan gider (yerel sunucular).
"""

from __future__ import annotations

from rlens.config import ProviderConfig
from rlens.providers.base import ProviderConfigError, require_api_key
from rlens.providers.openai_compat import OpenAICompatibleProvider

EXAMPLE = (
    "  provider:\n"
    "    name: openai_compatible\n"
    "    base_url: http://localhost:1234/v1\n"
    "    model: <model name the server lists>\n"
    "    api_key_env: MY_LLM_KEY   # optional: the variable that holds the key"
)


class GenericOpenAIProvider(OpenAICompatibleProvider):
    name = "openai_compatible"
    label = "OpenAI-compatible server"
    default_base_url = ""
    api_key_variable = ""

    def base_url(self, config: ProviderConfig) -> str:
        if not config.base_url:
            raise ProviderConfigError(
                "`openai_compatible` needs the server's address. Set `provider.base_url` "
                f"in rlens.yaml, for example:\n\n{EXAMPLE}\n"
            )
        return config.base_url

    def api_key(self, config: ProviderConfig) -> str | None:
        if config.api_key_env is None:
            return None
        return require_api_key(config.api_key_env, self.label)
