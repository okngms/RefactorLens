"""Sağlayıcı seçimi.

Config'teki ad, sağlayıcı sınıfına burada eşlenir. Yeni bir sağlayıcı eklemek,
bu sözlüğe bir satır eklemek demektir.
"""

from __future__ import annotations

from rlens.config import ProviderConfig
from rlens.providers.base import (
    Provider,
    ProviderConfigError,
    ProviderError,
    load_env_file,
)
from rlens.providers.gemini import GeminiProvider
from rlens.providers.generic import GenericOpenAIProvider
from rlens.providers.groq import GroqProvider
from rlens.providers.nvidia import NvidiaProvider
from rlens.providers.ollama import OllamaProvider

#: Çekirdek sağlayıcılar Groq ve Ollama; Gemini (LensBench v1, N4) ve NVIDIA
#: (N8) opsiyoneldir. `openai_compatible` adresi ve anahtar değişkenini config'ten alır.
#: Yeni bir adaptör `config.KNOWN_PROVIDERS`'a da eklenir.
PROVIDERS = {
    GroqProvider.name: GroqProvider,
    OllamaProvider.name: OllamaProvider,
    GeminiProvider.name: GeminiProvider,
    NvidiaProvider.name: NvidiaProvider,
    GenericOpenAIProvider.name: GenericOpenAIProvider,
}

__all__ = [
    "PROVIDERS",
    "Provider",
    "ProviderConfigError",
    "ProviderError",
    "check_ready",
    "get_provider",
    "load_env_file",
]


def get_provider(config: ProviderConfig) -> Provider:
    """Config'te adı geçen sağlayıcıyı örnekler."""
    factory = PROVIDERS.get(config.name)
    if factory is None:
        raise ProviderConfigError(
            f"No adapter for provider '{config.name}'. Available: {', '.join(sorted(PROVIDERS))}."
        )
    return factory()


def check_ready(adapter: Provider, config: ProviderConfig) -> None:
    """Model ve anahtar eksikse ilk çağrıdan önce `ProviderConfigError`.

    Eksik ayar eskiden ilk istekte, "asking about ..." satırından sonra
    çıkıyordu. `check` taşımayan (test sahtesi) sağlayıcılar denetlenmez.
    """
    check = getattr(adapter, "check", None)
    if check is not None:
        check(config)
